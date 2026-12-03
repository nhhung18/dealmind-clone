from datetime import UTC, datetime, timedelta
from uuid import UUID

import httpx
import pytest
from sqlalchemy import select

from backend.db import models as m
from backend.db.base import get_db
from backend.main import app
from backend.services import platform_health
from backend.services.platform_events import activity
from tests.test_api.test_lead import make_org
from tests.test_api.test_platform import PASSWORD
from tests.test_api.test_platform import org as org

API = "/api/v1/platform"


def add_notice(org, tenant):
    row = m.PlatformNotice(tenant_id=tenant, title="Test", body="Notice body", level="info",
        starts_at=datetime.now(UTC) - timedelta(minutes=1), expires_at=datetime.now(UTC) + timedelta(days=1), created_by=org.admin.id)
    org.db.add(row)
    org.db.commit()
    return row


@pytest.mark.asyncio
async def test_receipts_sync_are_idempotent_user_scoped_and_isolated(client, org):
    notice, foreign = add_notice(org, org.tenant), add_notice(org, org.other)
    url = "/api/v1/auth/notices"
    assert (await client.post(f"{url}/{foreign.id}/read", headers=org.sh)).status_code == 404
    for _ in range(2):
        assert (await client.post(f"{url}/{notice.id}/read", headers=org.sh)).status_code == 204
    rows = (await client.get(url, headers=org.sh)).json()
    assert next(n for n in rows if n["id"] == str(notice.id))["read_at"]
    assert next(n for n in (await client.get(url, headers=org.lh)).json() if n["id"] == str(notice.id))["read_at"] is None
    stats = (await client.get(f"{API}/notices/{notice.id}/statistics", headers=org.ah)).json()
    assert (stats["recipients"], stats["read"], stats["unread"]) == (3, 1, 2)
    assert (await client.post(url + "/read-all", headers={**org.lh, "X-Tenant-ID": org.other})).status_code == 204
    assert org.db.get(m.NoticeRead, (foreign.id, org.lead.id)) is None
    notice.cancelled_at = datetime.now(UTC)
    org.db.commit()
    assert (await client.post(f"{url}/{notice.id}/read", headers=org.ch)).status_code == 404


@pytest.mark.asyncio
async def test_business_audit_is_transactional_metadata_with_request_link(client, org):
    secret = "Private project content must not leak"
    response = await client.post("/api/v1/admin/projects", headers=org.ch,
        json={"id": "NEW", "name": secret, "status": "prep"})
    assert response.status_code == 201
    logs = list(org.db.scalars(select(m.PlatformAudit).where(m.PlatformAudit.tenant_id == org.tenant,
        m.PlatformAudit.target_id == "NEW")))
    assert logs and all(secret not in str(r.changes) for r in logs)
    assert any(r.changes.get("request_id") == response.headers["x-request-id"] for r in logs)
    with activity(org.company_admin):
        org.db.add(m.Project(tenant_id=org.tenant, id="ROLLBACK", name=secret))
        org.db.flush()
        org.db.rollback()
    assert not org.db.scalar(select(m.PlatformAudit.id).where(m.PlatformAudit.target_id == "ROLLBACK"))
    assert (await client.get(f"{API}/requests/{response.headers['x-request-id']}", headers=org.sh)).status_code == 403
    report = (await client.get(f"{API}/requests/{response.headers['x-request-id']}", headers=org.ah)).json()
    assert report["audit"] and secret not in str(report)


@pytest.mark.asyncio
async def test_quota_own_tenant_budget_unknown_and_onboarding_truth(client, org, monkeypatch):
    from backend.services import platform_quota
    monkeypatch.setattr(platform_quota, "get_storage", lambda: type("Store", (), {"tenant_objects": lambda self, tenant: []})())
    org.db.add(m.CompanyProfile(tenant_id=org.tenant, limits={"active_users": 5, "budget_usd": "10"}))
    org.db.add(m.UsageEvent(tenant_id=org.tenant, service="customer", provider="test", model="test", status="success",
                         units={}, expires_at=datetime.now(UTC)))
    org.db.commit()
    quota = (await client.get("/api/v1/auth/quota", headers={**org.ch, "X-Tenant-ID": org.other})).json()
    assert quota["tenant_id"] == org.tenant
    assert quota["metrics"]["active_users"]["used"] == 3
    assert quota["metrics"]["active_users"]["remaining"] == "2"
    assert "budget_usd" not in quota["metrics"]
    assert "estimated_cost_usd" not in quota and "unpriced_events" not in quota
    internal = (await client.get(f"{API}/tenants/{org.tenant}/quota", headers=org.ah)).json()
    assert internal["metrics"]["budget_usd"]["status"] == "unknown"
    assert internal["metrics"]["budget_usd"]["remaining"] is None
    org.sale.is_active = False
    org.db.commit()
    profile = (await client.get(f"{API}/tenants/{org.tenant}/profile", headers=org.ah)).json()
    assert not profile["onboarding"]["staff_created"]  # A lead alone does not satisfy sale onboarding.
    assert (await client.get("/api/v1/auth/quota", headers=org.ah)).status_code == 403


