"""Loại sản phẩm theo dự án và hai loại tài liệu mới (thông số, bảo hành) cho tác tử phân loại tài liệu.

Một công ty có thể bán căn hộ ở dự án này, bán xe ở dự án khác. `projects.product_type` NULL nghĩa là tự nhận
từ tên dự án và tài liệu, nên dự án cũ giữ nguyên hành vi cho tới khi lead chọn.

Revision ID: d5f1a7c3e208
Revises: c2e8b4f6a913
"""
import sqlalchemy as sa
from alembic import op

revision = "d5f1a7c3e208"
down_revision = "c2e8b4f6a913"
branch_labels = None
depends_on = None

OLD_KINDS = "kind IN ('price_list', 'sales_policy', 'legal', 'loan_policy', 'reference', 'process', 'other')"
NEW_KINDS = ("kind IN ('price_list', 'sales_policy', 'legal', 'loan_policy', 'specs', 'warranty', 'reference', "
             "'process', 'other')")


def upgrade():
    op.add_column("projects", sa.Column("product_type", sa.Text(), nullable=True))
    op.create_check_constraint("projects_product_type_check", "projects",
                               "product_type IN ('real_estate', 'vehicle', 'general')")
    op.drop_constraint("documents_kind_check", "documents", type_="check")
    op.create_check_constraint("documents_kind_check", "documents", NEW_KINDS)


def downgrade():
    # Loại mới không có ở bản cũ: đưa về «Khác» để ràng buộc cũ áp lại được, không mất tài liệu
    op.execute("UPDATE documents SET kind = 'other' WHERE kind IN ('specs', 'warranty')")
    op.drop_constraint("documents_kind_check", "documents", type_="check")
    op.create_check_constraint("documents_kind_check", "documents", OLD_KINDS)
    op.drop_constraint("projects_product_type_check", "projects", type_="check")
    op.drop_column("projects", "product_type")
