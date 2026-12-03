import logging
from uuid import uuid4

import pytest

from backend.db import models as m
from backend.db.base import get_db
from backend.main import app
from backend.request_log import redact_query, render_body
from backend.services.auth import hash_password


@pytest.fixture
def api(db):
    tenant = f"t_{uuid4().hex[:10]}"
    db.add(m.Tenant(id=tenant, name=tenant))
    db.flush()
    db.add(m.User(tenant_id=tenant, email="log@congty.vn", full_name="Người Log", role="trainee",
                  password_hash=hash_password("MatKhau@123")))
    db.flush()
    app.dependency_overrides[get_db] = lambda: db
    yield tenant
    app.dependency_overrides.clear()


def _lines(caplog):
    return [r for r in caplog.records if r.name == "dealmind.request"]


@pytest.mark.asyncio
async def test_request_log_has_user_endpoint_status_and_masked_bodies(client, api, caplog):
    caplog.set_level(logging.INFO, logger="dealmind.request")
    login = await client.post("/api/v1/auth/login", json={"email": "log@congty.vn", "password": "MatKhau@123"})
    token = login.json()["token"]
    me = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    await client.get("/api/v1/auth/me")

    login_log, me_log, anon_log = (r.getMessage() for r in _lines(caplog)[-3:])
    assert "POST /api/v1/auth/login -> 200" in login_log
    assert "MatKhau@123" not in login_log and token not in login_log
    assert '"password":"***"' in login_log and '"token":"***"' in login_log
    assert f"request_id={me.headers['X-Request-ID']}" in me_log
    assert f"email=log@congty.vn tenant={api} role=trainee" in me_log and "GET /api/v1/auth/me -> 200" in me_log
    assert '"email":"log@congty.vn"' in me_log  # response body được log
    assert "user=anonymous" in anon_log and "-> 401" in anon_log
    assert _lines(caplog)[-1].levelno == logging.WARNING


@pytest.mark.asyncio
async def test_request_log_wired_into_app_without_database(client, caplog):
    caplog.set_level(logging.INFO, logger="dealmind.request")
    response = await client.get("/api/v1/auth/me?token=abc")
    line = _lines(caplog)[-1].getMessage()
    assert response.status_code == 401
    assert f"request_id={response.headers['X-Request-ID']} ip=127.0.0.1 user=anonymous" in line
    assert "GET /api/v1/auth/me?token=*** -> 401" in line and "abc" not in line


@pytest.mark.asyncio
async def test_request_log_keeps_streaming_and_reads_identity(caplog):
    from fastapi import Depends, FastAPI, Request
    from fastapi.responses import StreamingResponse
    from httpx import ASGITransport, AsyncClient

    from backend.request_log import RequestLogMiddleware

    def who(request: Request):
        request.state.auth_identity = (7, "T1", "lead")
        request.state.auth_email = "lead@congty.vn"

    mini = FastAPI()

    @mini.post("/echo", dependencies=[Depends(who)])
    async def echo(body: dict):
        return {"got": body, "api_key": "k"}

    @mini.get("/audio")
    async def audio():
        return StreamingResponse(iter([b"a" * 10, b"b" * 10]), media_type="audio/mpeg")

    mini.add_middleware(RequestLogMiddleware, limit=500)
    caplog.set_level(logging.INFO, logger="dealmind.request")
    async with AsyncClient(transport=ASGITransport(app=mini), base_url="http://test") as http:
        assert (await http.post("/echo", json={"q": "giá căn hộ"})).json()["got"] == {"q": "giá căn hộ"}
        assert (await http.get("/audio")).content == b"a" * 10 + b"b" * 10
    echo_log, audio_log = (r.getMessage() for r in _lines(caplog)[-2:])
    assert "user=7 email=lead@congty.vn tenant=T1 role=lead POST /echo -> 200" in echo_log
    assert 'req={"q":"giá căn hộ"}' in echo_log and '"api_key":"***"' in echo_log
    assert "user=anonymous GET /audio -> 200" in audio_log and "resp=<audio/mpeg 20 bytes>" in audio_log


def test_render_body_skips_binary_and_truncates():
    assert render_body(b"ID3...", 4096, "audio/mpeg", 100) == "<audio/mpeg 4096 bytes>"
    assert render_body(b"", 0, "application/json", 100) == "-"
    long = b'{"a":"' + b"x" * 50 + b'"}'
    assert render_body(long[:11], len(long), "application/json", 10).endswith(f"...<{len(long)} bytes>")
    assert render_body(b"email=a%40b.vn&password=x", 25, "application/x-www-form-urlencoded", 100) == (
        "email=a%40b.vn&password=***")
    assert redact_query("token=abc&page=2") == "token=***&page=2"
