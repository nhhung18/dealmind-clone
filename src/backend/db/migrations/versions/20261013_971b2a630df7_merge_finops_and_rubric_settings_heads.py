"""Merge FinOps and rubric settings branches without changing data.

Revision ID: 971b2a630df7
Revises: c84f2e67a913, 4ecd8cf93fd3
"""

from collections.abc import Sequence

revision: str = '971b2a630df7'
down_revision: str | Sequence[str] | None = ('c84f2e67a913', '4ecd8cf93fd3')
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
