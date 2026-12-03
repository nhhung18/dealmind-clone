"""System operations: companies, their company admin accounts and usage — not company internals."""

from datetime import UTC, datetime, timedelta, timezone

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.db.models import (
    AuditEntry,
    AuthSession,
    CompanyProfile,
    Document,
    PracticeSession,
    Project,
    ReviewItem,
    RubricAxis,
    RubricVersion,
    ScoreOverride,
    ServicePlan,
    SessionScore,
    Tenant,
    TenantSettings,
    User,
)
from backend.services import users
from backend.services.auth import (
    AuthError,
    hash_password,
)
from backend.services.tenancy import ScopedActor, audit_data


class ConflictError(AuthError):
    status = 409


class NotFoundError(AuthError):
    status = 404


def _audit(db, actor, tenant_id, target_type, target_id, detail):
    from backend.services.platform_console import audit
    audit(db, actor, "company." + target_type, target_id, tenant_id=tenant_id, reason=detail)
    real = getattr(actor, "user", actor)
    db.add(AuditEntry(
        tenant_id=tenant_id, actor_id=real.id if real.tenant_id == tenant_id else None,
        kind="config", target_type=target_type, target_id=str(target_id), detail=detail, data=audit_data(actor),
    ))


def list_tenants(db: Session, tenant_ids: list[str] | None = None) -> list[dict]:
    counts = {}
    for name, model in (("user", User), ("project", Project), ("document", Document), ("session", PracticeSession)):
        query = select(model.tenant_id, func.count()).group_by(model.tenant_id)
        if tenant_ids is not None:
            query = query.where(model.tenant_id.in_(tenant_ids))
        if model is User:
            query = query.where(User.role != "admin")
        counts[name] = dict(db.execute(query).all())
    admins: dict[str, list[User]] = {}
    admin_query = select(User).where(User.role == "company_admin", User.is_active).order_by(User.created_at, User.id)
    tenant_query = select(Tenant).order_by(Tenant.name, Tenant.id)
    if tenant_ids is not None:
        admin_query = admin_query.where(User.tenant_id.in_(tenant_ids))
        tenant_query = tenant_query.where(Tenant.id.in_(tenant_ids))
    for admin in db.scalars(admin_query):
        admins.setdefault(admin.tenant_id, []).append(admin)
    return [{
        "id": t.id, "name": t.name, "is_active": t.is_active,
        "admin_email": admins[t.id][0].email if t.id in admins else None,
        "admin_name": admins[t.id][0].full_name if t.id in admins else None,
        "admin_count": len(admins.get(t.id, [])),
        **{f"{key}_count": values.get(t.id, 0) for key, values in counts.items()},
    } for t in db.scalars(tenant_query)]


def get_tenant(db: Session, tenant_id: str) -> dict:
    tenant = next(iter(list_tenants(db, [tenant_id])), None)
    if tenant is None:
        raise NotFoundError("Không tìm thấy công ty")
    return tenant


def create_tenant(db: Session, actor: User, *, id, name, admin_email, admin_name, admin_password) -> dict:
    if db.get(Tenant, id) is not None:
        raise ConflictError("Mã công ty đã tồn tại")
    tenant = Tenant(id=id, name=name)
    db.add(tenant)
    try:
        db.flush()
        company_admin = User(tenant_id=id, email=admin_email, full_name=admin_name, role="company_admin",
                             password_hash=hash_password(admin_password))
        db.add(company_admin)
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Mã công ty hoặc email quản trị công ty đã được dùng") from exc
    db.add(TenantSettings(tenant_id=id))
    if db.get(ServicePlan, "PLAN_FREE"):
        db.add(CompanyProfile(tenant_id=id, plan_code="PLAN_FREE", status="active"))
    rubric = RubricVersion(tenant_id=id, version=1, pass_mark=65, is_active=True, created_by=company_admin.id,
                           penalties=[], published_at=datetime.now(UTC))
    db.add(rubric)
    db.flush()
    axes = (("need", "Khám phá nhu cầu"), ("objection", "Xử lý phản đối"),
            ("close", "Chốt bước tiếp theo"), ("attitude", "Thái độ tư vấn"))
    db.add_all(RubricAxis(tenant_id=id, rubric_id=rubric.id, axis_key=key, label=label, weight=25,
                         description=label, bands=[]) for key, label in axes)
    _audit(db, actor, id, "tenant", id, f"Tạo công ty {name}; quản trị công ty {admin_email}")
    db.commit()
    return next(t for t in list_tenants(db) if t["id"] == id)


