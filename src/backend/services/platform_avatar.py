"""Connection observations are not provider billing records."""
from datetime import UTC, datetime

from backend.db.models import AvatarSession
from backend.services.platform_console import MissingError, row_out


def issue(db, actor, session_id, provider, usage_event_id=None):
    row = AvatarSession(tenant_id=actor.tenant_id, session_id=session_id, user_id=actor.id,
                        provider=provider, usage_event_id=usage_event_id)
    db.add(row)
    db.commit()
    return row_out(row)


def update(db, actor, avatar_id, status):
    row = db.get(AvatarSession, avatar_id, with_for_update=True)
    if not row or row.tenant_id != actor.tenant_id or row.user_id != actor.id:
        raise MissingError("Không tìm thấy kết nối avatar")
    now = datetime.now(UTC)
    if row.status == "ended":
        return row_out(row)
    if status == "connected":
        if not row.started_at:
            row.started_at = now
        row.status = "connected"
    if row.started_at:
        # No credit for missing heartbeat intervals after the last received signal.
        elapsed = int((now - (row.last_seen_at or row.started_at)).total_seconds())
        row.observed_seconds += min(45, max(0, elapsed))
    row.last_seen_at = now
    if status == "ended":
        row.status, row.ended_at = "ended", now
    db.commit()
    return row_out(row)
