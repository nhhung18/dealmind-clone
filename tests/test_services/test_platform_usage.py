from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import delete, select
from sqlalchemy.orm import sessionmaker

from backend.db import models as m
from backend.services import platform_usage as usage
from backend.services.storage import key_for


def test_exact_decimal_cost_cached_tokens_and_missing_rates():
    assert usage.cost_of({"input_tokens": 10, "cached_tokens": 20, "output_tokens": 5}, {"input_tokens": "0.000001", "cached_tokens": "0.0000005", "output_tokens": "0.000003"}) == Decimal("0.00003500")
    assert usage.cost_of({"input_tokens": 10}, {}) is None
    assert usage.cost_of({}, {"input_tokens": "0"}) is None
    assert usage.cost_of({"input_tokens": 10}, {"input_tokens": "0"}) == Decimal("0")


def test_terra_cache_writes_and_reasoning_are_billed_once(monkeypatch):
    from contextlib import contextmanager

    from backend.db.seed import DEFAULT_SERVICE_RATES
    from backend.models.platform_console import RateInput

    # Usage returned by the paid Terra build on 2026-10-13.
    result = SimpleNamespace(usage=SimpleNamespace(prompt_tokens=3196, completion_tokens=6866,
        prompt_tokens_details=SimpleNamespace(cached_tokens=0, cache_write_tokens=3193),
        completion_tokens_details=SimpleNamespace(reasoning_tokens=907)))
    prices = {unit: price for service, provider, model, unit, price in DEFAULT_SERVICE_RATES
              if (service, provider, model) == ("scenario", "openai", "gpt-5.6-terra")}
    assert usage.llm_units(result) == {"input_tokens": 3, "cached_tokens": 0,
                                     "cache_write_tokens": 3193, "output_tokens": 6866}
    assert usage.cost_of(usage.llm_units(result), prices) == Decimal("0.09038050")
    assert RateInput(service="scenario", provider="openai", model="gpt-5.6-terra",
        unit="cache_write_tokens", usd_per_unit="0.00000250").unit == "cache_write_tokens"
    captured = {}

    @contextmanager
    def meter(service, provider, model, estimate):
        captured["estimate"] = estimate
        captured["units"] = {}
        yield captured["units"]

    monkeypatch.setattr(usage, "metered", meter)
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kwargs: result)))
    usage.completion(client, "openai", service="scenario", model="gpt-5.6-terra",
                     messages=[{"role": "user", "content": "Build a tree"}], max_completion_tokens=20096)
    assert "input_tokens" not in captured["estimate"]
    assert captured["estimate"]["cache_write_tokens"] >= 512
    assert usage.cost_of(captured["estimate"], prices) >= usage.cost_of(captured["units"], prices)


@pytest.fixture
def live_tenant(engine, monkeypatch):
    tenant_id = "quota_test_" + uuid4().hex
    factory = sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(usage, "get_sessionmaker", lambda: factory)
    with factory() as db:
        db.add(m.Tenant(id=tenant_id, name="Quota integration test"))
        db.flush()
        db.add(m.CompanyProfile(tenant_id=tenant_id, limits={"concurrent_jobs": 1}))
        db.commit()
    yield tenant_id, factory
    with factory() as db:
        for model in (m.UsageEvent, m.CompanyProfile, m.Tenant):
            column = model.id if model is m.Tenant else model.tenant_id
            db.execute(delete(model).where(column == tenant_id))
        db.commit()


def test_concurrent_reservations_serialize_and_release_capacity(live_tenant):
    tenant, factory = live_tenant
    def reserve():
        try:
            return usage.begin_event(tenant, "customer", "test", "test", {"input_tokens": 10})[0]
        except usage.QuotaError:
            return None
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: reserve(), range(2)))
    assert sum(r is not None for r in results) == 1
    event_id = next(r for r in results if r is not None)
    usage.finish_event(event_id, {}, {}, 0.1, RuntimeError("private text must not be stored"))
    with factory() as db:
        event = db.get(m.UsageEvent, event_id)
        assert event.status == "error" and event.error_code == "RuntimeError" and event.cost_usd is None
    assert reserve() is not None