@pytest.mark.asyncio
async def test_auth_events_include_tenant_without_credentials(client, org):
    for password in ("incorrect", PASSWORD):
        await client.post("/api/v1/auth/login", json={"email": org.company_admin.email, "password": password})
    rows = list(org.db.scalars(select(m.PlatformAudit).where(m.PlatformAudit.tenant_id == org.tenant)))
    assert {"security.login", "security.login_failed"}.issubset({r.action for r in rows})
    assert all(PASSWORD not in str(r.changes) and org.company_admin.email not in str(r.changes) for r in rows)


@pytest.fixture
def training(db):
    org = make_org(db)
    app.dependency_overrides[get_db] = lambda: db
    session = m.PracticeSession(tenant_id=org.tenant, trainee_id=org.minh.id,
        scenario_version_id=org.version.id, persona={}, channel="voice")
    db.add(session)
    db.commit()
    yield org, session
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_voice_validates_session_before_provider_and_binds_context(client, training, monkeypatch):
    from backend.services.platform_events import ACTOR, SESSION_ID
    from src.api import voice
    org, session = training
    called = []
    def synthesize(text, voice, expression="neutral", tone=""):
        called.append((ACTOR.get().id, SESSION_ID.get()))
        return b"wav"
    monkeypatch.setattr(voice, "synthesize", synthesize)
    url = "/api/voice/tts"
    for body, status in (({"text": "Hi"}, 422), ({"text": "Hi", "session_id": session.id + 999999}, 404)):
        assert (await client.post(url, headers=org.minh_headers, json=body)).status_code == status
    assert not called
    response = await client.post(url, headers=org.minh_headers, json={"text": "Hi", "session_id": session.id})
    assert response.status_code == 200 and called == [(org.minh.id, session.id)]
    session.status, session.ended_at = "completed", datetime.now(UTC)
    org.db.commit()
    assert (await client.post(url, headers=org.minh_headers, json={"text": "Hi", "session_id": session.id})).status_code == 409
    assert len(called) == 1


@pytest.mark.asyncio
async def test_tts_voice_follows_the_session_persona_not_the_browser(client, training, monkeypatch):
    from src.api import voice
    from src.config import Settings
    from src.services import tts
    org, session = training
    session.persona = {"name": "Khách", "difficulty": 2,
                       "traits": {"behavior_style": "Nóng tính: Nói nhanh, hỏi dồn.", "xung_ho": "chị – em"}}
    org.db.commit()
    monkeypatch.setattr(tts, "get_settings", lambda: Settings(_env_file=None, elevenlabs_api_key="el-key"))
    called = []
    monkeypatch.setattr(voice, "synthesize", lambda text, v, expression="neutral", tone="": called.append((v, expression, tone)) or b"wav")
    body = {"text": "Sao lâu vậy em?", "session_id": session.id, "xung_ho": "anh", "expression": "angry"}
    assert (await client.post("/api/voice/tts", headers=org.minh_headers, json=body)).status_code == 200
    # Chân dung của phiên là khách nữ nóng tính: giọng nữ của tính cách đó, dù trình duyệt gửi «anh»
    assert called == [(tts.PERSONA_VOICES["nong_tinh"][0], "angry", "nong_tinh")]


@pytest.mark.asyncio
async def test_authenticated_speech_quota_is_returned_as_429(client, training, monkeypatch):
    from backend.services.platform_usage import QuotaError
    from src.api import voice
    org, session = training
    def exhausted(*args, **kwargs):
        raise QuotaError("Đã hết hạn mức nhận dạng giọng nói trong tháng")
    monkeypatch.setattr(voice, "transcribe_speech", exhausted)
    response = await client.post("/api/voice/transcribe", headers=org.minh_headers,
        data={"session_id": str(session.id)}, files={"audio": ("turn.webm", b"audio", "audio/webm")})
    assert response.status_code == 429
    assert response.json()["detail"] == "Đã hết hạn mức nhận dạng giọng nói trong tháng"


@pytest.mark.asyncio
async def test_avatar_receipts_enforce_owner_and_cap_missing_heartbeat(client, training):
    org, session = training
    issued = await client.post("/api/v1/trainee/avatar-sessions", headers=org.minh_headers, json={"session_id": session.id})
    assert issued.status_code == 201
    avatar_id = issued.json()["id"]
    url = "/api/v1/trainee/avatar-sessions/" + avatar_id
    assert (await client.patch(url, headers=org.outsider_headers, json={"status": "connected"})).status_code == 403
    assert (await client.patch(url, headers=org.minh_headers, json={"status": "connected"})).status_code == 200
    row = org.db.get(m.AvatarSession, UUID(avatar_id))
    row.last_seen_at = datetime.now(UTC) - timedelta(minutes=10)
    org.db.commit()
    ended = await client.patch(url, headers=org.minh_headers, json={"status": "ended", "observed_seconds": 999999})
    assert ended.json()["observed_seconds"] == 45
    assert ended.json()["usage_event_id"] is None and ended.json()["provider"] == "dh_live"
    again = await client.patch(url, headers=org.minh_headers, json={"status": "ended"})
    assert again.json()["observed_seconds"] == 45
    assert (await client.post("/api/v1/trainee/avatar-sessions", headers=org.minh_headers, json={"session_id": session.id + 999999})).status_code == 404
    assert (await client.post("/api/v1/trainee/simli/token", headers=org.minh_headers, json={"session_id": session.id})).status_code == 404


