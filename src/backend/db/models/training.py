"""Lộ trình huấn luyện, tài liệu đã đọc, giao bài, chứng nhận.

Trạng thái chặng (xong / đang học / khoá) và tiêu chí chứng nhận tính từ
phiên luyện, điểm và tài liệu đã đọc — không lưu.
"""

from datetime import date, datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    SmallInteger,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.db.base import Base, uuid_pk


class TrainingStage(Base):
    __tablename__ = "training_stages"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        UniqueConstraint("tenant_id", "code"),
        UniqueConstraint("tenant_id", "position"),
        ForeignKeyConstraint(["tenant_id", "practice_scenario_id"], ["scenarios.tenant_id", "scenarios.id"]),
        CheckConstraint("required_sessions > 0", name="required_sessions"),
        CheckConstraint("min_score BETWEEN 0 AND 100", name="min_score"),
    )

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"))
    id: Mapped[UUID] = uuid_pk()
    position: Mapped[int] = mapped_column(SmallInteger)
    code: Mapped[str]  # C1, C2...
    name: Mapped[str]
    goal: Mapped[str]
    practice_scenario_id: Mapped[UUID | None]
    required_sessions: Mapped[int] = mapped_column(SmallInteger)
    min_score: Mapped[int] = mapped_column(SmallInteger)


class StageLesson(Base):
    __tablename__ = "stage_lessons"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        UniqueConstraint("stage_id", "position"),
        ForeignKeyConstraint(
            ["tenant_id", "stage_id"], ["training_stages.tenant_id", "training_stages.id"], ondelete="CASCADE"
        ),
        ForeignKeyConstraint(
            ["tenant_id", "project_id", "document_id"],
            ["documents.tenant_id", "documents.project_id", "documents.id"],
        ),
    )

    tenant_id: Mapped[str]
    id: Mapped[UUID] = uuid_pk()
    stage_id: Mapped[UUID]
    position: Mapped[int] = mapped_column(SmallInteger)
    title: Mapped[str]
    project_id: Mapped[str | None]  # bài gắn với một tài liệu cụ thể (nếu có)
    document_id: Mapped[str | None]


class LessonCompletion(Base):
    __tablename__ = "lesson_completions"
    __table_args__ = (
        ForeignKeyConstraint(["tenant_id", "user_id"], ["users.tenant_id", "users.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(
            ["tenant_id", "lesson_id"], ["stage_lessons.tenant_id", "stage_lessons.id"], ondelete="CASCADE"
        ),
    )

    tenant_id: Mapped[str]
    user_id: Mapped[UUID] = mapped_column(primary_key=True)
    lesson_id: Mapped[UUID] = mapped_column(primary_key=True)
    completed_at: Mapped[datetime] = mapped_column(server_default=func.now())


class DocumentRead(Base):
    __tablename__ = "document_reads"
    __table_args__ = (
        ForeignKeyConstraint(["tenant_id", "user_id"], ["users.tenant_id", "users.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(
            ["tenant_id", "project_id", "document_id"],
            ["documents.tenant_id", "documents.project_id", "documents.id"],
            ondelete="CASCADE",
        ),
    )

    tenant_id: Mapped[str]
    user_id: Mapped[UUID] = mapped_column(primary_key=True)
    project_id: Mapped[str] = mapped_column(primary_key=True)
    document_id: Mapped[str] = mapped_column(primary_key=True)
    read_version: Mapped[str] = mapped_column(server_default="")
    read_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Assignment(Base):
    """Màn «Giao bài luyện» của lead. Số phiên đã làm = đếm practice_sessions.assignment_id."""

    __tablename__ = "assignments"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        ForeignKeyConstraint(["tenant_id", "trainee_id"], ["users.tenant_id", "users.id"]),
        ForeignKeyConstraint(["tenant_id", "scenario_id"], ["scenarios.tenant_id", "scenarios.id"]),
        ForeignKeyConstraint(["tenant_id", "assigned_by"], ["users.tenant_id", "users.id"]),
        ForeignKeyConstraint(["tenant_id", "scenario_id", "scenario_version_id"],
                             ["scenario_versions.tenant_id", "scenario_versions.scenario_id", "scenario_versions.id"]),
        CheckConstraint("target_sessions > 0", name="target_sessions"),
        Index("assignments_trainee_idx", "tenant_id", "trainee_id", postgresql_where=text("closed_at IS NULL")),
    )

    tenant_id: Mapped[str]
    id: Mapped[UUID] = uuid_pk()
    trainee_id: Mapped[UUID]
    scenario_id: Mapped[UUID]
    scenario_version_id: Mapped[UUID | None]
    assigned_by: Mapped[UUID]
    reason: Mapped[str]
    target_sessions: Mapped[int] = mapped_column(SmallInteger)
    due_on: Mapped[date]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    closed_at: Mapped[datetime | None]


class Certification(Base):
    """Chỉ ghi chứng nhận đã cấp; tiêu chí tính từ dữ liệu khác."""

    __tablename__ = "certifications"
    __table_args__ = (
        ForeignKeyConstraint(["tenant_id", "user_id"], ["users.tenant_id", "users.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(["tenant_id", "project_id"], ["projects.tenant_id", "projects.id"]),
        ForeignKeyConstraint(["tenant_id", "certified_by"], ["users.tenant_id", "users.id"]),
    )

    tenant_id: Mapped[str]
    user_id: Mapped[UUID] = mapped_column(primary_key=True)
    project_id: Mapped[str] = mapped_column(primary_key=True)
    certified_at: Mapped[datetime] = mapped_column(server_default=func.now())
    certified_by: Mapped[UUID | None]  # NULL = hệ thống tự cấp khi đủ tiêu chí
    revoked_at: Mapped[datetime | None]
