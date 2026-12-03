"""Đăng ký, đăng nhập, đăng xuất bằng phiên lưu trong database.

- Mật khẩu băm bằng scrypt (thư viện chuẩn), mỗi mật khẩu một salt.
- Token phiên là chuỗi ngẫu nhiên; database chỉ giữ SHA-256 của nó.
- Tenant và vai trò của người tự đăng ký do server quyết định, không lấy từ request.
"""

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from functools import lru_cache

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from backend.db.models import AuthSession, Tenant, User

SCRYPT_N, SCRYPT_R, SCRYPT_P = 2**14, 8, 1


class AuthError(Exception):
    """Lỗi nghiệp vụ xác thực; `status` là mã HTTP route trả về."""

    status = 400


class InvalidCredentialsError(AuthError):
    status = 401


class AccountDisabledError(AuthError):
    status = 403


class EmailTakenError(AuthError):
    status = 409


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P, dklen=32)
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt, digest = stored.split("$")
        if scheme != "scrypt":
            return False
        actual = hashlib.scrypt(
            password.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p), dklen=len(digest) // 2
        )
    except ValueError:
        return False
    return hmac.compare_digest(actual.hex(), digest)


@lru_cache
def _dummy_hash() -> str:
    return hash_password(secrets.token_urlsafe(16))


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _open_session(db: Session, user: User, hours: int) -> tuple[str, datetime]:
    token = secrets.token_urlsafe(32)
    expires_at = datetime.now(UTC) + timedelta(hours=hours)
    db.add(AuthSession(tenant_id=user.tenant_id, user_id=user.id, token_hash=_token_hash(token), expires_at=expires_at))
    return token, expires_at


def login(db: Session, *, email: str, password: str, hours: int) -> tuple[User, str, datetime]:
    from backend.services import security
    key, throttle = security.login_throttle(db, email)
    user = db.scalar(select(User).where(User.email == email).with_for_update().execution_options(populate_existing=True))
    # Vẫn băm khi không có tài khoản để thời gian phản hồi không lộ email nào tồn tại.
    stored = user.password_hash if user is not None and user.password_hash else _dummy_hash()
    matches = verify_password(password, stored)
    from backend.config import get_settings
    if matches and get_settings().app_env == "production":
        from backend.db.demo_seed import DEMO_PASSWORD, LEADS, TRAINEES
        from backend.db.seed import DEMO_USERS
        seeded = [(demo_email, demo_password) for demo_email, demo_password, *_ in DEMO_USERS]
        seeded.extend((row[0], DEMO_PASSWORD) for row in (*LEADS, *TRAINEES))
        if any(email == demo_email and hmac.compare_digest(password, demo_password)
               for demo_email, demo_password in seeded):
            raise InvalidCredentialsError("Tài khoản demo chưa đổi mật khẩu không được dùng trên production")
    if user is None or user.password_hash is None or not matches:
        security.failed_login(db, key, throttle, user)
        raise InvalidCredentialsError("Email hoặc mật khẩu không đúng")
    if not user.is_active:
        from backend.services.platform_console import audit
        audit(db, user, "security.login_denied", user.id, changes={"cause": "account_disabled"})
        db.commit()
        raise AccountDisabledError("Tài khoản đã bị khoá")
    tenant = db.scalar(select(Tenant).where(Tenant.id == user.tenant_id).with_for_update()
                       .execution_options(populate_existing=True))
    if user.role != "admin" and (tenant is None or not tenant.is_active):
        from backend.services.platform_console import audit
        audit(db, user, "security.login_denied", user.id, changes={"cause": "tenant_disabled"})
        db.commit()
        raise AccountDisabledError("Công ty đã bị tạm ngưng")
    if user.role != "admin":
        from backend.services.platform_usage import available
        try:
            available(db, user.tenant_id)
        except AuthError:
            from backend.services.platform_console import audit
            audit(db, user, "security.login_denied", user.id, changes={"cause": "tenant_unavailable"})
            db.commit()
            raise
    if throttle:
        throttle.failures, throttle.locked_until = 0, None
    token, expires_at = _open_session(db, user, hours)
    user.last_login_at = datetime.now(UTC)
    from backend.services.platform_console import audit
    audit(db, user, "security.login", user.id)
    db.commit()
    return user, token, expires_at


def user_for_token(db: Session, token: str) -> User | None:
    """Người dùng của token còn hiệu lực: chưa đăng xuất, chưa hết hạn, tài khoản chưa khoá."""
    user = db.scalar(
        select(User)
        .join(Tenant, Tenant.id == User.tenant_id)
        .join(AuthSession, (AuthSession.user_id == User.id) & (AuthSession.tenant_id == User.tenant_id))
        .where(
            AuthSession.token_hash == _token_hash(token),
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > datetime.now(UTC),
            User.is_active.is_(True),
            or_(User.role == "admin", Tenant.is_active.is_(True)),
        )
    )
    if user and user.role != "admin":
        from backend.services.platform_usage import available
        try:
            available(db, user.tenant_id)
        except AuthError:
            return None
    return user


def logout(db: Session, token: str) -> None:
    session = db.scalar(select(AuthSession).where(AuthSession.token_hash == _token_hash(token)))
    if session is not None and session.revoked_at is None:
        session.revoked_at = datetime.now(UTC)
        from backend.services.platform_console import audit
        audit(db, db.get(User, session.user_id), "security.logout", session.id)
        db.commit()
