from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import select

from backend.db import models as m
from backend.db.base import get_db
from backend.main import app
from backend.services import auth

URL = "/api/v1/admin/users"
PASSWORD = "MatKhau@123"


def _user(db, tenant, role, name):
    user = m.User(
        tenant_id=tenant, email=f"{name}@{tenant}.vn", full_name=name.title(), role=role,
        password_hash=auth.hash_password(PASSWORD),
    )
    db.add(user)
    db.flush()
    token, _ = auth._open_session(db, user, hours=1)
    db.flush()
    return user, {"Authorization": f"Bearer {token}"}


@pytest.fixture
def org(db):
    """Hai tenant: tenant chính có quản trị công ty + trainee, tenant khác có một người ngoài."""
    tenant, other = f"t_{uuid4().hex[:10]}", f"o_{uuid4().hex[:10]}"
    db.add_all([m.Tenant(id=tenant, name=tenant), m.Tenant(id=other, name=other)])
    db.flush()
    admin, admin_headers = _user(db, tenant, "company_admin", "admin")
    trainee, trainee_headers = _user(db, tenant, "trainee", "minh")
    outsider, _ = _user(db, other, "trainee", "ngoai")
    app.dependency_overrides[get_db] = lambda: db
    yield SimpleNamespace(
        db=db, tenant=tenant, admin=admin, admin_headers=admin_headers,
        trainee=trainee, trainee_headers=trainee_headers, outsider=outsider,
    )
    app.dependency_overrides.clear()


async def login(client, email, password=PASSWORD):
    return await client.post("/api/v1/auth/login", json={"email": email, "password": password})


@pytest.mark.asyncio
async def test_only_company_admin_can_use_the_api(client, org):
    assert (await client.get(URL)).status_code == 401
    assert (await client.get(URL, headers=org.trainee_headers)).status_code == 403
    body = {"email": "x@y.vn", "full_name": "X Y", "role": "trainee", "password": PASSWORD}
    assert (await client.post(URL, json=body, headers=org.trainee_headers)).status_code == 403
    # Quản trị hệ thống quản lý công ty qua /platform, không quản lý tài khoản nội bộ ở đây.
    _, system_headers = _user(org.db, org.tenant, "admin", "system")
    assert (await client.get(URL, headers=system_headers)).status_code == 403
    assert (await client.post(URL, json=body, headers=system_headers)).status_code == 403


@pytest.mark.asyncio
async def test_list_shows_only_own_tenant(client, org):
    response = await client.get(URL, headers=org.admin_headers)
    assert response.status_code == 200
    emails = {u["email"] for u in response.json()}
    assert emails == {org.admin.email, org.trainee.email}
    assert "password_hash" not in response.json()[0]


@pytest.mark.asyncio
async def test_create_user_with_role_in_admin_tenant(client, org):
    body = {"email": " Lan@CongTy.vn ", "full_name": "Trần Thị Lan", "role": "lead", "password": PASSWORD}
    created = await client.post(URL, json=body, headers=org.admin_headers)
    assert created.status_code == 201
    assert created.json()["email"] == "lan@congty.vn" and created.json()["role"] == "lead"
    stored = org.db.scalar(select(m.User).where(m.User.email == "lan@congty.vn"))
    assert stored.tenant_id == org.tenant

    logged_in = await login(client, "lan@congty.vn")
    assert logged_in.status_code == 200 and logged_in.json()["user"]["role"] == "lead"

    assert (await client.post(URL, json=body, headers=org.admin_headers)).status_code == 409
    forged = {**body, "email": "khac@congty.vn", "tenant_id": "OTHER"}
    assert (await client.post(URL, json=forged, headers=org.admin_headers)).status_code == 422
    weak = {**body, "email": "khac@congty.vn", "password": "ngan"}
    assert (await client.post(URL, json=weak, headers=org.admin_headers)).status_code == 422


@pytest.mark.asyncio
async def test_active_capacity_blocks_create_and_unlock_but_locked_accounts_free_a_seat(client, org):
    org.db.add(m.CompanyProfile(tenant_id=org.tenant, limits={"active_users": 2}))
    org.db.flush()
    body = {"email": f"new@{org.tenant}.vn", "full_name": "New User", "role": "trainee", "password": PASSWORD}
    full = await client.post(URL, json=body, headers=org.admin_headers)
    assert full.status_code == 429 and "hạn mức tài khoản" in full.json()["detail"]
    assert org.db.scalar(select(m.User).where(m.User.email == body["email"])) is None
    url = f"{URL}/{org.trainee.id}"
    assert (await client.patch(url, json={"is_active": False}, headers=org.admin_headers)).status_code == 200
    created = await client.post(URL, json=body, headers=org.admin_headers)
    assert created.status_code == 201
    locked = await client.patch(url, json={"is_active": True}, headers=org.admin_headers)
    assert locked.status_code == 429 and "hạn mức tài khoản" in locked.json()["detail"]
    org.db.refresh(org.trainee)
    assert not org.trainee.is_active


