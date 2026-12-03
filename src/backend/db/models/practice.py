"""Phiên luyện, lượt nói, fact-check, chấm điểm, duyệt, góp ý, nhật ký."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Index,
    Numeric,
    SmallInteger,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from backend.db.base import Base


def _bigint_pk():
    return mapped_column(BigInteger, Identity(always=True), primary_key=True)


class PracticeSession(Base):
    __tablename__ = "practice_sessions"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        ForeignKeyConstraint(["tenant_id", "trainee_id"], ["users.tenant_id", "users.id"]),
        ForeignKeyConstraint(
            ["tenant_id", "scenario_version_id"], ["scenario_versions.tenant_id", "scenario_versions.id"]
        ),
        ForeignKeyConstraint(["tenant_id", "persona_id"], ["customer_personas.tenant_id", "customer_personas.id"]),
        ForeignKeyConstraint(["tenant_id", "assignment_id"], ["assignments.tenant_id", "assignments.id"]),
        ForeignKeyConstraint(["tenant_id", "rubric_id"], ["rubric_versions.tenant_id", "rubric_versions.id"]),
        ForeignKeyConstraint(
            ["scenario_version_id", "current_node_key"], ["tree_nodes.version_id", "tree_nodes.node_key"]
        ),
        ForeignKeyConstraint(["scenario_version_id", "end_node_key"], ["tree_nodes.version_id", "tree_nodes.node_key"]),
        CheckConstraint("channel IN ('chat', 'voice')", name="channel"),
        CheckConstraint("mode IN ('guided', 'solo')", name="mode"),
        CheckConstraint("status IN ('in_progress', 'completed', 'abandoned', 'expired')", name="status"),
        CheckConstraint("(status = 'in_progress') = (ended_at IS NULL)", name="ended"),
        CheckConstraint("scoring_status IN ('pending', 'scored', 'error', 'skipped')", name="scoring_status"),
        Index("practice_sessions_trainee_idx", "tenant_id", "trainee_id", text("started_at DESC")),
        Index("practice_sessions_version_idx", "scenario_version_id"),
        Index("practice_sessions_assignment_idx", "assignment_id", postgresql_where=text("assignment_id IS NOT NULL")),
    )

    tenant_id: Mapped[str]
    id: Mapped[int] = _bigint_pk()  # hiện trên UI dạng #2041
    trainee_id: Mapped[UUID]
    scenario_version_id: Mapped[UUID]
    persona_id: Mapped[UUID | None]  # NULL khi khách bốc ngẫu nhiên từ ma trận
    persona: Mapped[dict] = mapped_column(JSONB)  # chân dung thực tế đã dùng, kể cả seed ngẫu nhiên
    channel: Mapped[str]
    mode: Mapped[str] = mapped_column(server_default="solo")
    assignment_id: Mapped[UUID | None]
    rubric_id: Mapped[UUID | None]  # Khung đánh giá được ghim lúc mở phiên.
    scoring_status: Mapped[str] = mapped_column(server_default="pending")
    scoring_error: Mapped[str | None]
    status: Mapped[str] = mapped_column(server_default="in_progress")
    current_node_key: Mapped[str | None]
    end_node_key: Mapped[str | None]
    settings: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'"))  # giọng, tốc độ, cắt lời...
    started_at: Mapped[datetime] = mapped_column(server_default=func.now())
    ended_at: Mapped[datetime | None]


class SessionTurn(Base):
    __tablename__ = "session_turns"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "session_id"], ["practice_sessions.tenant_id", "practice_sessions.id"], ondelete="CASCADE"
        ),
        CheckConstraint("turn_no > 0", name="turn_no"),
        CheckConstraint("speaker IN ('customer', 'sale')", name="speaker"),
        CheckConstraint("hint_level BETWEEN 0 AND 3", name="hint_level"),
        CheckConstraint("started_ms >= 0 AND duration_ms >= 0", name="timing"),
        CheckConstraint("score BETWEEN 0 AND 100", name="score"),
    )

    tenant_id: Mapped[str]
    session_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    turn_no: Mapped[int] = mapped_column(primary_key=True)
    speaker: Mapped[str]
    text: Mapped[str]
    node_key: Mapped[str | None]  # lượt sale: nút đang được chấm theo
    edge_key: Mapped[str | None]  # lượt khách: nhánh AI đã chọn
    hint_level: Mapped[int | None] = mapped_column(SmallInteger)  # mức gợi ý đã mở (chế độ guided)
    started_ms: Mapped[int | None]  # mốc tính từ đầu phiên (phòng gọi)
    duration_ms: Mapped[int | None]
    interrupted: Mapped[bool] = mapped_column(server_default=text("false"))
    audio_path: Mapped[str | None]
    vision: Mapped[dict | None] = mapped_column(JSONB)
    # Lượt sale: điểm câu trả lời (0–100) do máy chấm theo lượt; NULL = chưa chấm / lượt khách.
    score: Mapped[int | None] = mapped_column(SmallInteger)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class FactCheck(Base):
    """Kết luận đúng/sai phải dẫn lại được tài liệu và câu trích."""

    __tablename__ = "fact_checks"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "session_id"], ["practice_sessions.tenant_id", "practice_sessions.id"], ondelete="CASCADE"
        ),
        ForeignKeyConstraint(
            ["session_id", "turn_no"], ["session_turns.session_id", "session_turns.turn_no"], ondelete="CASCADE"
        ),
        ForeignKeyConstraint(
            ["tenant_id", "chunk_id"], ["doc_chunks.tenant_id", "doc_chunks.id"], ondelete="SET NULL (chunk_id)"
        ),
        CheckConstraint("verdict IN ('CORRECT', 'INCORRECT', 'NOT_FOUND', 'UNVERIFIABLE')", name="verdict"),
        CheckConstraint(
            "verdict NOT IN ('CORRECT', 'INCORRECT') OR (document_id IS NOT NULL AND evidence_quote IS NOT NULL)",
            name="cited",
        ),
        Index("fact_checks_session_idx", "session_id", "turn_no"),
    )

    tenant_id: Mapped[str]
    id: Mapped[int] = _bigint_pk()
    session_id: Mapped[int] = mapped_column(BigInteger)
    turn_no: Mapped[int]
    claim: Mapped[str]
    verdict: Mapped[str]
    project_id: Mapped[str]
    document_id: Mapped[str | None]
    chunk_id: Mapped[int | None] = mapped_column(BigInteger)  # NULL khi chunk bị ingest lại
    source_path: Mapped[str | None]
    source_line: Mapped[int | None]
    evidence_quote: Mapped[str | None]
    explanation: Mapped[str]
    checked_at: Mapped[datetime] = mapped_column(server_default=func.now())


class SessionScore(Base):
    __tablename__ = "session_scores"
    __table_args__ = (
        UniqueConstraint("tenant_id", "session_id"),
        ForeignKeyConstraint(
            ["tenant_id", "session_id"], ["practice_sessions.tenant_id", "practice_sessions.id"], ondelete="CASCADE"
        ),
        ForeignKeyConstraint(["tenant_id", "rubric_id"], ["rubric_versions.tenant_id", "rubric_versions.id"]),
        ForeignKeyConstraint(["tenant_id", "finalized_by"], ["users.tenant_id", "users.id"]),
        CheckConstraint("total_machine BETWEEN 0 AND 100", name="total_machine"),
        CheckConstraint("total_final BETWEEN 0 AND 100", name="total_final"),
        CheckConstraint("confidence IN ('low', 'medium', 'high')", name="confidence"),
        CheckConstraint("info_errors >= 0", name="info_errors"),
        CheckConstraint("status IN ('provisional', 'final')", name="status"),
        CheckConstraint("(status = 'final') = (finalized_at IS NOT NULL AND total_final IS NOT NULL)", name="final"),
    )

    tenant_id: Mapped[str]
    session_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    rubric_id: Mapped[UUID]
    total_machine: Mapped[float] = mapped_column(Numeric(14, 10, asdecimal=False))
    total_final: Mapped[float | None] = mapped_column(Numeric(14, 10, asdecimal=False))
    confidence: Mapped[str]
    info_errors: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    status: Mapped[str] = mapped_column(server_default="provisional")
    scored_at: Mapped[datetime] = mapped_column(server_default=func.now())
    finalized_at: Mapped[datetime | None]
    finalized_by: Mapped[UUID | None]  # NULL + final = tự chốt khi quá hạn duyệt


class SessionAxisScore(Base):
    __tablename__ = "session_axis_scores"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "session_id"], ["session_scores.tenant_id", "session_scores.session_id"], ondelete="CASCADE"
        ),
        ForeignKeyConstraint(["rubric_id", "axis_key"], ["rubric_axes.rubric_id", "rubric_axes.axis_key"]),
        CheckConstraint("machine_score BETWEEN 0 AND 1000", name="machine_score"),
        CheckConstraint("final_score BETWEEN 0 AND 1000", name="final_score"),
        CheckConstraint("(machine_score IS NOT NULL AND not_assessed_reason IS NULL) OR "
                        "(machine_score IS NULL AND final_score IS NULL AND not_assessed_reason IS NOT NULL "
                        "AND length(btrim(not_assessed_reason)) > 0)", name="assessment"),
    )

    tenant_id: Mapped[str]
    session_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    rubric_id: Mapped[UUID]
    axis_key: Mapped[str] = mapped_column(primary_key=True)
    machine_score: Mapped[int | None] = mapped_column(SmallInteger)
    final_score: Mapped[int | None] = mapped_column(SmallInteger)
    not_assessed_reason: Mapped[str | None]


class ScoreEvidence(Base):
    """Đoạn hội thoại làm bằng chứng cho một trục, kèm gợi ý viết lại cho sale."""

    __tablename__ = "score_evidence"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "session_id"], ["practice_sessions.tenant_id", "practice_sessions.id"], ondelete="CASCADE"
        ),
        ForeignKeyConstraint(
            ["session_id", "turn_no"], ["session_turns.session_id", "session_turns.turn_no"], ondelete="CASCADE"
        ),
        ForeignKeyConstraint(
            ["session_id", "axis_key"], ["session_axis_scores.session_id", "session_axis_scores.axis_key"],
            ondelete="CASCADE",
        ),
        CheckConstraint("verdict IN ('good', 'bad')", name="verdict"),
    )

    tenant_id: Mapped[str]
    id: Mapped[int] = _bigint_pk()
    session_id: Mapped[int] = mapped_column(BigInteger)
    turn_no: Mapped[int]
    axis_key: Mapped[str]
    verdict: Mapped[str]
    note: Mapped[str]
    quote: Mapped[str | None]  # Trích nguyên văn đã kiểm tra thuộc lượt sale này; NULL cho dữ liệu cũ.
    rewrite: Mapped[str | None]


class ScoreOverride(Base):
    """Lead chỉnh điểm. Cặp (điểm máy, điểm người) là dữ liệu tính kappa."""

    __tablename__ = "score_overrides"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        ForeignKeyConstraint(
            ["session_id", "axis_key"], ["session_axis_scores.session_id", "session_axis_scores.axis_key"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "session_id"], ["practice_sessions.tenant_id", "practice_sessions.id"], ondelete="CASCADE"
        ),
        ForeignKeyConstraint(["tenant_id", "overridden_by"], ["users.tenant_id", "users.id"]),
        CheckConstraint("old_score BETWEEN 0 AND 1000 AND new_score BETWEEN 0 AND 1000", name="scores"),
        CheckConstraint("length(btrim(reason)) > 0", name="reason"),
        Index("score_overrides_session_idx", "session_id"),
    )

    tenant_id: Mapped[str]
    id: Mapped[int] = _bigint_pk()
    session_id: Mapped[int] = mapped_column(BigInteger)
    axis_key: Mapped[str]
    old_score: Mapped[int] = mapped_column(SmallInteger)
    new_score: Mapped[int] = mapped_column(SmallInteger)
    reason: Mapped[str]
    overridden_by: Mapped[UUID]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class ReviewItem(Base):
    __tablename__ = "review_queue"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "session_id"], ["practice_sessions.tenant_id", "practice_sessions.id"], ondelete="CASCADE"
        ),
        ForeignKeyConstraint(["tenant_id", "resolved_by"], ["users.tenant_id", "users.id"]),
        CheckConstraint("reason IN ('borderline', 'appeal', 'sample', 'flagged')", name="reason"),
        CheckConstraint("resolved_by IS NULL OR resolved_at IS NOT NULL", name="resolved"),
        # Một phiên chỉ có một mục đang mở.
        Index("review_queue_one_open", "session_id", unique=True, postgresql_where=text("resolved_at IS NULL")),
        Index("review_queue_open_idx", "tenant_id", "due_at", postgresql_where=text("resolved_at IS NULL")),
    )

    tenant_id: Mapped[str]
    id: Mapped[int] = _bigint_pk()
    session_id: Mapped[int] = mapped_column(BigInteger)
    reason: Mapped[str]
    note: Mapped[str | None]  # lời khiếu nại của sale, lý do gắn cờ...
    enqueued_at: Mapped[datetime] = mapped_column(server_default=func.now())
    due_at: Mapped[datetime]
    resolved_by: Mapped[UUID | None]  # NULL + resolved_at = tự chốt khi quá hạn
    resolved_at: Mapped[datetime | None]


class Feedback(Base):
    __tablename__ = "feedback"
    __table_args__ = (
        ForeignKeyConstraint(["tenant_id", "from_user"], ["users.tenant_id", "users.id"]),
        ForeignKeyConstraint(["tenant_id", "to_user"], ["users.tenant_id", "users.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(
            ["tenant_id", "session_id"], ["practice_sessions.tenant_id", "practice_sessions.id"],
            ondelete="SET NULL (session_id)",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "override_id"], ["score_overrides.tenant_id", "score_overrides.id"],
            ondelete="SET NULL (override_id)",
        ),
        CheckConstraint("length(btrim(body)) > 0", name="body"),
        Index("feedback_inbox_idx", "to_user", text("created_at DESC")),
    )

    tenant_id: Mapped[str]
    id: Mapped[int] = _bigint_pk()
    from_user: Mapped[UUID]
    to_user: Mapped[UUID]
    session_id: Mapped[int | None] = mapped_column(BigInteger)
    override_id: Mapped[int | None] = mapped_column(BigInteger)  # góp ý kèm chỉnh điểm
    body: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    read_at: Mapped[datetime | None]


class AuditEntry(Base):
    """Nhật ký hệ thống — chỉ thêm, không sửa."""

    __tablename__ = "audit_log"
    __table_args__ = (
        ForeignKeyConstraint(["tenant_id", "actor_id"], ["users.tenant_id", "users.id"]),
        CheckConstraint("kind IN ('score', 'doc', 'user', 'config', 'appeal', 'scenario')", name="kind"),
        Index("audit_log_recent_idx", "tenant_id", text("created_at DESC")),
    )

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"))
    id: Mapped[int] = _bigint_pk()
    actor_id: Mapped[UUID | None]  # NULL = hệ thống
    kind: Mapped[str]
    target_type: Mapped[str]
    target_id: Mapped[str]
    detail: Mapped[str]
    data: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
