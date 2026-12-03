"""Global system admin operations, distinct from company management.

Quản trị hệ thống quản lý công ty và tài khoản quản trị công ty; không đọc/ghi dữ liệu
nội bộ (dự án, tài liệu, phiên luyện…) — việc đó thuộc quản trị công ty ở `/admin`.
"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.api.admin_users import user_out
from backend.api.auth import current_user
from backend.db.base import get_db
from backend.db.models import User
from backend.models.platform_schemas import (
    CompanyAdminCreate,
    CompanyAdminUpdate,
    PlatformTenant,
    TenantCreate,
    TenantUpdate,
)
from backend.models.schemas import AdminPasswordReset, AdminUser
from backend.services import platform as svc
from backend.services.auth import AuthError


def require_platform_admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Chỉ quản trị hệ thống")
    return user


def platform_permission(permission: str):
    def check(user: User = Depends(require_platform_admin), db: Session = Depends(get_db)):
        from backend.services.platform_console import require
        try:
            require(db, user, permission)
        except AuthError as exc:
            raise HTTPException(exc.status, str(exc)) from exc
        return user
    return check


router = APIRouter(prefix="/platform", tags=["platform"])
Admin = Depends(require_platform_admin)
Writer = Depends(platform_permission("company"))
DB = Depends(get_db)


def _run(action, *args, **kwargs):
    try:
        return action(*args, **kwargs)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc


@router.get("/tenants", response_model=list[PlatformTenant])
def list_tenants(admin: User = Admin, db: Session = DB):
    return svc.list_tenants(db)


@router.post("/tenants", response_model=PlatformTenant, status_code=201)
def create_tenant(body: TenantCreate, admin: User = Writer, db: Session = DB):
    return _run(svc.create_tenant, db, admin, **body.model_dump())


@router.get("/tenants/{tenant_id}", response_model=PlatformTenant)
def get_tenant(tenant_id: str, admin: User = Admin, db: Session = DB):
    return _run(svc.get_tenant, db, tenant_id)


@router.patch("/tenants/{tenant_id}", response_model=PlatformTenant)
def update_tenant(tenant_id: str, body: TenantUpdate, admin: User = Writer, db: Session = DB):
    return _run(svc.update_tenant, db, admin, tenant_id, **body.model_dump(exclude_unset=True))


@router.get("/tenants/{tenant_id}/admins", response_model=list[AdminUser])
def list_company_admins(tenant_id: str, admin: User = Admin, db: Session = DB):
    return [user_out(db, user, team) for user, team in _run(svc.list_company_admins, db, admin, tenant_id)]


@router.post("/tenants/{tenant_id}/admins", response_model=AdminUser, status_code=201)
def create_company_admin(tenant_id: str, body: CompanyAdminCreate, admin: User = Writer, db: Session = DB):
    return user_out(db, _run(svc.create_company_admin, db, admin, tenant_id, **body.model_dump()))


@router.patch("/tenants/{tenant_id}/admins/{user_id}", response_model=AdminUser)
def update_company_admin(
    tenant_id: str, user_id: UUID, body: CompanyAdminUpdate, admin: User = Writer, db: Session = DB
):
    changes = body.model_dump(exclude_unset=True)
    return user_out(db, _run(svc.update_company_admin, db, admin, tenant_id, user_id, **changes))


@router.post("/tenants/{tenant_id}/admins/{user_id}/reset-password", response_model=AdminUser)
def reset_company_admin_password(
    tenant_id: str, user_id: UUID, body: AdminPasswordReset, admin: User = Writer, db: Session = DB
):
    return user_out(db, _run(svc.reset_company_admin_password, db, admin, tenant_id, user_id,
                             password=body.password))


@router.get("/dashboard")
def dashboard(admin: User = Admin, db: Session = DB):
    return svc.dashboard(db)
