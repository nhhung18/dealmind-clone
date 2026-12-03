"""document original path

Revision ID: 0008
Revises: 0007
Create Date: 2026-10-04 15:44:48.298628

Khoá object storage của file gốc lead tải lên (`documents.original_path`); tài liệu cũ và
tài liệu ingest bằng CLI để NULL. `source_path` vẫn là bản văn bản đã duyệt.
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0008'
down_revision: str | Sequence[str] | None = '0007'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column('documents', sa.Column('original_path', sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column('documents', 'original_path')