def test_budget_fails_closed_on_missing_rate_and_unpriced_usage(live_tenant):
    tenant, factory = live_tenant
    with factory() as db:
        db.get(m.CompanyProfile, tenant).limits = {"budget_usd": "0.01"}
        db.commit()
    with pytest.raises(usage.QuotaError):
        usage.begin_event(tenant, "customer", "test", "unknown", {"input_tokens": 1})
    model = uuid4().hex
    with factory() as db:
        rate = m.ServiceRate(service="customer", provider="test", model=model, unit="input_tokens", usd_per_unit=Decimal("0.001"))
        db.add(rate)
        db.commit()
        rate_id = rate.id
    try:
        from datetime import UTC, datetime, timedelta
        with factory() as db:
            unknown = m.UsageEvent(tenant_id=tenant, service="customer", provider="test", model=model,
                                   expires_at=datetime.now(UTC) + timedelta(minutes=10), status="running")
            db.add(unknown)
            db.commit()
            unknown_id = unknown.id
        with pytest.raises(usage.QuotaError, match="đối soát"):
            usage.begin_event(tenant, "customer", "test", model, {"input_tokens": 5})
        with factory() as db:
            db.execute(delete(m.UsageEvent).where(m.UsageEvent.id == unknown_id))
            db.commit()
        with pytest.raises(usage.QuotaError):
            usage.begin_event(tenant, "customer", "test", model, {"input_tokens": 11})
        event, prices = usage.begin_event(tenant, "customer", "test", model, {"input_tokens": 5})
        usage.finish_event(event, {}, prices, 0.2, RuntimeError())
        with pytest.raises(usage.QuotaError):
            usage.begin_event(tenant, "customer", "test", model, {"input_tokens": 1})
    finally:
        with factory() as db:
            db.execute(delete(m.ServiceRate).where(m.ServiceRate.id == rate_id))
            db.commit()


def test_storage_quota_counts_overwrites_and_cannot_cross_tenant(live_tenant):
    tenant, factory = live_tenant
    with factory() as db:
        db.get(m.CompanyProfile, tenant).limits = {"storage_bytes": 5}
        db.commit()
    objects = {}
    store = SimpleNamespace(tenant_objects=lambda tid: [SimpleNamespace(object_name=k, size=v) for k, v in objects.items()])
    key = key_for("uploads", tenant, "test.md")
    with usage.storage_write(store, key, 5):
        objects[key] = 5
    with usage.storage_write(store, key, 3):
        objects[key] = 3
    with pytest.raises(usage.QuotaError):
        with usage.storage_write(store, key_for("audio", tenant, "2.wav"), 3):
            pytest.fail("Quota must reject before object upload")
    with pytest.raises(usage.ServiceDisabledError):
        with usage.storage_write(store, key_for("uploads", "nonexistent_" + uuid4().hex, "x.md"), 1):
            pytest.fail("Unknown tenant must not upload")


def test_speech_limit_blocks_zero_allowance_and_reserves_remaining_seconds(live_tenant):
    tenant, factory = live_tenant
    with factory() as db:
        db.get(m.CompanyProfile, tenant).limits = {"voice_seconds_month": 0}
        db.commit()
    with pytest.raises(usage.QuotaError, match="hạn mức nhận dạng giọng nói"):
        usage.begin_event(tenant, "stt", "test", "test", {"seconds": 0.01})
    with factory() as db:
        assert db.scalar(select(m.UsageEvent).where(m.UsageEvent.tenant_id == tenant)) is None
        db.get(m.CompanyProfile, tenant).limits = {"voice_seconds_month": 5}
        db.commit()
    event, prices = usage.begin_event(tenant, "stt", "test", "test", {"seconds": 5})
    with pytest.raises(usage.QuotaError, match="hạn mức nhận dạng giọng nói"):
        usage.begin_event(tenant, "stt", "test", "test", {"seconds": 0.01})
    usage.finish_event(event, {"seconds": 5}, prices, 0.1, None)
    with pytest.raises(usage.QuotaError, match="hạn mức nhận dạng giọng nói"):
        usage.begin_event(tenant, "stt", "test", "test", {"seconds": 1})


