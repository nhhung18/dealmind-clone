"""Durable metadata; expired running work requires review before an explicit retry."""
from contextvars import copy_context
from datetime import UTC, datetime, timedelta
from threading import Event, Thread

from sqlalchemy import func, select, text, update

from backend.db.base import get_sessionmaker
from backend.db.models import Document, PlatformJob, PracticeSession, User
from backend.services.ai_tracing import REQUEST_ID
from backend.services.platform_events import ACTOR, activity
from backend.services.platform_usage import tenant_scope

LEASE = timedelta(minutes=5)


def metadata(job):
    return {c.name: getattr(job, c.name) for c in PlatformJob.__table__.columns if c.name not in ("payload", "result")}


def create(db, tenant, kind, target, *, project_id=None, payload=None):
    actor = ACTOR.get()
    if kind == "index":
        target = project_id + "/" + str(target)
    db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
               {"key": f"job:{tenant}:{kind}:{target}"})
    existing = db.scalar(select(PlatformJob).where(PlatformJob.tenant_id == tenant,
        PlatformJob.kind == kind, PlatformJob.target_id == str(target), PlatformJob.status.in_(("queued", "running"))))
    if existing:
        return existing
    attempt = (db.scalar(select(func.max(PlatformJob.attempt)).where(PlatformJob.tenant_id == tenant,
        PlatformJob.kind == kind, PlatformJob.target_id == str(target))) or 0) + 1
    job = PlatformJob(tenant_id=tenant, kind=kind, target_id=str(target), project_id=project_id,
        actor_id=actor.id if actor else None, request_id=REQUEST_ID.get(), attempt=attempt, payload=payload or {})
    db.add(job)
    db.flush()
    return job


def enqueue(tenant, kind, target, *, project_id=None, payload=None):
    with get_sessionmaker()() as db:
        job = create(db, tenant, kind, target, project_id=project_id, payload=payload)
        job_id = job.id
        db.commit()
    dispatch(job_id, kind)
    return job_id


def dispatch(job_id, kind):
    if kind == "scoring":
        from backend.services import evaluation
        pool = evaluation.POOL
    elif kind == "index":
        from backend.services import project_documents
        pool = project_documents.POOL
    else:
        from src.api import scenario
        pool = scenario._build_pool
    try:
        pool.submit(copy_context().run, run, job_id)
    except RuntimeError:
        pass  # Persisted queued jobs are recovered on startup.


def heartbeat(job_id, stop):
    while not stop.wait(30):
        try:
            with get_sessionmaker()() as db:
                db.execute(update(PlatformJob).where(PlatformJob.id == job_id, PlatformJob.status == "running")
                           .values(lease_until=datetime.now(UTC) + LEASE))
                db.commit()
        except Exception:
            return  # A lost lease is surfaced as interrupted, never silently re-executed.


def run(job_id):
    with get_sessionmaker()() as db:
        now = datetime.now(UTC)
        claimed = db.scalar(update(PlatformJob).where(PlatformJob.id == job_id, PlatformJob.status == "queued")
            .values(status="running", started_at=now, lease_until=now + LEASE).returning(PlatformJob.id))
        db.commit()
        if not claimed:
            return
        job = db.get(PlatformJob, job_id)
        tenant, kind, target, project, payload, request_id = (job.tenant_id, job.kind, job.target_id,
            job.project_id, job.payload, job.request_id)
        if kind == "index":
            target = target.removeprefix(project + "/")
        actor_id = job.actor_id
        actor = db.get(User, actor_id) if actor_id else None
        if actor:
            db.expunge(actor)
    stop = Event()
    timer = Thread(target=heartbeat, args=(job_id, stop), daemon=True)
    timer.start()
    token = REQUEST_ID.set(request_id)
    result, error = None, None
    try:
        with activity(actor, session_id=int(target) if kind == "scoring" else None, job_id=job_id), tenant_scope(tenant):
            if kind == "scoring":
                from backend.services.evaluation import evaluate_session
                with get_sessionmaker()() as db:
                    session = evaluate_session(db, tenant, int(target))
                    if not session or session.scoring_status == "error":
                        raise RuntimeError("ScoringFailed")
            elif kind == "index":
                from backend.services.project_documents import index_document
                index_document(tenant, project, target)
                with get_sessionmaker()() as db:
                    document = db.get(Document, (tenant, project, target))
                    if not document or document.index_status != "ready":
                        raise RuntimeError("IndexingFailed")
            else:
                from backend.services.ai_tracing import span
                from src.api.scenario import BuildRequest, api_build
                with span("scenario.build", tenant_id=tenant, force_root=True):
                    if actor_id and not actor:
                        raise PermissionError("ScenarioAccessRevoked")
                    if actor:
                        from backend.services.platform_usage import available
                        from backend.services.project_documents import project as check_project
                        from backend.services.scenario_publication import studio_project_id
                        with get_sessionmaker()() as db:
                            available(db, tenant)
                            if not actor.is_active or actor.role != "lead" or actor.tenant_id != tenant:
                                raise PermissionError("ScenarioAccessRevoked")
                            project_id = studio_project_id(db, actor, project)
                            check_project(db, actor, project_id)
                    result = api_build(BuildRequest.model_validate(payload))
    except Exception as exc:
        error = type(exc).__name__
    finally:
        stop.set()
        timer.join(timeout=2)
        REQUEST_ID.reset(token)
    with get_sessionmaker()() as db:
        row = db.get(PlatformJob, job_id, with_for_update=True)
        if row and row.status == "running":
            if error:
                fail_target(db, row)
            row.status, row.error_code, row.result = "failed" if error else "succeeded", error, result
            row.finished_at, row.lease_until = datetime.now(UTC), None
            db.commit()


def fail_target(db, job):
    if job.kind == "scoring":
        row = db.get(PracticeSession, int(job.target_id), with_for_update=True)
        if row and row.tenant_id == job.tenant_id and row.scoring_status == "pending":
            row.scoring_status, row.scoring_error = "error", "Tác vụ bị gián đoạn hoặc thất bại; cần thử lại"
    elif job.kind == "index":
        row = db.get(Document, (job.tenant_id, job.project_id, job.target_id.removeprefix(job.project_id + "/")), with_for_update=True)
        if row and row.index_status == "processing":
            row.index_status, row.index_error = "error", "Tác vụ bị gián đoạn hoặc thất bại; cần thử lại"


def recover():
    with get_sessionmaker()() as db:
        expired = list(db.scalars(select(PlatformJob).where(PlatformJob.status == "running",
            PlatformJob.lease_until <= datetime.now(UTC)).with_for_update(skip_locked=True)))
        for job in expired:
            job.status, job.error_code, job.finished_at, job.lease_until = "failed", "WorkerInterrupted", datetime.now(UTC), None
            fail_target(db, job)
        db.commit()
        queued = db.execute(select(PlatformJob.id, PlatformJob.kind).where(PlatformJob.status == "queued")).all()
    for job_id, kind in queued:
        dispatch(job_id, kind)
    return len(queued)
