"""app schema: sinh từ model (backend.db.models) bằng autogenerate

Phần viết tay: sửa bảng RAG trước, CHECK trên bảng cũ, khoá ngoại vòng, trigger nghiệp vụ.

Revision ID: 0002
Revises: 0001
Create Date: 2026-09-30 01:00:50.338326

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '0002'
down_revision: str | Sequence[str] | None = '0001'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BUSINESS_RULES_SQL = """
-- Cây đã duyệt (hoặc đã nghỉ) là bất biến: phiên luyện cũ luôn chấm theo đúng cây lúc đó.
CREATE FUNCTION forbid_change_to_frozen_tree() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    v uuid;
BEGIN
    IF TG_OP = 'DELETE' THEN v := OLD.version_id; ELSE v := NEW.version_id; END IF;
    IF EXISTS (SELECT 1 FROM scenario_versions WHERE id = v AND status <> 'draft') THEN
        RAISE EXCEPTION 'scenario version % is no longer a draft; its tree cannot change', v;
    END IF;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER scenario_claims_frozen BEFORE INSERT OR UPDATE OR DELETE ON scenario_claims
    FOR EACH ROW EXECUTE FUNCTION forbid_change_to_frozen_tree();
CREATE TRIGGER tree_nodes_frozen BEFORE INSERT OR UPDATE OR DELETE ON tree_nodes
    FOR EACH ROW EXECUTE FUNCTION forbid_change_to_frozen_tree();
CREATE TRIGGER node_claims_frozen BEFORE INSERT OR UPDATE OR DELETE ON node_claims
    FOR EACH ROW EXECUTE FUNCTION forbid_change_to_frozen_tree();
CREATE TRIGGER tree_edges_frozen BEFORE INSERT OR UPDATE OR DELETE ON tree_edges
    FOR EACH ROW EXECUTE FUNCTION forbid_change_to_frozen_tree();

-- Đã duyệt thì không quay về nháp.
CREATE FUNCTION forbid_unapprove() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.status <> 'draft' AND NEW.status = 'draft' THEN
        RAISE EXCEPTION 'scenario version % cannot return to draft', OLD.id;
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER scenario_versions_no_unapprove BEFORE UPDATE OF status ON scenario_versions
    FOR EACH ROW EXECUTE FUNCTION forbid_unapprove();

-- Sale chỉ luyện được cây đã duyệt.
CREATE FUNCTION require_approved_version() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM scenario_versions
                   WHERE id = NEW.scenario_version_id AND status = 'approved') THEN
        RAISE EXCEPTION 'scenario version % is not approved for practice', NEW.scenario_version_id;
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER practice_sessions_need_approved BEFORE INSERT ON practice_sessions
    FOR EACH ROW EXECUTE FUNCTION require_approved_version();
