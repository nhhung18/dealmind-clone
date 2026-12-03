"""Best-effort delivery AFTER business commit; inbox mutations always use authenticated ownership."""

import logging
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, insert, select, update
from sqlalchemy.orm import Session

from backend.db.models import Notification, Team, User

logger = logging.getLogger(__name__)


class NotificationDispatcher:
    @staticmethod
    def create_notification(db: Session, tenant_id: str, recipient_id: UUID, category: str, title: str, body: str,
                            action_url: str | None, sender_id: UUID | None = None,
                            reference_type: str | None = None, reference_id: str | None = None) -> Notification | None:
        """Call only after the business commit. A failed delivery cannot roll it back.

        shortcut: delivery is best-effort, add a transactional outbox when guaranteed delivery is required.
        """
        try:
            if action_url is not None and (not action_url.startswith("/") or action_url.startswith("//")
                                           or "\\" in action_url or any(ord(c) < 32 for c in action_url)):
                raise ValueError("Notification action must be an internal path")
            # A separate Session protects the caller, including when the notification connection fails.
            with Session(bind=db.get_bind(), expire_on_commit=False, join_transaction_mode="create_savepoint") as inbox:
                # Core insert avoids audit flush listeners loading the caller's expired actor/session.
                row = inbox.scalar(insert(Notification).values(tenant_id=tenant_id, recipient_id=recipient_id, sender_id=sender_id,
                    category=category, title=title, body=body, action_url=action_url,
                    reference_type=reference_type, reference_id=reference_id).returning(Notification))
                inbox.commit()
                return row
        except Exception as exc:
            logger.warning("Notification delivery failed (%s)", type(exc).__name__)
            return None

    @staticmethod
    def notify_appeal(db: Session, tenant_id: str, sender_id: UUID, team_id: UUID | None,
                      session_id: int, body: str) -> None:
        """Prefer the active team lead; fall back to active tenant leads when no mentor is assigned."""
        try:
            with Session(bind=db.get_bind(), join_transaction_mode="create_savepoint") as inbox:
                query = select(User.id).where(User.tenant_id == tenant_id, User.role == "lead", User.is_active)
                assigned = inbox.scalar(query.join(Team, (Team.tenant_id == User.tenant_id) & (Team.lead_id == User.id))
                                        .where(Team.tenant_id == tenant_id, Team.id == team_id)) if team_id else None
                recipients = [assigned] if assigned else list(inbox.scalars(query))
            for recipient_id in recipients:
                NotificationDispatcher.create_notification(db, tenant_id, recipient_id, "review",
                    f"Yêu cầu xem lại điểm phiên #{session_id}", body, "/lead/hang-doi", sender_id,
                    "practice_session", str(session_id))
        except Exception as exc:
            logger.warning("Appeal notification dispatch failed (%s)", type(exc).__name__)


def owned(user: User):
    return (Notification.tenant_id == user.tenant_id, Notification.recipient_id == user.id)


def unread_count(db: Session, user: User) -> int:
    return db.scalar(select(func.count()).select_from(Notification).where(*owned(user), ~Notification.is_read)) or 0


def listing(db: Session, user: User, *, limit: int, offset: int, unread: bool) -> dict:
    query = select(Notification).where(*owned(user))
    if unread:
        query = query.where(~Notification.is_read)
    rows = list(db.scalars(query.order_by(Notification.created_at.desc(), Notification.id.desc())
                           .offset(offset).limit(limit + 1)))
    return {"items": rows[:limit], "has_more": len(rows) > limit, "limit": limit, "offset": offset,
            "unread_count": unread_count(db, user)}


def mark_read(db: Session, user: User, notification_id: UUID | None = None) -> bool:
    query = update(Notification).where(*owned(user), ~Notification.is_read)
    if notification_id is not None:
        if db.scalar(select(Notification.id).where(*owned(user), Notification.id == notification_id)) is None:
            return False
        query = query.where(Notification.id == notification_id)
    db.execute(query.values(is_read=True, read_at=datetime.now(UTC)))
    db.commit()
    return True
