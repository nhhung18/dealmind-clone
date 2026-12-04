"""Schema code-first: model dựng được DDL, và database đã migrate chặn đúng các quy tắc nghiệp vụ.

Test database chạy trên DATABASE_URL đã `alembic upgrade head`, mọi thứ nằm trong
một transaction rồi rollback. Chưa có PostgreSQL / chưa migrate thì bỏ qua.
"""

import re
from datetime import date
from importlib import import_module
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.script import ScriptDirectory
from sqlalchemy import text
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import DBAPIError
from sqlalchemy.schema import CreateTable

from backend.db import models as m
from backend.db.base import Base, sqlalchemy_url


def test_migrations_have_one_head():
    """Startup and readiness both require one unambiguous Alembic head."""
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    assert ScriptDirectory.from_config(config).get_current_head() is not None


def test_models_compile_to_postgres_ddl():
    tables = Base.metadata.tables.values()
    assert len(tables) == 51
    for table in tables:
        CreateTable(table).compile(dialect=postgresql.dialect())


def test_data_dictionary_matches_models():
    """docs/architecture/db-tables.md phải liệt kê đúng bảng, cột và NOT NULL như model — sửa model thì sửa cả tài liệu."""
    path = Path(__file__).resolve().parents[1] / "docs" / "architecture" / "db-tables.md"
    documented: dict[str, dict[str, bool]] = {}
    table = None
    for line in path.read_text(encoding="utf-8").splitlines():
        if heading := re.fullmatch(r"### `(\w+)`", line.strip()):
            table = documented.setdefault(heading.group(1), {})
        elif table is not None and (row := re.match(r"\| `(\w+)` \|", line)):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            table[row.group(1)] = cells[3] == "có"

    expected = {
        name: {c.name: not c.nullable for c in t.columns} for name, t in Base.metadata.tables.items()
    }
    assert sorted(documented) == sorted(expected), "bảng trong tài liệu khác model"
    for name, columns in expected.items():
        assert documented[name] == columns, f"cột hoặc cột «Bắt buộc» của `{name}` khác model"


def test_database_url_uses_psycopg3_driver():
    assert sqlalchemy_url("postgresql://u:p@h:5433/db") == "postgresql+psycopg://u:p@h:5433/db"


def test_payment_source_migration_backfills_only_audited_manual_and_downgrades_without_losing_rows(db, monkeypatch):
    namespace = f"payment_migration_{uuid4().hex}"
    connection = db.connection()
    connection.execute(text(f"CREATE SCHEMA {namespace}"))
    connection.execute(text(f"SET LOCAL search_path TO {namespace}, public"))
    migration = import_module("backend.db.migrations.versions.20261013_10f1894b0301_payment_source_revenue")
    monkeypatch.setattr(migration, "op", Operations(MigrationContext.configure(connection)))
    try:
        connection.execute(text("CREATE TABLE platform_payments (id uuid PRIMARY KEY, tenant_id text, paid_on date, created_at timestamptz)"))
        connection.execute(text("CREATE TABLE platform_audit (action text, target_id text, tenant_id text)"))
        ids = [str(uuid4()) for _ in range(3)]
        for value in ids:
            connection.execute(text("INSERT INTO platform_payments VALUES (:id, 'A', CURRENT_DATE, now())"), {"id": value})
        for value, tenant in ((ids[0], "A"), (ids[1], "B")):
            connection.execute(text("INSERT INTO platform_audit VALUES ('payment.record', :id, :tenant)"), {"id": value, "tenant": tenant})
        migration.upgrade()
        sources = dict(connection.execute(text("SELECT id::text, source FROM platform_payments")).all())
        assert sources == {ids[0]: "manual", ids[1]: "stripe_unknown", ids[2]: "stripe_unknown"}
        with pytest.raises(DBAPIError), connection.begin_nested():
            connection.execute(text("UPDATE platform_payments SET source = 'fake'"))
        migration.downgrade()
        assert connection.scalar(text("SELECT count(*) FROM platform_payments")) == 3
        assert connection.scalar(text("SELECT count(*) FROM information_schema.columns WHERE table_schema = :s AND table_name = 'platform_payments' AND column_name = 'source'"), {"s": namespace}) == 0
    finally:
        connection.execute(text("SET LOCAL search_path TO public"))


