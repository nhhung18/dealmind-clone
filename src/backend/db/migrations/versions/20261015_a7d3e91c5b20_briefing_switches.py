"""Lead bật/tắt tài liệu hỗ trợ (tờ phao) theo dự án của nhóm và ghi đè theo từng kịch bản.

Mặc định bật cho mọi dự án và mọi kịch bản kế thừa, nên dữ liệu cũ giữ nguyên hành vi.

Revision ID: a7d3e91c5b20
Revises: f4b216c08a35
"""
import sqlalchemy as sa
from alembic import op

revision = "a7d3e91c5b20"
down_revision = "f4b216c08a35"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("team_projects", sa.Column("briefing_enabled", sa.Boolean(), server_default=sa.true(), nullable=False))
    op.add_column("scenarios", sa.Column("briefing_mode", sa.Text(), server_default="inherit", nullable=False))
    op.create_check_constraint("scenarios_briefing_mode_check", "scenarios", "briefing_mode IN ('inherit', 'on', 'off')")


def downgrade():
    op.drop_constraint("scenarios_briefing_mode_check", "scenarios", type_="check")
    op.drop_column("scenarios", "briefing_mode")
    op.drop_column("team_projects", "briefing_enabled")
