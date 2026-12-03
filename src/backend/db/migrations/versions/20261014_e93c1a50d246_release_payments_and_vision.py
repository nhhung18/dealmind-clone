"""Keep payment reconciliation snapshots and per-turn vision results.

Revision ID: e93c1a50d246
Revises: 971b2a630df7
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "e93c1a50d246"
down_revision = "971b2a630df7"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("platform_payments", sa.Column("refunded_minor", sa.BigInteger(), nullable=False, server_default="0"))
    for name in ("provider_details", "adjustments"):
        op.add_column("platform_payments", sa.Column(name, postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'")))
    op.create_check_constraint("platform_payments_refund_amount_check", "platform_payments", "refunded_minor >= 0 AND refunded_minor <= amount_minor")
    op.add_column("session_turns", sa.Column("vision", postgresql.JSONB(), nullable=True))


def downgrade():
    op.drop_column("session_turns", "vision")
    op.drop_constraint("platform_payments_refund_amount_check", "platform_payments", type_="check")
    for name in ("adjustments", "provider_details", "refunded_minor"):
        op.drop_column("platform_payments", name)