def test_usage_survives_outer_transaction_failure(live_tenant):
    tenant, factory = live_tenant
    with pytest.raises(ValueError), usage.tenant_scope(tenant):
        with factory() as caller:
            with usage.metered("customer", "test", "test", {"input_tokens": 20}) as units:
                units["input_tokens"] = 9
                raise ValueError("private prompt")
            caller.rollback()
    with factory() as db:
        event = db.scalar(select(m.UsageEvent).where(m.UsageEvent.tenant_id == tenant))
        assert event.units == {"input_tokens": 9} and event.error_code == "ValueError"


@pytest.mark.parametrize("kind,units,expected", [
    ("auth", {}, Decimal("0")),
    ("auth", {"input_tokens": 10}, Decimal("0.00000400")),
    ("auth", {"input_tokens": 10, "unsupported_tokens": 1}, None),
    ("timeout", {}, None),
    ("runtime", {}, None),
    ("success", {}, None),
])
def test_only_confirmed_auth_rejection_is_free_and_releases_budget(live_tenant, kind, units, expected):
    import httpx
    from openai import APITimeoutError, AuthenticationError

    tenant, factory = live_tenant
    with factory() as db:
        db.get(m.CompanyProfile, tenant).limits = {"budget_usd": "0.01"}
        db.commit()
    request = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
    error = {"auth": AuthenticationError("Invalid key", response=httpx.Response(401, request=request), body=None),
             "timeout": APITimeoutError(request=request), "runtime": RuntimeError(), "success": None}[kind]
    event_id, prices = usage.begin_event(tenant, "customer", "openai", "gpt-4.1-mini", {"input_tokens": 10})
    usage.finish_event(event_id, units, prices, 0.1, error)
    with factory() as db:
        event = db.get(m.UsageEvent, event_id)
        assert event.cost_usd == expected
        assert event.status == ("success" if error is None else "error")
        assert event.units == units
    if expected is None:
        with pytest.raises(usage.QuotaError, match="đối soát"):
            usage.begin_event(tenant, "customer", "openai", "gpt-4.1-mini", {"input_tokens": 1})
    else:
        next_id, _ = usage.begin_event(tenant, "customer", "openai", "gpt-4.1-mini", {"input_tokens": 1})
        assert next_id != event_id


def test_shared_budget_charges_practice_scenario_ingestion_and_voice(live_tenant):
    tenant, factory = live_tenant
    with factory() as db:
        db.get(m.CompanyProfile, tenant).limits = {"budget_usd": "0.002",
            "sessions_month": None, "voice_seconds_month": None}
        db.commit()
    for service, provider, model, units in (
        ("customer", "openai", "gpt-4.1-mini", {"input_tokens": 1000}),
        ("scenario", "openai", "gpt-4.1-mini", {"input_tokens": 1000}),
        ("embedding", "openai", "text-embedding-3-small", {"input_tokens": 50000}),
        ("stt", "elevenlabs", "scribe_v2", {"seconds": 1}),
        ("tts", "openai", "tts-1", {"characters": 1}),
    ):
        event, prices = usage.begin_event(tenant, service, provider, model, units)
        usage.finish_event(event, units, prices, 0.1, None)
    with pytest.raises(usage.QuotaError, match="Đã hết ngân sách AI"):
        usage.begin_event(tenant, "scenario", "openai", "gpt-4.1-mini", {"input_tokens": 1000})


