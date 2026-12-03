from uuid import uuid4

from sqlalchemy import func, select, text

from backend.config import get_settings
from backend.db import models as m
from backend.db.base import Base
from backend.db.demo_seed import PERSONAS, PROJECTS, TEAMS, seed_demo


def _counts(db, tenant):
    tables = (m.User, m.Team, m.Project, m.CustomerPersona, m.RubricVersion, m.Document, m.AuditEntry,
              m.PracticeSession, m.SessionScore, m.ReviewItem, m.Assignment, m.Certification)
    return {t.__name__: db.scalar(select(func.count()).select_from(t).where(t.tenant_id == tenant)) for t in tables}


def test_demo_seed_fills_admin_screens_and_is_idempotent(db):
    """Schema riêng trong transaction rollback; không phụ thuộc tài khoản demo đã được sửa ở DB dev."""
    schema = "seed_test_" + uuid4().hex
    db.execute(text(f'CREATE SCHEMA "{schema}"'))
    db.execute(text(f'SET LOCAL search_path TO "{schema}", public'))
    Base.metadata.create_all(db.connection(), checkfirst=False)
    tenant = get_settings().auth_default_tenant
    before = _counts(db, tenant)
    seed_demo(db, tenant, ingest=False)
    first = _counts(db, tenant)

    teams = {t.name: t for t in db.scalars(select(m.Team).where(m.Team.tenant_id == tenant))}
    assert {name for name, *_ in TEAMS} <= set(teams)
    assert teams["Nhóm Lakeview (mới)"].lead_id is None
    unassigned = db.scalars(select(m.User.email).where(
        m.User.tenant_id == tenant, m.User.role == "trainee", m.User.team_id.is_(None)
    )).all()
    assert {"trang.phan@dealmind.vn", "khoa.bui@dealmind.vn"} <= set(unassigned)
    assert not db.scalar(select(m.User).where(m.User.email == "long.hoang@dealmind.vn")).is_active

    projects = {p.id: p.status for p in db.scalars(select(m.Project).where(m.Project.tenant_id == tenant))}
    assert {pid: status for pid, _, status in PROJECTS}.items() <= projects.items()
    personas = set(db.scalars(select(m.CustomerPersona.name).where(m.CustomerPersona.tenant_id == tenant)))
    assert {p["name"] for p in PERSONAS} <= personas

    active = db.scalar(select(m.RubricVersion).where(m.RubricVersion.tenant_id == tenant, m.RubricVersion.is_active))
    assert active is not None and first["RubricVersion"] >= 2
    assert db.get(m.TenantSettings, tenant) is not None
    broken = db.get(m.Document, (tenant, "THE_MIRA", "DOC_MIRA_PL_SCAN"))
    assert broken.index_status == "error"

    # Phiên luyện demo cho màn lead: phiên của sale trong nhóm, có điểm, có mục chờ duyệt.
    if before["PracticeSession"]:
        # Real chat sessions are unscored. The seed deliberately preserves them,
        # rather than adding fabricated scores or replacing their conversation.
        for table in ("PracticeSession", "SessionScore", "ReviewItem", "Assignment"):
            assert first[table] == before[table]
    else:
        assert first["PracticeSession"] > 0 and first["SessionScore"] == first["PracticeSession"]
        assert first["ReviewItem"] > 0 and first["Assignment"] > 0
        scored = db.scalars(select(m.SessionScore).where(m.SessionScore.tenant_id == tenant)).all()
        assert {s.status for s in scored} == {"final", "provisional"}

    seed_demo(db, tenant, ingest=False)
    assert _counts(db, tenant) == first  # chạy lại không tạo trùng, không ghi thêm nhật ký