@pytest.mark.asyncio
async def test_update_name_email_and_role(client, org):
    url = f"{URL}/{org.trainee.id}"
    updated = await client.patch(
        url, json={"full_name": "Nguyễn Văn Minh", "email": "Minh.Moi@congty.vn", "role": "lead"},
        headers=org.admin_headers,
    )
    assert updated.status_code == 200
    assert updated.json() == {**updated.json(), "full_name": "Nguyễn Văn Minh", "email": "minh.moi@congty.vn",
                              "role": "lead"}
    # Đổi vai trò thì phiên cũ (mang quyền cũ) phải hết hiệu lực.
    assert (await client.get("/api/v1/auth/me", headers=org.trainee_headers)).status_code == 401

    taken = await client.patch(url, json={"email": org.admin.email}, headers=org.admin_headers)
    assert taken.status_code == 409
    assert (await client.patch(url, json={"role": "sep"}, headers=org.admin_headers)).status_code == 422


@pytest.mark.asyncio
async def test_cannot_touch_user_of_another_tenant(client, org):
    url = f"{URL}/{org.outsider.id}"
    assert (await client.patch(url, json={"role": "lead"}, headers=org.admin_headers)).status_code == 404
    reset = await client.post(f"{url}/reset-password", json={"password": PASSWORD}, headers=org.admin_headers)
    assert reset.status_code == 404
    assert org.outsider.role == "trainee"


@pytest.mark.asyncio
async def test_ban_blocks_login_and_kills_sessions_then_unban(client, org):
    url = f"{URL}/{org.trainee.id}"
    banned = await client.patch(url, json={"is_active": False}, headers=org.admin_headers)
    assert banned.status_code == 200 and banned.json()["is_active"] is False
    assert (await client.get("/api/v1/auth/me", headers=org.trainee_headers)).status_code == 401
    assert (await login(client, org.trainee.email)).status_code == 403

    assert (await client.patch(url, json={"is_active": True}, headers=org.admin_headers)).status_code == 200
    assert (await login(client, org.trainee.email)).status_code == 200


@pytest.mark.asyncio
async def test_admin_cannot_lock_or_demote_self(client, org):
    url = f"{URL}/{org.admin.id}"
    assert (await client.patch(url, json={"is_active": False}, headers=org.admin_headers)).status_code == 409
    assert (await client.patch(url, json={"role": "lead"}, headers=org.admin_headers)).status_code == 409
    # Sửa tên của chính mình thì vẫn được, và phiên của mình không bị thu hồi.
    assert (await client.patch(url, json={"full_name": "Quản Trị"}, headers=org.admin_headers)).status_code == 200
    assert (await client.get(URL, headers=org.admin_headers)).status_code == 200


@pytest.mark.asyncio
async def test_reset_password_replaces_password_and_sessions(client, org):
    url = f"{URL}/{org.trainee.id}/reset-password"
    assert (await client.post(url, json={"password": "ngan"}, headers=org.admin_headers)).status_code == 422
    reset = await client.post(url, json={"password": "MatKhauMoi@456"}, headers=org.admin_headers)
    assert reset.status_code == 200

    assert (await client.get("/api/v1/auth/me", headers=org.trainee_headers)).status_code == 401
    assert (await login(client, org.trainee.email)).status_code == 401
    assert (await login(client, org.trainee.email, "MatKhauMoi@456")).status_code == 200


@pytest.mark.asyncio
async def test_changes_are_written_to_audit_log(client, org):
    await client.patch(f"{URL}/{org.trainee.id}", json={"role": "lead"}, headers=org.admin_headers)
    await client.post(
        f"{URL}/{org.trainee.id}/reset-password", json={"password": "MatKhauMoi@456"}, headers=org.admin_headers
    )
    entries = org.db.scalars(
        select(m.AuditEntry).where(m.AuditEntry.tenant_id == org.tenant).order_by(m.AuditEntry.id)
    ).all()
    assert [e.kind for e in entries] == ["user", "user"]
    assert all(e.actor_id == org.admin.id and e.target_id == str(org.trainee.id) for e in entries)
    assert entries[0].data["role"] == ["trainee", "lead"]
    assert entries[0].data["operator"]["id"] == str(org.admin.id)
    assert "mật khẩu" in entries[1].detail and "MatKhauMoi" not in str(entries[1].data)
