"""company admin role

Tách quản trị nội bộ công ty (`company_admin`) khỏi quản trị hệ thống (`admin`) và bỏ
cờ `users.is_tenant_owner`. Lead từng là «người phụ trách» trở lại lead thường; quản
trị hệ thống cấp tài khoản `company_admin` cho từng công ty.
"""

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # PostgreSQL drops the dependent check too, including its legacy name tenant_owner_role.
    op.drop_column("users", "is_tenant_owner")
    op.drop_constraint(op.f("users_role_check"), "users", type_="check")
    op.create_check_constraint(op.f("users_role_check"), "users", "role IN ('trainee', 'lead', 'company_admin', 'admin')")


def downgrade() -> None:
    op.add_column("users", sa.Column("is_tenant_owner", sa.Boolean(), nullable=False, server_default=sa.false()))
    # Quản trị công ty trở về dạng cũ: lead có cờ người phụ trách.
    op.execute("UPDATE users SET role = 'lead', is_tenant_owner = true WHERE role = 'company_admin'")
    op.drop_constraint(op.f("users_role_check"), "users", type_="check")
    op.create_check_constraint(op.f("users_role_check"), "users", "role IN ('trainee', 'lead', 'admin')")
    op.create_check_constraint(op.f("users_tenant_owner_role_check"), "users", "NOT is_tenant_owner OR role = 'lead'")
