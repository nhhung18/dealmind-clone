"""increase paid plan voice quotas

Revision ID: fef2d0eeb852
Revises: 3bc46207151e
Create Date: 2026-10-12 21:59:33.511856

Đọc lại trước khi commit: autogenerate không thấy CHECK trên bảng đã có, trigger,
function, và có thể xếp sai thứ tự khi bảng mới tham chiếu bảng cũ vừa đổi.
"""
from collections.abc import Sequence

from alembic import op

revision: str = 'fef2d0eeb852'
down_revision: str | Sequence[str] | None = '3bc46207151e'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("""
        UPDATE service_plans
        SET limits = jsonb_set(limits, '{voice_seconds_month}',
            to_jsonb(CASE code WHEN 'PLAN_STANDARD' THEN 36000 ELSE 180000 END), true)
        WHERE code IN ('PLAN_STANDARD', 'PLAN_ENTERPRISE')
    """)


def downgrade() -> None:
    op.execute("""
        UPDATE service_plans
        SET limits = jsonb_set(limits, '{voice_seconds_month}',
            to_jsonb(CASE code WHEN 'PLAN_STANDARD' THEN 0 ELSE 3600 END), true)
        WHERE (code = 'PLAN_STANDARD' AND limits->>'voice_seconds_month' = '36000')
           OR (code = 'PLAN_ENTERPRISE' AND limits->>'voice_seconds_month' = '180000')
    """)
