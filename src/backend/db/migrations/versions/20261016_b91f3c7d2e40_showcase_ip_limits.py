"""Tài khoản test cho showcase và IP người gọi trên usage_events để giới hạn token theo IP.

Dữ liệu cũ: mọi tài khoản không phải tài khoản test; lượt usage cũ không có IP (không tính vào hạn mức IP).

Revision ID: b91f3c7d2e40
Revises: d5f1a7c3e208
"""
import sqlalchemy as sa
from alembic import op

revision = "b91f3c7d2e40"
down_revision = "d5f1a7c3e208"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column("is_test_account", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column("usage_events", sa.Column("client_ip", sa.Text(), nullable=True))
    op.create_index("usage_events_client_ip_idx", "usage_events", ["client_ip", "created_at"])


def downgrade():
    op.drop_index("usage_events_client_ip_idx", table_name="usage_events")
    op.drop_column("usage_events", "client_ip")
    op.drop_column("users", "is_test_account")
