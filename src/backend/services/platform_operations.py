"""Operational metadata and bounded retries without exposing tenant content."""

from datetime import UTC, datetime, timedelta
from time import perf_counter

from sqlalchemy import func, select, text

from backend.db.models import Document, PlatformAudit, PracticeSession, UsageEvent
from backend.services import storage
from backend.services.platform_console import ConflictError, MissingError, audit, backup_report, company, row_out
from backend.services.platform_usage import available


def overview(db, tenant_id=None):
    checks = []
    start = perf_counter()
    db.execute(text("SELECT 1"))
    checks.append({"service": "database", "status": "healthy", "latency_ms": round((perf_counter() - start) * 1000)})
    start = perf_counter()
    try:
        store = storage.get_storage()
        ready = store._call(store.client.bucket_exists, store.bucket)
        checks.append({"service": "storage", "status": "healthy" if ready else "error",
                       "latency_ms": round((perf_counter() - start) * 1000)})
    except Exception:
        checks.append({"service": "storage", "status": "error", "latency_ms": round((perf_counter() - start) * 1000)})
    from backend.services.platform_health import checks as provider_checks
    checks.extend(provider_checks(db))
    from backend.db.models import AvatarSession, PlatformJob, ServiceHealth
    from backend.services.platform_jobs import metadata
    documents = select(Document).where(Document.index_status.in_(("error", "processing")))
    sessions = select(PracticeSession).where(PracticeSession.status == "completed", PracticeSession.scoring_status.in_(("error", "pending")))
    errors = select(UsageEvent).where((UsageEvent.status == "error") | (
        (UsageEvent.status != "running") & UsageEvent.cost_usd.is_(None)) | (
        (UsageEvent.status == "running") & (UsageEvent.expires_at <= datetime.now(UTC))))
    jobs = select(PlatformJob)
    avatars = select(AvatarSession)
    if tenant_id:
        company(db, tenant_id)
        documents = documents.where(Document.tenant_id == tenant_id)
        sessions = sessions.where(PracticeSession.tenant_id == tenant_id)
        errors = errors.where(UsageEvent.tenant_id == tenant_id)
        jobs = jobs.where(PlatformJob.tenant_id == tenant_id)
        avatars = avatars.where(AvatarSession.tenant_id == tenant_id)
    return {"jobs": [metadata(j) for j in db.scalars(jobs.order_by(PlatformJob.created_at.desc()).limit(100))],
            "avatars": [row_out(a) for a in db.scalars(avatars.order_by(AvatarSession.created_at.desc()).limit(100))],
            "health_history": [row_out(h) for h in db.scalars(select(ServiceHealth).order_by(ServiceHealth.checked_at.desc()).limit(60))],
            "checked_at": datetime.now(UTC), "checks": checks, "backup": backup_report(db),
            "documents": [{"tenant_id": d.tenant_id, "project_id": d.project_id, "id": d.id,
                           "status": d.index_status} for d in db.scalars(documents.limit(100))],
            "sessions": [{"tenant_id": s.tenant_id, "id": s.id, "status": s.scoring_status,
                          "started_at": s.started_at} for s in db.scalars(sessions.order_by(PracticeSession.id.desc()).limit(100))],
            "events": [row_out(e) for e in db.scalars(errors.order_by(UsageEvent.created_at.desc()).limit(100))]}


def retry_allowed(db, tenant_id, target_id):
    available(db, tenant_id)
    count = db.scalar(select(func.count()).select_from(PlatformAudit).where(
        PlatformAudit.tenant_id == tenant_id, PlatformAudit.target_id == target_id,
        PlatformAudit.action == "operations.retry", PlatformAudit.created_at > datetime.now(UTC) - timedelta(hours=1))) or 0
    if count >= 3:
        raise ConflictError("Đã thử lại 3 lần trong giờ; cần kiểm tra nguyên nhân trước")


def retry_session(db, actor, tenant_id, session_id, reason):
    target = "session:" + str(session_id)
    session = db.scalar(select(PracticeSession).where(PracticeSession.tenant_id == tenant_id,
        PracticeSession.id == session_id).with_for_update())
    if not session:
        raise MissingError("Không tìm thấy tác vụ")
    retry_allowed(db, tenant_id, target)
    if session.scoring_status != "error" or session.status != "completed":
        raise ConflictError("Chỉ thử lại tác vụ chấm phiên đã kết thúc và đang lỗi")
    session.scoring_status, session.scoring_error = "pending", None
    audit(db, actor, "operations.retry", target, tenant_id=tenant_id, reason=reason)
    db.commit()
    from backend.services.evaluation import enqueue
    enqueue(tenant_id, session_id)
    return {"status": "pending"}


def retry_document(db, actor, tenant_id, project_id, document_id, reason):
    target = "document:" + project_id + "/" + document_id
    document = db.get(Document, (tenant_id, project_id, document_id), with_for_update=True)
    if not document:
        raise MissingError("Không tìm thấy tác vụ")
    retry_allowed(db, tenant_id, target)
    if document.index_status != "error" or not storage.managed_key(document.source_path):
        raise ConflictError("Chỉ thử lại tài liệu tải lên đang lỗi")
    document.index_status, document.index_error = "processing", None
    audit(db, actor, "operations.retry", target, tenant_id=tenant_id, reason=reason)
    db.commit()
    from backend.services.project_documents import enqueue
    enqueue(tenant_id, project_id, document_id)
    return {"status": "processing"}