@pytest.mark.parametrize("failures,expected", [
    (["connect", "connect", "connect"], Decimal("0")),
    (["connect_timeout", "connect", "tls"], Decimal("0")),
    (["read", "connect", "connect"], None),
    (["server_error", "connect", "connect"], None),
    (["write", "connect", "connect"], None),
    (["connect", "connect", "untraced"], None),
    (["unknown_event", "connect", "connect"], None),
    (["connect", "connect", "auth"], Decimal("0")),
    (["read", "connect", "auth"], None),
])
def test_sdk_retries_are_free_only_when_every_attempt_fails_before_dispatch(live_tenant, monkeypatch, failures, expected):
    import httpx
    from openai import APIConnectionError, AuthenticationError, OpenAI

    tenant, factory = live_tenant
    with factory() as db:
        db.get(m.CompanyProfile, tenant).limits = {"budget_usd": "0.01"}
        db.commit()
    pending = iter(failures)
    seen = []

    def respond(request):
        action = next(pending)
        seen.append(action)
        trace = request.extensions["trace"]
        if action == "untraced":
            raise httpx.ConnectError("No transport proof", request=request)
        if action == "auth":
            trace("http11.send_request_headers.started", {})
            return httpx.Response(401, json={"error": {"message": "Invalid key"}})
        if action == "unknown_event":
            trace("future_transport.operation.started", {})
        if action in {"read", "write", "server_error"}:
            trace("http11.send_request_headers.started", {})
            if action == "server_error":
                return httpx.Response(500, json={"error": {"message": "Unavailable"}})
            error = (httpx.ReadTimeout if action == "read" else httpx.WriteError)("Unknown remote outcome", request=request)
            trace("http11.receive_response_headers.failed", {"exception": error})
            raise error
        error = (httpx.ConnectTimeout if action == "connect_timeout" else httpx.ConnectError)("Connection failed", request=request)
        trace("connection.start_tls.failed" if action == "tls" else "connection.connect_tcp.failed", {"exception": error})
        raise error

    with httpx.Client(transport=httpx.MockTransport(respond), event_hooks={"request": [usage.track_usage_request]}) as http:
        with OpenAI(api_key="test-key", http_client=http, max_retries=2) as client:
            monkeypatch.setattr(client, "_calculate_retry_timeout", lambda *args, **kwargs: 0)
            with usage.tenant_scope(tenant), pytest.raises((APIConnectionError, AuthenticationError)):
                usage.completion(client, "openai", service="grader", model="gpt-4.1-mini",
                                 messages=[{"role": "user", "content": "Synthetic test"}], max_completion_tokens=10)
    assert seen == failures
    assert usage.HTTP_ATTEMPTS.get() is None
    with factory() as db:
        event = db.scalar(select(m.UsageEvent).where(m.UsageEvent.tenant_id == tenant))
        assert event.cost_usd == expected and event.status == "error" and event.units == {}
    if expected is None:
        with pytest.raises(usage.QuotaError, match="đối soát"):
            usage.begin_event(tenant, "grader", "openai", "gpt-4.1-mini", {"input_tokens": 1})
    else:
        usage.begin_event(tenant, "grader", "openai", "gpt-4.1-mini", {"input_tokens": 1})


