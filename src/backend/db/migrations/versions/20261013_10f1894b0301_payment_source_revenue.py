"""payment_source_revenue

Revision ID: 10f1894b0301
Revises: d9a6f10b7c42
Create Date: 2026-10-13 18:19:49.894038

Đọc lại trước khi commit: autogenerate không thấy CHECK trên bảng đã có, trigger,
function, và có thể xếp sai thứ tự khi bảng mới tham chiếu bảng cũ vừa đổi.
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '10f1894b0301'
down_revision: str | Sequence[str] | None = 'd9a6f10b7c42'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column('platform_payments', sa.Column('source', sa.Text(), server_default='stripe_unknown', nullable=False))
    # Only audit-proven manual entries are classified without contacting Stripe.
    op.execute("""UPDATE platform_payments p SET source = 'manual' WHERE EXISTS (
        SELECT 1 FROM platform_audit a WHERE a.action = 'payment.record'
        AND a.target_id = p.id::text AND a.tenant_id = p.tenant_id)""")
    op.create_check_constraint('source', 'platform_payments',
        "source IN ('manual', 'stripe_live', 'stripe_test', 'stripe_unknown')")
    op.create_index('platform_payments_paid_on_idx', 'platform_payments', ['paid_on', 'created_at'])


def downgrade() -> None:
    op.drop_index('platform_payments_paid_on_idx', table_name='platform_payments')
    op.drop_constraint('source', 'platform_payments', type_='check')
    op.drop_column('platform_payments', 'source')
