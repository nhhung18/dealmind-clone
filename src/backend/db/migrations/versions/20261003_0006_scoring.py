"""Pin rubric and expose scoring failures without discarding completed conversations."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("practice_sessions", sa.Column("rubric_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("practice_sessions", sa.Column("scoring_status", sa.Text(), server_default="pending", nullable=False))
    op.add_column("practice_sessions", sa.Column("scoring_error", sa.Text(), nullable=True))
    op.create_foreign_key("fk_practice_sessions_rubric", "practice_sessions", "rubric_versions",
                          ["tenant_id", "rubric_id"], ["tenant_id", "id"])
    op.create_check_constraint("ck_practice_sessions_scoring_status", "practice_sessions",
                               "scoring_status IN ('pending', 'scored', 'error', 'skipped')")
    op.add_column("score_evidence", sa.Column("quote", sa.Text(), nullable=True))
    op.execute("UPDATE practice_sessions SET rubric_id = s.rubric_id, scoring_status = 'scored' "
               "FROM session_scores s WHERE s.session_id = practice_sessions.id "
               "AND s.tenant_id = practice_sessions.tenant_id")
    op.execute("UPDATE practice_sessions SET scoring_status = 'skipped' "
               "WHERE status <> 'in_progress' AND scoring_status = 'pending'")


def downgrade():
    op.drop_column("score_evidence", "quote")
    op.drop_constraint("ck_practice_sessions_scoring_status", "practice_sessions", type_="check")
    op.drop_constraint("fk_practice_sessions_rubric", "practice_sessions", type_="foreignkey")
    op.drop_column("practice_sessions", "scoring_error")
    op.drop_column("practice_sessions", "scoring_status")
    op.drop_column("practice_sessions", "rubric_id")
