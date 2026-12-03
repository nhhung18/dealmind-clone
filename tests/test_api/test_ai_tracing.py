import json
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest

from backend.config import get_settings
from backend.db import models as m
from backend.services import ai_tracing as tracing
from tests.test_api.test_platform import org as org

API = "/api/v1/platform/traces"


def make_obs(*, id=None, trace_id=None, parent_id=None, name="customer", status="error",
             tenant="A", session="42", request=None, is_root=True):
    identity = str(id or uuid4())
    tid = str(trace_id or identity)
    req = str(request or uuid4())
    return {
        "id": identity,
        "traceId": tid,
        "parentObservationId": str(parent_id) if parent_id else None,
        "isRootObservation": is_root,
        "name": name,
        "level": "ERROR" if status == "error" else "DEFAULT",
        "startTime": datetime.now(UTC).isoformat(),
        "endTime": datetime.now(UTC).isoformat(),
        "userId": tenant,
        "sessionId": session,
        "input": {"prompt": "SECRET CUSTOMER DOCUMENT"},
        "output": {"text": "SECRET CUSTOMER RESPONSE"},
        "metadata": {
            "tenant_id": tenant,
            "session_id": session,
            "request_id": req,
            "application": "dealmind",
            "environment": "test",
            "secret": "SECRET METADATA",
            "privacy": "SECRET PRIVACY",
        },
    }


@pytest.fixture
def smith(monkeypatch):
    settings = get_settings().model_copy(update={
        "langfuse_public_key": "pk-test-key",
        "langfuse_secret_key": "unit-test-secret",
        "langfuse_tracing": True,
        "langfuse_host": "https://cloud.langfuse.com",
        "app_env": "test",
    })
    monkeypatch.setattr(tracing, "get_settings", lambda: settings)
    calls, batches = [], []

    def mock_get(url, auth=None, params=None, timeout=None):
        calls.append({"url": url, "auth": auth, "params": params})
        data = batches.pop(0) if batches else []
        return SimpleNamespace(status_code=200, json=lambda: {"data": data})

    monkeypatch.setattr(tracing.httpx, "get", mock_get)
    return SimpleNamespace(calls=calls, batches=batches, settings=settings)


@pytest.mark.asyncio
async def test_platform_tracing_access_and_no_secrets(client, org, smith):
    security = m.UserSecurity(user_id=org.admin.id, tenant_id=org.home, platform_access="owner")
    org.db.add(security)
    org.db.flush()
    for access in ("owner", "support", "billing", "viewer"):
        security.platform_access = access
        org.db.flush()
        if access in ("owner", "support"):
            smith.batches.append([make_obs()])
        response = await client.get(API, headers=org.ah)
        assert response.status_code == (200 if access in ("owner", "support") else 403)
        assert "SECRET" not in response.text and "unit-test-secret" not in response.text
        if access in ("owner", "support"):
            smith.batches.append([])
        detail = await client.get(f"{API}/{uuid4()}", headers=org.ah)
        assert detail.status_code == (404 if access in ("owner", "support") else 403)
    for headers in ({}, org.ch, org.lh, org.sh):
        assert (await client.get(API, headers=headers)).status_code in (401, 403)
        assert (await client.get(f"{API}/{uuid4()}", headers=headers)).status_code in (401, 403)


@pytest.mark.asyncio
async def test_missing_key_returns_honest_config_and_backend_generated_request_id(client, org, smith):
    smith.settings.langfuse_public_key = ""
    supplied = str(uuid4())
    response = await client.get(API, headers={**org.ah, "X-Request-ID": supplied})
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    assert response.headers["x-request-id"] != supplied
    assert len(response.headers["x-request-id"]) == 36
    assert response.json()["connection"] == "not_configured" and not response.json()["items"]
    assert smith.calls == []


