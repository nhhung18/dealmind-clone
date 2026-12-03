"""FinOps catalog and forward-only rate corrections; preserve signed subscriptions.

Revision ID: b470c91a820e
Revises: 8cdfae97e99f
Sources (2026-10-13): developers.openai.com/api/docs/pricing,
ai.google.dev/gemini-api/docs/pricing, elevenlabs.io/pricing/api.
"""
import json
from decimal import Decimal
from uuid import NAMESPACE_URL, uuid5

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, insert

revision = "b470c91a820e"
down_revision = "8cdfae97e99f"
branch_labels = None
depends_on = None

PLANS = sa.table("service_plans", sa.column("code"), sa.column("name"), sa.column("currency"),
    sa.column("price_minor"), sa.column("limits", JSONB), sa.column("is_active"))
RATES = sa.table("service_rates", sa.column("id", sa.Uuid), sa.column("service"),
    sa.column("provider"), sa.column("model"), sa.column("unit"),
    sa.column("usd_per_unit", sa.Numeric(20, 12)), sa.column("created_at"))
CHANGES = (
    ("PLAN_STANDARD", 2490000, 2990000, {"storage_bytes": (209715200, 524288000),
        "budget_usd": ("5.00000000", "30.00000000"), "sessions_month": (250, None),
        "voice_seconds_month": (36000, None)}),
    ("PLAN_ENTERPRISE", 6990000, 8990000, {"storage_bytes": (1073741824, 3221225472),
        "budget_usd": ("20.00000000", "98.00000000"), "sessions_month": (800, None),
        "voice_seconds_month": (180000, None)}),
)
SCALE_LIMITS = {"active_users": 110, "storage_bytes": 10737418240, "sessions_month": None,
    "voice_seconds_month": None, "concurrent_jobs": 15, "budget_usd": "330.00000000"}


def update_plans(reverse=False):
    # Guard each default independently; never overwrite negotiated operator settings.
    for code, old_price, new_price, limits in CHANGES:
        if reverse:
            old_price, new_price = new_price, old_price
        op.execute(PLANS.update().where(PLANS.c.code == code, PLANS.c.currency == "VND",
            PLANS.c.price_minor == old_price).values(price_minor=new_price))
        for key, (previous, value) in limits.items():
            if reverse:
                previous, value = value, previous
            condition = "limits -> :key = 'null'::jsonb" if previous is None else (
                "(limits ->> :key)::numeric = CAST(:previous AS numeric)")
            op.execute(sa.text("""UPDATE service_plans SET limits =
                jsonb_set(limits, ARRAY[:key], CAST(:value AS jsonb), true)
                WHERE code = :code AND currency = 'VND' AND """ + condition).bindparams(
                    key=key, value=json.dumps(value), code=code,
                    **({"previous": previous} if previous is not None else {})))


def rate_defaults():
    units = ("input_tokens", "cached_tokens", "output_tokens")
    for service in ("customer", "grader", "fact_check", "scenario"):
        for provider, model, prices in (
            ("openai", "gpt-4.1-mini", ("0.00000040", "0.00000010", "0.00000160")),
            ("openai", "gpt-6-luna", ("0.00000010", "0.00000001", "0.00000050")),
            ("gemini", "gemini-2.5-flash", ("0.00000030", "0.00000003", "0.00000250")),
            ("gemini", "gemini-3.5-flash-lite", ("0.00000030", "0.00000003", "0.00000250")),
        ):
            for unit, price in zip(units, prices):
                legacy = None
                if provider == "openai" and model == "gpt-4.1-mini":
                    legacy = {"input_tokens": "0.00000015", "output_tokens": "0.00000060",
                              "cached_tokens": "0.000000075"}.get(unit)
                elif provider == "gemini":
                    legacy = {"input_tokens": "0.000000075", "output_tokens": "0.00000030",
                              "cached_tokens": "0.00000001875"}.get(unit)
                yield service, provider, model, unit, price, legacy
    yield "embedding", "openai", "text-embedding-3-small", "input_tokens", "0.00000002", None
    yield "stt", "elevenlabs", "scribe_v2", "seconds", "0.000061111111", "0.000111111111"
    yield "tts", "openai", "tts-1", "characters", "0.000015", None
    yield "tts", "gemini", "gemini-2.5-flash-preview-tts", "input_tokens", "0.00000050", None
    yield "tts", "gemini", "gemini-2.5-flash-preview-tts", "output_tokens", "0.000010", None


def rate_id(service, provider, model, unit):
    return uuid5(NAMESPACE_URL, f"dealmind:{revision}:{service}:{provider}:{model}:{unit}")


def upgrade():
    update_plans()
    op.execute(insert(PLANS).values(code="PLAN_SCALE", name="Gói Quy Mô Lớn", currency="VND",
        price_minor=29990000, limits=SCALE_LIMITS, is_active=True).on_conflict_do_nothing(
            index_elements=["code"]))
    connection = op.get_bind()
    for service, provider, model, unit, price, legacy in rate_defaults():
        latest = connection.scalar(sa.select(RATES.c.usd_per_unit).where(
            RATES.c.service == service, RATES.c.provider == provider,
            RATES.c.model == model, RATES.c.unit == unit).order_by(
                RATES.c.created_at.desc(), RATES.c.id.desc()).limit(1))
        if latest is None or legacy is not None and latest == Decimal(legacy):
            op.execute(insert(RATES).values(id=rate_id(service, provider, model, unit),
                service=service, provider=provider, model=model, unit=unit,
                usd_per_unit=Decimal(price), created_at=sa.func.clock_timestamp()).on_conflict_do_nothing(
                    index_elements=["id"]))


def downgrade():
    update_plans(reverse=True)
    # Usage stores its own rate snapshots; remove only rows owned by this migration.
    op.execute(RATES.delete().where(RATES.c.id.in_([rate_id(*row[:4]) for row in rate_defaults()])))
    op.execute(sa.text("""DELETE FROM service_plans p WHERE code = 'PLAN_SCALE'
        AND name = 'Gói Quy Mô Lớn' AND currency = 'VND' AND price_minor = 29990000
        AND is_active AND limits = CAST(:limits AS jsonb)
        AND NOT EXISTS (SELECT 1 FROM company_profiles WHERE plan_code = p.code)
        AND NOT EXISTS (SELECT 1 FROM tenant_subscriptions WHERE plan_code = p.code
            OR checkout_plan_code = p.code OR upgrade->>'plan_code' = p.code)""").bindparams(
                limits=json.dumps(SCALE_LIMITS)))
