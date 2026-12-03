"""Tenant lifecycle, billing and platform accountability."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, or_, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.db.models import (
    AuthSession,
    CompanyProfile,
    Document,
    PlatformAudit,
    PlatformNotice,
    PlatformPayment,
    PracticeSession,
    ServicePlan,
    ServiceRate,
    Tenant,
    TenantSubscription,
    User,
    UserSecurity,
)
from backend.services.auth import AuthError, hash_password

PERMISSIONS = {
    "owner": {"read", "company", "billing", "operations", "notice", "operators", "delete", "tracing"},
    "support": {"read", "company", "operations", "notice", "tracing"},
    "billing": {"read", "billing"},
    "viewer": {"read"},
}


class ForbiddenError(AuthError):
    status = 403


class MissingError(AuthError):
    status = 404


class ConflictError(AuthError):
    status = 409


def access_of(db: Session, user: User) -> str:
    security = db.get(UserSecurity, user.id)
    return security.platform_access if security else "owner"


def require(db: Session, user: User, permission: str) -> None:
    if user.role != "admin" or permission not in PERMISSIONS[access_of(db, user)]:
        raise ForbiddenError("Bạn không có quyền thực hiện thao tác nền tảng này")


def audit(db, actor, action, target_id, *, tenant_id=None, reason=None, changes=None):
    real = getattr(actor, "user", actor)
    from backend.services.ai_tracing import REQUEST_ID
    changes = {**(changes or {}), **({"request_id": str(REQUEST_ID.get())} if REQUEST_ID.get() else {})}
    db.add(PlatformAudit(operator_id=real.id if real else None, tenant_id=tenant_id if tenant_id is not None else (real.tenant_id if real and real.role != "admin" else None), action=action,
                         target_id=str(target_id), reason=reason, changes=changes or {}))


def company(db, tenant_id, *, lock=False):
    query = select(Tenant).where(Tenant.id == tenant_id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    tenant = db.scalar(query)
    if not tenant:
        raise MissingError("Không tìm thấy công ty")
    return tenant


def profile(db, tenant_id, *, create=False):
    tenant = company(db, tenant_id)
    row = db.get(CompanyProfile, tenant_id)
    if row is None and create:
        row = CompanyProfile(tenant_id=tenant_id, status="active" if tenant.is_active else "suspended")
        db.add(row)
        db.flush()
    return row


def effective_plan(db, tenant_id):
    row = db.get(CompanyProfile, tenant_id)
    if not row or not row.plan_code:
        return None
    subscription = db.get(TenantSubscription, tenant_id)
    code = row.plan_code
    if (subscription and subscription.plan_code and code == subscription.plan_code
        and (not subscription.paid_until or subscription.paid_until <= datetime.now(UTC))):
        code = "PLAN_FREE"
    return db.get(ServicePlan, code)


def effective_limits(db, tenant_id):
    row = db.get(CompanyProfile, tenant_id)
    if not row:
        return {}
    plan = effective_plan(db, tenant_id)
    limits = {**(plan.limits if plan else {}), **(row.limits or {})}
    if row.extra_until and row.extra_until > datetime.now(UTC):
        for key, value in (row.extra_limits or {}).items():
            if value is not None and limits.get(key) is not None:
                limits[key] = str(Decimal(str(limits[key])) + Decimal(str(value))) if key == "budget_usd" else limits[key] + value
    return limits


def profile_out(db, tenant_id):
    tenant = company(db, tenant_id)
    row = profile(db, tenant_id)
    fields = ("status", "contact_name", "contact_email", "contact_phone", "notes", "status_reason",
              "starts_on", "ends_on", "plan_code", "limits", "extra_limits", "extra_until",
              "audio_retention_days", "data_retention_days", "deletion_requested_at", "deletion_due_at", "deleted_at",
              "created_at")
    data = {key: getattr(row, key) if row else None for key in fields}
    data["status"] = data["status"] or ("active" if tenant.is_active else "suspended")
    data["limits"], data["extra_limits"] = data["limits"] or {}, data["extra_limits"] or {}
    today = datetime.now(UTC).date()
    access_state = ("deleted" if row and row.deleted_at else "pending_deletion" if row and row.deletion_due_at
                    else "suspended" if not tenant.is_active else "expired" if row and row.ends_on and row.ends_on < today
                    else "scheduled" if row and row.starts_on and row.starts_on > today else "available")
    active_admins = list(db.scalars(select(User).where(User.tenant_id == tenant_id,
                                                    User.role == "company_admin", User.is_active)))
    def count(model, *filters):
        return db.scalar(select(func.count()).select_from(model).where(model.tenant_id == tenant_id, *filters)) or 0
    return {"tenant_id": tenant_id, **data, "access_state": access_state, "effective_limits": effective_limits(db, tenant_id),
            "onboarding": {"admin_created": bool(active_admins),
                           "admin_logged_in": any(u.last_login_at for u in active_admins),
                           "staff_created": count(User, User.role == "trainee", User.is_active) > 0,
                           "document_uploaded": count(Document, Document.index_status == "ready") > 0,
                           "first_practice": count(PracticeSession) > 0}}


def update_profile(db, actor, tenant_id, values):
    tenant = company(db, tenant_id, lock=True)
    row = profile(db, tenant_id, create=True)
    if row.deleted_at:
        raise ConflictError("Công ty đã được xóa dữ liệu, không thể khôi phục truy cập")
    if row.deletion_due_at:
        raise ConflictError("Hủy yêu cầu xóa trước khi thay đổi hồ sơ hoặc mở lại công ty")
    reason = values.pop("reason")
    if values.get("status") is None:
        values.pop("status", None)
    if values.get("plan_code"):
        plan = db.get(ServicePlan, values["plan_code"])
        if not plan or (not plan.is_active and values["plan_code"] != row.plan_code):
            raise ConflictError("Gói dịch vụ không tồn tại hoặc đã ngừng cấp")
    starts, ends = values.get("starts_on", row.starts_on), values.get("ends_on", row.ends_on)
    if starts and ends and ends < starts:
        raise ConflictError("Ngày hết hạn phải từ ngày bắt đầu trở đi")
    if values.get("status", row.status) == "trial" and not ends:
        raise ConflictError("Công ty dùng thử phải có ngày hết hạn")
    extra = values.get("extra_limits", row.extra_limits)
    until = values.get("extra_until", row.extra_until)
    if ("extra_limits" in values or "extra_until" in values) and extra and (not until or until <= datetime.now(UTC)):
        raise ConflictError("Hạn mức bổ sung phải có thời hạn trong tương lai")
    changes = {}
    for key, value in values.items():
        old = getattr(row, key)
        if old != value:
            changes[key] = [json_value(old), json_value(value)]
            setattr(row, key, value if value is not None or key not in ("limits", "extra_limits") else {})
    if "status" in values:
        row.status_reason = reason
        tenant.is_active = row.status in ("trial", "active")
        if not tenant.is_active:
            revoke_company(db, tenant_id)
    audit(db, actor, "company.profile", tenant_id, tenant_id=tenant_id, reason=reason, changes=changes)
    db.commit()
    return profile_out(db, tenant_id)


def json_value(value):
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, (Decimal, UUID)):
        return str(value)
    return value


def revoke_company(db, tenant_id):
    members = select(User.id).where(User.tenant_id == tenant_id, User.role != "admin")
    db.execute(update(AuthSession).where(AuthSession.user_id.in_(members), AuthSession.revoked_at.is_(None))
               .values(revoked_at=datetime.now(UTC)))


def row_out(row):
    return {col.name: json_value(getattr(row, col.name)) for col in row.__table__.columns}


def save_plan(db, actor, body):
    row = db.get(ServicePlan, body["code"])
    before = row_out(row) if row else None
    if row is None:
        row = ServicePlan(**body)
        db.add(row)
    else:
        for key, value in body.items():
            setattr(row, key, value)
    db.flush()
    audit(db, actor, "plan.save", row.code, changes={"before": before, "after": row_out(row)})
    db.commit()
    return row_out(row)


def add_payment(db, actor, tenant_id, body):
    company(db, tenant_id)
    row = PlatformPayment(tenant_id=tenant_id, created_by=actor.id, source="manual", **body)
    db.add(row)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Mã giao dịch đã được ghi nhận cho công ty này") from exc
    audit(db, actor, "payment.record", row.id, tenant_id=tenant_id,
          changes={"reference": row.reference, "amount_minor": row.amount_minor, "currency": row.currency})
    db.commit()
    return row_out(row)


def add_rate(db, actor, body):
    row = ServiceRate(**body)
    db.add(row)
    db.flush()
    audit(db, actor, "rate.create", row.id, changes=row_out(row))
    db.commit()
    return row_out(row)


def add_notice(db, actor, body):
    if body.get("tenant_id"):
        company(db, body["tenant_id"])
    row = PlatformNotice(created_by=actor.id, **body)
    db.add(row)
    db.flush()
    audit(db, actor, "notice.create", row.id, tenant_id=row.tenant_id, changes={"title": row.title})
    db.commit()
    return row_out(row)


def cancel_notice(db, actor, notice_id):
    row = db.get(PlatformNotice, notice_id)
    if not row:
        raise MissingError("Không tìm thấy thông báo")
    row.cancelled_at = datetime.now(UTC)
    audit(db, actor, "notice.cancel", row.id, tenant_id=row.tenant_id)
    db.commit()


def notices_for(db, user):
    now = datetime.now(UTC)
    return [row_out(row) for row in db.scalars(select(PlatformNotice).where(
        or_(PlatformNotice.tenant_id.is_(None), PlatformNotice.tenant_id == user.tenant_id),
        PlatformNotice.cancelled_at.is_(None), PlatformNotice.starts_at <= now, PlatformNotice.expires_at > now,
    ).order_by(PlatformNotice.created_at.desc()).limit(20))]


def list_audit(db, *, tenant_id=None, operator_id=None, action=None, offset=0, limit=50):
    query = select(PlatformAudit)
    if tenant_id:
        query = query.where(PlatformAudit.tenant_id == tenant_id)
    if operator_id:
        query = query.where(PlatformAudit.operator_id == operator_id)
    if action:
        query = query.where(PlatformAudit.action == action)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(query.order_by(PlatformAudit.created_at.desc(), PlatformAudit.id).offset(offset).limit(limit))
    return {"items": [row_out(r) for r in rows], "total": total, "offset": offset, "limit": limit}


def operators(db):
    return [{"id": str(u.id), "email": u.email, "full_name": u.full_name, "is_active": u.is_active,
             "last_login_at": u.last_login_at, "access": access_of(db, u)}
            for u, s in db.execute(select(User, UserSecurity).outerjoin(UserSecurity, UserSecurity.user_id == User.id)
                                  .where(User.role == "admin").order_by(User.created_at))]


def add_operator(db, actor, body):
    user = User(tenant_id=actor.tenant_id, email=body["email"], full_name=body["full_name"], role="admin",
                password_hash=hash_password(body["password"]))
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Email đã được dùng") from exc
    db.add(UserSecurity(user_id=user.id, tenant_id=user.tenant_id, platform_access=body["access"],
                        must_change_password=True))
    audit(db, actor, "operator.create", user.id, changes={"email": user.email, "access": body["access"]})
    db.commit()
    return next(u for u in operators(db) if u["id"] == str(user.id))


def update_operator(db, actor, user_id, body):
    # Serialize changes to the owner set, including concurrent requests by different owners.
    db.execute(text("SELECT pg_advisory_xact_lock(480001)"))
    user = db.scalar(select(User).where(User.id == user_id, User.role == "admin").with_for_update())
    if not user:
        raise MissingError("Không tìm thấy quản trị viên nền tảng")
    security = db.get(UserSecurity, user.id)
    before = {"is_active": user.is_active, "access": access_of(db, user)}
    active = body.get("is_active") if body.get("is_active") is not None else user.is_active
    access = body.get("access") or before["access"]
    if user.id == actor.id and (not active or access != "owner"):
        raise ConflictError("Không thể tự khóa hoặc tự hạ quyền")
    if user.is_active and before["access"] == "owner" and (not active or access != "owner"):
        if sum(u["is_active"] and u["access"] == "owner" for u in operators(db)) <= 1:
            raise ConflictError("Phải còn ít nhất một chủ nền tảng đang hoạt động")
    if not security:
        security = UserSecurity(user_id=user.id, tenant_id=user.tenant_id)
        db.add(security)
    security.platform_access = access
    user.is_active = active
    if not active or access != before["access"]:
        db.execute(update(AuthSession).where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
                   .values(revoked_at=datetime.now(UTC)))
    audit(db, actor, "operator.update", user.id, reason=body["reason"],
          changes={"before": before, "after": {"is_active": active, "access": access}})
    db.commit()
    return next(u for u in operators(db) if u["id"] == str(user.id))


def schedule_deletion(db, actor, tenant_id, body):
    tenant = company(db, tenant_id, lock=True)
    if body["confirmation"] != tenant.name:
        raise ConflictError("Nhập đúng tên công ty để xác nhận")
    if db.scalar(select(User.id).where(User.tenant_id == tenant_id, User.role == "admin").limit(1)):
        raise ConflictError("Không xóa công ty chứa tài khoản quản trị nền tảng")
    row = profile(db, tenant_id, create=True)
    if row.deleted_at or row.deletion_due_at:
        raise ConflictError("Công ty đã có yêu cầu xóa hoặc đã xóa dữ liệu")
    now = datetime.now(UTC)
    row.deletion_requested_at, row.deletion_due_at = now, now + timedelta(days=body["grace_days"])
    row.status, row.status_reason, tenant.is_active = "terminated", body["reason"], False
    revoke_company(db, tenant_id)
    audit(db, actor, "company.deletion_requested", tenant_id, tenant_id=tenant_id, reason=body["reason"],
          changes={"due_at": row.deletion_due_at.isoformat()})
    db.commit()
    return profile_out(db, tenant_id)


def cancel_deletion(db, actor, tenant_id, reason):
    company(db, tenant_id, lock=True)
    row = profile(db, tenant_id)
    if not row or row.deleted_at or not row.deletion_due_at:
        raise ConflictError("Không có yêu cầu xóa có thể hủy")
    if row.deletion_due_at <= datetime.now(UTC):
        raise ConflictError("Yêu cầu đã đến hạn; cần kiểm tra tác vụ bảo trì")
    row.deletion_requested_at = row.deletion_due_at = None
    row.status = "suspended"
    audit(db, actor, "company.deletion_cancelled", tenant_id, tenant_id=tenant_id, reason=reason)
    db.commit()
    return profile_out(db, tenant_id)


def record_backup(db, actor, body):
    now = datetime.now(UTC)
    if body["backup_at"] > now or (body.get("restore_checked_at") and body["restore_checked_at"] > now):
        raise ConflictError("Không ghi nhận kiểm tra backup trong tương lai")
    audit(db, actor, "backup.report", "platform", changes={k: json_value(v) for k, v in body.items()})
    db.commit()
    return body


def backup_report(db):
    row = db.scalar(select(PlatformAudit).where(PlatformAudit.action == "backup.report")
                    .order_by(PlatformAudit.created_at.desc()).limit(1))
    return {"report": row.changes if row else None, "recorded_at": row.created_at if row else None}


