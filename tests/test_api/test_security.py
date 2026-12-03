import hashlib
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from backend.db import models as m
from backend.services import auth, security
from tests.test_api.test_platform import PASSWORD
from tests.test_api.test_platform import org as org


@pytest.fixture
def login_settings(monkeypatch):
    settings = security.get_settings().model_copy(update={"auth_login_max_failures": 3})
    monkeypatch.setattr(security, "get_settings", lambda: settings)
    return settings


@pytest.mark.asyncio
@pytest.mark.parametrize("user_attr", ["admin", "company_admin", "lead", "sale"])
@pytest.mark.parametrize("legacy_mfa", [False, True])
async def test_password_only_login_in_production_with_or_without_legacy_mfa(client, org, monkeypatch, user_attr, legacy_mfa):
    from backend import config
    settings = config.get_settings().model_copy(update={"app_env": "production"})
    monkeypatch.setattr(config, "get_settings", lambda: settings)
    monkeypatch.setattr(security, "get_settings", lambda: settings)
    user = getattr(org, user_attr)
    if legacy_mfa:
        org.db.add(m.UserSecurity(user_id=user.id, tenant_id=user.tenant_id,
                                  mfa_secret="legacy-ciphertext-without-decryption-key", recovery_hashes=["legacy-hash"]))
        org.db.flush()
    body = {"email": user.email, "password": PASSWORD}
    assert (await client.post("/api/v1/auth/login", json={**body, "password": "WrongPassword123"})).status_code == 401
    r = await client.post("/api/v1/auth/login", json=body)
    assert r.status_code == 200, r.text
    assert "mfa_required" not in r.json()["user"]
    headers = {"Authorization": "Bearer " + r.json()["token"]}
    assert (await client.get("/api/v1/auth/me", headers=headers)).status_code == 200
    status = (await client.get("/api/v1/auth/security", headers=headers)).json()
    assert not status["must_change_password"]
    assert not any(key.startswith("mfa_") for key in status)
    if user_attr == "admin":
        assert (await client.get("/api/v1/platform/tenants", headers=headers)).status_code == 200


@pytest.mark.asyncio
async def test_legacy_mfa_password_change_checks_password_and_revokes_sessions(client, org):
    row = m.UserSecurity(user_id=org.admin.id, tenant_id=org.home, mfa_secret="legacy-ciphertext")
    org.db.add(row)
    org.db.flush()
    path = "/api/v1/auth/security/password"
    body = {"password": "WrongPassword123", "new_password": "NewPassword123"}
    assert (await client.post(path, headers=org.ah, json=body)).status_code == 401
    assert (await client.get("/api/v1/auth/me", headers=org.ah)).status_code == 200
    r = await client.post(path, headers=org.ah, json={**body, "password": PASSWORD})
    assert r.status_code == 204, r.text
    assert (await client.get("/api/v1/auth/me", headers=org.ah)).status_code == 401
    assert (await client.post("/api/v1/auth/login", json={"email": org.admin.email, "password": PASSWORD})).status_code == 401
    r = await client.post("/api/v1/auth/login", json={"email": org.admin.email, "password": body["new_password"]})
    assert r.status_code == 200, r.text
    assert row.mfa_secret == "legacy-ciphertext"


@pytest.mark.asyncio
@pytest.mark.parametrize("action", ["setup", "confirm", "disable"])
async def test_removed_mfa_endpoints_are_unavailable(client, org, action):
    r = await client.post(f"/api/v1/auth/security/mfa/{action}", headers=org.ah, json={"password": PASSWORD, "otp_code": "123456"})
    assert r.status_code == 404, r.text


@pytest.mark.asyncio
async def test_login_throttle_blocks_correct_password_after_limit(client, org, login_settings):
    body = {"email": org.sale.email, "password": "SaiMatKhau"}
    for _ in range(3):
        assert (await client.post("/api/v1/auth/login", json=body)).status_code == 401
    assert (await client.post("/api/v1/auth/login", json={**body, "password": PASSWORD})).status_code == 429
    row = org.db.get(m.LoginThrottle, hashlib.sha256(org.sale.email.encode()).hexdigest())
    row.locked_until = datetime.now(UTC) - timedelta(seconds=1)
    row.window_started_at -= timedelta(hours=1)
    org.db.flush()
    assert (await client.post("/api/v1/auth/login", json={**body, "password": PASSWORD})).status_code == 200


