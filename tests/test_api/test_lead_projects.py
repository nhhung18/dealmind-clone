"""CRUD dự án của trưởng nhóm + Smart Hybrid Delete (xoá hẳn nếu rỗng, đóng nếu còn dữ liệu)."""

import pytest
from sqlalchemy import select

from backend.db import models as m
from backend.db.base import get_db
from backend.main import app
from tests.test_api.test_lead import make_org

API = "/api/v1/lead"


@pytest.fixture
def org(db):
    data = make_org(db)
    app.dependency_overrides[get_db] = lambda: db
    yield data
    app.dependency_overrides.clear()


def _team2_id(org):
    return org.db.scalar(select(m.Team.id).where(m.Team.tenant_id == org.tenant, m.Team.lead_id == org.lead2.id))


@pytest.mark.asyncio
async def test_only_lead_can_crud_projects(client, org):
    body = {"id": "NEWPRJ", "name": "Dự án mới", "status": "prep"}
    assert (await client.post(f"{API}/projects", json=body)).status_code == 401
    assert (await client.post(f"{API}/projects", json=body, headers=org.minh_headers)).status_code == 403
    assert (await client.patch(f"{API}/projects/{org.project_id}", json={"name": "xx"},
                               headers=org.minh_headers)).status_code == 403
    assert (await client.delete(f"{API}/projects/{org.project_id}", headers=org.minh_headers)).status_code == 403


@pytest.mark.asyncio
async def test_lead_creates_project_auto_assigns_single_team(client, org):
    body = {"id": "NEWPRJ", "name": "Dự án mới", "status": "prep"}
    res = await client.post(f"{API}/projects", json=body, headers=org.headers)
    assert res.status_code == 201
    data = res.json()
    assert data["id"] == "NEWPRJ" and data["name"] == "Dự án mới" and data["status"] == "prep"
    link = org.db.get(m.TeamProject, (org.tenant, org.team.id, "NEWPRJ"))
    assert link is not None
    # Vào ngay danh sách dự án trong phạm vi của lead (API chung /api/v1/projects).
    listing = await client.get("/api/v1/projects", headers=org.headers)
    assert "NEWPRJ" in [p["id"] for p in listing.json()]


@pytest.mark.asyncio
async def test_create_project_duplicate_id_conflicts(client, org):
    body = {"id": org.project_id, "name": "Trùng mã", "status": "prep"}
    res = await client.post(f"{API}/projects", json=body, headers=org.headers)
    assert res.status_code == 409


@pytest.mark.asyncio
async def test_create_project_rejects_team_not_owned(client, org):
    other_team = _team2_id(org)
    body = {"id": "NEWPRJ", "name": "Dự án mới", "status": "prep", "team_id": str(other_team)}
    res = await client.post(f"{API}/projects", json=body, headers=org.headers)
    assert res.status_code == 422
    assert org.db.get(m.Project, (org.tenant, "NEWPRJ")) is None


@pytest.mark.asyncio
async def test_lead_updates_own_project(client, org):
    res = await client.patch(f"{API}/projects/{org.project_id}", json={"name": "Tên mới", "status": "closed"},
                             headers=org.headers)
    assert res.status_code == 200
    body = res.json()
    assert body["name"] == "Tên mới"
    assert body["status"] == "closed"
    entry = org.db.scalar(select(m.AuditEntry).where(m.AuditEntry.tenant_id == org.tenant,
                                                      m.AuditEntry.target_type == "project",
                                                      m.AuditEntry.target_id == org.project_id)
                           .order_by(m.AuditEntry.id.desc()))
    assert entry is not None and "Tên mới" in entry.detail


@pytest.mark.asyncio
async def test_lead_cannot_update_project_outside_scope(client, org):
    # Dự án chỉ gán cho nhóm của lead2 (Dũng) — Lan (org.lead) không được sửa.
    other_team = _team2_id(org)
    org.db.add(m.Project(tenant_id=org.tenant, id="ONLYDUNG", name="Chỉ nhóm Dũng", status="prep"))
    org.db.add(m.TeamProject(tenant_id=org.tenant, team_id=other_team, project_id="ONLYDUNG"))
    org.db.commit()
    res = await client.patch(f"{API}/projects/ONLYDUNG", json={"name": "xx"}, headers=org.headers)
    assert res.status_code == 404


@pytest.mark.asyncio
async def test_delete_project_without_data_hard_deletes(client, org):
    create = await client.post(f"{API}/projects", json={"id": "EMPTYPRJ", "name": "Rỗng", "status": "prep"},
                               headers=org.headers)
    assert create.status_code == 201
    res = await client.delete(f"{API}/projects/EMPTYPRJ", headers=org.headers)
    assert res.status_code == 200
    assert res.json() == {"mode": "deleted"}
    assert org.db.get(m.Project, (org.tenant, "EMPTYPRJ")) is None


@pytest.mark.asyncio
async def test_delete_project_with_data_closes_instead(client, org):
    # org.project_id đã có Scenario (seed trong make_org) — ràng buộc khoá ngoại sẽ chặn xoá hẳn.
    res = await client.delete(f"{API}/projects/{org.project_id}", headers=org.headers)
    assert res.status_code == 200
    assert res.json() == {"mode": "closed"}
    project = org.db.get(m.Project, (org.tenant, org.project_id))
    assert project is not None
    assert project.status == "closed"


@pytest.mark.asyncio
async def test_update_and_delete_missing_project_not_found(client, org):
    assert (await client.delete(f"{API}/projects/NOPE", headers=org.headers)).status_code == 404
    assert (await client.patch(f"{API}/projects/NOPE", json={"name": "xx"}, headers=org.headers)).status_code == 404