def test_notifications_migration_upgrade_and_downgrade_in_isolated_schema(db):
    namespace = f"notification_migration_{uuid4().hex}"
    connection = db.connection()
    connection.execute(text(f"CREATE SCHEMA {namespace}"))
    connection.execute(text(f"SET LOCAL search_path TO {namespace}, public"))
    migration = import_module("backend.db.migrations.versions.20261013_8cdfae97e99f_internal_notifications")
    context = MigrationContext.configure(connection)
    with Operations.context(context):
        migration.upgrade()
        assert connection.scalar(text("SELECT count(*) FROM information_schema.columns WHERE table_schema = :s "
                                      "AND table_name = 'notifications'"), {"s": namespace}) == 13
        assert connection.scalar(text("SELECT count(*) FROM pg_indexes WHERE schemaname = :s "
                                      "AND tablename = 'notifications'"), {"s": namespace}) == 6
        migration.downgrade()
        assert connection.scalar(text("SELECT count(*) FROM information_schema.tables WHERE table_schema = :s "
                                      "AND table_name = 'notifications'"), {"s": namespace}) == 0


@pytest.mark.parametrize("owner_check", ["tenant_owner_role", "users_tenant_owner_role_check"])
def test_company_admin_migration_preserves_users_with_old_constraint_names(db, owner_check):
    connection = db.connection()
    # A temporary table shadows public.users; all DDL and rows roll back with the fixture.
    connection.execute(text(f"""CREATE TEMP TABLE users (
        id integer PRIMARY KEY,
        role text NOT NULL CONSTRAINT users_role_check CHECK (role IN ('trainee', 'lead', 'admin')),
        is_tenant_owner boolean NOT NULL DEFAULT false
            CONSTRAINT {owner_check} CHECK (NOT is_tenant_owner OR role = 'lead')
    ) ON COMMIT DROP"""))
    connection.execute(text("INSERT INTO users VALUES (1, 'lead', true), (2, 'trainee', false), (3, 'admin', false)"))
    migration = import_module("backend.db.migrations.versions.20261008_0009_company_admin_role")
    context = MigrationContext.configure(connection, opts={"target_metadata": Base.metadata})
    with Operations.context(context):
        migration.upgrade()
        assert connection.execute(text("SELECT * FROM users ORDER BY id")).all() == [
            (1, "lead"), (2, "trainee"), (3, "admin"),
        ]
        connection.execute(text("INSERT INTO users VALUES (4, 'company_admin')"))
        fails(db, "users_role_check", "INSERT INTO users VALUES (5, 'invalid')")
        migration.downgrade()
        assert connection.execute(text("SELECT * FROM users ORDER BY id")).all() == [
            (1, "lead", False), (2, "trainee", False), (3, "admin", False), (4, "lead", True),
        ]
        fails(db, "users_role_check", "INSERT INTO users VALUES (5, 'company_admin', false)")
        fails(db, "users_tenant_owner_role_check", "UPDATE users SET is_tenant_owner = true WHERE id = 2")


@pytest.fixture
def seed(db):
    tenant, other = f"t_{uuid4().hex[:10]}", f"o_{uuid4().hex[:10]}"
    db.add_all([m.Tenant(id=tenant, name=tenant), m.Tenant(id=other, name=other)])
    db.flush()
    lead = m.User(tenant_id=tenant, email=f"lead@{tenant}.vn", full_name="Trần Thị Lan", role="lead")
    outsider = m.User(tenant_id=other, email=f"lead@{other}.vn", full_name="Người ngoài", role="lead")
    db.add_all([lead, outsider, m.Project(tenant_id=tenant, id="P", name="Sunrise Residence")])
    db.flush()
    db.add(m.Document(
        tenant_id=tenant, project_id="P", id="D", title="Bảng hàng", version="v1",
        effective_from=date(2026, 1, 1), effective_to=date(2026, 12, 31), source_path="bang-hang.md",
    ))
    scenario = m.Scenario(tenant_id=tenant, project_id="P", name="Sunrise · cây v1", created_by=lead.id)
    db.add(scenario)
    db.flush()
    version = m.ScenarioVersion(
        tenant_id=tenant, scenario_id=scenario.id, version=1, root_node_key="N01", built_by=lead.id
    )
    db.add(version)
    db.flush()
    db.add_all([
        m.ScenarioClaim(
            tenant_id=tenant, version_id=version.id, claim_key="C001", category="gia", text="giá từ 3,2 tỷ",
            source_span="Căn 1 phòng ngủ giá từ 3,2 tỷ đồng.", project_id="P", document_id="D",
            document_version="v1",
        ),
        m.TreeNode(
            tenant_id=tenant, version_id=version.id, node_key="N01", kind="root", title="Chào",
            template="Dạ em chào anh/chị.", tone_label="niềm nở", tone_level=1,
        ),
    ])
    db.flush()
    return SimpleNamespace(db=db, tenant=tenant, other=other, lead=lead, outsider=outsider, version=version)


