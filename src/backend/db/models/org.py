"""Tổ chức, tài khoản, cấu hình chung, khung đánh giá."""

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
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from backend.db.base import Base, uuid_pk

AXIS_KEYS = ("need", "objection", "close", "attitude")
AXIS_CHECK = "axis_key ~ '^[a-z][a-z0-9_]{0,63}$'"


class User(Base):
    """Trạng thái «lâu không dùng», «cần theo dõi», số tháng làm việc... tính khi đọc, không lưu."""

    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        UniqueConstraint("email"),
        # users ↔ teams tham chiếu vòng nên khoá này tạo sau (use_alter).
        ForeignKeyConstraint(
            ["tenant_id", "team_id"], ["teams.tenant_id", "teams.id"],
            ondelete="SET NULL (team_id)", use_alter=True,
        ),
        CheckConstraint("email = lower(email) AND position('@' IN email) > 1", name="email"),
        # admin = quản trị hệ thống (mọi công ty); company_admin = quản trị nội bộ một công ty.
        CheckConstraint("role IN ('trainee', 'lead', 'company_admin', 'admin')", name="role"),
        Index("users_team_idx", "tenant_id", "team_id"),
    )

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"))
    id: Mapped[UUID] = uuid_pk()
    email: Mapped[str]
    full_name: Mapped[str]
    role: Mapped[str]
    team_id: Mapped[UUID | None]  # NULL = chưa gán nhóm
    password_hash: Mapped[str | None]  # NULL = chưa kích hoạt
    hired_on: Mapped[date | None]
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))
    # Tài khoản test phát cho người dùng thử (showcase): token AI bị giới hạn theo IP
    is_test_account: Mapped[bool] = mapped_column(server_default=text("false"))
    last_login_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class AuthSession(Base):
    """Phiên đăng nhập. Chỉ lưu băm SHA-256 của token — lộ database cũng không dùng lại được token."""

    __tablename__ = "auth_sessions"
    __table_args__ = (
        UniqueConstraint("token_hash"),
        ForeignKeyConstraint(["tenant_id", "user_id"], ["users.tenant_id", "users.id"], ondelete="CASCADE"),
        CheckConstraint("expires_at > created_at", name="expiry"),
        Index("auth_sessions_user_idx", "user_id"),
    )

    tenant_id: Mapped[str]
    id: Mapped[UUID] = uuid_pk()
    user_id: Mapped[UUID]
    token_hash: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    expires_at: Mapped[datetime]
    revoked_at: Mapped[datetime | None]  # đăng xuất; có giá trị = token hết dùng được


class Team(Base):
    __tablename__ = "teams"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        UniqueConstraint("tenant_id", "name"),
        ForeignKeyConstraint(["tenant_id", "lead_id"], ["users.tenant_id", "users.id"]),
    )

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"))
    id: Mapped[UUID] = uuid_pk()
    name: Mapped[str]
    lead_id: Mapped[UUID | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class TeamProject(Base):
    """Phạm vi dự án của nhóm; mọi tham chiếu được ràng buộc trong cùng công ty."""

    __tablename__ = "team_projects"
    __table_args__ = (
        ForeignKeyConstraint(["tenant_id", "team_id"], ["teams.tenant_id", "teams.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(["tenant_id", "project_id"], ["projects.tenant_id", "projects.id"], ondelete="CASCADE"),
    )
    tenant_id: Mapped[str] = mapped_column(primary_key=True)
    team_id: Mapped[UUID] = mapped_column(primary_key=True)
    project_id: Mapped[str] = mapped_column(primary_key=True)
    # Tài liệu hỗ trợ (tờ phao) mặc định cho sale của nhóm ở dự án này; kịch bản có thể ghi đè
    briefing_enabled: Mapped[bool] = mapped_column(server_default=text("true"))


class TenantSettings(Base):
    """Màn "Cấu hình chung": một dòng mỗi tenant, cột có kiểu thay vì key-value."""

    __tablename__ = "tenant_settings"
    __table_args__ = (
        ForeignKeyConstraint(["tenant_id", "updated_by"], ["users.tenant_id", "users.id"]),
        CheckConstraint("max_session_minutes > 0", name="max_session_minutes"),
        CheckConstraint("max_sessions_per_day > 0", name="max_sessions_per_day"),
        CheckConstraint("max_turns_per_session > 0", name="max_turns_per_session"),
        CheckConstraint("review_margin BETWEEN 0 AND 50", name="review_margin"),
        CheckConstraint("review_sample_pct BETWEEN 0 AND 100", name="review_sample_pct"),
        CheckConstraint("review_due_days > 0", name="review_due_days"),
        CheckConstraint("factcheck_sensitivity IN ('low', 'medium', 'high')", name="factcheck_sensitivity"),
        CheckConstraint("min_citations_per_comment >= 0", name="min_citations_per_comment"),
    )

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), primary_key=True)
    max_session_minutes: Mapped[int] = mapped_column(SmallInteger, server_default="20")
    max_sessions_per_day: Mapped[int] = mapped_column(SmallInteger, server_default="6")
    max_turns_per_session: Mapped[int] = mapped_column(SmallInteger, server_default="40")
    review_margin: Mapped[int] = mapped_column(SmallInteger, server_default="7")
    review_sample_pct: Mapped[int] = mapped_column(SmallInteger, server_default="10")
    review_due_days: Mapped[int] = mapped_column(SmallInteger, server_default="7")
    factcheck_sensitivity: Mapped[str] = mapped_column(server_default="medium")
    block_without_required_docs: Mapped[bool] = mapped_column(server_default=text("false"))
    min_citations_per_comment: Mapped[int] = mapped_column(SmallInteger, server_default="1")
    # Sale chỉ thấy tên trục và điểm, không thấy trọng số/mô tả tiêu chí của khung đánh giá
    hide_rubric_from_trainee: Mapped[bool] = mapped_column(server_default=text("false"))
    updated_by: Mapped[UUID | None]
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())