@pytest.mark.asyncio
async def test_activation_resend_expiry_single_use_and_session_revoke(client, org):
    path = f"/api/v1/platform/tenants/{org.tenant}/admins/{org.company_admin.id}/invitation"
    first = (await client.post(path, headers=org.ah)).json()
    second = (await client.post(path, headers=org.ah)).json()
    token1, token2 = [d["activation_path"].split("token=")[1] for d in (first, second)]
    endpoint = "/api/v1/auth/activate"
    assert (await client.post(endpoint, json={"token": token1, "password": "NewPassword123"})).status_code == 400
    assert (await client.post(endpoint, json={"token": token2, "password": "NewPassword123"})).status_code == 204
    assert (await client.post(endpoint, json={"token": token2, "password": "NewPassword123"})).status_code == 400
    assert (await client.get("/api/v1/auth/me", headers=org.ch)).status_code == 401
    assert auth.verify_password("NewPassword123", org.company_admin.password_hash)
    third = (await client.post(path, headers=org.ah)).json()["activation_path"].split("token=")[1]
    row = org.db.get(m.ActivationToken, hashlib.sha256(third.encode()).hexdigest())
    row.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    org.db.flush()
    assert (await client.post(endpoint, json={"token": third, "password": "NewPassword123"})).status_code == 400


@pytest.mark.asyncio
async def test_personal_sessions_cannot_revoke_another_user(client, org):
    own = (await client.get("/api/v1/auth/security/sessions", headers=org.sh)).json()
    other = org.db.scalar(select(m.AuthSession).where(m.AuthSession.user_id == org.lead.id))
    assert own[0]["current"]
    assert (await client.delete(f"/api/v1/auth/security/sessions/{other.id}", headers=org.sh)).status_code == 400
    assert (await client.delete(f"/api/v1/auth/security/sessions/{own[0]['id']}", headers=org.sh)).status_code == 204
    assert (await client.get("/api/v1/auth/me", headers=org.sh)).status_code == 401
    assert (await client.get("/api/v1/auth/me", headers=org.lh)).status_code == 200


@pytest.mark.asyncio
async def test_forced_password_change_only_allows_security_endpoints(client, org):
    org.db.add(m.UserSecurity(user_id=org.admin.id, tenant_id=org.home, must_change_password=True))
    org.db.flush()
    assert (await client.get("/api/v1/platform/tenants", headers=org.ah)).status_code == 403
    assert (await client.get("/api/v1/auth/security", headers=org.ah)).status_code == 200
    r = await client.post("/api/v1/auth/security/password", headers=org.ah, json={"password": PASSWORD, "new_password": "NewPassword123"})
    assert r.status_code == 204, r.text
    assert (await client.get("/api/v1/auth/me", headers=org.ah)).status_code == 401


@pytest.mark.asyncio
async def test_production_paid_legacy_endpoints_require_login(client, monkeypatch):
    from backend.api import provider_scope
    settings = provider_scope.get_settings().model_copy(update={"app_env": "production"})
    monkeypatch.setattr(provider_scope, "get_settings", lambda: settings)
    assert (await client.post("/api/voice/tts", json={"text": "Xin chào"})).status_code == 401
    assert (await client.post("/api/scenario/build", json={})).status_code == 401


@pytest.mark.asyncio
async def test_production_rejects_public_demo_password_until_rotated(client, org, monkeypatch):
    from backend import config
    from backend.db import seed
    settings = config.get_settings().model_copy(update={"app_env": "production"})
    monkeypatch.setattr(config, "get_settings", lambda: settings)
    monkeypatch.setattr(seed, "DEMO_USERS", [(org.sale.email, PASSWORD)])
    body = {"email": org.sale.email, "password": PASSWORD}
    assert (await client.post("/api/v1/auth/login", json=body)).status_code == 401
    org.sale.password_hash = auth.hash_password("RotatedPassword123")
    org.db.flush()
    assert (await client.post("/api/v1/auth/login", json={**body, "password": "RotatedPassword123"})).status_code == 200


@pytest.mark.asyncio
async def test_production_rejects_extended_demo_seed_accounts(client, org, monkeypatch):
    from backend import config
    from backend.db import demo_seed
    settings = config.get_settings().model_copy(update={"app_env": "production"})
    monkeypatch.setattr(config, "get_settings", lambda: settings)
    monkeypatch.setattr(demo_seed, "LEADS", [(org.lead.email, "Demo lead")])
    org.lead.password_hash = auth.hash_password(demo_seed.DEMO_PASSWORD)
    org.db.flush()
    body = {"email": org.lead.email, "password": demo_seed.DEMO_PASSWORD}
    assert (await client.post("/api/v1/auth/login", json=body)).status_code == 401
    org.lead.password_hash = auth.hash_password("RotatedPassword123")
    org.db.flush()
    assert (await client.post("/api/v1/auth/login", json={**body, "password": "RotatedPassword123"})).status_code == 200