@pytest.mark.asyncio
async def test_query_filters_are_escaped_and_only_safe_fields_are_requested(client, org, smith):
    req_id = str(uuid4())
    smith.batches.append([
        make_obs(tenant="A", session="42", request=req_id),
        make_obs(tenant="B", session="42"),
    ])
    response = await client.get(API, headers=org.ah, params={"tenant_id": "A", "session_id": 42,
                                                            "request_id": req_id, "status": "error"})
    assert response.status_code == 200 and len(response.json()["items"]) == 1
    call = smith.calls[0]
    assert call["params"]["userId"] == "A"
    assert call["params"]["sessionId"] == "42"
    assert call["params"]["level"] == "ERROR"
    assert call["params"]["limit"] == 50
    assert "io" not in call["params"]["fields"].split(",")
    assert "input" not in response.json()["items"][0]
    assert "output" not in response.json()["items"][0]
    assert "SECRET" not in response.text


@pytest.mark.asyncio
async def test_detail_excludes_foreign_tenant_trace_and_old_payloads(client, org, smith):
    root_id = str(uuid4())
    root = make_obs(id=root_id, trace_id=root_id, is_root=True)
    child = make_obs(id=str(uuid4()), trace_id=root_id, parent_id=root_id, is_root=False)
    smith.batches.append([root, child])
    response = await client.get(f"{API}/{root_id}", headers=org.ah)
    assert response.status_code == 200
    assert {r["id"] for r in response.json()["runs"]} == {root_id, child["id"]}
    assert "SECRET" not in response.text and "unit-test-secret" not in response.text
    assert smith.calls[0]["params"]["traceId"] == root_id
    assert all("io" not in call["params"]["fields"].split(",") for call in smith.calls)
    for run in [response.json()["root"], *response.json()["runs"]]:
        assert "input" not in run and "output" not in run
        assert run["metadata"]["privacy"] == "metadata_only_v1"


@pytest.mark.asyncio
async def test_detail_rejects_foreign_root(client, org, smith):
    smith.batches.append([])
    response = await client.get(f"{API}/{uuid4()}", headers=org.ah)
    assert response.status_code == 404 and len(smith.calls) == 2


@pytest.mark.asyncio
async def test_tracing_read_outage_is_safe_and_does_not_report_connected(client, org, smith, monkeypatch):
    def failed(*args, **kwargs):
        raise RuntimeError("SECRET credentials in SDK error")
    monkeypatch.setattr(tracing.httpx, "get", failed)
    response = await client.get(API, headers=org.ah)
    assert response.status_code == 200 and response.json()["connection"] == "error"
    detail = await client.get(f"{API}/{uuid4()}", headers=org.ah)
    assert detail.status_code == 503
    assert "SECRET" not in response.text + detail.text


@pytest.mark.asyncio
async def test_missing_langfuse_project_is_reported_without_fake_history(client, org, smith, monkeypatch):
    def missing(*args, **kwargs):
        return SimpleNamespace(status_code=404, json=lambda: {})
    monkeypatch.setattr(tracing.httpx, "get", missing)
    response = await client.get(API, headers=org.ah)
    assert response.status_code == 200 and response.json()["connection"] == "project_missing"
    assert response.json()["items"] == [] and "SECRET" not in response.text


@pytest.mark.asyncio
async def test_large_trace_is_bounded_and_keeps_root(client, org, smith):
    root_id = str(uuid4())
    root = make_obs(id=root_id, trace_id=root_id, is_root=True)
    children = [make_obs(id=str(uuid4()), trace_id=root_id, parent_id=root_id, is_root=False) for _ in range(201)]
    smith.batches.append([root, *children])
    response = await client.get(f"{API}/{root_id}", headers=org.ah)
    assert response.status_code == 200 and response.json()["truncated"]
    assert len(response.json()["runs"]) == 200
    assert root_id in {r["id"] for r in response.json()["runs"]}


@pytest.mark.asyncio
@pytest.mark.parametrize("field,value", [("application", "other-app"), ("environment", "production")])
async def test_real_foreign_metadata_is_never_returned(client, org, smith, field, value):
    foreign = make_obs()
    foreign["metadata"][field] = value
    smith.batches.append([foreign])
    listing = await client.get(API, headers=org.ah)
    assert listing.status_code == 200 and listing.json()["items"] == []
    smith.batches.append([foreign])
    detail = await client.get(f"{API}/{foreign['traceId']}", headers=org.ah)
    assert detail.status_code == 404
    assert "Customer asking" not in detail.text
    filters = json.loads(smith.calls[0]["params"]["filter"])
    assert any(f.get("key") == "application" and f["value"] == "dealmind" for f in filters)
    assert any(f.get("key") == "environment" and f["value"] == "test" for f in filters)


