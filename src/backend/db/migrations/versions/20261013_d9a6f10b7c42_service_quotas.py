"""Restore individual service allowances; retain prices and internal cost guard.

Revision ID: d9a6f10b7c42
Revises: b470c91a820e
"""
import json

import sqlalchemy as sa
from alembic import op

revision = "d9a6f10b7c42"
down_revision = "b470c91a820e"
branch_labels = None
depends_on = None

# Product allowances, not measured customer averages. Scenario requests include
# extract/build; automatic repairs inside one build do not consume another request.
QUOTAS = {
    "PLAN_FREE": {"tts_characters_month": 0, "scenario_runs_month": 4, "ingestion_tokens_month": 50000},
    "PLAN_STANDARD": {"sessions_month": 250, "voice_seconds_month": 36000,
        "tts_characters_month": 500000, "scenario_runs_month": 20, "ingestion_tokens_month": 250000},
    "PLAN_ENTERPRISE": {"sessions_month": 800, "voice_seconds_month": 180000,
        "tts_characters_month": 1500000, "scenario_runs_month": 60, "ingestion_tokens_month": 1000000},
    "PLAN_SCALE": {"sessions_month": 2500, "voice_seconds_month": 300000,
        "tts_characters_month": 5000000, "scenario_runs_month": 200, "ingestion_tokens_month": 4000000},
}


def upgrade():
    for code, quotas in QUOTAS.items():
        for key, value in quotas.items():
            # Preserve explicit finite overrides or a deliberate unlimited new service.
            old = "limits -> :key = 'null'::jsonb" if key in ("sessions_month", "voice_seconds_month") else "NOT (limits ? :key)"
            op.execute(sa.text("""UPDATE service_plans SET limits =
                jsonb_set(limits, ARRAY[:key], CAST(:value AS jsonb), true)
                WHERE code = :code AND currency = 'VND' AND """ + old).bindparams(
                    key=key, value=json.dumps(value), code=code))


def downgrade():
    for code, quotas in QUOTAS.items():
        for key, value in quotas.items():
            expression = "jsonb_set(limits, ARRAY[:key], 'null'::jsonb)" if key in (
                "sessions_month", "voice_seconds_month") else "limits - :key"
            op.execute(sa.text("UPDATE service_plans SET limits = " + expression + """
                WHERE code = :code AND currency = 'VND'
                AND limits -> :key = CAST(:value AS jsonb)""").bindparams(
                    code=code, key=key, value=json.dumps(value)))
