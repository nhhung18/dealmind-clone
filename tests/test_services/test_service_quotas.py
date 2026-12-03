import importlib
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import UTC, date, datetime
from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from backend.db import models as m
from backend.services import platform_quota
from backend.services import platform_usage as usage
from tests.test_services.test_platform_usage import live_tenant as live_tenant


@pytest.mark.parametrize("key,service,provider,model,units", [
    ("voice_seconds_month", "stt", "elevenlabs", "scribe_v2", {"seconds": 5}),
    ("tts_characters_month", "tts", "gemini", "gemini-2.5-flash-preview-tts",
     {"input_tokens": 1, "output_tokens": 1, "_tts_characters": 5}),
    ("scenario_runs_month", "scenario_action", "dealmind", "scenario-workflow", {"requests": 5}),
    ("ingestion_tokens_month", "ingestion", "openai", "text-embedding-3-small", {"input_tokens": 5}),
])
def test_service_allowance_reserves_inflight_and_does_not_transfer_to_another_service(
        live_tenant, key, service, provider, model, units):
    tenant, factory = live_tenant
    with factory() as db:
        db.get(m.CompanyProfile, tenant).limits = {key: 5}
        db.commit()
    event, prices = usage.begin_event(tenant, service, provider, model, units)
    with pytest.raises(usage.QuotaError, match=usage.SERVICE_QUOTAS[key][2]):
        usage.begin_event(tenant, service, provider, model, units)
    # Exhaustion of this quota must not consume/limit the other service's counter.
    other, other_prices = usage.begin_event(tenant, "customer", "openai", "gpt-4.1-mini", {"input_tokens": 1})
    usage.finish_event(other, {"input_tokens": 1}, other_prices, 0.1, None)
    usage.finish_event(event, units, prices, 0.1, None)
    with factory() as db:
        assert usage.service_quota_used(db, tenant, key, datetime.now(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)) == 5
        if service == "tts":
            assert db.get(m.UsageEvent, event).cost_usd == Decimal("0.00001050")


def test_ingestion_releases_unused_reservation_and_preserves_unknown_attempt(live_tenant):
    tenant, factory = live_tenant
    with factory() as db:
        db.get(m.CompanyProfile, tenant).limits = {"ingestion_tokens_month": 10}
        db.commit()
    event, prices = usage.begin_event(tenant, "ingestion", "openai", "text-embedding-3-small", {"input_tokens": 10})
    usage.finish_event(event, {"input_tokens": 4}, prices, 0.1, None)
    failed, prices = usage.begin_event(tenant, "ingestion", "openai", "text-embedding-3-small", {"input_tokens": 6})
    usage.finish_event(failed, {}, prices, 0.1, RuntimeError("unknown response"))
    with pytest.raises(usage.QuotaError, match="nạp tài liệu"):
        usage.begin_event(tenant, "ingestion", "openai", "text-embedding-3-small", {"input_tokens": 1})
    with factory() as db:
        assert db.get(m.UsageEvent, failed).cost_usd is None
        assert db.get(m.UsageEvent, failed).units["input_tokens"] == 6


def test_scenario_one_request_includes_internal_repair_calls_and_serializes(live_tenant):
    tenant, factory = live_tenant
    with factory() as db:
        db.get(m.CompanyProfile, tenant).limits = {"scenario_runs_month": 1, "concurrent_jobs": 1}
        db.commit()

    def run():
        try:
            with usage.tenant_scope(tenant), usage.scenario_action():
                for _ in range(3):
                    with usage.metered("scenario", "openai", "gpt-4.1-mini", {"input_tokens": 1}) as units:
                        units["input_tokens"] = 1
            return True
        except usage.QuotaError:
            return False

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sum(pool.map(lambda _: run(), range(2))) == 1


def test_scenario_rejection_preserves_429_and_does_not_call_model(live_tenant, monkeypatch):
    from src.api import scenario

    tenant, factory = live_tenant
    with factory() as db:
        db.get(m.CompanyProfile, tenant).limits = {"scenario_runs_month": 0}
        db.commit()
    monkeypatch.setattr(scenario, "extract_claims", lambda *a, **k: pytest.fail("Must reject before paid work"))
    with usage.tenant_scope(tenant), pytest.raises(HTTPException) as error:
        scenario.api_extract(scenario.ExtractRequest(document="sample " * 10))
    assert error.value.status_code == 429


def test_embedding_query_never_consumes_document_allowance(monkeypatch):
    from backend.services import rag

    services = []

    @contextmanager
    def metered(service, *args):
        services.append(service)
        yield {}

    class Client:
        def __init__(self, **kwargs):
            self.embeddings = SimpleNamespace(create=lambda **kw: SimpleNamespace(
                data=[SimpleNamespace(index=0, embedding=[0.0] * 1024)], usage=SimpleNamespace(total_tokens=5)))

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

    monkeypatch.setattr(usage, "metered", metered)
    monkeypatch.setattr(rag, "OpenAI", Client)
    monkeypatch.setattr(rag, "get_settings", lambda: SimpleNamespace(openai_api_key="test", embedding_model="test"))
    monkeypatch.setattr(rag, "_search", lambda *a: rag.embed_texts(["query"]))
    with usage.service_scope("ingestion"):
        rag.embed_texts(["new document"])
        rag.search("test", "project", date.today(), "query")
    assert services == ["ingestion", "embedding"]


def test_customer_snapshot_hides_cost_but_platform_keeps_it(live_tenant, monkeypatch):
    tenant, factory = live_tenant
    monkeypatch.setattr(platform_quota, "get_storage", lambda: SimpleNamespace(tenant_objects=lambda _: []))
    with factory() as db:
        db.get(m.CompanyProfile, tenant).limits = {"budget_usd": "30", "scenario_runs_month": 20}
        db.commit()
        public = platform_quota.snapshot(db, tenant, internal=False)
        internal = platform_quota.snapshot(db, tenant)
        assert "budget_usd" not in public["metrics"] and "concurrent_jobs" not in public["metrics"]
        assert not {"estimated_cost_usd", "reserved_usd", "unpriced_events"}.intersection(public)
        assert internal["metrics"]["budget_usd"]["limit"] == "30"
        assert public["metrics"]["scenario_runs_month"]["remaining"] == "20"


def test_service_migration_preserves_negotiated_limits_and_prices(db, monkeypatch):
    migration = importlib.import_module("backend.db.migrations.versions.20261013_d9a6f10b7c42_service_quotas")
    monkeypatch.setattr(migration.op, "execute", db.execute)
    standard = db.get(m.ServicePlan, "PLAN_STANDARD")
    enterprise = db.get(m.ServicePlan, "PLAN_ENTERPRISE")
    new = {"tts_characters_month", "scenario_runs_month", "ingestion_tokens_month"}
    standard.limits = {k: v for k, v in standard.limits.items() if k not in new}
    standard.limits = {**standard.limits, "sessions_month": None, "voice_seconds_month": None}
    enterprise.limits = {**enterprise.limits, "sessions_month": 123, "tts_characters_month": None}
    before_price = standard.price_minor
    db.flush()
    migration.upgrade()
    migration.upgrade()
    db.expire_all()
    assert standard.limits["sessions_month"] == 250 and standard.limits["scenario_runs_month"] == 20
    assert enterprise.limits["sessions_month"] == 123 and enterprise.limits["tts_characters_month"] is None
    migration.downgrade()
    db.expire_all()
    assert standard.limits["sessions_month"] is None and "scenario_runs_month" not in standard.limits
    assert standard.price_minor == before_price
    assert enterprise.limits["sessions_month"] == 123