def run(db, sql, **params):
    return db.execute(text(sql), params)


def fails(db, reason, sql, **params):
    """Câu lệnh phải bị database từ chối đúng vì `reason`; savepoint giữ transaction ngoài còn dùng được."""
    with pytest.raises(DBAPIError, match=reason):
        with db.begin_nested():
            run(db, sql, **params)


def approve(s, gate_passed, note=None):
    run(
        s.db,
        "UPDATE scenario_versions SET status = 'approved', approved_by = :u, approved_at = now(),"
        " gate_passed = :g, approval_note = :n WHERE id = :v",
        u=s.lead.id, g=gate_passed, n=note, v=s.version.id,
    )


def start_session(s):
    return run(
        s.db,
        "INSERT INTO practice_sessions (tenant_id, trainee_id, scenario_version_id, persona, channel)"
        " VALUES (:t, :u, :v, '{}', 'chat') RETURNING id",
        t=s.tenant, u=s.lead.id, v=s.version.id,
    ).scalar_one()


def test_approving_failed_gate_requires_a_reason(seed):
    with pytest.raises(DBAPIError, match="scenario_versions_approval_check"):
        with seed.db.begin_nested():
            approve(seed, gate_passed=False, note="  ")
    approve(seed, gate_passed=False, note="Tài liệu phí quản lý chưa có bản chính thức")


def test_approved_tree_is_frozen_and_cannot_return_to_draft(seed):
    approve(seed, gate_passed=True)
    fails(seed.db, "no longer a draft", "UPDATE tree_nodes SET title = 'Sửa lén' WHERE version_id = :v", v=seed.version.id)
    fails(seed.db, "no longer a draft", "DELETE FROM scenario_claims WHERE version_id = :v", v=seed.version.id)
    fails(seed.db, "cannot return to draft", "UPDATE scenario_versions SET status = 'draft' WHERE id = :v", v=seed.version.id)


def test_practice_only_on_approved_tree(seed):
    with pytest.raises(DBAPIError, match="not approved for practice"):
        with seed.db.begin_nested():
            start_session(seed)
    approve(seed, gate_passed=True)
    assert start_session(seed) > 0


def test_rows_cannot_reference_another_tenant(seed):
    fails(
        seed.db, "scenarios_tenant_id_created_by_fkey",
        "INSERT INTO scenarios (tenant_id, project_id, name, created_by) VALUES (:t, 'P', 'x', :u)",
        t=seed.tenant, u=seed.outsider.id,
    )


def test_fact_check_verdict_must_cite_evidence(seed):
    approve(seed, gate_passed=True)
    session_id = start_session(seed)
    run(
        seed.db,
        "INSERT INTO session_turns (tenant_id, session_id, turn_no, speaker, text)"
        " VALUES (:t, :s, 1, 'sale', 'Khoảng 6 tháng nữa là có sổ')",
        t=seed.tenant, s=session_id,
    )
    insert = (
        "INSERT INTO fact_checks (tenant_id, session_id, turn_no, claim, verdict, project_id,"
        " document_id, evidence_quote, explanation) VALUES (:t, :s, 1, 'Có sổ sau 6 tháng', 'INCORRECT', 'P',"
        " :d, :q, 'Tài liệu ghi dự kiến quý 4/2027')"
    )
    fails(seed.db, "fact_checks_cited_check", insert, t=seed.tenant, s=session_id, d=None, q=None)
    run(seed.db, insert, t=seed.tenant, s=session_id, d="D", q="Sổ hồng dự kiến cấp từ quý 4/2027")


def test_reingest_keeps_claim_citation_but_drops_chunk_link(seed):
    vector = "[" + ",".join(["0.1"] * 1024) + "]"
    chunk_id = run(
        seed.db,
        "INSERT INTO doc_chunks (tenant_id, project_id, document_id, chunk_index, source_line, content,"
        " embedding_model, embedding) VALUES (:t, 'P', 'D', 0, 3, 'Căn 1 phòng ngủ...', 'test', CAST(:e AS vector))"
        " RETURNING id",
        t=seed.tenant, e=vector,
    ).scalar_one()
    run(seed.db, "UPDATE scenario_claims SET chunk_id = :c WHERE version_id = :v", c=chunk_id, v=seed.version.id)
    run(seed.db, "DELETE FROM doc_chunks WHERE id = :c", c=chunk_id)
    row = run(seed.db, "SELECT chunk_id, source_span FROM scenario_claims WHERE version_id = :v",
              v=seed.version.id).one()
    assert row.chunk_id is None
    assert row.source_span.startswith("Căn 1 phòng ngủ")