"""

DROP_BUSINESS_RULES_SQL = """
DROP TRIGGER practice_sessions_need_approved ON practice_sessions;
DROP TRIGGER scenario_versions_no_unapprove ON scenario_versions;
DROP TRIGGER tree_edges_frozen ON tree_edges;
DROP TRIGGER node_claims_frozen ON node_claims;
DROP TRIGGER tree_nodes_frozen ON tree_nodes;
DROP TRIGGER scenario_claims_frozen ON scenario_claims;
DROP FUNCTION require_approved_version();
DROP FUNCTION forbid_unapprove();
DROP FUNCTION forbid_change_to_frozen_tree();
"""


def upgrade() -> None:
    """Upgrade schema."""
    # --- 1. Mở rộng bảng RAG có sẵn (phải chạy trước: bảng mới tham chiếu doc_chunks(tenant_id, id)).
    op.create_unique_constraint(op.f('doc_chunks_tenant_id_id_key'), 'doc_chunks', ['tenant_id', 'id'])
    op.add_column('documents', sa.Column('kind', sa.Text(), server_default='other', nullable=False))
    op.add_column('documents', sa.Column('index_status', sa.Text(), server_default='ready', nullable=False))
    op.add_column('documents', sa.Column('index_error', sa.Text(), nullable=True))
    op.add_column('documents', sa.Column('must_read', sa.Boolean(), server_default=sa.text('false'), nullable=False))
    op.add_column('documents', sa.Column('read_minutes', sa.SmallInteger(), nullable=True))
    op.add_column('documents', sa.Column('summary', sa.Text(), nullable=True))
    op.add_column('documents', sa.Column('uploaded_by', sa.Uuid(), nullable=True))
    op.add_column('documents', sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False))
    op.add_column('projects', sa.Column('status', sa.Text(), server_default='prep', nullable=False))
    op.add_column('projects', sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False))
    # Autogenerate không sinh CHECK cho bảng đã tồn tại — viết tay.
    op.create_check_constraint("projects_status_check", "projects", "status IN ('prep', 'selling', 'closed')")
    op.create_check_constraint(
        "documents_kind_check", "documents",
        "kind IN ('price_list', 'sales_policy', 'legal', 'loan_policy', 'reference', 'process', 'other')",
    )
    op.create_check_constraint(
        "documents_index_status_check", "documents", "index_status IN ('processing', 'ready', 'error')"
    )
    op.create_check_constraint("documents_read_minutes_check", "documents", "read_minutes > 0")

    # --- 2. Bảng mới (autogenerate).
    op.create_table('users',
    sa.Column('tenant_id', sa.Text(), nullable=False),
    sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('email', sa.Text(), nullable=False),
    sa.Column('full_name', sa.Text(), nullable=False),
    sa.Column('role', sa.Text(), nullable=False),
    sa.Column('team_id', sa.Uuid(), nullable=True),
    sa.Column('password_hash', sa.Text(), nullable=True),
    sa.Column('hired_on', sa.Date(), nullable=True),
    sa.Column('is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    sa.Column('last_login_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("email = lower(email) AND position('@' IN email) > 1", name=op.f('users_email_check')),
    sa.CheckConstraint("role IN ('trainee', 'lead', 'admin')", name=op.f('users_role_check')),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], name=op.f('users_tenant_id_fkey')),
    sa.PrimaryKeyConstraint('id', name=op.f('users_pkey')),
    sa.UniqueConstraint('email', name=op.f('users_email_key')),
    sa.UniqueConstraint('tenant_id', 'id', name=op.f('users_tenant_id_id_key'))
    )
    op.create_index('users_team_idx', 'users', ['tenant_id', 'team_id'], unique=False)
    op.create_table('audit_log',
    sa.Column('tenant_id', sa.Text(), nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('actor_id', sa.Uuid(), nullable=True),
    sa.Column('kind', sa.Text(), nullable=False),
    sa.Column('target_type', sa.Text(), nullable=False),
    sa.Column('target_id', sa.Text(), nullable=False),
    sa.Column('detail', sa.Text(), nullable=False),
    sa.Column('data', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'"), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("kind IN ('score', 'doc', 'user', 'config', 'appeal', 'scenario')", name=op.f('audit_log_kind_check')),
    sa.ForeignKeyConstraint(['tenant_id', 'actor_id'], ['users.tenant_id', 'users.id'], name=op.f('audit_log_tenant_id_actor_id_fkey')),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], name=op.f('audit_log_tenant_id_fkey')),
    sa.PrimaryKeyConstraint('id', name=op.f('audit_log_pkey'))
    )
    op.create_index('audit_log_recent_idx', 'audit_log', ['tenant_id', sa.literal_column('created_at DESC')], unique=False)
    op.create_table('certifications',
    sa.Column('tenant_id', sa.Text(), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('project_id', sa.Text(), nullable=False),
    sa.Column('certified_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('certified_by', sa.Uuid(), nullable=True),
    sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['tenant_id', 'certified_by'], ['users.tenant_id', 'users.id'], name=op.f('certifications_tenant_id_certified_by_fkey')),
    sa.ForeignKeyConstraint(['tenant_id', 'project_id'], ['projects.tenant_id', 'projects.id'], name=op.f('certifications_tenant_id_project_id_fkey')),
    sa.ForeignKeyConstraint(['tenant_id', 'user_id'], ['users.tenant_id', 'users.id'], name=op.f('certifications_tenant_id_user_id_fkey'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('user_id', 'project_id', name=op.f('certifications_pkey'))
    )
    op.create_table('customer_personas',
    sa.Column('tenant_id', sa.Text(), nullable=False),
    sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('project_id', sa.Text(), nullable=True),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('description', sa.Text(), nullable=False),
    sa.Column('difficulty', sa.SmallInteger(), nullable=False),
    sa.Column('traits', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'"), nullable=False),
    sa.Column('hidden_goal', sa.Text(), nullable=True),
    sa.Column('is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('difficulty BETWEEN 1 AND 3', name=op.f('customer_personas_difficulty_check')),
    sa.ForeignKeyConstraint(['tenant_id', 'created_by'], ['users.tenant_id', 'users.id'], name=op.f('customer_personas_tenant_id_created_by_fkey')),
    sa.ForeignKeyConstraint(['tenant_id', 'project_id'], ['projects.tenant_id', 'projects.id'], name=op.f('customer_personas_tenant_id_project_id_fkey')),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], name=op.f('customer_personas_tenant_id_fkey')),
    sa.PrimaryKeyConstraint('id', name=op.f('customer_personas_pkey')),
    sa.UniqueConstraint('tenant_id', 'id', name=op.f('customer_personas_tenant_id_id_key'))
    )
    op.create_table('rubric_versions',
    sa.Column('tenant_id', sa.Text(), nullable=False),
    sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('pass_mark', sa.SmallInteger(), server_default='65', nullable=False),
    sa.Column('penalties', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'"), nullable=False),
    sa.Column('is_active', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('pass_mark BETWEEN 0 AND 100', name=op.f('rubric_versions_pass_mark_check')),
    sa.CheckConstraint('version > 0', name=op.f('rubric_versions_version_check')),
    sa.ForeignKeyConstraint(['tenant_id', 'created_by'], ['users.tenant_id', 'users.id'], name=op.f('rubric_versions_tenant_id_created_by_fkey')),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], name=op.f('rubric_versions_tenant_id_fkey')),
    sa.PrimaryKeyConstraint('id', name=op.f('rubric_versions_pkey')),
    sa.UniqueConstraint('tenant_id', 'id', name=op.f('rubric_versions_tenant_id_id_key')),
    sa.UniqueConstraint('tenant_id', 'version', name=op.f('rubric_versions_tenant_id_version_key'))
    )
    op.create_index('rubric_versions_one_active', 'rubric_versions', ['tenant_id'], unique=True, postgresql_where=sa.text('is_active'))
    op.create_table('teams',
    sa.Column('tenant_id', sa.Text(), nullable=False),
    sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('lead_id', sa.Uuid(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['tenant_id', 'lead_id'], ['users.tenant_id', 'users.id'], name=op.f('teams_tenant_id_lead_id_fkey')),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], name=op.f('teams_tenant_id_fkey')),
    sa.PrimaryKeyConstraint('id', name=op.f('teams_pkey')),
    sa.UniqueConstraint('tenant_id', 'id', name=op.f('teams_tenant_id_id_key')),
    sa.UniqueConstraint('tenant_id', 'name', name=op.f('teams_tenant_id_name_key'))
    )
    op.create_table('tenant_settings',
    sa.Column('tenant_id', sa.Text(), nullable=False),
    sa.Column('max_session_minutes', sa.SmallInteger(), server_default='20', nullable=False),
    sa.Column('max_sessions_per_day', sa.SmallInteger(), server_default='6', nullable=False),
    sa.Column('max_turns_per_session', sa.SmallInteger(), server_default='40', nullable=False),
    sa.Column('review_margin', sa.SmallInteger(), server_default='7', nullable=False),
    sa.Column('review_sample_pct', sa.SmallInteger(), server_default='10', nullable=False),
    sa.Column('review_due_days', sa.SmallInteger(), server_default='7', nullable=False),
    sa.Column('factcheck_sensitivity', sa.Text(), server_default='medium', nullable=False),
    sa.Column('block_without_required_docs', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('min_citations_per_comment', sa.SmallInteger(), server_default='1', nullable=False),
    sa.Column('updated_by', sa.Uuid(), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("factcheck_sensitivity IN ('low', 'medium', 'high')", name=op.f('tenant_settings_factcheck_sensitivity_check')),
    sa.CheckConstraint('max_session_minutes > 0', name=op.f('tenant_settings_max_session_minutes_check')),
    sa.CheckConstraint('max_sessions_per_day > 0', name=op.f('tenant_settings_max_sessions_per_day_check')),
    sa.CheckConstraint('max_turns_per_session > 0', name=op.f('tenant_settings_max_turns_per_session_check')),
    sa.CheckConstraint('min_citations_per_comment >= 0', name=op.f('tenant_settings_min_citations_per_comment_check')),
    sa.CheckConstraint('review_due_days > 0', name=op.f('tenant_settings_review_due_days_check')),
    sa.CheckConstraint('review_margin BETWEEN 0 AND 50', name=op.f('tenant_settings_review_margin_check')),
    sa.CheckConstraint('review_sample_pct BETWEEN 0 AND 100', name=op.f('tenant_settings_review_sample_pct_check')),
    sa.ForeignKeyConstraint(['tenant_id', 'updated_by'], ['users.tenant_id', 'users.id'], name=op.f('tenant_settings_tenant_id_updated_by_fkey')),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], name=op.f('tenant_settings_tenant_id_fkey')),
    sa.PrimaryKeyConstraint('tenant_id', name=op.f('tenant_settings_pkey'))
    )
    op.create_table('document_reads',
    sa.Column('tenant_id', sa.Text(), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('project_id', sa.Text(), nullable=False),
    sa.Column('document_id', sa.Text(), nullable=False),
    sa.Column('read_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['tenant_id', 'project_id', 'document_id'], ['documents.tenant_id', 'documents.project_id', 'documents.id'], name=op.f('document_reads_tenant_id_project_id_document_id_fkey'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['tenant_id', 'user_id'], ['users.tenant_id', 'users.id'], name=op.f('document_reads_tenant_id_user_id_fkey'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('user_id', 'project_id', 'document_id', name=op.f('document_reads_pkey'))
    )
    op.create_table('rubric_axes',
    sa.Column('tenant_id', sa.Text(), nullable=False),
    sa.Column('rubric_id', sa.Uuid(), nullable=False),
    sa.Column('axis_key', sa.Text(), nullable=False),
    sa.Column('label', sa.Text(), nullable=False),
    sa.Column('weight', sa.SmallInteger(), nullable=False),
    sa.Column('description', sa.Text(), nullable=False),
    sa.Column('bands', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'"), nullable=False),
    sa.CheckConstraint("axis_key IN ('need', 'objection', 'close', 'attitude')", name=op.f('rubric_axes_axis_key_check')),
    sa.CheckConstraint('weight BETWEEN 0 AND 100', name=op.f('rubric_axes_weight_check')),
    sa.ForeignKeyConstraint(['tenant_id', 'rubric_id'], ['rubric_versions.tenant_id', 'rubric_versions.id'], name=op.f('rubric_axes_tenant_id_rubric_id_fkey'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('rubric_id', 'axis_key', name=op.f('rubric_axes_pkey'))
    )
    op.create_table('scenarios',
    sa.Column('tenant_id', sa.Text(), nullable=False),
    sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('project_id', sa.Text(), nullable=False),
    sa.Column('team_id', sa.Uuid(), nullable=True),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('live_version_id', sa.Uuid(), nullable=True),
    sa.Column('created_by', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('archived_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['tenant_id', 'created_by'], ['users.tenant_id', 'users.id'], name=op.f('scenarios_tenant_id_created_by_fkey')),
    sa.ForeignKeyConstraint(['tenant_id', 'project_id'], ['projects.tenant_id', 'projects.id'], name=op.f('scenarios_tenant_id_project_id_fkey')),
    sa.ForeignKeyConstraint(['tenant_id', 'team_id'], ['teams.tenant_id', 'teams.id'], name=op.f('scenarios_tenant_id_team_id_fkey')),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], name=op.f('scenarios_tenant_id_fkey')),
    sa.PrimaryKeyConstraint('id', name=op.f('scenarios_pkey')),
    sa.UniqueConstraint('tenant_id', 'id', name=op.f('scenarios_tenant_id_id_key'))
    )
    op.create_index('scenarios_project_idx', 'scenarios', ['tenant_id', 'project_id'], unique=False, postgresql_where=sa.text('archived_at IS NULL'))
    op.create_table('assignments',
    sa.Column('tenant_id', sa.Text(), nullable=False),
    sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('trainee_id', sa.Uuid(), nullable=False),
    sa.Column('scenario_id', sa.Uuid(), nullable=False),
    sa.Column('assigned_by', sa.Uuid(), nullable=False),
    sa.Column('reason', sa.Text(), nullable=False),
    sa.Column('target_sessions', sa.SmallInteger(), nullable=False),
    sa.Column('due_on', sa.Date(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('closed_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint('target_sessions > 0', name=op.f('assignments_target_sessions_check')),
    sa.ForeignKeyConstraint(['tenant_id', 'assigned_by'], ['users.tenant_id', 'users.id'], name=op.f('assignments_tenant_id_assigned_by_fkey')),
    sa.ForeignKeyConstraint(['tenant_id', 'scenario_id'], ['scenarios.tenant_id', 'scenarios.id'], name=op.f('assignments_tenant_id_scenario_id_fkey')),
    sa.ForeignKeyConstraint(['tenant_id', 'trainee_id'], ['users.tenant_id', 'users.id'], name=op.f('assignments_tenant_id_trainee_id_fkey')),
    sa.PrimaryKeyConstraint('id', name=op.f('assignments_pkey')),
    sa.UniqueConstraint('tenant_id', 'id', name=op.f('assignments_tenant_id_id_key'))
    )
    op.create_index('assignments_trainee_idx', 'assignments', ['tenant_id', 'trainee_id'], unique=False, postgresql_where=sa.text('closed_at IS NULL'))
    op.create_table('scenario_versions',
    sa.Column('tenant_id', sa.Text(), nullable=False),
    sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('scenario_id', sa.Uuid(), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('status', sa.Text(), server_default='draft', nullable=False),
    sa.Column('source_documents', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'"), nullable=False),
    sa.Column('root_node_key', sa.Text(), nullable=True),
    sa.Column('built_by', sa.Uuid(), nullable=False),
    sa.Column('built_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('gate_passed', sa.Boolean(), nullable=True),
    sa.Column('approved_by', sa.Uuid(), nullable=True),
    sa.Column('approved_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('approval_note', sa.Text(), nullable=True),
    sa.CheckConstraint("status = 'draft' OR (approved_by IS NOT NULL AND approved_at IS NOT NULL AND gate_passed IS NOT NULL AND (gate_passed OR length(btrim(coalesce(approval_note, ''))) > 0))", name=op.f('scenario_versions_approval_check')),
    sa.CheckConstraint("status IN ('draft', 'approved', 'retired')", name=op.f('scenario_versions_status_check')),
    sa.CheckConstraint('version > 0', name=op.f('scenario_versions_version_check')),
    sa.ForeignKeyConstraint(['tenant_id', 'approved_by'], ['users.tenant_id', 'users.id'], name=op.f('scenario_versions_tenant_id_approved_by_fkey')),
    sa.ForeignKeyConstraint(['tenant_id', 'built_by'], ['users.tenant_id', 'users.id'], name=op.f('scenario_versions_tenant_id_built_by_fkey')),
    sa.ForeignKeyConstraint(['tenant_id', 'scenario_id'], ['scenarios.tenant_id', 'scenarios.id'], name=op.f('scenario_versions_tenant_id_scenario_id_fkey'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('scenario_versions_pkey')),
    sa.UniqueConstraint('scenario_id', 'version', name=op.f('scenario_versions_scenario_id_version_key')),
    sa.UniqueConstraint('tenant_id', 'id', name=op.f('scenario_versions_tenant_id_id_key')),
    sa.UniqueConstraint('tenant_id', 'scenario_id', 'id', name=op.f('scenario_versions_tenant_id_scenario_id_id_key'))
    )
    op.create_table('training_stages',
    sa.Column('tenant_id', sa.Text(), nullable=False),
    sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('position', sa.SmallInteger(), nullable=False),
    sa.Column('code', sa.Text(), nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('goal', sa.Text(), nullable=False),
    sa.Column('practice_scenario_id', sa.Uuid(), nullable=True),
    sa.Column('required_sessions', sa.SmallInteger(), nullable=False),
    sa.Column('min_score', sa.SmallInteger(), nullable=False),
    sa.CheckConstraint('min_score BETWEEN 0 AND 100', name=op.f('training_stages_min_score_check')),
    sa.CheckConstraint('required_sessions > 0', name=op.f('training_stages_required_sessions_check')),
    sa.ForeignKeyConstraint(['tenant_id', 'practice_scenario_id'], ['scenarios.tenant_id', 'scenarios.id'], name=op.f('training_stages_tenant_id_practice_scenario_id_fkey')),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], name=op.f('training_stages_tenant_id_fkey')),
    sa.PrimaryKeyConstraint('id', name=op.f('training_stages_pkey')),
    sa.UniqueConstraint('tenant_id', 'code', name=op.f('training_stages_tenant_id_code_key')),
    sa.UniqueConstraint('tenant_id', 'id', name=op.f('training_stages_tenant_id_id_key')),
    sa.UniqueConstraint('tenant_id', 'position', name=op.f('training_stages_tenant_id_position_key'))
    )
    op.create_table('gate_reports',
    sa.Column('tenant_id', sa.Text(), nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('version_id', sa.Uuid(), nullable=False),
    sa.Column('passed', sa.Boolean(), nullable=False),
    sa.Column('verdict', sa.Text(), nullable=False),
    sa.Column('counts', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('metrics', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('findings', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('evaluated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['tenant_id', 'version_id'], ['scenario_versions.tenant_id', 'scenario_versions.id'], name=op.f('gate_reports_tenant_id_version_id_fkey'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('gate_reports_pkey'))
    )
    op.create_index('gate_reports_version_idx', 'gate_reports', ['version_id', sa.literal_column('evaluated_at DESC')], unique=False)
    op.create_table('scenario_claims',
    sa.Column('tenant_id', sa.Text(), nullable=False),
    sa.Column('version_id', sa.Uuid(), nullable=False),
    sa.Column('claim_key', sa.Text(), nullable=False),
    sa.Column('category', sa.Text(), nullable=False),
    sa.Column('text', sa.Text(), nullable=False),
    sa.Column('source_span', sa.Text(), nullable=False),
    sa.Column('project_id', sa.Text(), nullable=False),
    sa.Column('document_id', sa.Text(), nullable=False),
    sa.Column('document_version', sa.Text(), nullable=False),
    sa.Column('chunk_id', sa.BigInteger(), nullable=True),
    sa.Column('is_forbidden_to_promise', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('rejected_reason', sa.Text(), nullable=True),
    sa.CheckConstraint("claim_key ~ '^C[0-9]{3,}$'", name=op.f('scenario_claims_claim_key_check')),
    sa.ForeignKeyConstraint(['tenant_id', 'chunk_id'], ['doc_chunks.tenant_id', 'doc_chunks.id'], name=op.f('scenario_claims_tenant_id_chunk_id_fkey'), ondelete='SET NULL (chunk_id)'),
    sa.ForeignKeyConstraint(['tenant_id', 'project_id', 'document_id'], ['documents.tenant_id', 'documents.project_id', 'documents.id'], name=op.f('scenario_claims_tenant_id_project_id_document_id_fkey')),
    sa.ForeignKeyConstraint(['tenant_id', 'version_id'], ['scenario_versions.tenant_id', 'scenario_versions.id'], name=op.f('scenario_claims_tenant_id_version_id_fkey'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('version_id', 'claim_key', name=op.f('scenario_claims_pkey'))
    )
    op.create_table('stage_lessons',
    sa.Column('tenant_id', sa.Text(), nullable=False),
    sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('stage_id', sa.Uuid(), nullable=False),
    sa.Column('position', sa.SmallInteger(), nullable=False),
    sa.Column('title', sa.Text(), nullable=False),
    sa.Column('project_id', sa.Text(), nullable=True),
    sa.Column('document_id', sa.Text(), nullable=True),
    sa.ForeignKeyConstraint(['tenant_id', 'project_id', 'document_id'], ['documents.tenant_id', 'documents.project_id', 'documents.id'], name=op.f('stage_lessons_tenant_id_project_id_document_id_fkey')),
    sa.ForeignKeyConstraint(['tenant_id', 'stage_id'], ['training_stages.tenant_id', 'training_stages.id'], name=op.f('stage_lessons_tenant_id_stage_id_fkey'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('stage_lessons_pkey')),
    sa.UniqueConstraint('stage_id', 'position', name=op.f('stage_lessons_stage_id_position_key')),
    sa.UniqueConstraint('tenant_id', 'id', name=op.f('stage_lessons_tenant_id_id_key'))
    )
    op.create_table('tree_nodes',
    sa.Column('tenant_id', sa.Text(), nullable=False),
    sa.Column('version_id', sa.Uuid(), nullable=False),
    sa.Column('node_key', sa.Text(), nullable=False),
    sa.Column('kind', sa.Text(), nullable=False),
    sa.Column('title', sa.Text(), nullable=False),
    sa.Column('template', sa.Text(), nullable=False),
    sa.Column('tone_label', sa.Text(), nullable=False),
    sa.Column('tone_level', sa.SmallInteger(), nullable=False),
    sa.Column('topic', sa.Text(), nullable=True),
    sa.Column('guardrails', postgresql.ARRAY(sa.Text()), server_default=sa.text("'{}'"), nullable=False),
    sa.Column('is_terminal', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.CheckConstraint("kind IN ('root', 'probe', 'answer', 'acknowledge', 'reframe', 'close', 'handoff', 'refuse')", name=op.f('tree_nodes_kind_check')),
    sa.CheckConstraint('tone_level BETWEEN 1 AND 3', name=op.f('tree_nodes_tone_level_check')),
    sa.ForeignKeyConstraint(['tenant_id', 'version_id'], ['scenario_versions.tenant_id', 'scenario_versions.id'], name=op.f('tree_nodes_tenant_id_version_id_fkey'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('version_id', 'node_key', name=op.f('tree_nodes_pkey'))
    )
    op.create_table('lesson_completions',
    sa.Column('tenant_id', sa.Text(), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('lesson_id', sa.Uuid(), nullable=False),
    sa.Column('completed_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['tenant_id', 'lesson_id'], ['stage_lessons.tenant_id', 'stage_lessons.id'], name=op.f('lesson_completions_tenant_id_lesson_id_fkey'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['tenant_id', 'user_id'], ['users.tenant_id', 'users.id'], name=op.f('lesson_completions_tenant_id_user_id_fkey'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('user_id', 'lesson_id', name=op.f('lesson_completions_pkey'))
    )
    op.create_table('node_claims',
    sa.Column('tenant_id', sa.Text(), nullable=False),
    sa.Column('version_id', sa.Uuid(), nullable=False),
    sa.Column('node_key', sa.Text(), nullable=False),
    sa.Column('claim_key', sa.Text(), nullable=False),
    sa.ForeignKeyConstraint(['tenant_id', 'version_id'], ['scenario_versions.tenant_id', 'scenario_versions.id'], name=op.f('node_claims_tenant_id_version_id_fkey'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['version_id', 'claim_key'], ['scenario_claims.version_id', 'scenario_claims.claim_key'], name=op.f('node_claims_version_id_claim_key_fkey'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['version_id', 'node_key'], ['tree_nodes.version_id', 'tree_nodes.node_key'], name=op.f('node_claims_version_id_node_key_fkey'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('version_id', 'node_key', 'claim_key', name=op.f('node_claims_pkey'))
    )
    op.create_table('practice_sessions',
    sa.Column('tenant_id', sa.Text(), nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('trainee_id', sa.Uuid(), nullable=False),
    sa.Column('scenario_version_id', sa.Uuid(), nullable=False),
    sa.Column('persona_id', sa.Uuid(), nullable=True),
    sa.Column('persona', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('channel', sa.Text(), nullable=False),
    sa.Column('mode', sa.Text(), server_default='solo', nullable=False),
    sa.Column('assignment_id', sa.Uuid(), nullable=True),
    sa.Column('status', sa.Text(), server_default='in_progress', nullable=False),
    sa.Column('current_node_key', sa.Text(), nullable=True),
    sa.Column('end_node_key', sa.Text(), nullable=True),
    sa.Column('settings', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'"), nullable=False),
    sa.Column('started_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('ended_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("(status = 'in_progress') = (ended_at IS NULL)", name=op.f('practice_sessions_ended_check')),
    sa.CheckConstraint("channel IN ('chat', 'voice')", name=op.f('practice_sessions_channel_check')),
    sa.CheckConstraint("mode IN ('guided', 'solo')", name=op.f('practice_sessions_mode_check')),
    sa.CheckConstraint("status IN ('in_progress', 'completed', 'abandoned', 'expired')", name=op.f('practice_sessions_status_check')),
    sa.ForeignKeyConstraint(['scenario_version_id', 'current_node_key'], ['tree_nodes.version_id', 'tree_nodes.node_key'], name=op.f('practice_sessions_scenario_version_id_current_node_key_fkey')),
    sa.ForeignKeyConstraint(['scenario_version_id', 'end_node_key'], ['tree_nodes.version_id', 'tree_nodes.node_key'], name=op.f('practice_sessions_scenario_version_id_end_node_key_fkey')),
    sa.ForeignKeyConstraint(['tenant_id', 'assignment_id'], ['assignments.tenant_id', 'assignments.id'], name=op.f('practice_sessions_tenant_id_assignment_id_fkey')),
    sa.ForeignKeyConstraint(['tenant_id', 'persona_id'], ['customer_personas.tenant_id', 'customer_personas.id'], name=op.f('practice_sessions_tenant_id_persona_id_fkey')),
    sa.ForeignKeyConstraint(['tenant_id', 'scenario_version_id'], ['scenario_versions.tenant_id', 'scenario_versions.id'], name=op.f('practice_sessions_tenant_id_scenario_version_id_fkey')),
    sa.ForeignKeyConstraint(['tenant_id', 'trainee_id'], ['users.tenant_id', 'users.id'], name=op.f('practice_sessions_tenant_id_trainee_id_fkey')),
    sa.PrimaryKeyConstraint('id', name=op.f('practice_sessions_pkey')),
    sa.UniqueConstraint('tenant_id', 'id', name=op.f('practice_sessions_tenant_id_id_key'))
    )
    op.create_index('practice_sessions_assignment_idx', 'practice_sessions', ['assignment_id'], unique=False, postgresql_where=sa.text('assignment_id IS NOT NULL'))
    op.create_index('practice_sessions_trainee_idx', 'practice_sessions', ['tenant_id', 'trainee_id', sa.literal_column('started_at DESC')], unique=False)
    op.create_index('practice_sessions_version_idx', 'practice_sessions', ['scenario_version_id'], unique=False)
    op.create_table('tree_edges',
    sa.Column('tenant_id', sa.Text(), nullable=False),
    sa.Column('version_id', sa.Uuid(), nullable=False),
    sa.Column('edge_key', sa.Text(), nullable=False),
    sa.Column('source_key', sa.Text(), nullable=False),
    sa.Column('target_key', sa.Text(), nullable=False),
    sa.Column('position', sa.SmallInteger(), server_default='0', nullable=False),
    sa.Column('intent', sa.Text(), nullable=False),
    sa.Column('examples', postgresql.ARRAY(sa.Text()), server_default=sa.text("'{}'"), nullable=False),
    sa.ForeignKeyConstraint(['tenant_id', 'version_id'], ['scenario_versions.tenant_id', 'scenario_versions.id'], name=op.f('tree_edges_tenant_id_version_id_fkey'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['version_id', 'source_key'], ['tree_nodes.version_id', 'tree_nodes.node_key'], name=op.f('tree_edges_version_id_source_key_fkey'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['version_id', 'target_key'], ['tree_nodes.version_id', 'tree_nodes.node_key'], name=op.f('tree_edges_version_id_target_key_fkey'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('version_id', 'edge_key', name=op.f('tree_edges_pkey'))
    )
    op.create_table('review_queue',
    sa.Column('tenant_id', sa.Text(), nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('session_id', sa.BigInteger(), nullable=False),
    sa.Column('reason', sa.Text(), nullable=False),
    sa.Column('note', sa.Text(), nullable=True),
    sa.Column('enqueued_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('due_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('resolved_by', sa.Uuid(), nullable=True),
    sa.Column('resolved_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("reason IN ('borderline', 'appeal', 'sample', 'flagged')", name=op.f('review_queue_reason_check')),
    sa.CheckConstraint('resolved_by IS NULL OR resolved_at IS NOT NULL', name=op.f('review_queue_resolved_check')),
    sa.ForeignKeyConstraint(['tenant_id', 'resolved_by'], ['users.tenant_id', 'users.id'], name=op.f('review_queue_tenant_id_resolved_by_fkey')),
    sa.ForeignKeyConstraint(['tenant_id', 'session_id'], ['practice_sessions.tenant_id', 'practice_sessions.id'], name=op.f('review_queue_tenant_id_session_id_fkey'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('review_queue_pkey'))
    )
    op.create_index('review_queue_one_open', 'review_queue', ['session_id'], unique=True, postgresql_where=sa.text('resolved_at IS NULL'))
    op.create_index('review_queue_open_idx', 'review_queue', ['tenant_id', 'due_at'], unique=False, postgresql_where=sa.text('resolved_at IS NULL'))
    op.create_table('session_scores',
    sa.Column('tenant_id', sa.Text(), nullable=False),
    sa.Column('session_id', sa.BigInteger(), nullable=False),
    sa.Column('rubric_id', sa.Uuid(), nullable=False),
    sa.Column('total_machine', sa.SmallInteger(), nullable=False),
    sa.Column('total_final', sa.SmallInteger(), nullable=True),
    sa.Column('confidence', sa.Text(), nullable=False),
    sa.Column('info_errors', sa.SmallInteger(), server_default='0', nullable=False),
    sa.Column('status', sa.Text(), server_default='provisional', nullable=False),
    sa.Column('scored_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('finalized_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('finalized_by', sa.Uuid(), nullable=True),
    sa.CheckConstraint("(status = 'final') = (finalized_at IS NOT NULL AND total_final IS NOT NULL)", name=op.f('session_scores_final_check')),
    sa.CheckConstraint("confidence IN ('low', 'medium', 'high')", name=op.f('session_scores_confidence_check')),
    sa.CheckConstraint("status IN ('provisional', 'final')", name=op.f('session_scores_status_check')),
    sa.CheckConstraint('info_errors >= 0', name=op.f('session_scores_info_errors_check')),
    sa.CheckConstraint('total_final BETWEEN 0 AND 100', name=op.f('session_scores_total_final_check')),
    sa.CheckConstraint('total_machine BETWEEN 0 AND 100', name=op.f('session_scores_total_machine_check')),
    sa.ForeignKeyConstraint(['tenant_id', 'finalized_by'], ['users.tenant_id', 'users.id'], name=op.f('session_scores_tenant_id_finalized_by_fkey')),
    sa.ForeignKeyConstraint(['tenant_id', 'rubric_id'], ['rubric_versions.tenant_id', 'rubric_versions.id'], name=op.f('session_scores_tenant_id_rubric_id_fkey')),
    sa.ForeignKeyConstraint(['tenant_id', 'session_id'], ['practice_sessions.tenant_id', 'practice_sessions.id'], name=op.f('session_scores_tenant_id_session_id_fkey'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('session_id', name=op.f('session_scores_pkey')),
    sa.UniqueConstraint('tenant_id', 'session_id', name=op.f('session_scores_tenant_id_session_id_key'))
    )
    op.create_table('session_turns',
    sa.Column('tenant_id', sa.Text(), nullable=False),
    sa.Column('session_id', sa.BigInteger(), nullable=False),
    sa.Column('turn_no', sa.Integer(), nullable=False),
    sa.Column('speaker', sa.Text(), nullable=False),
    sa.Column('text', sa.Text(), nullable=False),
    sa.Column('node_key', sa.Text(), nullable=True),
    sa.Column('edge_key', sa.Text(), nullable=True),
    sa.Column('hint_level', sa.SmallInteger(), nullable=True),
    sa.Column('started_ms', sa.Integer(), nullable=True),
    sa.Column('duration_ms', sa.Integer(), nullable=True),
    sa.Column('interrupted', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('audio_path', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("speaker IN ('customer', 'sale')", name=op.f('session_turns_speaker_check')),
    sa.CheckConstraint('hint_level BETWEEN 0 AND 3', name=op.f('session_turns_hint_level_check')),
    sa.CheckConstraint('started_ms >= 0 AND duration_ms >= 0', name=op.f('session_turns_timing_check')),
    sa.CheckConstraint('turn_no > 0', name=op.f('session_turns_turn_no_check')),
    sa.ForeignKeyConstraint(['tenant_id', 'session_id'], ['practice_sessions.tenant_id', 'practice_sessions.id'], name=op.f('session_turns_tenant_id_session_id_fkey'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('session_id', 'turn_no', name=op.f('session_turns_pkey'))
    )
    op.create_table('fact_checks',
    sa.Column('tenant_id', sa.Text(), nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('session_id', sa.BigInteger(), nullable=False),
    sa.Column('turn_no', sa.Integer(), nullable=False),
    sa.Column('claim', sa.Text(), nullable=False),
    sa.Column('verdict', sa.Text(), nullable=False),
    sa.Column('project_id', sa.Text(), nullable=False),
    sa.Column('document_id', sa.Text(), nullable=True),
    sa.Column('chunk_id', sa.BigInteger(), nullable=True),
    sa.Column('source_path', sa.Text(), nullable=True),
    sa.Column('source_line', sa.Integer(), nullable=True),
    sa.Column('evidence_quote', sa.Text(), nullable=True),
    sa.Column('explanation', sa.Text(), nullable=False),
    sa.Column('checked_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("verdict IN ('CORRECT', 'INCORRECT', 'NOT_FOUND', 'UNVERIFIABLE')", name=op.f('fact_checks_verdict_check')),
    sa.CheckConstraint("verdict NOT IN ('CORRECT', 'INCORRECT') OR (document_id IS NOT NULL AND evidence_quote IS NOT NULL)", name=op.f('fact_checks_cited_check')),
    sa.ForeignKeyConstraint(['session_id', 'turn_no'], ['session_turns.session_id', 'session_turns.turn_no'], name=op.f('fact_checks_session_id_turn_no_fkey'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['tenant_id', 'chunk_id'], ['doc_chunks.tenant_id', 'doc_chunks.id'], name=op.f('fact_checks_tenant_id_chunk_id_fkey'), ondelete='SET NULL (chunk_id)'),
    sa.ForeignKeyConstraint(['tenant_id', 'session_id'], ['practice_sessions.tenant_id', 'practice_sessions.id'], name=op.f('fact_checks_tenant_id_session_id_fkey'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('fact_checks_pkey'))
    )
    op.create_index('fact_checks_session_idx', 'fact_checks', ['session_id', 'turn_no'], unique=False)
    op.create_table('session_axis_scores',
    sa.Column('tenant_id', sa.Text(), nullable=False),
    sa.Column('session_id', sa.BigInteger(), nullable=False),
    sa.Column('rubric_id', sa.Uuid(), nullable=False),
    sa.Column('axis_key', sa.Text(), nullable=False),
    sa.Column('machine_score', sa.SmallInteger(), nullable=False),
    sa.Column('final_score', sa.SmallInteger(), nullable=True),
    sa.CheckConstraint('final_score BETWEEN 0 AND 100', name=op.f('session_axis_scores_final_score_check')),
    sa.CheckConstraint('machine_score BETWEEN 0 AND 100', name=op.f('session_axis_scores_machine_score_check')),
    sa.ForeignKeyConstraint(['rubric_id', 'axis_key'], ['rubric_axes.rubric_id', 'rubric_axes.axis_key'], name=op.f('session_axis_scores_rubric_id_axis_key_fkey')),
    sa.ForeignKeyConstraint(['tenant_id', 'session_id'], ['session_scores.tenant_id', 'session_scores.session_id'], name=op.f('session_axis_scores_tenant_id_session_id_fkey'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('session_id', 'axis_key', name=op.f('session_axis_scores_pkey'))
    )
    op.create_table('score_evidence',
    sa.Column('tenant_id', sa.Text(), nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('session_id', sa.BigInteger(), nullable=False),
    sa.Column('turn_no', sa.Integer(), nullable=False),
    sa.Column('axis_key', sa.Text(), nullable=False),
    sa.Column('verdict', sa.Text(), nullable=False),
    sa.Column('note', sa.Text(), nullable=False),
    sa.Column('rewrite', sa.Text(), nullable=True),
    sa.CheckConstraint("verdict IN ('good', 'bad')", name=op.f('score_evidence_verdict_check')),
    sa.ForeignKeyConstraint(['session_id', 'axis_key'], ['session_axis_scores.session_id', 'session_axis_scores.axis_key'], name=op.f('score_evidence_session_id_axis_key_fkey'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['session_id', 'turn_no'], ['session_turns.session_id', 'session_turns.turn_no'], name=op.f('score_evidence_session_id_turn_no_fkey'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['tenant_id', 'session_id'], ['practice_sessions.tenant_id', 'practice_sessions.id'], name=op.f('score_evidence_tenant_id_session_id_fkey'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('score_evidence_pkey'))
    )
    op.create_table('score_overrides',
    sa.Column('tenant_id', sa.Text(), nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('session_id', sa.BigInteger(), nullable=False),
    sa.Column('axis_key', sa.Text(), nullable=False),
    sa.Column('old_score', sa.SmallInteger(), nullable=False),
    sa.Column('new_score', sa.SmallInteger(), nullable=False),
    sa.Column('reason', sa.Text(), nullable=False),
    sa.Column('overridden_by', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('length(btrim(reason)) > 0', name=op.f('score_overrides_reason_check')),
    sa.CheckConstraint('old_score BETWEEN 0 AND 100 AND new_score BETWEEN 0 AND 100', name=op.f('score_overrides_scores_check')),
    sa.ForeignKeyConstraint(['session_id', 'axis_key'], ['session_axis_scores.session_id', 'session_axis_scores.axis_key'], name=op.f('score_overrides_session_id_axis_key_fkey'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['tenant_id', 'overridden_by'], ['users.tenant_id', 'users.id'], name=op.f('score_overrides_tenant_id_overridden_by_fkey')),
    sa.ForeignKeyConstraint(['tenant_id', 'session_id'], ['practice_sessions.tenant_id', 'practice_sessions.id'], name=op.f('score_overrides_tenant_id_session_id_fkey'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('score_overrides_pkey')),
    sa.UniqueConstraint('tenant_id', 'id', name=op.f('score_overrides_tenant_id_id_key'))
    )
    op.create_index('score_overrides_session_idx', 'score_overrides', ['session_id'], unique=False)
    op.create_table('feedback',
    sa.Column('tenant_id', sa.Text(), nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('from_user', sa.Uuid(), nullable=False),
    sa.Column('to_user', sa.Uuid(), nullable=False),
    sa.Column('session_id', sa.BigInteger(), nullable=True),
    sa.Column('override_id', sa.BigInteger(), nullable=True),
    sa.Column('body', sa.Text(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('read_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint('length(btrim(body)) > 0', name=op.f('feedback_body_check')),
    sa.ForeignKeyConstraint(['tenant_id', 'from_user'], ['users.tenant_id', 'users.id'], name=op.f('feedback_tenant_id_from_user_fkey')),
    sa.ForeignKeyConstraint(['tenant_id', 'override_id'], ['score_overrides.tenant_id', 'score_overrides.id'], name=op.f('feedback_tenant_id_override_id_fkey'), ondelete='SET NULL (override_id)'),
    sa.ForeignKeyConstraint(['tenant_id', 'session_id'], ['practice_sessions.tenant_id', 'practice_sessions.id'], name=op.f('feedback_tenant_id_session_id_fkey'), ondelete='SET NULL (session_id)'),
    sa.ForeignKeyConstraint(['tenant_id', 'to_user'], ['users.tenant_id', 'users.id'], name=op.f('feedback_tenant_id_to_user_fkey'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('feedback_pkey'))
    )
    op.create_index('feedback_inbox_idx', 'feedback', ['to_user', sa.literal_column('created_at DESC')], unique=False)
    # --- 3. Khoá ngoại vòng: tạo sau khi đủ bảng.
    op.create_foreign_key(op.f('documents_tenant_id_uploaded_by_fkey'), 'documents', 'users', ['tenant_id', 'uploaded_by'], ['tenant_id', 'id'])
    op.create_foreign_key(
        "users_tenant_id_team_id_fkey", "users", "teams", ["tenant_id", "team_id"], ["tenant_id", "id"],
        ondelete="SET NULL (team_id)",
    )
    op.create_foreign_key(
        "scenarios_tenant_id_id_live_version_id_fkey", "scenarios", "scenario_versions",
        ["tenant_id", "id", "live_version_id"], ["tenant_id", "scenario_id", "id"],
    )
    op.create_foreign_key(
        "scenario_versions_id_root_node_key_fkey", "scenario_versions", "tree_nodes",
        ["id", "root_node_key"], ["version_id", "node_key"], deferrable=True, initially="DEFERRED",
    )

    # --- 4. Quy tắc nghiệp vụ không diễn đạt được bằng CHECK. Autogenerate không thấy
    # trigger/function: sửa ở đây thì phải viết migration tay tương ứng.
    op.execute(BUSINESS_RULES_SQL)


def downgrade() -> None:
    """Downgrade schema."""
    op.execute(DROP_BUSINESS_RULES_SQL)
    op.drop_constraint("scenario_versions_id_root_node_key_fkey", "scenario_versions", type_="foreignkey")
    op.drop_constraint("scenarios_tenant_id_id_live_version_id_fkey", "scenarios", type_="foreignkey")
    op.drop_constraint("users_tenant_id_team_id_fkey", "users", type_="foreignkey")
    op.drop_constraint(op.f('documents_tenant_id_uploaded_by_fkey'), 'documents', type_='foreignkey')
    op.drop_index('feedback_inbox_idx', table_name='feedback')
    op.drop_table('feedback')
    op.drop_index('score_overrides_session_idx', table_name='score_overrides')
    op.drop_table('score_overrides')
    op.drop_table('score_evidence')
    op.drop_table('session_axis_scores')
    op.drop_index('fact_checks_session_idx', table_name='fact_checks')
    op.drop_table('fact_checks')
    op.drop_table('session_turns')
    op.drop_table('session_scores')
    op.drop_index('review_queue_open_idx', table_name='review_queue', postgresql_where=sa.text('resolved_at IS NULL'))
    op.drop_index('review_queue_one_open', table_name='review_queue', postgresql_where=sa.text('resolved_at IS NULL'))
    op.drop_table('review_queue')
    op.drop_table('tree_edges')
    op.drop_index('practice_sessions_version_idx', table_name='practice_sessions')
    op.drop_index('practice_sessions_trainee_idx', table_name='practice_sessions')
    op.drop_index('practice_sessions_assignment_idx', table_name='practice_sessions', postgresql_where=sa.text('assignment_id IS NOT NULL'))
    op.drop_table('practice_sessions')
    op.drop_table('node_claims')
    op.drop_table('lesson_completions')
    op.drop_table('tree_nodes')
    op.drop_table('stage_lessons')
    op.drop_table('scenario_claims')
    op.drop_index('gate_reports_version_idx', table_name='gate_reports')
    op.drop_table('gate_reports')
    op.drop_table('training_stages')
    op.drop_table('scenario_versions')
    op.drop_index('assignments_trainee_idx', table_name='assignments', postgresql_where=sa.text('closed_at IS NULL'))
    op.drop_table('assignments')
    op.drop_index('scenarios_project_idx', table_name='scenarios', postgresql_where=sa.text('archived_at IS NULL'))
    op.drop_table('scenarios')
    op.drop_table('rubric_axes')
    op.drop_table('document_reads')
    op.drop_table('tenant_settings')
    op.drop_table('teams')
    op.drop_index('rubric_versions_one_active', table_name='rubric_versions', postgresql_where=sa.text('is_active'))
    op.drop_table('rubric_versions')
    op.drop_table('customer_personas')
    op.drop_table('certifications')
    op.drop_index('audit_log_recent_idx', table_name='audit_log')
    op.drop_table('audit_log')
    op.drop_index('users_team_idx', table_name='users')
    op.drop_table('users')
    # Trả bảng RAG về như migration 0001 (CHECK trên cột bị xoá tự mất theo cột).
    op.drop_column('projects', 'created_at')
    op.drop_column('projects', 'status')
    op.drop_column('documents', 'updated_at')
    op.drop_column('documents', 'uploaded_by')
    op.drop_column('documents', 'summary')
    op.drop_column('documents', 'read_minutes')
    op.drop_column('documents', 'must_read')
    op.drop_column('documents', 'index_error')
    op.drop_column('documents', 'index_status')
    op.drop_column('documents', 'kind')
    op.drop_constraint(op.f('doc_chunks_tenant_id_id_key'), 'doc_chunks', type_='unique')
