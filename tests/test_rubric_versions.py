"""Names and deletion must preserve pinned grades and tenant boundaries."""

import json
from importlib import import_module
from unittest.mock import patch
from uuid import UUID, uuid4

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import func, select, text

from backend.db import models as m
from backend.services import scoring, trainee
from tests.test_rubrics import API, body
from tests.test_rubrics import org as rubric_org
from tests.test_scoring import _completed, _payload, _turns

org = rubric_org


@pytest.mark.asyncio
async def test_name_roundtrip_and_legacy_fallback(client, org):
    legacy = (await client.get(API, headers=org.admin_headers)).json()
    assert legacy["active"]["name"] == "Khung đánh giá bán hàng"
    org.rubric.source = {"filename": "Khung_NOX.pdf", "content": "Nguồn", "warnings": [], "excluded_metrics": []}
    org.db.flush()
    assert (await client.get(API, headers=org.admin_headers)).json()["active"]["name"] == "Khung NOX"
    proposal = {**body(), "name": "  Tư vấn SaaS nâng cao  "}
    saved = (await client.post(API, json=proposal, headers=org.admin_headers)).json()
    version = saved["versions"][0]
    assert version["name"] == "Tư vấn SaaS nâng cao"
    assert (await client.get(f"{API}/{version['id']}", headers=org.admin_headers)).json()["name"] == version["name"]
    for name in ("   ", "a" * 161):
        assert (await client.post(API, json={**body(), "name": name}, headers=org.admin_headers)).status_code == 422


@pytest.mark.asyncio
async def test_delete_draft_is_scoped_audited_and_never_reuses_version(client, org):
    saved = (await client.post(API, json={**body(), "name": "Nháp cần xoá"}, headers=org.admin_headers)).json()
    draft = saved["versions"][0]
    url = f"{API}/{draft['id']}"
    for headers, status in [(None, 401), (org.minh_headers, 403), (org.headers, 403), (org.foreign_headers, 404)]:
        assert (await client.delete(url, headers=headers)).status_code == status
    assert (await client.delete(f"{API}/{org.rubric.id}", headers=org.admin_headers)).status_code == 409
    result = await client.delete(url, headers=org.admin_headers)
    assert result.status_code == 200
    assert draft["id"] not in [v["id"] for v in result.json()["versions"]]
    retained = org.db.get(m.RubricVersion, UUID(draft["id"]))
    assert retained.deleted_at is not None and retained.name == "Nháp cần xoá"
    assert org.db.scalar(select(func.count()).select_from(m.RubricAxis).where(m.RubricAxis.rubric_id == retained.id)) == 4
    assert (await client.get(url, headers=org.admin_headers)).status_code == 404
    assert (await client.post(f"{url}/activate", headers=org.admin_headers)).status_code == 404
    assert (await client.delete(url, headers=org.admin_headers)).status_code == 404
    next_state = (await client.post(API, json=body(), headers=org.admin_headers)).json()
    assert next_state["versions"][0]["version"] == draft["version"] + 1
    audit = org.db.scalar(select(m.AuditEntry).where(m.AuditEntry.target_id == draft["id"],
                                                  m.AuditEntry.detail.like("Xoá phiên bản%")))
    assert audit.tenant_id == org.tenant


@pytest.mark.asyncio
@pytest.mark.parametrize("already_scored", [False, True])
async def test_delete_published_version_preserves_pinned_scoring_and_reports(client, org, already_scored):
    session = _completed(org.db, org)
    grade = scoring.validate_grade(json.dumps(_payload()), _turns())
    if already_scored:
        with patch.object(scoring, "generate_grade", return_value=grade):
            scoring.score_session(org.db, org.tenant, session.id)
    draft = (await client.post(API, json=body(), headers=org.admin_headers)).json()["versions"][0]
    assert (await client.post(f"{API}/{draft['id']}/activate", headers=org.admin_headers)).status_code == 200
    assert (await client.delete(f"{API}/{org.rubric.id}", headers=org.admin_headers)).status_code == 200
    org.db.refresh(session)
    assert session.rubric_id == org.rubric.id
    if not already_scored:
        with patch.object(scoring, "generate_grade", return_value=grade):
            scoring.score_session(org.db, org.tenant, session.id)
    report = trainee.session_report(org.db, org.minh, session.id)
    assert report["rubric_version"] == 1 and len(report["axes"]) == 4
    assert org.db.get(m.SessionScore, session.id).rubric_id == org.rubric.id


def test_migration_preserves_rows_and_blocks_resurrection_on_downgrade(db, monkeypatch):
    module = import_module("backend.db.migrations.versions.20261017_5b5be88a7195_rubric_names_and_soft_deletion")
    conn = db.connection()
    namespace = "rubric_names_" + uuid4().hex
    conn.execute(text(f"CREATE SCHEMA {namespace}"))
    conn.execute(text(f"SET LOCAL search_path TO {namespace}"))
    try:
        conn.execute(text("CREATE TABLE rubric_versions (id integer PRIMARY KEY)"))
        conn.execute(text("INSERT INTO rubric_versions VALUES (1)"))
        monkeypatch.setattr(module, "op", Operations(MigrationContext.configure(conn)))
        module.upgrade()
        assert conn.execute(text("SELECT id, name, deleted_at FROM rubric_versions")).one() == (1, None, None)
        conn.execute(text("UPDATE rubric_versions SET deleted_at = now()"))
        with pytest.raises(RuntimeError, match="Không thể downgrade"):
            module.downgrade()
        conn.execute(text("UPDATE rubric_versions SET deleted_at = NULL"))
        module.downgrade()
        assert conn.scalar(text("SELECT id FROM rubric_versions")) == 1
    finally:
        conn.execute(text("SET LOCAL search_path TO public"))
