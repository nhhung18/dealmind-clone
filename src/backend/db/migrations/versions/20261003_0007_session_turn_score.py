"""session turn score

Revision ID: 0004
Revises: 0003
Create Date: 2026-10-03 15:27:23.580544

Điểm từng câu trả lời của sale (`session_turns.score`, 0–100) để màn thẩm định tô màu
từng lượt. Autogenerate sinh cột; CHECK trên bảng đã có phải viết tay.
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0007'
down_revision: str | Sequence[str] | None = '0006'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column('session_turns', sa.Column('score', sa.SmallInteger(), nullable=True))
    op.create_check_constraint('session_turns_score_check', 'session_turns', 'score BETWEEN 0 AND 100')


def downgrade() -> None:
    op.drop_constraint('session_turns_score_check', 'session_turns', type_='check')
    op.drop_column('session_turns', 'score')
