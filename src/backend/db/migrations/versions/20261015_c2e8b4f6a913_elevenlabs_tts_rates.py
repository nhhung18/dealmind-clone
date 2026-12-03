"""Giá ElevenLabs Text to Speech để TTS chuyển sang ElevenLabs vẫn qua được kiểm soát ngân sách AI.

Nguồn (2026-10-15): elevenlabs.io/pricing/api — Flash/Turbo 0,04 USD và v3 0,08 USD cho 1.000 ký tự,
như nhau ở Pay as you go / Creator / Pro. Multilingual v2 không đọc tiếng Việt nên không thêm.

Revision ID: c2e8b4f6a913
Revises: a7d3e91c5b20
"""
from decimal import Decimal
from uuid import NAMESPACE_URL, uuid5

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import insert

revision = "c2e8b4f6a913"
down_revision = "a7d3e91c5b20"
branch_labels = None
depends_on = None

RATES = sa.table("service_rates", sa.column("id", sa.Uuid), sa.column("service"),
    sa.column("provider"), sa.column("model"), sa.column("unit"),
    sa.column("usd_per_unit", sa.Numeric(20, 12)), sa.column("created_at"))
ROWS = (
    ("tts", "elevenlabs", "eleven_flash_v2_5", "characters", "0.00004"),
    ("tts", "elevenlabs", "eleven_v3", "characters", "0.00008"),
)


def rate_id(service, provider, model, unit):
    return uuid5(NAMESPACE_URL, f"dealmind:{revision}:{service}:{provider}:{model}:{unit}")


def upgrade():
    for service, provider, model, unit, price in ROWS:
        op.execute(insert(RATES).values(id=rate_id(service, provider, model, unit), service=service,
            provider=provider, model=model, unit=unit, usd_per_unit=Decimal(price),
            created_at=sa.func.clock_timestamp()).on_conflict_do_nothing(index_elements=["id"]))


def downgrade():
    # Usage giữ ảnh chụp giá của chính nó; chỉ xoá dòng do migration này tạo.
    op.execute(RATES.delete().where(RATES.c.id.in_([rate_id(*row[:4]) for row in ROWS])))
