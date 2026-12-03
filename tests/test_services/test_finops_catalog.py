import importlib
from decimal import Decimal

from sqlalchemy import delete, func, select

from backend.db import models as m
from backend.db.seed import DEFAULT_SERVICE_RATES
from backend.services.platform_usage import cost_of, rates_for

MIGRATION = "backend.db.migrations.versions.20261013_b470c91a820e_finops_catalog"


def test_migration_preserves_operator_overrides_signed_prices_and_usage(db, monkeypatch):
    migration = importlib.import_module(MIGRATION)
    monkeypatch.setattr(migration.op, "execute", db.execute)
    monkeypatch.setattr(migration.op, "get_bind", db.get_bind)
    standard = db.get(m.ServicePlan, "PLAN_STANDARD")
    enterprise = db.get(m.ServicePlan, "PLAN_ENTERPRISE")
    signed = list(db.execute(select(m.TenantSubscription.tenant_id, m.TenantSubscription.price_minor)))
    usage = list(db.execute(select(m.UsageEvent.id, m.UsageEvent.rates, m.UsageEvent.cost_usd)))
    standard.price_minor = 2490000
    standard.limits = {**standard.limits, "storage_bytes": 209715200, "budget_usd": "5",
                       "sessions_month": 250, "voice_seconds_month": 36000}
    enterprise.price_minor = 7777777
    enterprise.limits = {**enterprise.limits, "storage_bytes": 123, "budget_usd": "42",
                         "sessions_month": 17, "voice_seconds_month": 9}
    # One negotiated rate and one missing cached-token rate.
    db.execute(delete(m.ServiceRate).where(m.ServiceRate.service == "scenario",
        m.ServiceRate.provider == "openai", m.ServiceRate.model == "gpt-4.1-mini",
        m.ServiceRate.unit == "cached_tokens"))
    db.add(m.ServiceRate(service="grader", provider="openai", model="gpt-4.1-mini",
                        unit="output_tokens", usd_per_unit=Decimal("0.123")))
    db.flush()
    migration.upgrade()
    count = db.scalar(select(func.count()).select_from(m.ServiceRate))
    migration.upgrade()
    assert db.scalar(select(func.count()).select_from(m.ServiceRate)) == count
    db.expire_all()
    assert standard.price_minor == 2990000
    assert standard.limits["storage_bytes"] == 524288000
    assert Decimal(standard.limits["budget_usd"]) == 30
    assert standard.limits["sessions_month"] is None and standard.limits["voice_seconds_month"] is None
    assert enterprise.price_minor == 7777777 and enterprise.limits["sessions_month"] == 17
    assert enterprise.limits["storage_bytes"] == 123 and Decimal(enterprise.limits["budget_usd"]) == 42
    assert Decimal(rates_for(db, "grader", "openai", "gpt-4.1-mini")["output_tokens"]) == Decimal("0.123")
    assert Decimal(rates_for(db, "scenario", "openai", "gpt-4.1-mini")["cached_tokens"]) == Decimal("0.00000010")
    assert list(db.execute(select(m.TenantSubscription.tenant_id, m.TenantSubscription.price_minor))) == signed
    assert list(db.execute(select(m.UsageEvent.id, m.UsageEvent.rates, m.UsageEvent.cost_usd))) == usage
    standard.limits = {**standard.limits, "budget_usd": "77"}
    db.flush()
    migration.downgrade()
    db.expire_all()
    assert standard.price_minor == 2490000 and standard.limits["sessions_month"] == 250
    assert standard.limits["voice_seconds_month"] == 36000 and Decimal(standard.limits["budget_usd"]) == 77
    assert enterprise.price_minor == 7777777


def test_seed_and_migration_prices_agree_and_all_cached_services_are_priced(db):
    migration = importlib.import_module(MIGRATION)
    targets = {tuple(row[:4]): Decimal(row[4]) for row in migration.rate_defaults()}
    seeded = {tuple(row[:4]): row[4] for row in DEFAULT_SERVICE_RATES}
    assert targets.items() <= seeded.items()  # Historical migration; new models have a later revision.
    for service in ("customer", "grader", "fact_check", "scenario"):
        for model, expected in (("gpt-4.1-mini", Decimal("0.00140000")),
                                ("gpt-6-luna", Decimal("0.00037000"))):
            prices = rates_for(db, service, "openai", model)
            assert cost_of({"input_tokens": 1000, "cached_tokens": 2000, "output_tokens": 500}, prices) == expected


