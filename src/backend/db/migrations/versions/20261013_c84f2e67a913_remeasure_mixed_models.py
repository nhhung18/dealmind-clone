"""Reprice catalog after paid mixed-model measurements; preserve signed contracts.

Revision ID: c84f2e67a913
Revises: 10f1894b0301
"""
import json
from decimal import Decimal
from uuid import NAMESPACE_URL, uuid5

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, insert

revision = "c84f2e67a913"
down_revision = "10f1894b0301"
branch_labels = None
depends_on = None

CHANGES = (
    ("PLAN_FREE", 0, 0, "0.50000000", "3.00000000"),
    ("PLAN_STANDARD", 2990000, 3390000, "30.00000000", "35.00000000"),
    ("PLAN_ENTERPRISE", 8990000, 10190000, "98.00000000", "105.00000000"),
    ("PLAN_SCALE", 29990000, 29490000, "330.00000000", "305.00000000"),
)
PLANS = sa.table("service_plans", sa.column("code"), sa.column("currency"),
                 sa.column("price_minor"), sa.column("limits", JSONB))
RATES = sa.table("service_rates", sa.column("id", sa.Uuid), sa.column("service"),
    sa.column("provider"), sa.column("model"), sa.column("unit"),
    sa.column("usd_per_unit", sa.Numeric(20, 12)), sa.column("created_at"))
AUDIT = sa.table("platform_audit", sa.column("id", sa.Uuid), sa.column("action"),
    sa.column("target_id"), sa.column("reason"), sa.column("changes", JSONB))


def rate_defaults():
    for service in ("customer", "grader", "fact_check", "scenario"):
        for model, prices in (("gpt-4.1", ("0.00000200", "0.00000050", "0.00000800")),
                              ("gpt-5.6-terra", ("0.00000200", "0.00000020", "0.00001200"))):
            for unit, price in zip(("input_tokens", "cached_tokens", "output_tokens"), prices):
                yield service, "openai", model, unit, price
        for model, price in (("gpt-5.6-terra", "0.00000250"), ("gpt-6-luna", "0.000000125")):
            yield service, "openai", model, "cache_write_tokens", price


def owned_id(*parts):
    return uuid5(NAMESPACE_URL, ":".join(("dealmind", revision, *parts)))


def update_plans(reverse=False):
    changed = []
    for code, previous, price, old_budget, budget in CHANGES:
        if reverse:
            previous, price, old_budget, budget = price, previous, budget, old_budget
        if previous != price:
            result = op.get_bind().execute(PLANS.update().where(
                PLANS.c.code == code, PLANS.c.currency == "VND",
                PLANS.c.price_minor == previous).values(price_minor=price))
            if result.rowcount:
                changed.append({"plan": code, "price_before": previous, "price_after": price})
        result = op.get_bind().execute(sa.text("""UPDATE service_plans SET limits =
            jsonb_set(limits, '{budget_usd}', CAST(:value AS jsonb), true)
            WHERE code = :code AND currency = 'VND'
              AND CASE WHEN limits ->> 'budget_usd' ~ '^[0-9]+([.][0-9]+)?$'
                  THEN (limits ->> 'budget_usd')::numeric END = CAST(:old_budget AS numeric)""").bindparams(
                  value=json.dumps(budget), code=code, old_budget=old_budget))
        if result.rowcount:
            changed.append({"plan": code, "budget_before": old_budget, "budget_after": budget})
    return changed


def upgrade():
    changed = update_plans()
    connection = op.get_bind()
    inserted = 0
    for service, provider, model, unit, price in rate_defaults():
        exists = connection.scalar(sa.select(RATES.c.id).where(
            RATES.c.service == service, RATES.c.provider == provider,
            RATES.c.model == model, RATES.c.unit == unit).limit(1))
        if exists is None:
            op.execute(insert(RATES).values(id=owned_id(service, provider, model, unit),
                service=service, provider=provider, model=model, unit=unit,
                usd_per_unit=Decimal(price), created_at=sa.func.clock_timestamp()).on_conflict_do_nothing(
                    index_elements=["id"]))
            inserted += 1
    if changed or inserted:
        op.execute(insert(AUDIT).values(id=owned_id("audit"), action="catalog.reprice",
            target_id=revision, reason="Paid mixed-model benchmark; owner selected current-sample pricing",
            changes={"plans": changed, "rates_added": inserted,
                     "report": "docs/AI_COST_AND_PRICING_REPORT.md",
                     "terra_build_request_id": "req_7c88e0ff82b149738ac5c3883196e251"}).on_conflict_do_nothing(
                         index_elements=["id"]))


def downgrade():
    update_plans(reverse=True)
    op.execute(RATES.delete().where(RATES.c.id.in_([owned_id(*row[:4]) for row in rate_defaults()])))
    op.execute(AUDIT.delete().where(AUDIT.c.id == owned_id("audit")))
