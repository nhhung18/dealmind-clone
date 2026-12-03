"""Password protection, one-use activation and personal session management."""

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, text, update

from backend.config import get_settings
from backend.db.models import ActivationToken, AuthSession, LoginThrottle, User, UserSecurity
from backend.services.auth import AuthError, InvalidCredentialsError, hash_password, verify_password
from backend.services.platform_console import audit


class LockedError(AuthError):
    status = 429


def state(db, user, *, create=False, lock=False):
    query = select(UserSecurity).where(UserSecurity.user_id == user.id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    row = db.scalar(query)
    if row is None and create:
        row = UserSecurity(user_id=user.id, tenant_id=user.tenant_id)
        db.add(row)
        db.flush()
    return row


def flags(db, user):
    row = state(db, user)
    return {"must_change_password": bool(row and row.must_change_password),
            "platform_access": row.platform_access if row and user.role == "admin" else "owner" if user.role == "admin" else None}


def login_throttle(db, email):
    key = hashlib.sha256(email.casefold().encode()).hexdigest()
    db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"), {"key": "login:" + key})
    row = db.get(LoginThrottle, key)
    now = datetime.now(UTC)
    if row and row.locked_until and row.locked_until > now:
        raise LockedError("Đăng nhập sai quá nhiều lần; thử lại sau ít phút")
    return key, row


def failed_login(db, key, row, user=None):
    now, minutes = datetime.now(UTC), get_settings().auth_login_lock_minutes
    if not row:
        row = LoginThrottle(key=key, failures=0, window_started_at=now)
        db.add(row)
    if now - row.window_started_at >= timedelta(minutes=minutes):
        row.failures, row.window_started_at, row.locked_until = 0, now, None
    row.failures += 1
    if row.failures >= get_settings().auth_login_max_failures:
        row.locked_until = now + timedelta(minutes=minutes)
    audit(db, user, "security.login_locked" if row.locked_until else "security.login_failed", user.id if user else "unknown")
    db.commit()


def authenticate_sensitive(db, user, password):
    key, throttle = login_throttle(db, user.email)
    db.refresh(user, with_for_update=True)
    if not user.password_hash or not verify_password(password, user.password_hash):
        failed_login(db, key, throttle, user)
        raise InvalidCredentialsError("Mật khẩu không đúng")
    if throttle:
        throttle.failures, throttle.locked_until = 0, None


def revoke_all(db, user_id):
    db.execute(update(AuthSession).where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
               .values(revoked_at=datetime.now(UTC)))


def change_password(db, user, current_password, password):
    authenticate_sensitive(db, user, current_password)
    user.password_hash = hash_password(password)
    row = state(db, user, create=True)
    row.must_change_password = False
    revoke_all(db, user.id)
    audit(db, user, "security.password_changed", user.id)
    db.commit()


def issue_activation(db, actor, user):
    now = datetime.now(UTC)
    # Lock the user so concurrent resend/activate requests cannot leave multiple valid links.
    db.scalar(select(User.id).where(User.id == user.id).with_for_update())
    db.execute(update(ActivationToken).where(ActivationToken.user_id == user.id, ActivationToken.consumed_at.is_(None))
               .values(consumed_at=now))
    token = secrets.token_urlsafe(32)
    db.add(ActivationToken(token_hash=hashlib.sha256(token.encode()).hexdigest(), tenant_id=user.tenant_id,
                           user_id=user.id, expires_at=now + timedelta(hours=24)))
    audit(db, actor, "company.invitation", user.id, tenant_id=user.tenant_id)
    db.commit()
    return {"activation_path": "/activate?token=" + token, "expires_at": now + timedelta(hours=24),
            "delivery": "manual"}


def activate(db, token, password):
    digest = hashlib.sha256(token.encode()).hexdigest()
    row = db.scalar(select(ActivationToken).where(ActivationToken.token_hash == digest))
    if not row:
        raise AuthError("Liên kết không hợp lệ hoặc đã hết hạn")
    user = db.scalar(select(User).where(User.id == row.user_id).with_for_update())
    db.refresh(row)
    if row.consumed_at or row.expires_at <= datetime.now(UTC) or not user or not user.is_active:
        raise AuthError("Liên kết không hợp lệ hoặc đã hết hạn")
    from backend.services.platform_usage import available
    if user.role != "admin":
        available(db, user.tenant_id)
    user.password_hash = hash_password(password)
    state(db, user, create=True).must_change_password = False
    row.consumed_at = datetime.now(UTC)
    revoke_all(db, user.id)
    audit(db, user, "security.activated", user.id)
    db.commit()


def sessions(db, user, current_token):
    digest = hashlib.sha256(current_token.encode()).hexdigest()
    now = datetime.now(UTC)
    return [{"id": str(s.id), "created_at": s.created_at, "expires_at": s.expires_at,
             "current": hmac.compare_digest(s.token_hash, digest)} for s in db.scalars(
        select(AuthSession).where(AuthSession.user_id == user.id, AuthSession.tenant_id == user.tenant_id,
                                 AuthSession.revoked_at.is_(None), AuthSession.expires_at > now)
        .order_by(AuthSession.created_at.desc()))]


def revoke_session(db, user, session_id):
    session = db.scalar(select(AuthSession).where(AuthSession.id == session_id,
        AuthSession.user_id == user.id, AuthSession.tenant_id == user.tenant_id))
    if not session:
        raise AuthError("Không tìm thấy phiên đăng nhập của bạn")
    session.revoked_at = datetime.now(UTC)
    audit(db, user, "security.session_revoked", session_id)
    db.commit()