def update_tenant(db: Session, actor: User, tenant_id: str, **changes) -> dict:
    tenant = db.scalar(select(Tenant).where(Tenant.id == tenant_id).with_for_update()
                       .execution_options(populate_existing=True))
    if tenant is None:
        raise NotFoundError("Không tìm thấy công ty")
    from backend.services.platform_console import profile
    metadata = profile(db, tenant_id, create=True)
    if metadata.deleted_at or metadata.deletion_due_at:
        raise ConflictError("Công ty đã xóa dữ liệu hoặc đang chờ xóa; hủy yêu cầu trước khi thay đổi")
    for key, value in changes.items():
        if value is not None:
            setattr(tenant, key, value)
    if changes.get("is_active") is False:
        # Revocation prevents old tokens becoming usable again after resuming the company.
        members = select(User.id).where(User.tenant_id == tenant_id, User.role != "admin")
        db.execute(update(AuthSession).where(AuthSession.user_id.in_(members), AuthSession.revoked_at.is_(None))
                   .values(revoked_at=datetime.now(UTC)))
    if "is_active" in changes and changes["is_active"] is not None:
        metadata.status = "active" if changes["is_active"] else "suspended"
    _audit(db, actor, tenant_id, "tenant", tenant_id, f"Sửa công ty {tenant.name}: {', '.join(changes)}")
    db.commit()
    return next(t for t in list_tenants(db) if t["id"] == tenant_id)


def _company_scope(db: Session, actor: User, tenant_id: str) -> ScopedActor:
    if db.get(Tenant, tenant_id) is None:
        raise NotFoundError("Không tìm thấy công ty")
    return ScopedActor(tenant_id=tenant_id, user=actor)


# Tài khoản quản trị công ty: quản trị hệ thống chỉ chạm được vai trò company_admin (xem users._manageable_roles).

def list_company_admins(db: Session, actor: User, tenant_id: str) -> list[tuple[User, str | None]]:
    return users.list_users(db, _company_scope(db, actor, tenant_id))


def create_company_admin(db: Session, actor: User, tenant_id: str, *, email, full_name, password) -> User:
    return users.create_user(db, _company_scope(db, actor, tenant_id), email=email, full_name=full_name,
                             role="company_admin", password=password)


def update_company_admin(db: Session, actor: User, tenant_id: str, user_id, **changes) -> User:
    return users.update_user(db, _company_scope(db, actor, tenant_id), user_id, **changes)


def reset_company_admin_password(db: Session, actor: User, tenant_id: str, user_id, *, password) -> User:
    return users.reset_password(db, _company_scope(db, actor, tenant_id), user_id, password=password)


def analytics(db: Session, tenant_id: str | None = None) -> dict:
    def count(model, *conditions):
        query = select(func.count()).select_from(model).where(*conditions)
        if tenant_id is not None:
            query = query.where(model.tenant_id == tenant_id)
        return db.scalar(query) or 0

    scores = select(
        func.avg(SessionScore.total_machine).filter(SessionScore.status == "final"),
        func.avg(func.abs(SessionScore.total_machine - SessionScore.total_final))
            .filter(SessionScore.finalized_by.is_not(None)),
    )
    if tenant_id is not None:
        scores = scores.where(SessionScore.tenant_id == tenant_id, SessionScore.rubric_id.in_(
            select(RubricVersion.id).where(RubricVersion.tenant_id == tenant_id, RubricVersion.is_active)))
    avg, mae = db.execute(scores).one()
    result = {
        "user_count": count(User, User.role != "admin"), "project_count": count(Project),
        "document_count": count(Document), "session_count": count(PracticeSession),
        "scored_count": count(SessionScore), "finalized_count": count(SessionScore, SessionScore.status == "final"),
        "review_pending_count": count(ReviewItem, ReviewItem.resolved_at.is_(None)),
        "override_count": count(ScoreOverride),
        "average_machine_score": round(float(avg), 2) if avg is not None and tenant_id is not None else None,
        "machine_final_mae": round(float(mae), 2) if mae is not None else None,
    }
    if tenant_id is not None:
        local_tz = timezone(timedelta(hours=7))
        today = datetime.now(UTC).astimezone(local_tz).date()
        days = [today - timedelta(days=offset) for offset in reversed(range(14))]
        start = datetime.combine(days[0], datetime.min.time(), tzinfo=local_tz)
        end = datetime.combine(today + timedelta(days=1), datetime.min.time(), tzinfo=local_tz)
        day = func.date(func.timezone("Asia/Ho_Chi_Minh", PracticeSession.started_at))
        daily = dict(db.execute(select(day, func.count()).where(
            PracticeSession.tenant_id == tenant_id, PracticeSession.started_at >= start,
            PracticeSession.started_at < end).group_by(day)).all())
        result["daily_sessions"] = [{"date": day.isoformat(), "sessions": daily.get(day, 0)} for day in days]
    return result


def dashboard(db: Session) -> dict:
    tenants = list_tenants(db)
    today = datetime.now(UTC).date()
    active = db.scalar(select(func.count()).select_from(Tenant).outerjoin(
        CompanyProfile, CompanyProfile.tenant_id == Tenant.id).where(
        Tenant.is_active, CompanyProfile.deleted_at.is_(None), CompanyProfile.deletion_due_at.is_(None),
        CompanyProfile.starts_on.is_(None) | (CompanyProfile.starts_on <= today),
        CompanyProfile.ends_on.is_(None) | (CompanyProfile.ends_on >= today))) or 0
    return {**analytics(db), "tenant_count": len(tenants),
            "active_tenant_count": active, "tenants": tenants}