@pytest.mark.asyncio
async def test_pending_filters_before_limit_and_preserves_metadata_tokens(client, org, smith):
    pending = make_obs(status="success")
    pending["endTime"] = None
    pending["metadata"].update(input_tokens=123, cached_tokens=8, output_tokens=45)
    finished = make_obs(status="success")
    smith.batches.append([pending, finished])
    req_id = pending["metadata"]["request_id"]
    response = await client.get(API, headers=org.ah, params={"status": "pending", "request_id": req_id})
    assert response.status_code == 200
    item, = response.json()["items"]
    assert item["status"] == "pending" and item["latency_ms"] is None
    assert (item["metadata"]["input_tokens"], item["metadata"]["cached_tokens"], item["metadata"]["output_tokens"]) == (123, 8, 45)
    filters = json.loads(smith.calls[0]["params"]["filter"])
    assert any(f.get("key") == "request_id" and f["value"] == req_id for f in filters)
    assert any(f["column"] == "endTime" and f["operator"] == "is null" and f["value"] == "" for f in filters)


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [401, 429, 500, 503])
async def test_detail_http_outage_stays_503_instead_of_false_404(client, org, smith, monkeypatch, status):
    monkeypatch.setattr(tracing.httpx, "get", lambda *a, **k: SimpleNamespace(status_code=status, json=lambda: {}))
    response = await client.get(f"{API}/{uuid4()}", headers=org.ah)
    assert response.status_code == 503


def test_observation_native_zero_is_not_replaced_by_metadata():
    obs = make_obs(status="success")
    obs["metadata"].update(input_tokens=123, output_tokens=45)
    obs.update(inputUsage=0, outputUsage=0, usageDetails={"cache_read": 7}, model="actual-model")
    meta = tracing._observation_to_run(obs)["metadata"]
    assert (meta["input_tokens"], meta["output_tokens"], meta["cached_tokens"], meta["model"]) == (0, 0, 7, "actual-model")
    obs.pop("startTime")
    assert tracing._observation_to_run(obs)["started_at"] is None


def test_detail_follows_cursor_and_fetches_root_outside_newest_page(smith, monkeypatch):
    root = make_obs()
    children = [make_obs(trace_id=root["traceId"], parent_id=root["id"], is_root=False) for _ in range(201)]
    replies = [
        {"data": children[:100], "meta": {"cursor": "page2"}},
        {"data": children[100:200], "meta": {"cursor": "page3"}},
        {"data": children[200:], "meta": {"cursor": "page4"}},
        {"data": [root]},
    ]
    calls = []
    def get(*a, **kwargs):
        calls.append(kwargs["params"].copy())
        body = replies.pop(0)
        return SimpleNamespace(status_code=200, json=lambda: body)
    monkeypatch.setattr(tracing.httpx, "get", get)
    result = tracing.trace_detail(root["traceId"])
    assert result["root"]["id"] == root["id"] and result["truncated"]
    assert len(result["runs"]) == 200 and result["root"] in result["runs"]
    assert calls[1]["cursor"] == "page2" and calls[2]["cursor"] == "page3"


def test_separately_fetched_root_counts_toward_200_step_limit(smith):
    root = make_obs()
    children = [make_obs(trace_id=root["traceId"], parent_id=root["id"], is_root=False) for _ in range(200)]
    smith.batches.extend([children, [root]])
    result = tracing.trace_detail(root["traceId"])
    assert result["truncated"] and len(result["runs"]) == 200


def test_foreign_child_content_is_excluded_from_our_trace(smith):
    root = make_obs()
    child = make_obs(trace_id=root["traceId"], parent_id=root["id"], tenant="OTHER", is_root=False)
    smith.batches.append([root, child])
    result = tracing.trace_detail(root["traceId"])
    assert [r["id"] for r in result["runs"]] == [root["id"]]
