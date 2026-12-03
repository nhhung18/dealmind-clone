"""Receipts are scoped to the authenticated user; repeated reads are idempotent."""
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from backend.db.models import NoticeRead, PlatformNotice, Tenant, User
from backend.services.platform_console import MissingError, row_out


def visible(user):
    now = datetime.now(UTC)
    return ((PlatformNotice.tenant_id.is_(None) | (PlatformNotice.tenant_id == user.tenant_id)) &
            PlatformNotice.cancelled_at.is_(None) & (PlatformNotice.starts_at <= now) & (PlatformNotice.expires_at > now))


def listing(db, user):
    rows = db.execute(select(PlatformNotice, NoticeRead.read_at).outerjoin(NoticeRead,
        (NoticeRead.notice_id == PlatformNotice.id) & (NoticeRead.user_id == user.id)).where(visible(user))
        .order_by(PlatformNotice.created_at.desc(), PlatformNotice.id.desc()).limit(20))
    return [{**row_out(n), "read_at": read_at} for n, read_at in rows]


def mark(db, user, notice_id=None):
    query = select(PlatformNotice.id).where(visible(user)).with_for_update()
    if notice_id is not None:
        query = query.where(PlatformNotice.id == notice_id)
    ids = list(db.scalars(query))
    if notice_id is not None and not ids:
        raise MissingError("Không tìm thấy thông báo trong phạm vi của bạn")
    if ids:
        db.execute(insert(NoticeRead).values([{"notice_id": i, "user_id": user.id, "tenant_id": user.tenant_id}
                                            for i in ids]).on_conflict_do_nothing())
    db.commit()


def statistics(db, notice_id):
    notice = db.get(PlatformNotice, notice_id)
    if notice is None:
        raise MissingError("Không tìm thấy thông báo")
    recipients = select(User.id).join(Tenant, Tenant.id == User.tenant_id).where(User.is_active, Tenant.is_active | (User.role == "admin"))
    if notice.tenant_id is not None:
        recipients = recipients.where(User.tenant_id == notice.tenant_id)
    total = db.scalar(select(func.count()).select_from(recipients.subquery())) or 0
    read = db.scalar(select(func.count()).select_from(NoticeRead).where(
        NoticeRead.notice_id == notice_id, NoticeRead.user_id.in_(recipients))) or 0
    return {"notice_id": str(notice_id), "recipients": total, "read": read, "unread": max(0, total - read)}
