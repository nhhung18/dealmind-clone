"""Authenticated metadata context and transactional, content-free activity history."""
from contextlib import contextmanager
from contextvars import ContextVar

from sqlalchemy import event, inspect
from sqlalchemy.orm import Session

ACTOR = ContextVar("platform_actor", default=None)
SESSION_ID = ContextVar("platform_session", default=None)
JOB_ID = ContextVar("platform_job", default=None)


@contextmanager
def activity(actor=None, session_id=None, job_id=None):
    tokens = [(ACTOR, ACTOR.set(actor)), (SESSION_ID, SESSION_ID.set(session_id)), (JOB_ID, JOB_ID.set(job_id))]
    try:
        yield
    finally:
        for variable, token in reversed(tokens):
            variable.reset(token)


def capture(db, flush_context):
    from backend.db.models import AuditEntry, PlatformAudit
    from backend.services.ai_tracing import REQUEST_ID
    actor = ACTOR.get()
    entries = [row for row in db.new if isinstance(row, AuditEntry)]
    targets = {(row.tenant_id, row.target_type, row.target_id) for row in entries}
    for row in entries:
        operator = (row.data or {}).get("operator") or {}
        if not isinstance(operator, dict):
            operator = {}
        if operator.get("role") == "admin":
            continue  # Platform administration already writes its own audit in the same transaction.
        db.add(PlatformAudit(tenant_id=row.tenant_id, operator_id=row.actor_id,
            action=f"tenant.{row.kind}.{row.target_type}", target_id=row.target_id,
            changes={"request_id": str(REQUEST_ID.get()) if REQUEST_ID.get() else None}))
    if actor is None or actor.role == "admin":
        return
    tracked = {"users", "teams", "team_projects", "projects", "documents", "scenarios", "assignments",
               "certifications", "practice_sessions", "session_scores", "feedback", "document_reads",
               "lesson_completions", "tenant_settings", "rubric_versions"}
    for operation, rows in (("created", db.new), ("updated", db.dirty), ("deleted", db.deleted)):
        for row in list(rows):
            table = inspect(type(row)).local_table
            if table.name not in tracked or getattr(row, "tenant_id", None) != actor.tenant_id:
                continue
            state = inspect(row)
            changed = [key for key in state.attrs.keys() if state.attrs[key].history.has_changes()]
            if operation == "updated" and not changed:
                continue
            target = "/".join(str(getattr(row, col.name)) for col in table.primary_key if col.name != "tenant_id")
            singular = {"users": "user", "projects": "project", "documents": "document", "teams": "team",
                        "scenarios": "scenario", "practice_sessions": "session"}.get(table.name, table.name)
            if (actor.tenant_id, singular, target) in targets:
                continue
            db.add(PlatformAudit(tenant_id=actor.tenant_id, operator_id=actor.id,
                action=f"tenant.{table.name}.{operation}", target_id=target,
                changes={"fields": changed, "role": actor.role,
                         "request_id": str(REQUEST_ID.get()) if REQUEST_ID.get() else None}))


def install():
    if not event.contains(Session, "after_flush", capture):
        event.listen(Session, "after_flush", capture)


def http_failure(identity, request_id, method, route, status):
    from backend.db.base import get_sessionmaker
    from backend.db.models import PlatformAudit
    with get_sessionmaker()() as db:
        db.add(PlatformAudit(operator_id=identity[0], tenant_id=identity[1] if identity[2] != "admin" else None,
            action="http.failed", target_id=str(request_id), changes={"request_id": str(request_id),
            "method": method, "route": route, "status": status}))
        db.commit()
