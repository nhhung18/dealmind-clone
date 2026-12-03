import json
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from backend.api import routes
from backend.config import Settings
from backend.db.base import get_db
from backend.main import app


def test_fact_check_keys_load_from_env_and_reject_weak_or_shared_keys(monkeypatch):
    monkeypatch.setenv("FACT_CHECK_API_KEYS", json.dumps({"DEMO": "x" * 32}))
    assert Settings(_env_file=None).fact_check_api_keys == {"DEMO": "x" * 32}
    with pytest.raises(ValidationError):
        Settings(_env_file=None, fact_check_api_keys={"DEMO": "short"})
    with pytest.raises(ValidationError):
        Settings(_env_file=None, fact_check_api_keys={"DEMO": "x" * 32, "OTHER": "x" * 32})


@pytest.mark.asyncio
async def test_health(client):
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"


@pytest.mark.asyncio
async def test_ping(client):
    response = await client.get("/api/v1/ping")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": "dev"}


@pytest.mark.asyncio
async def test_chat_empty_message(client):
    response = await client.post("/api/v1/chat", json={"message": ""})
    assert response.status_code == 422  # Validation error


@pytest.mark.asyncio
async def test_agent_status(client):
    response = await client.get("/api/v1/status")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_fact_check_requires_configured_tenant_key(client, monkeypatch):
    monkeypatch.setattr(routes, "get_settings", lambda: SimpleNamespace(fact_check_api_keys={}))
    response = await client.post("/api/v1/fact-check", json={
        "project_id": "PROJECT", "session_date": "2026-09-15", "claim": "Giá là 8%",
    })
    assert response.status_code == 503


@pytest.mark.asyncio
async def test_fact_check_key_binds_tenant_and_accepts_one_claim(client, monkeypatch):
    from backend.services import platform_usage
    monkeypatch.setattr(platform_usage, "available", lambda db, tenant: {})
    monkeypatch.setitem(app.dependency_overrides, get_db,
                        lambda: SimpleNamespace(get=lambda model, tenant: SimpleNamespace(is_active=True)))
    keys = {"TENANT_A": "a" * 32, "TENANT_B": "b" * 32}
    monkeypatch.setattr(routes, "get_settings", lambda: SimpleNamespace(fact_check_api_keys=keys))
    calls = []

    def fake_fact_check(tenant_id, project_id, session_date, claim):
        calls.append((tenant_id, project_id, session_date.isoformat(), claim))
        return {
            "verdict": "CORRECT", "document_id": "DOC_A", "chunk_id": 7,
            "source_path": "policy.md", "source_line": 12, "evidence_quote": "Giá 8%",
            "explanation": "Khớp chính sách",
        }

    monkeypatch.setattr(routes, "fact_check", fake_fact_check)
    payload = {"project_id": "PROJECT", "session_date": "2026-09-15", "claim": " Giá là 8% "}
    url = "/api/v1/fact-check"
    assert (await client.post(url, json=payload)).status_code == 401
    assert (await client.post(url, json=payload, headers={"X-API-Key": "wrong"})).status_code == 401
    assert calls == []

    response = await client.post(url, json=payload, headers={"X-API-Key": keys["TENANT_B"]})
    assert response.status_code == 200
    assert calls == [("TENANT_B", "PROJECT", "2026-09-15", "Giá là 8%")]
    assert response.json()["source_line"] == 12

    response = await client.post(url, json={**payload, "tenant_id": "TENANT_A"},
                                 headers={"X-API-Key": keys["TENANT_B"]})
    assert response.status_code == 422
    response = await client.post(url, json={**payload, "claim": ["Giá 8%", "Giá 10%"]},
                                 headers={"X-API-Key": keys["TENANT_B"]})
    assert response.status_code == 422
    assert len(calls) == 1

    def unavailable(*args):
        raise RuntimeError("Gemini unavailable")

    monkeypatch.setattr(routes, "fact_check", unavailable)
    response = await client.post(url, json=payload, headers={"X-API-Key": keys["TENANT_B"]})
    assert response.status_code == 503
    assert "Gemini" not in response.text