def test_remeasurement_migration_preserves_contracts_quotas_and_negotiated_prices(db, monkeypatch):
    migration = importlib.import_module(
        "backend.db.migrations.versions.20261013_c84f2e67a913_remeasure_mixed_models")
    monkeypatch.setattr(migration.op, "execute", db.execute)
    monkeypatch.setattr(migration.op, "get_bind", lambda: db.connection())
    standard = db.get(m.ServicePlan, "PLAN_STANDARD")
    enterprise = db.get(m.ServicePlan, "PLAN_ENTERPRISE")
    signed = list(db.execute(select(m.TenantSubscription.tenant_id, m.TenantSubscription.price_minor)))
    history = list(db.execute(select(m.UsageEvent.id, m.UsageEvent.rates, m.UsageEvent.cost_usd)))
    quotas = {p.code: {k: v for k, v in p.limits.items() if k != "budget_usd"}
              for p in db.scalars(select(m.ServicePlan))}
    standard.price_minor = 2990000
    standard.limits = {**standard.limits, "budget_usd": "30.0"}
    enterprise.price_minor = 7777777
    enterprise.limits = {**enterprise.limits, "budget_usd": "42"}
    db.execute(delete(m.ServiceRate).where(m.ServiceRate.service == "scenario",
        m.ServiceRate.model == "gpt-5.6-terra", m.ServiceRate.unit == "cache_write_tokens"))
    db.add(m.ServiceRate(service="grader", provider="openai", model="gpt-4.1",
                        unit="output_tokens", usd_per_unit=Decimal("0.123")))
    db.flush()
    migration.upgrade()
    count = db.scalar(select(func.count()).select_from(m.ServiceRate))
    audits = db.scalar(select(func.count()).select_from(m.PlatformAudit))
    migration.upgrade()
    assert db.scalar(select(func.count()).select_from(m.ServiceRate)) == count
    assert db.scalar(select(func.count()).select_from(m.PlatformAudit)) == audits
    db.expire_all()
    assert standard.price_minor == 3390000 and Decimal(standard.limits["budget_usd"]) == 35
    assert enterprise.price_minor == 7777777 and Decimal(enterprise.limits["budget_usd"]) == 42
    assert {p.code: {k: v for k, v in p.limits.items() if k != "budget_usd"}
            for p in db.scalars(select(m.ServicePlan))} == quotas
    assert Decimal(rates_for(db, "scenario", "openai", "gpt-5.6-terra")["cache_write_tokens"]) == Decimal("0.0000025")
    assert Decimal(rates_for(db, "grader", "openai", "gpt-4.1")["output_tokens"]) == Decimal("0.123")
    assert list(db.execute(select(m.TenantSubscription.tenant_id, m.TenantSubscription.price_minor))) == signed
    assert list(db.execute(select(m.UsageEvent.id, m.UsageEvent.rates, m.UsageEvent.cost_usd))) == history
    old = {tuple(row[:4]): Decimal(row[4]) for row in importlib.import_module(MIGRATION).rate_defaults()}
    new = {tuple(row[:4]): Decimal(row[4]) for row in migration.rate_defaults()}
    assert old | new == {tuple(row[:4]): row[4] for row in DEFAULT_SERVICE_RATES}
    standard.limits = {**standard.limits, "budget_usd": "77"}
    db.flush()
    migration.downgrade()
    db.expire_all()
    assert standard.price_minor == 2990000 and Decimal(standard.limits["budget_usd"]) == 77
    assert enterprise.price_minor == 7777777 and Decimal(enterprise.limits["budget_usd"]) == 42
    assert Decimal(rates_for(db, "grader", "openai", "gpt-4.1")["output_tokens"]) == Decimal("0.123")