class RubricVersion(Base):
    __tablename__ = "rubric_versions"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        UniqueConstraint("tenant_id", "version"),
        ForeignKeyConstraint(["tenant_id", "created_by"], ["users.tenant_id", "users.id"]),
        CheckConstraint("version > 0", name="version"),
        CheckConstraint("total_scale BETWEEN 1 AND 1000 AND pass_mark BETWEEN 0 AND total_scale", name="pass_mark"),
        # Mỗi tenant chỉ một rubric đang dùng.
        Index("rubric_versions_one_active", "tenant_id", unique=True, postgresql_where=text("is_active")),
    )

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"))
    id: Mapped[UUID] = uuid_pk()
    version: Mapped[int]
    name: Mapped[str | None]
    deleted_at: Mapped[datetime | None]
    pass_mark: Mapped[int] = mapped_column(SmallInteger, server_default="65")
    total_scale: Mapped[int] = mapped_column(SmallInteger, server_default="100")
    penalties: Mapped[list] = mapped_column(JSONB, server_default=text("'[]'"))  # [{rule, effect, note}]
    is_active: Mapped[bool] = mapped_column(server_default=text("false"))
    published_at: Mapped[datetime | None]
    source: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'"))
    created_by: Mapped[UUID | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class RubricAxis(Base):
    """Tổng trọng số = 100 kiểm ở tầng ứng dụng (CHECK không nhìn được nhiều dòng)."""

    __tablename__ = "rubric_axes"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "rubric_id"], ["rubric_versions.tenant_id", "rubric_versions.id"], ondelete="CASCADE"
        ),
        CheckConstraint(AXIS_CHECK, name="axis_key"),
        CheckConstraint("weight BETWEEN 0 AND 100", name="weight"),
        CheckConstraint("scale_min >= 0 AND scale_max <= 1000 AND scale_min < scale_max", name="scale"),
        CheckConstraint("scale_kind IN ('numeric', 'binary') AND "
                        "(scale_kind != 'binary' OR (scale_min = 0 AND scale_max = 1))", name="scale_kind"),
        CheckConstraint("position BETWEEN 0 AND 29", name="position"),
    )

    tenant_id: Mapped[str]
    rubric_id: Mapped[UUID] = mapped_column(primary_key=True)
    axis_key: Mapped[str] = mapped_column(primary_key=True)
    label: Mapped[str]
    weight: Mapped[int] = mapped_column(SmallInteger)
    description: Mapped[str]
    bands: Mapped[list] = mapped_column(JSONB, server_default=text("'[]'"))  # [{range, label, desc}]
    criteria: Mapped[list] = mapped_column(JSONB, server_default=text("'[]'"))
    scale_min: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    scale_max: Mapped[int] = mapped_column(SmallInteger, server_default="100")
    scale_kind: Mapped[str] = mapped_column(server_default="numeric")
    position: Mapped[int] = mapped_column(SmallInteger, server_default="0")
