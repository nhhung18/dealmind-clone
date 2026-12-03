"""merge showcase and rubric migrations

Revision ID: 170b8fd21216
Revises: b91f3c7d2e40, 7a14d9efeba6
Create Date: 2026-10-16 20:51:33.946906

Đọc lại trước khi commit: autogenerate không thấy CHECK trên bảng đã có, trigger,
function, và có thể xếp sai thứ tự khi bảng mới tham chiếu bảng cũ vừa đổi.
"""
from collections.abc import Sequence

revision: str = '170b8fd21216'
down_revision: str | Sequence[str] | None = ('b91f3c7d2e40', '7a14d9efeba6')
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
