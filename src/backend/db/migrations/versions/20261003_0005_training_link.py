"""Pin assigned practice and preserve publication/read snapshots."""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("scenario_versions", sa.Column("artifact", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'")))
    op.add_column("assignments", sa.Column("scenario_version_id", sa.Uuid(), nullable=True))
    op.execute("UPDATE assignments a SET scenario_version_id=s.live_version_id FROM scenarios s WHERE s.id=a.scenario_id AND s.tenant_id=a.tenant_id")
    op.create_foreign_key("assignments_tenant_id_scenario_id_scenario_version_id_fkey", "assignments", "scenario_versions",
                          ["tenant_id", "scenario_id", "scenario_version_id"], ["tenant_id", "scenario_id", "id"])
    op.add_column("document_reads", sa.Column("read_version", sa.Text(), nullable=False, server_default=""))
    op.execute("UPDATE document_reads r SET read_version=d.version FROM documents d WHERE d.tenant_id=r.tenant_id AND d.project_id=r.project_id AND d.id=r.document_id")
    op.execute("""
        CREATE FUNCTION preserve_published_source() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF OLD.status <> 'draft' AND
               (NEW.artifact IS DISTINCT FROM OLD.artifact OR
                NEW.source_documents IS DISTINCT FROM OLD.source_documents OR
                NEW.root_node_key IS DISTINCT FROM OLD.root_node_key) THEN
                RAISE EXCEPTION 'published scenario source snapshot cannot change';
            END IF;
            RETURN NEW;
        END $$;
        CREATE TRIGGER scenario_versions_preserve_source BEFORE UPDATE ON scenario_versions
            FOR EACH ROW EXECUTE FUNCTION preserve_published_source();
    """)


def downgrade():
    op.execute("DROP TRIGGER scenario_versions_preserve_source ON scenario_versions; DROP FUNCTION preserve_published_source();")
    op.drop_column("document_reads", "read_version")
    op.drop_constraint("assignments_tenant_id_scenario_id_scenario_version_id_fkey", "assignments", type_="foreignkey")
    op.drop_column("assignments", "scenario_version_id")
    op.drop_column("scenario_versions", "artifact")
