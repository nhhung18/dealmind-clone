"""Default retention for new companies; keep existing values, including unlimited.

Revision ID: f4b216c08a35
Revises: e93c1a50d246
"""
from alembic import op

revision = "f4b216c08a35"
down_revision = "e93c1a50d246"
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column("company_profiles", "audio_retention_days", server_default="30")
    op.alter_column("company_profiles", "data_retention_days", server_default="365")


def downgrade():
    op.alter_column("company_profiles", "audio_retention_days", server_default=None)
    op.alter_column("company_profiles", "data_retention_days", server_default=None)
