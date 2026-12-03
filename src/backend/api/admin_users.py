"""API quản trị tài khoản — chỉ quản trị công ty, chỉ trong công ty của chính họ."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.api.auth import current_user
from backend.db.base import get_db
from backend.db.models import Team, User
from backend.models.schemas import AdminPasswordReset, AdminUser, AdminUserCreate, AdminUserUpdate
from backend.services import users
from backend.services.auth import AuthError
from backend.services.tenancy import ScopedActor


def require_company_admin(user: User = Depends(current_user)) -> ScopedActor:
    """Quản trị công ty, luôn trong công ty của chính tài khoản đó — không nhận tenant từ request.

    Quản trị hệ thống không vào dữ liệu nội bộ công ty; họ quản lý công ty qua `/platform`.
    """
    if user.role != "company_admin":
        raise HTTPException(status_code=403, detail="Chỉ quản trị công ty")
    return ScopedActor(tenant_id=user.tenant_id, user=user)


# Các route danh mục công ty (`api/admin.py`, `api/project_hub.py`) dùng tên này.
require_admin = require_company_admin


router = APIRouter(prefix="/admin/users", tags=["admin"])


def user_out(db: Session, user: User, team_name: str | None = None) -> AdminUser:
    if team_name is None and user.team_id is not None:
        team = db.get(Team, user.team_id)
        team_name = team.name if team else None
    return AdminUser(
        id=user.id, email=user.email, full_name=user.full_name, role=user.role, team_id=user.team_id,
        team_name=team_name, is_active=user.is_active,
        last_login_at=user.last_login_at, created_at=user.created_at,
    )


def fail(exc: AuthError) -> HTTPException:
    return HTTPException(status_code=exc.status, detail=str(exc))


@router.get("", response_model=list[AdminUser])
def list_users(admin: User = Depends(require_company_admin), db: Session = Depends(get_db)) -> list[AdminUser]:
    return [user_out(db, user, team) for user, team in users.list_users(db, admin)]


@router.post("", response_model=AdminUser, status_code=201)
def create_user(
    body: AdminUserCreate, admin: User = Depends(require_company_admin), db: Session = Depends(get_db)
) -> AdminUser:
    try:
        user = users.create_user(
            db, admin, email=body.email, full_name=body.full_name, role=body.role, password=body.password,
        )
    except AuthError as exc:
        raise fail(exc) from exc
    return user_out(db, user)


@router.patch("/{user_id}", response_model=AdminUser)
def update_user(
    user_id: UUID, body: AdminUserUpdate, admin: User = Depends(require_company_admin), db: Session = Depends(get_db)
) -> AdminUser:
    try:
        user = users.update_user(db, admin, user_id, **body.model_dump(exclude_unset=True))
    except AuthError as exc:
        raise fail(exc) from exc
    return user_out(db, user)


@router.post("/{user_id}/reset-password", response_model=AdminUser)
def reset_password(
    user_id: UUID, body: AdminPasswordReset, admin: User = Depends(require_company_admin), db: Session = Depends(get_db)
) -> AdminUser:
    try:
        user = users.reset_password(db, admin, user_id, password=body.password)
    except AuthError as exc:
        raise fail(exc) from exc
    return user_out(db, user)
