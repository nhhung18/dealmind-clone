"""System admin manages companies and their company admins; company admins manage only their own company."""

from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import select

from backend.api import routes
from backend.db import models as m
from backend.db.base import get_db
from backend.main import app
from backend.services import auth
from backend.services.tenancy import accessible_project_ids

PASSWORD = "MatKhau@123"


def make_user(db, tenant, role):
    user = m.User(tenant_id=tenant, email=f"{uuid4().hex}@example.vn", full_name="Test User", role=role,
                  password_hash=auth.hash_password(PASSWORD))
    db.add(user)
    db.flush()
    token, _ = auth._open_session(db, user, 1)
    db.flush()
    return user, {"Authorization": f"Bearer {token}"}


@pytest.fixture
def org(db):
    home, tenant, other = [f"t_{uuid4().hex[:10]}" for _ in range(3)]
    db.add_all(m.Tenant(id=tid, name=tid) for tid in (home, tenant, other))
    db.flush()
    admin, ah = make_user(db, home, "admin")
    company_admin, ch = make_user(db, tenant, "company_admin")
    lead, lh = make_user(db, tenant, "lead")
    sale, sh = make_user(db, tenant, "trainee")
    other_admin, _ = make_user(db, other, "company_admin")
    db.add_all(m.Project(tenant_id=tid, id="SAME_PROJECT", name="Same code") for tid in (tenant, other))
    db.flush()
    app.dependency_overrides[get_db] = lambda: db
    yield SimpleNamespace(db=db, home=home, tenant=tenant, other=other, admin=admin, ah=ah,
                          company_admin=company_admin, ch=ch, lead=lead, lh=lh, sale=sale, sh=sh,
                          other_admin=other_admin)
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_system_admin_cannot_read_or_write_company_internals(client, org):
    for header in ({}, {"X-Tenant-ID": org.tenant}):
        headers = {**org.ah, **header}
        assert (await client.get("/api/v1/admin/projects", headers=headers)).status_code == 403
        assert (await client.get("/api/v1/admin/users", headers=headers)).status_code == 403
        assert (await client.get("/api/v1/projects", headers=headers)).status_code == 403
        created = await client.post("/api/v1/admin/projects", headers=headers,
                                    json={"id": "NEW", "name": "New project", "status": "prep"})
        assert created.status_code == 403
    assert org.db.get(m.Project, (org.tenant, "NEW")) is None


@pytest.mark.asyncio
async def test_company_admin_is_bound_to_own_company(client, org):
    assert (await client.get("/api/v1/platform/tenants", headers=org.ch)).status_code == 403
    assert (await client.get("/api/v1/admin/users", headers=org.lh)).status_code == 403
    users = await client.get("/api/v1/admin/users", headers=org.ch)
    assert users.status_code == 200
    assert {u["email"] for u in users.json()} == {org.company_admin.email, org.lead.email, org.sale.email}
    # Header từ request không đổi được công ty: vẫn chỉ thấy dự án công ty mình.
    forged = {**org.ch, "X-Tenant-ID": org.other}
    created = await client.post("/api/v1/admin/projects", headers=forged,
                                json={"id": "MINE", "name": "Mine", "status": "prep"})
    assert created.status_code == 201
    assert org.db.get(m.Project, (org.tenant, "MINE")) and org.db.get(m.Project, (org.other, "MINE")) is None
    company = await client.get("/api/v1/admin/company", headers=forged)
    assert company.status_code == 200 and company.json()["id"] == org.tenant
    # Cấp được vai trò trong công ty, không cấp được quản trị hệ thống.
    body = {"email": f"{uuid4().hex}@example.vn", "full_name": "New Admin", "password": PASSWORD}
    assert (await client.post("/api/v1/admin/users", headers=org.ch, json={**body, "role": "admin"})).status_code == 422
    made = await client.post("/api/v1/admin/users", headers=org.ch, json={**body, "role": "company_admin"})
    assert made.status_code == 201 and made.json()["role"] == "company_admin"
    patch = await client.patch(f"/api/v1/admin/users/{org.sale.id}", headers=org.ch, json={"role": "admin"})
    assert patch.status_code == 422
    assert (await client.patch(f"/api/v1/admin/users/{org.other_admin.id}", headers=org.ch,
                               json={"full_name": "Changed Name"})).status_code == 404
    self_lock = await client.patch(f"/api/v1/admin/users/{org.company_admin.id}", headers=org.ch,
                                   json={"is_active": False})
    assert self_lock.status_code == 409 and org.company_admin.is_active