def test_health_probes_are_real_sanitized_and_do_not_generate(monkeypatch):
    calls = []
    def get(url, **kwargs):
        calls.append(url)
        return httpx.Response(401, text="private diagnostic", request=httpx.Request("GET", url))
    monkeypatch.setattr(platform_health.httpx, "get", get)
    result = platform_health.probe("openai", "https://api.openai.com/v1/models", {"Authorization": "secret"}, True)
    assert result["status"] == "error" and result["error_code"] == "HTTP401"
    assert "secret" not in str(result) and "private" not in str(result)
    assert platform_health.probe("openai", "unused", {}, False)["status"] == "not_configured"
    assert calls == ["https://api.openai.com/v1/models"]


@pytest.mark.asyncio
async def test_http_failures_persist_metadata_and_hide_server_exception(org, monkeypatch, caplog):
    from contextlib import contextmanager

    from backend.db import base
    from backend.services import admin
    from backend.services.ai_tracing import REQUEST_ID
    from backend.services.platform_events import ACTOR

    @contextmanager
    def session():
        yield org.db

    monkeypatch.setattr(base, "get_sessionmaker", lambda: session)
    leaked = "secret provider response must not leak"
    def broken(*args):
        raise RuntimeError(leaked)
    monkeypatch.setattr(admin, "list_teams", broken)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app, raise_app_exceptions=False), base_url="http://test") as client:
        response = await client.get("/api/v1/admin/teams", headers=org.ch)
        assert response.status_code == 500
        request_id = response.headers["x-request-id"]
        assert response.json()["request_id"] == request_id
        assert "secret" not in response.text
        health = await client.get("/health")
        assert health.headers["x-request-id"] != request_id
        unauthenticated = await client.get("/api/v1/admin/teams")
    assert "GET /api/v1/admin/teams -> 500" in caplog.text and f"request_id={request_id}" in caplog.text
    assert "GET /api/v1/admin/teams failed (RuntimeError)" in caplog.text and "in broken" in caplog.text
    assert f"GET /api/v1/admin/teams -> {unauthenticated.status_code}" in caplog.text
    assert unauthenticated.status_code in (401, 403) and "secret" not in caplog.text
    row =org.db.scalar(select(m.PlatformAudit).where(m.PlatformAudit.action == "http.failed", m.PlatformAudit.target_id == request_id))
    assert row.operator_id == org.company_admin.id and row.tenant_id == org.tenant
    assert row.changes == {"request_id": request_id, "method": "GET", "route": "/admin/teams", "status": 500}
    assert ACTOR.get() is None and REQUEST_ID.get() is None


@pytest.mark.asyncio
async def test_authenticated_scenario_job_persists_and_isolates_snapshot(client, training, monkeypatch):
    import hashlib
    from contextlib import contextmanager

    from backend.db import base
    from backend.services import platform_jobs
    org, _ = training
    @contextmanager
    def session():
        yield org.db
    monkeypatch.setattr(base, "get_sessionmaker", lambda: session)
    dispatched = []
    monkeypatch.setattr(platform_jobs, "dispatch", lambda *args: dispatched.append(args))
    studio_id = "u-" + hashlib.sha256(org.tenant.encode()).hexdigest()[:16] + "-" + hashlib.sha256(org.project_id.encode()).hexdigest()[:16]
    private = "Private document source text"
    body = {"project_id": studio_id, "claims": [{"id": "C001", "text": private, "category": "gia", "source_doc": "source.md", "source_span": private, "project_id": studio_id}], "documents": {"source.md": private}}
    response = await client.post("/api/scenario/build/jobs", headers=org.headers, json=body)
    assert response.status_code == 202
    job_id = UUID(response.json()["job"]["id"])
    row = org.db.get(m.PlatformJob, job_id)
    assert (row.tenant_id, row.actor_id, row.request_id) == (org.tenant, org.lead.id, UUID(response.headers["x-request-id"]))
    assert row.payload["documents"] == body["documents"] and row.payload["claims"][0]["text"] == private
    assert dispatched == [(job_id, "scenario")]
    assert (await client.post("/api/scenario/build/jobs", headers=org.headers, json=body)).status_code == 409
    own = await client.get("/api/scenario/build/jobs/" + studio_id, headers=org.headers)
    assert own.json()["job"]["id"] == str(job_id)
    assert (await client.get("/api/scenario/build/jobs/" + studio_id, headers=org.outsider_headers)).status_code == 404
    assert private not in str(platform_jobs.metadata(row))
