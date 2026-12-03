from uuid import uuid4

import pytest
from sqlalchemy import select

from backend.db import models as m
from backend.db.base import get_db
from backend.main import app
from backend.services.auth import hash_password, verify_password


def test_password_hash_is_salted_and_verifiable():
    first, second = hash_password("Trainee@123"), hash_password("Trainee@123")
    assert first != second and first.startswith("scrypt$")
    assert verify_password("Trainee@123", first)
    assert not verify_password("trainee@123", first)
    assert not verify_password("Trainee@123", "không-phải-hash")


@pytest.fixture
def api(db):
    """App dùng session rollback của test và một tenant riêng có một sale do admin cấp."""
    tenant = f"t_{uuid4().hex[:10]}"
    db.add(m.Tenant(id=tenant, name=tenant))
    db.flush()
    db.add(m.User(tenant_id=tenant, email="minh@congty.vn", full_name="Nguyễn Văn Minh", role="trainee",
                  password_hash=hash_password("MatKhau@123")))
    db.flush()
    app.dependency_overrides[get_db] = lambda: db
    yield tenant
    app.dependency_overrides.clear()


async def _login(client, email="minh@congty.vn", password="MatKhau@123"):
    return await client.post("/api/v1/auth/login", json={"email": email, "password": password})


@pytest.mark.asyncio
async def test_no_public_self_registration(client, api):
    """Tài khoản chỉ do admin tạo; endpoint đăng ký công khai không còn."""
    body = {"email": "moi@congty.vn", "password": "MatKhau@123", "full_name": "Người Mới"}
    assert (await client.post("/api/v1/auth/register", json=body)).status_code == 404
    assert (await _login(client, "moi@congty.vn")).status_code == 401


@pytest.mark.asyncio
async def test_login_rejects_extra_fields(client, api):
    url = "/api/v1/auth/login"
    assert (await client.post(url, json={"email": "minh@congty.vn", "password": "MatKhau@123",
                                         "role": "admin"})).status_code == 422
    assert (await client.post(url, json={"email": "khong-phai-email", "password": "x"})).status_code == 422


@pytest.mark.asyncio
async def test_login_me_logout_cycle(client, api):
    wrong = await _login(client, password="Sai@12345")
    unknown = await _login(client, "ai@congty.vn", "Sai@12345")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()  # không lộ email nào tồn tại

    login = await _login(client, "MINH@congty.vn")
    assert login.status_code == 200
    assert login.json()["user"]["role"] == "trainee" and login.json()["user"]["tenant_id"] == api
    headers = {"Authorization": f"Bearer {login.json()['token']}"}

    me = await client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200 and me.json()["email"] == "minh@congty.vn"

    assert (await client.post("/api/v1/auth/logout", headers=headers)).status_code == 204
    assert (await client.get("/api/v1/auth/me", headers=headers)).status_code == 401
    assert (await client.get("/api/v1/auth/me")).status_code == 401


@pytest.mark.asyncio
async def test_disabled_account_cannot_log_in_or_use_old_token(client, api, db):
    logged_in = await _login(client)
    headers = {"Authorization": f"Bearer {logged_in.json()['token']}"}
    user = db.scalar(select(m.User).where(m.User.email == "minh@congty.vn"))
    user.is_active = False
    db.flush()

    assert (await _login(client)).status_code == 403
    assert (await client.get("/api/v1/auth/me", headers=headers)).status_code == 401
