"""Platform admin, company owners and project membership."""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("tenants", sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.add_column("users", sa.Column("is_tenant_owner", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.create_check_constraint("tenant_owner_role", "users", "NOT is_tenant_owner OR role = 'lead'")
    op.create_table(
        "team_projects",
        sa.Column("tenant_id", sa.Text(), nullable=False),
        sa.Column("team_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("tenant_id", "team_id", "project_id"),
        sa.ForeignKeyConstraint(["tenant_id", "team_id"], ["teams.tenant_id", "teams.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tenant_id", "project_id"], ["projects.tenant_id", "projects.id"], ondelete="CASCADE"),
    )
    # Preserve access for companies and teams that existed before project assignment.
    op.execute("""INSERT INTO team_projects (tenant_id, team_id, project_id)
                  SELECT t.tenant_id, t.id, p.id FROM teams t JOIN projects p ON p.tenant_id = t.tenant_id
                  WHERE t.tenant_id = 'DEMO'""")
    op.execute("""UPDATE users SET is_tenant_owner = true
                  WHERE tenant_id = 'DEMO' AND email = 'lead@dealmind.vn' AND role = 'lead'""")


def downgrade():
    op.drop_table("team_projects")
    op.drop_constraint(op.f("users_tenant_owner_role_check"), "users", type_="check")
    op.drop_column("users", "is_tenant_owner")
    op.drop_column("tenants", "is_active")
