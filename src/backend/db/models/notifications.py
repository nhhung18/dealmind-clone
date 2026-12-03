"""Personal inbox; both participants must belong to the notification's tenant."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, ForeignKeyConstraint, Index, func, text
from sqlalchemy.orm import Mapped, mapped_column

from backend.db.base import Base, uuid_pk


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        ForeignKeyConstraint(["tenant_id", "recipient_id"], ["users.tenant_id", "users.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(["tenant_id", "sender_id"], ["users.tenant_id", "users.id"],
                             ondelete="SET NULL (sender_id)"),
        CheckConstraint("category IN ('assignment', 'feedback', 'review', 'scoring', 'system_alert')", name="category"),
        CheckConstraint("length(btrim(title)) > 0 AND length(btrim(body)) > 0", name="content"),
        CheckConstraint("is_read = (read_at IS NOT NULL)", name="read_state"),
        Index("notifications_inbox_idx", "tenant_id", "recipient_id", text("created_at DESC"), text("id DESC")),
        Index("notifications_unread_idx", "tenant_id", "recipient_id", postgresql_where=text("NOT is_read")),
    )

    id: Mapped[UUID] = uuid_pk()
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    recipient_id: Mapped[UUID] = mapped_column(index=True)
    sender_id: Mapped[UUID | None]
    category: Mapped[str]
    title: Mapped[str]
    body: Mapped[str]
    action_url: Mapped[str | None]
    reference_type: Mapped[str | None]
    reference_id: Mapped[str | None]
    is_read: Mapped[bool] = mapped_column(server_default=text("false"))
    read_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)
