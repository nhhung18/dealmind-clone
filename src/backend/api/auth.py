"""API đăng nhập / đăng xuất (không có tự đăng ký — tài khoản do admin cấp). Token trả về dùng làm `Authorization: Bearer <token>`."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.db.base import get_db
from backend.db.models import Tenant, User
from backend.models.schemas import AuthResponse, AuthUser, LoginRequest
from backend.services import auth

router = APIRouter(prefix="/auth", tags=["auth"])
bearer = HTTPBearer(auto_error=False)


def current_user(
    request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)
) -> User:
    user = auth.user_for_token(db, credentials.credentials) if credentials else None
    if user is None:
        raise HTTPException(status_code=401, detail="Phiên đăng nhập không hợp lệ hoặc đã hết hạn",
                            headers={"WWW-Authenticate": "Bearer"})
    request.state.auth_identity = (user.id, user.tenant_id, user.role)
    request.state.auth_email = user.email  # cho request log
    from backend.services.security import flags
    security = flags(db, user)
    if security["must_change_password"] and request.url.path not in (
        "/api/v1/auth/me", "/api/v1/auth/logout",
    ) and not request.url.path.startswith("/api/v1/auth/security"):
        raise HTTPException(403, "Hoàn tất thiết lập bảo mật tài khoản trước khi tiếp tục")
    return user


def _auth_user(db: Session, user: User) -> AuthUser:
    """Người dùng kèm tên công ty họ thuộc về — frontend dựa vào đây để mở đúng khu của công ty."""
    tenant = db.get(Tenant, user.tenant_id)
    from backend.services.security import flags
    security = flags(db, user)
    return AuthUser.model_validate(user).model_copy(update={"tenant_name": tenant.name if tenant else None,
        **{key: security[key] for key in ("must_change_password", "platform_access")}})


def _response(db: Session, user: User, token: str, expires_at) -> AuthResponse:
    return AuthResponse(token=token, expires_at=expires_at, user=_auth_user(db, user))


@router.post("/login", response_model=AuthResponse)
def login(body: LoginRequest, db: Session = Depends(get_db)) -> AuthResponse:
    try:
        user, token, expires_at = auth.login(
            db, email=body.email, password=body.password, hours=get_settings().auth_session_hours
        )
    except auth.AuthError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc
    return _response(db, user, token, expires_at)


@router.post("/logout", status_code=204)
def logout(credentials: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)):
    # Đăng xuất luôn trả 204: token sai hay đã hết hạn thì cũng coi như đã đăng xuất.
    if credentials:
        auth.logout(db, credentials.credentials)
    return Response(status_code=204)


@router.get("/me", response_model=AuthUser)
def me(user: User = Depends(current_user), db: Session = Depends(get_db)) -> AuthUser:
    return _auth_user(db, user)