@pytest.mark.asyncio
async def test_platform_admin_in_company_tenant_is_hidden_and_untouchable(client, org):
    # Quản trị hệ thống có `tenant_id` chỉ để thoả khoá ngoại; công ty không thấy, không sửa được.
    platform_admin, _ = make_user(org.db, org.tenant, "admin")
    emails = {u["email"] for u in (await client.get("/api/v1/admin/users", headers=org.ch)).json()}
    assert platform_admin.email not in emails
    patch = await client.patch(f"/api/v1/admin/users/{platform_admin.id}", headers=org.ch, json={"is_active": False})
    assert patch.status_code == 404 and platform_admin.is_active


@pytest.mark.asyncio
async def test_system_admin_manages_only_company_admin_accounts(client, org):
    url = f"/api/v1/platform/tenants/{org.tenant}/admins"
    listed = await client.get(url, headers=org.ah)
    assert listed.status_code == 200 and [u["email"] for u in listed.json()] == [org.company_admin.email]
    assert (await client.get(url, headers=org.ch)).status_code == 403
    assert (await client.get("/api/v1/platform/tenants/MISSING/admins", headers=org.ah)).status_code == 404

    body = {"email": f"{uuid4().hex}@example.vn", "full_name": "Second Admin", "password": PASSWORD}
    created = await client.post(url, headers=org.ah, json=body)
    assert created.status_code == 201 and created.json()["role"] == "company_admin"
    assert (await client.post(url, headers=org.ah, json={**body, "role": "lead"})).status_code == 422
    stored = org.db.scalar(select(m.User).where(m.User.email == body["email"]))
    assert stored.tenant_id == org.tenant
    audit = org.db.scalar(select(m.AuditEntry).where(m.AuditEntry.tenant_id == org.tenant,
                                                    m.AuditEntry.target_id == str(stored.id)))
    assert audit.actor_id is None and audit.data["operator"]["id"] == str(org.admin.id)

    locked = await client.patch(f"{url}/{stored.id}", headers=org.ah, json={"is_active": False})
    assert locked.status_code == 200 and locked.json()["is_active"] is False
    reset = await client.post(f"{url}/{org.company_admin.id}/reset-password", headers=org.ah,
                              json={"password": "MatKhauMoi@123"})
    assert reset.status_code == 200
    # Chỉ chạm được quản trị công ty, không chạm lead/sale.
    assert (await client.patch(f"{url}/{org.sale.id}", headers=org.ah, json={"is_active": False})).status_code == 404
    assert (await client.patch(f"{url}/{org.sale.id}", headers=org.ah, json={"role": "lead"})).status_code == 422
    assert org.sale.is_active