@pytest.mark.parametrize("service,model", [("grader", "gpt-4.1-mini"), ("ingestion", "text-embedding-3-small")])
def test_real_connection_refusal_uses_default_sdk_transport_without_blocking_budget(live_tenant, service, model):
    import socket

    from openai import APIConnectionError, DefaultHttpxClient, OpenAI

    tenant, factory = live_tenant
    with factory() as db:
        db.get(m.CompanyProfile, tenant).limits = {"budget_usd": "0.01", "ingestion_tokens_month": 10}
        db.commit()
    # Bind but never listen: the OS refuses the connection before any HTTP request can be sent.
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        with DefaultHttpxClient(trust_env=False, event_hooks={"request": [usage.track_usage_request]}) as http:
            with OpenAI(api_key="test-key", base_url=f"http://127.0.0.1:{port}/v1", max_retries=0,
                        timeout=1, http_client=http) as client:
                with usage.tenant_scope(tenant), pytest.raises(APIConnectionError):
                    with usage.metered(service, "openai", model, {"input_tokens": 10}):
                        if service == "ingestion":
                            client.embeddings.create(model=model, input=["Synthetic test"])
                        else:
                            client.chat.completions.create(model=model, messages=[{"role": "user", "content": "Synthetic test"}])
    with factory() as db:
        event = db.scalar(select(m.UsageEvent).where(m.UsageEvent.tenant_id == tenant))
        assert event.status == "error" and event.cost_usd == Decimal("0") and event.units == {}
    assert usage.HTTP_ATTEMPTS.get() is None
    usage.begin_event(tenant, service, "openai", model, {"input_tokens": 10})


def test_connection_proof_does_not_override_reported_units_or_leak_context(live_tenant):
    import httpx
    from openai import APIConnectionError

    tenant, factory = live_tenant
    error = APIConnectionError(request=httpx.Request("POST", "https://example.invalid"))
    with usage.tenant_scope(tenant), pytest.raises(APIConnectionError):
        with usage.metered("grader", "openai", "gpt-4.1-mini", {"input_tokens": 10}) as units:
            request = httpx.Request("POST", "https://example.invalid")
            called = []
            request.extensions["trace"] = lambda name, info: called.append(name)
            usage.track_usage_request(request)
            request.extensions["trace"]("connection.connect_tcp.failed", {})
            assert called == ["connection.connect_tcp.failed"]
            units["input_tokens"] = 10
            raise error
    assert usage.HTTP_ATTEMPTS.get() is None
    with factory() as db:
        event = db.scalar(select(m.UsageEvent).where(m.UsageEvent.tenant_id == tenant))
        assert event.cost_usd == Decimal("0.00000400")


def test_report_aggregates_cost_units_failures_and_stale_jobs(db):
    from datetime import UTC, datetime, timedelta
    tenant = "report_" + uuid4().hex
    other = "other_report_" + uuid4().hex
    now = datetime.now(UTC)
    db.add_all([m.Tenant(id=tenant, name="Usage report"), m.Tenant(id=other, name="Other report")])
    db.flush()
    db.add(m.CompanyProfile(tenant_id=tenant, limits={"budget_usd": "1"}))
    for tid, service, status, units, cost, latency in [
        (tenant, "customer", "success", {"input_tokens": 10, "cached_tokens": 5, "cache_write_tokens": 7,
                                       "output_tokens": 3}, Decimal("0.9"), 100),
        (tenant, "stt", "error", {"seconds": 6}, None, 200),
        (tenant, "customer", "running", {"input_tokens": 1000}, None, None),
        (other, "customer", "success", {"input_tokens": 900}, Decimal("9"), 900),
    ]:
        db.add(m.UsageEvent(tenant_id=tid, service=service, provider="test", model="test", status=status,
            units=units, cost_usd=cost, latency_ms=latency, expires_at=now - timedelta(minutes=1)))
    db.flush()
    report = usage.usage_report(db, tenant_id=tenant)
    summary = report["summary"]
    assert (summary["requests"], summary["errors"], summary["stale"], summary["unpriced"]) == (3, 1, 1, 1)
    assert (summary["input_tokens"], summary["output_tokens"], summary["voice_seconds"]) == (22, 3, 6)
    assert Decimal(summary["estimated_cost_usd"]) == Decimal("0.9") and summary["p95_ms"] == 200
    assert len(report["alerts"]) == 3 and [row["tenant_id"] for row in report["companies"]] == [tenant]
