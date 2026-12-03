"""Explicit maintenance: preview by default; only configured, overdue data is removed."""

import hashlib
import shutil
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select, text, update

from backend.db.base import Base
from backend.db.models import (
    CompanyProfile,
    LoginThrottle,
    PlatformAudit,
    PracticeSession,
    Scenario,
    SessionTurn,
    TenantSubscription,
    UsageEvent,
    User,
)
from backend.services.platform_console import ConflictError, audit, company
from backend.services.storage import get_storage, managed_key, tenant_hash

# These children must cascade from versions: deleting them first would change a frozen tree.
TREE_CHILDREN = {"scenario_versions", "scenario_claims", "tree_nodes", "node_claims", "tree_edges", "gate_reports"}
KEEP = {"tenants", "company_profiles", "platform_audit", "platform_payments", "usage_events", "platform_notices"}


def _audio_keys(db, tenant_id, session_ids=None, cutoff=None):
    query = select(SessionTurn).join(PracticeSession, PracticeSession.id == SessionTurn.session_id).where(
        SessionTurn.tenant_id == tenant_id, PracticeSession.tenant_id == tenant_id, SessionTurn.audio_path.is_not(None))
    if session_ids is not None:
        query = query.where(SessionTurn.session_id.in_(session_ids))
    if cutoff:
        query = query.where(PracticeSession.ended_at < cutoff)
    return list(db.scalars(query))


def _delete_audio(store, turns, tenant_id):
    for turn in turns:
        key = managed_key(turn.audio_path)
        if not key or not key.startswith(f"audio/{tenant_hash(tenant_id)}/"):
            raise ConflictError("Ghi âm không thuộc namespace của công ty; dừng bảo trì")
        store.delete(key)
        turn.audio_path = None


def _delete_studio(tenant_id):
    from src.scenario.store import PROJECTS
    root = PROJECTS.resolve()
    if not root.is_dir():
        return
    prefix = "u-" + hashlib.sha256(tenant_id.encode()).hexdigest()[:16] + "-"
    for candidate in root.glob(prefix + "*"):
        target = candidate.resolve()
        if target.parent != root or target != candidate.absolute() or not candidate.is_dir():
            raise ConflictError("Thư mục kịch bản không an toàn; dừng bảo trì")
        shutil.rmtree(target)


def purge(db, tenant_id, now, store):
    tenant = company(db, tenant_id, lock=True)
    p = db.get(CompanyProfile, tenant_id, with_for_update=True, populate_existing=True)
    if not p or p.deleted_at or not p.deletion_due_at or p.deletion_due_at > now or tenant.is_active:
        raise ConflictError("Công ty chưa đủ điều kiện xóa")
    if db.scalar(select(User.id).where(User.tenant_id == tenant_id, User.role == "admin").limit(1)):
        raise ConflictError("Không xóa tenant chứa quản trị nền tảng")
    subscription = db.get(TenantSubscription, tenant_id)
    if subscription and subscription.status not in ("canceled", "incomplete_expired"):
        raise ConflictError("Hủy đăng ký/Checkout Stripe và đối soát trước khi xóa dữ liệu công ty")
    if db.scalar(select(UsageEvent.id).where(UsageEvent.tenant_id == tenant_id, UsageEvent.status == "running").limit(1)):
        raise ConflictError("Còn tác vụ AI chưa kết thúc / chưa đối soát")
    from backend.db.models import PlatformJob
    if db.scalar(select(PlatformJob.id).where(PlatformJob.tenant_id == tenant_id,
                                             PlatformJob.status.in_(("queued", "running"))).limit(1)):
        raise ConflictError("Còn tác vụ nền chưa kết thúc; cần kiểm tra trước khi xóa")
    _delete_studio(tenant_id)
    for obj in store.tenant_objects(tenant_id):
        key = managed_key(obj.object_name)
        if not key or key.split("/")[1] != tenant_hash(tenant_id):
            raise ConflictError("Object không thuộc namespace công ty; dừng bảo trì")
        store.delete(key)
    db.execute(update(User).where(User.tenant_id == tenant_id).values(team_id=None))
    db.execute(update(Scenario).where(Scenario.tenant_id == tenant_id).values(live_version_id=None))
    # Delete parent scenarios once references are gone; children then disappear atomically.
    for table in reversed(Base.metadata.sorted_tables):
        if table.name in KEEP | TREE_CHILDREN or "tenant_id" not in table.c:
            continue
        db.execute(delete(table).where(table.c.tenant_id == tenant_id))
    p.contact_name = p.contact_email = p.contact_phone = p.notes = None
    p.deleted_at = now
    audit(db, None, "company.data_deleted", tenant_id, tenant_id=tenant_id,
          changes={"due_at": p.deletion_due_at.isoformat(), "deleted_at": now.isoformat()})
    db.commit()