@pytest.mark.asyncio
async def test_company_create_atomic_and_suspend_revokes_members(client, org):
    tid = f"NEW_{uuid4().hex[:8]}"
    body = {"id": tid, "name": "New company", "admin_email": f"{uuid4().hex}@new.vn",
            "admin_name": "Company Admin", "admin_password": PASSWORD}
    created = await client.post("/api/v1/platform/tenants", headers=org.ah, json=body)
    assert created.status_code == 201
    assert created.json()["user_count"] == 1 and created.json()["session_count"] == 0
    assert created.json()["admin_email"] == body["admin_email"] and created.json()["admin_count"] == 1
    company_admin = org.db.scalar(select(m.User).where(m.User.email == body["admin_email"]))
    assert company_admin.role == "company_admin" and auth.verify_password(PASSWORD, company_admin.password_hash)
    assert org.db.scalar(select(m.RubricVersion).where(m.RubricVersion.tenant_id == tid, m.RubricVersion.is_active))
    assert org.db.get(m.TenantSettings, tid)
    login = await client.post("/api/v1/auth/login", json={"email": company_admin.email, "password": PASSWORD})
    assert login.json()["user"]["tenant_id"] == tid and login.json()["user"]["tenant_name"] == "New company"
    headers = {"Authorization": f"Bearer {login.json()['token']}"}
    assert (await client.patch(f"/api/v1/platform/tenants/{tid}", headers=org.ah,
                               json={"is_active": False})).status_code == 200
    assert (await client.get("/api/v1/auth/me", headers=headers)).status_code == 401
    assert (await client.post("/api/v1/auth/login",
                              json={"email": company_admin.email, "password": PASSWORD})).status_code == 403
    await client.patch(f"/api/v1/platform/tenants/{tid}", headers=org.ah, json={"is_active": True})
    assert (await client.get("/api/v1/auth/me", headers=headers)).status_code == 401
    # Email quản trị trùng không được để lại công ty tạo dở.
    tid2 = f"NEW_{uuid4().hex[:8]}"
    bad = await client.post("/api/v1/platform/tenants", headers=org.ah, json={**body, "id": tid2})
    assert bad.status_code == 409 and org.db.get(m.Tenant, tid2) is None


@pytest.mark.asyncio
async def test_project_assignment_only_grants_same_company(client, org):
    team = m.Team(tenant_id=org.tenant, name="Sales", lead_id=org.lead.id)
    org.db.add(team)
    org.db.flush()
    org.sale.team_id = team.id
    org.db.flush()
    assert accessible_project_ids(org.db, org.lead) == set()
    assert accessible_project_ids(org.db, org.sale) == set()
    assert accessible_project_ids(org.db, org.company_admin) == {"SAME_PROJECT"}
    url = f"/api/v1/admin/teams/{team.id}/projects"
    assert (await client.put(url, headers=org.ch, json={"project_ids": ["MISSING"]})).status_code == 422
    result = await client.put(url, headers=org.ch, json={"project_ids": ["SAME_PROJECT"]})
    assert result.status_code == 200 and result.json()["project_ids"] == ["SAME_PROJECT"]
    assert accessible_project_ids(org.db, org.lead) == {"SAME_PROJECT"}
    assert accessible_project_ids(org.db, org.sale) == {"SAME_PROJECT"}
    assert org.db.get(m.TeamProject, (org.other, team.id, "SAME_PROJECT")) is None


@pytest.mark.asyncio
async def test_analytics_empty_and_company_scoped(client, org):
    result = await client.get("/api/v1/admin/analytics", headers=org.ch)
    assert result.status_code == 200
    assert result.json()["user_count"] == 3
    assert result.json()["project_count"] == 1
    assert result.json()["session_count"] == 0
    assert result.json()["machine_final_mae"] is None
    global_result = await client.get("/api/v1/platform/dashboard", headers=org.ah)
    assert global_result.status_code == 200
    assert org.tenant in {t["id"] for t in global_result.json()["tenants"]}


@pytest.mark.asyncio
async def test_suspended_company_key_cannot_factcheck(client, org, monkeypatch):
    key = "a" * 32
    monkeypatch.setattr(routes, "get_settings", lambda: SimpleNamespace(fact_check_api_keys={org.tenant: key}))
    org.db.get(m.Tenant, org.tenant).is_active = False
    org.db.flush()
    response = await client.post("/api/v1/fact-check", headers={"X-API-Key": key},
                                 json={"project_id": "SAME_PROJECT", "session_date": "2026-10-03", "claim": "Giá 8%"})
    assert response.status_code == 403
