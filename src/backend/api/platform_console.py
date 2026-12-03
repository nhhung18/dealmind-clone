"""Platform console endpoints; every write checks a specific platform permission."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import AwareDatetime, Field
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from backend.api.platform import _run, platform_permission, require_platform_admin
from backend.db.base import get_db
from backend.db.models import (
    CompanyProfile,
    PlatformNotice,
    PlatformPayment,
    ServicePlan,
    ServiceRate,
    Tenant,
    UsageEvent,
    User,
)
from backend.models.platform_console import (
    BackupReport,
    DeletionRequest,
    NoticeInput,
    OperatorCreate,
    OperatorUpdate,
    PaymentInput,
    PlanInput,
    ProfileUpdate,
    RateInput,
    Reason,
)
from backend.services import platform, platform_operations, platform_usage, security
from backend.services import platform_console as svc

router = APIRouter(prefix="/platform", tags=["platform-console"])
Admin, DB = Depends(require_platform_admin), Depends(get_db)
Company = Depends(platform_permission("company"))
Billing = Depends(platform_permission("billing"))
Owner = Depends(platform_permission("operators"))
Operations = Depends(platform_permission("operations"))


@router.get("/companies")
def companies(q: str = Query(default="", max_length=120), status: str | None = None,
              offset: int = Query(default=0, ge=0), limit: int = Query(default=20, ge=1, le=100),
              admin: User = Admin, db: Session = DB):
    query = select(Tenant.id).outerjoin(CompanyProfile, CompanyProfile.tenant_id == Tenant.id)
    if q:
        query = query.where(Tenant.name.icontains(q, autoescape=True) | Tenant.id.icontains(q, autoescape=True))
    if status:
        if status not in ("trial", "active", "suspended", "terminated", "expired", "expiring"):
            raise HTTPException(422, "Trạng thái không hợp lệ")
        if status in ("expired", "expiring"):
            today = datetime.now(UTC).date()
            date_filter = CompanyProfile.ends_on < today if status == "expired" else CompanyProfile.ends_on.between(today, today + timedelta(days=7))
            query = query.where(date_filter, CompanyProfile.deleted_at.is_(None))
        else:
            query = query.where(func.coalesce(CompanyProfile.status, case((Tenant.is_active, "active"), else_="suspended")) == status)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    ids = list(db.scalars(query.order_by(Tenant.name, Tenant.id).offset(offset).limit(limit)))
    return {"items": [{**t, "profile": svc.profile_out(db, t["id"])} for t in platform.list_tenants(db, ids)],
            "total": total, "offset": offset, "limit": limit}


@router.get("/tenants/{tenant_id}/profile")
def profile(tenant_id: str, admin: User = Admin, db: Session = DB):
    return _run(svc.profile_out, db, tenant_id)


@router.patch("/tenants/{tenant_id}/profile")
def update_profile(tenant_id: str, body: ProfileUpdate, admin: User = Admin, db: Session = DB):
    values = body.model_dump(exclude_unset=True)
    # Keep Decimal in dates/fields; JSON limits serialize budgets as exact decimal strings.
    for key in ("limits", "extra_limits"):
        if key in values and values[key] is not None:
            values[key] = getattr(body, key).model_dump(mode="json", exclude_unset=True)
    if any(key in values for key in ("plan_code", "limits", "extra_limits", "extra_until")):
        _run(svc.require, db, admin, "billing")
    if any(key in values for key in ("audio_retention_days", "data_retention_days")):
        _run(svc.require, db, admin, "delete")
    if any(key not in ("reason", "plan_code", "limits", "extra_limits", "extra_until", "starts_on", "ends_on") for key in values):
        _run(svc.require, db, admin, "company")
    if any(key in values for key in ("starts_on", "ends_on")) and svc.access_of(db, admin) not in ("owner", "support", "billing"):
        raise HTTPException(403, "Không có quyền gia hạn sử dụng")
    return _run(svc.update_profile, db, admin, tenant_id, values)


@router.get("/plans")
def plans(admin: User = Admin, db: Session = DB):
    return [svc.row_out(p) for p in db.scalars(select(ServicePlan).order_by(ServicePlan.name))]


@router.post("/plans")
def save_plan(body: PlanInput, admin: User = Billing, db: Session = DB):
    return _run(svc.save_plan, db, admin, body.model_dump(mode="json"))


@router.get("/tenants/{tenant_id}/payments")
def payments(tenant_id: str, admin: User = Admin, db: Session = DB):
    _run(svc.company, db, tenant_id)
    return [svc.row_out(p) for p in db.scalars(select(PlatformPayment).where(PlatformPayment.tenant_id == tenant_id)
                                             .order_by(PlatformPayment.paid_on.desc()).limit(200))]


@router.post("/tenants/{tenant_id}/payments", status_code=201)
def add_payment(tenant_id: str, body: PaymentInput, admin: User = Billing, db: Session = DB):
    return _run(svc.add_payment, db, admin, tenant_id, body.model_dump())


@router.get("/revenue")
def revenue(tenant_id: str | None = Query(default=None, max_length=120), since: date | None = None,
            until: date | None = None, mode: Literal["all", "real", "test", "unknown"] = "all",
            offset: int = Query(default=0, ge=0), limit: int = Query(default=50, ge=1, le=200),
            admin: User = Admin, db: Session = DB):
    from backend.services.platform_revenue import report
    return _run(report, db, tenant_id=tenant_id, since=since, until=until, mode=mode, offset=offset, limit=limit)


@router.get("/rates")
def rates(admin: User = Admin, db: Session = DB):
    return [svc.row_out(p) for p in db.scalars(select(ServiceRate).order_by(ServiceRate.created_at.desc()).limit(500))]


@router.post("/rates", status_code=201)
def add_rate(body: RateInput, admin: User = Billing, db: Session = DB):
    return _run(svc.add_rate, db, admin, body.model_dump())


@router.get("/usage")
def usage(tenant_id: str | None = None, since: AwareDatetime | None = None, until: AwareDatetime | None = None,
          admin: User = Admin, db: Session = DB):
    return _run(platform_usage.usage_report, db, tenant_id=tenant_id, since=since, until=until)


class Reconcile(Reason):
    cost_usd: Decimal = Field(ge=0, le=1000000, decimal_places=8)


@router.post("/usage/{event_id}/reconcile")
def reconcile(event_id: UUID, body: Reconcile, admin: User = Billing, db: Session = DB):
    event = db.get(UsageEvent, event_id, with_for_update=True)
    if not event or (event.status == "running" and event.expires_at > datetime.now(UTC)):
        raise HTTPException(409, "Chỉ đối soát chi phí tác vụ đã kết thúc")
    svc.audit(db, admin, "usage.reconcile", event_id, tenant_id=event.tenant_id, reason=body.reason,
              changes={"before": str(event.cost_usd) if event.cost_usd is not None else None, "after": str(body.cost_usd)})
    event.cost_usd = body.cost_usd
    if event.status == "running":
        event.status, event.error_code = "error", "ReconciledStale"
    db.commit()
    return svc.row_out(event)


@router.get("/usage/{event_id}")
def usage_event(event_id: UUID, admin: User = Admin, db: Session = DB):
    row = db.get(UsageEvent, event_id)
    if not row:
        raise HTTPException(404, "Không tìm thấy mã yêu cầu")
    return svc.row_out(row)


@router.get("/audit")
def audit(tenant_id: str | None = None, operator_id: UUID | None = None, action: str | None = None,
          offset: int = Query(default=0, ge=0), limit: int = Query(default=50, ge=1, le=200),
          admin: User = Admin, db: Session = DB):
    return svc.list_audit(db, tenant_id=tenant_id, operator_id=operator_id, action=action, offset=offset, limit=limit)


@router.get("/operations")
def operations(tenant_id: str | None = None, admin: User = Admin, db: Session = DB):
    return _run(platform_operations.overview, db, tenant_id)


@router.post("/tenants/{tenant_id}/retry-sessions/{session_id}", status_code=202)
def retry_session(tenant_id: str, session_id: int, body: Reason, admin: User = Operations, db: Session = DB):
    return _run(platform_operations.retry_session, db, admin, tenant_id, session_id, body.reason)


@router.post("/tenants/{tenant_id}/retry-documents/{project_id}/{document_id}", status_code=202)
def retry_document(tenant_id: str, project_id: str, document_id: str, body: Reason,
                   admin: User = Operations, db: Session = DB):
    return _run(platform_operations.retry_document, db, admin, tenant_id, project_id, document_id, body.reason)


@router.get("/notices")
def notices(admin: User = Admin, db: Session = DB):
    return [svc.row_out(n) for n in db.scalars(select(PlatformNotice).order_by(PlatformNotice.created_at.desc()).limit(200))]


@router.post("/notices", status_code=201)
def notice(body: NoticeInput, admin: User = Depends(platform_permission("notice")), db: Session = DB):
    return _run(svc.add_notice, db, admin, body.model_dump())


@router.delete("/notices/{notice_id}", status_code=204)
def cancel_notice(notice_id: UUID, admin: User = Depends(platform_permission("notice")), db: Session = DB):
    _run(svc.cancel_notice, db, admin, notice_id)
    return Response(status_code=204)


@router.get("/operators")
def operators(admin: User = Owner, db: Session = DB):
    return svc.operators(db)


@router.post("/operators", status_code=201)
def operator(body: OperatorCreate, admin: User = Owner, db: Session = DB):
    return _run(svc.add_operator, db, admin, body.model_dump())


@router.patch("/operators/{user_id}")
def update_operator(user_id: UUID, body: OperatorUpdate, admin: User = Owner, db: Session = DB):
    return _run(svc.update_operator, db, admin, user_id, body.model_dump(exclude_unset=True))


@router.post("/tenants/{tenant_id}/admins/{user_id}/invitation")
def invitation(tenant_id: str, user_id: UUID, response: Response, admin: User = Company, db: Session = DB):
    user = db.scalar(select(User).where(User.tenant_id == tenant_id, User.id == user_id, User.role == "company_admin"))
    if not user or not user.is_active:
        raise HTTPException(404, "Không tìm thấy quản trị viên công ty đang hoạt động")
    response.headers["Cache-Control"] = "no-store"
    return _run(security.issue_activation, db, admin, user)


@router.post("/tenants/{tenant_id}/deletion")
def request_deletion(tenant_id: str, body: DeletionRequest, admin: User = Depends(platform_permission("delete")), db: Session = DB):
    return _run(svc.schedule_deletion, db, admin, tenant_id, body.model_dump())


@router.post("/tenants/{tenant_id}/deletion/cancel")
def cancel_deletion(tenant_id: str, body: Reason, admin: User = Depends(platform_permission("delete")), db: Session = DB):
    return _run(svc.cancel_deletion, db, admin, tenant_id, body.reason)


@router.post("/backups")
def backup(body: BackupReport, admin: User = Operations, db: Session = DB):
    return _run(svc.record_backup, db, admin, body.model_dump())


@router.get("/notices/{notice_id}/statistics")
def notice_statistics(notice_id: UUID, admin: User = Admin, db: Session = DB):
    from backend.services.platform_notices import statistics
    return _run(statistics, db, notice_id)


@router.get("/tenants/{tenant_id}/quota")
def company_quota(tenant_id: str, admin: User = Admin, db: Session = DB):
    from backend.services.platform_quota import snapshot
    return _run(snapshot, db, tenant_id)


@router.get("/requests/{request_id}")
def request_events(request_id: UUID, admin: User = Operations, db: Session = DB):
    from backend.db.models import PlatformAudit, PlatformJob
    from backend.services.platform_jobs import metadata
    return {"request_id": str(request_id), "limit": 200,
        "events": [svc.row_out(row) for row in db.scalars(select(UsageEvent).where(UsageEvent.request_id == request_id)
            .order_by(UsageEvent.created_at).limit(200))],
        "audit": [svc.row_out(row) for row in db.scalars(select(PlatformAudit).where(
            PlatformAudit.changes["request_id"].astext == str(request_id)).order_by(PlatformAudit.created_at).limit(200))],
        "jobs": [metadata(row) for row in db.scalars(select(PlatformJob).where(PlatformJob.request_id == request_id)
            .order_by(PlatformJob.created_at).limit(200))]}


@router.post("/jobs/{job_id}/retry", status_code=202)
def retry_job(job_id: UUID, body: Reason, admin: User = Operations, db: Session = DB):
    from backend.db.models import PlatformJob
    from backend.db.models import User as Account
    from backend.services import platform_jobs
    from backend.services.platform_events import activity
    job = db.get(PlatformJob, job_id, with_for_update=True)
    if not job:
        raise HTTPException(404, "Không tìm thấy tác vụ")
    if job.status != "failed" or job.kind != "scenario":
        raise HTTPException(409, "Chỉ thử lại tác vụ tạo kịch bản đang lỗi; tài liệu/điểm dùng thao tác tương ứng")
    _run(platform_operations.retry_allowed, db, job.tenant_id, "job:" + job.target_id)
    actor = db.get(Account, job.actor_id) if job.actor_id else None
    if not actor or not actor.is_active or actor.role != "lead":
        raise HTTPException(409, "Người tạo tác vụ không còn quyền sử dụng")
    from backend.services.project_documents import project as check_project
    from backend.services.scenario_publication import studio_project_id
    project_id = _run(studio_project_id, db, actor, job.project_id)
    _run(check_project, db, actor, project_id)
    svc.audit(db, admin, "operations.retry", "job:" + job.target_id, tenant_id=job.tenant_id, reason=body.reason)
    with activity(actor):
        retry = platform_jobs.create(db, job.tenant_id, job.kind, job.target_id, project_id=job.project_id, payload=job.payload)
    result = platform_jobs.metadata(retry)
    retry_id = retry.id
    db.commit()
    platform_jobs.dispatch(retry_id, retry.kind)
    return result