def run(db, *, execute=False, store=None, now=None, tenant_id=None):
    now = now or datetime.now(UTC)
    db.execute(text("SELECT pg_advisory_xact_lock(480002)"))
    query = select(CompanyProfile).where(CompanyProfile.deleted_at.is_(None))
    if tenant_id:
        query = query.where(CompanyProfile.tenant_id == tenant_id)
    report = []
    profiles = list(db.scalars(query.order_by(CompanyProfile.tenant_id)))
    for p in profiles:
        if execute:
            company(db, p.tenant_id, lock=True)
            db.refresh(p, with_for_update=True)
            if p.deleted_at:
                continue
        if p.deletion_due_at and p.deletion_due_at <= now:
            row = {"tenant_id": p.tenant_id, "action": "purge", "executed": False}
            if execute:
                try:
                    purge(db, p.tenant_id, now, store or get_storage())
                    row["executed"] = True
                except ConflictError as exc:
                    db.rollback()
                    row["blocked"] = str(exc)
            report.append(row)
            continue
        ids = []
        if p.data_retention_days:
            ids = list(db.scalars(select(PracticeSession.id).where(PracticeSession.tenant_id == p.tenant_id,
                PracticeSession.ended_at < now - timedelta(days=p.data_retention_days))))
        turns = _audio_keys(db, p.tenant_id, cutoff=now - timedelta(days=p.audio_retention_days)) if p.audio_retention_days else []
        if ids:
            by_key = {(t.session_id, t.turn_no): t for t in [*turns, *_audio_keys(db, p.tenant_id, ids)]}
            turns = list(by_key.values())
        row = {"tenant_id": p.tenant_id, "action": "retention", "sessions": len(ids), "audio_files": len(turns), "executed": False}
        if execute and (ids or turns):
            company(db, p.tenant_id, lock=True)
            _delete_audio(store or get_storage(), turns, p.tenant_id)
            if ids:
                # Keep quota accounting after retention removes the underlying sessions.
                for session in db.scalars(select(PracticeSession).where(
                    PracticeSession.tenant_id == p.tenant_id, PracticeSession.id.in_(ids))):
                    db.add(PlatformAudit(tenant_id=p.tenant_id, action="usage.session_retained",
                                         target_id=str(session.id), created_at=session.started_at))
                db.execute(delete(PracticeSession).where(PracticeSession.tenant_id == p.tenant_id, PracticeSession.id.in_(ids)))
            audit(db, None, "company.retention", p.tenant_id, tenant_id=p.tenant_id,
                  changes={"sessions": len(ids), "audio_files": len(turns)})
            db.commit()
            row["executed"] = True
        report.append(row)
    if execute:
        db.execute(delete(LoginThrottle).where(LoginThrottle.window_started_at < now - timedelta(days=7),
                   (LoginThrottle.locked_until.is_(None)) | (LoginThrottle.locked_until < now)))
        db.commit()
    return report
