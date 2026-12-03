"""Quản trị tài khoản: admin xem, tạo, sửa, khoá và đặt lại mật khẩu người dùng trong tenant của mình.

Mọi hàm nhận `actor` (admin đang thao tác) và chỉ chạm tới người dùng cùng
`actor.tenant_id`. Thao tác ghi đều để lại một dòng trong `audit_log`.
"""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.db.models import AuditEntry, AuthSession, Team, User, UserSecurity
from backend.services.auth import AuthError, EmailTakenError, hash_password
from backend.services.tenancy import audit_data


class UserNotFoundError(AuthError):
    status = 404


class SelfLockoutError(AuthError):
    """Admin không được tự khoá hay tự hạ quyền — tránh tenant mất người quản trị cuối cùng."""

    status = 409


class RolePermissionError(AuthError):
    status = 403


COMPANY_ROLES = ("trainee", "lead", "company_admin")


def _manageable_roles(actor: User) -> tuple[str, ...]:
    """Vai trò người này được cấp và quản lý trong công ty `actor.tenant_id`.

    Quản trị công ty quản lý mọi tài khoản của công ty mình. Quản trị hệ thống (đi qua
    `ScopedActor` của một công ty) chỉ cấp và quản lý tài khoản quản trị công ty.
    """
    if actor.role == "company_admin":
        return COMPANY_ROLES
    if actor.role == "admin":
        return ("company_admin",)
    raise RolePermissionError("Chỉ quản trị công ty được quản lý tài khoản")


def list_users(db: Session, actor: User) -> list[tuple[User, str | None]]:
    """Người dùng trong tenant kèm tên nhóm, mới tạo trước."""
    rows = db.execute(
        select(User, Team.name)
        .outerjoin(Team, (Team.id == User.team_id) & (Team.tenant_id == User.tenant_id))
        .where(User.tenant_id == actor.tenant_id, User.role.in_(_manageable_roles(actor)))
        .order_by(User.created_at.desc(), User.email)
    ).all()
    return [(user, team) for user, team in rows]


def _get(db: Session, actor: User, user_id: UUID) -> User:
    user = db.scalar(select(User).where(
        User.id == user_id, User.tenant_id == actor.tenant_id, User.role.in_(_manageable_roles(actor))
    ).with_for_update().execution_options(populate_existing=True))
    if user is None:
        raise UserNotFoundError("Không tìm thấy người dùng")
    return user


def _audit(db: Session, actor: User, target: User, detail: str, data: dict | None = None) -> None:
    if actor.role == "admin":
        from backend.services.platform_console import audit
        audit(db, actor, "company.admin", target.id, tenant_id=target.tenant_id, reason=detail, changes=data)
    db.add(AuditEntry(
        tenant_id=actor.tenant_id, actor_id=actor.id, kind="user",
        target_type="user", target_id=str(target.id), detail=detail, data=audit_data(actor, data),
    ))


def _revoke_sessions(db: Session, user: User) -> None:
    db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )


def _flush_unique_email(db: Session) -> None:
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise EmailTakenError("Email đã được dùng") from exc


def create_user(db: Session, actor: User, *, email: str, full_name: str, role: str, password: str) -> User:
    if role not in _manageable_roles(actor):
        raise RolePermissionError("Không được cấp vai trò này")
    from backend.services.platform_usage import enforce_users
    enforce_users(db, actor.tenant_id)
    user = User(
        tenant_id=actor.tenant_id, email=email, full_name=full_name, role=role,
        password_hash=hash_password(password),
    )
    db.add(user)
    _flush_unique_email(db)
    _audit(db, actor, user, f"Tạo tài khoản {email} với vai trò {role}", {"role": role})
    db.commit()
    return user


def update_user(
    db: Session,
    actor: User,
    user_id: UUID,
    *,
    email: str | None = None,
    full_name: str | None = None,
    role: str | None = None,
    is_active: bool | None = None,
) -> User:
    user = _get(db, actor, user_id)
    if is_active is True and not user.is_active:
        from backend.services.platform_usage import enforce_users
        enforce_users(db, actor.tenant_id)
    if role is not None and role not in _manageable_roles(actor):
        raise RolePermissionError("Không được cấp vai trò này")
    changes: dict[str, list] = {}

    def change(field: str, value) -> None:
        if value is not None and getattr(user, field) != value:
            changes[field] = [getattr(user, field), value]
            setattr(user, field, value)

    real_actor_id = getattr(actor, "real_actor_id", actor.id)
    if user.id == real_actor_id and (
        is_active is False or (role is not None and role != actor.role)
    ):
        raise SelfLockoutError("Không thể tự khoá hoặc tự hạ quyền tài khoản của chính mình")

    was_lead = user.role == "lead"
    change("email", email)
    change("full_name", full_name)
    change("role", role)
    change("is_active", is_active)
    if not changes:
        return user
    _flush_unique_email(db)

    if was_lead and user.role != "lead":
        # Nhóm không được giữ trưởng nhóm đã mất vai trò lead.
        db.execute(update(Team).where(Team.lead_id == user.id).values(lead_id=None))
    if "role" in changes or changes.get("is_active", [None, True])[1] is False:
        # Đổi quyền hay khoá thì phiên cũ hết hiệu lực ngay, không chờ hết hạn.
        _revoke_sessions(db, user)

    _audit(db, actor, user, f"Sửa tài khoản {user.email}: {', '.join(changes)}", changes)
    db.commit()
    return user


def reset_password(db: Session, actor: User, user_id: UUID, *, password: str) -> User:
    user = _get(db, actor, user_id)
    user.password_hash = hash_password(password)
    security = db.get(UserSecurity, user.id)
    if not security:
        security = UserSecurity(user_id=user.id, tenant_id=user.tenant_id)
        db.add(security)
    security.must_change_password = True
    _revoke_sessions(db, user)
    _audit(db, actor, user, f"Đặt lại mật khẩu cho {user.email}")
    db.commit()
    return user
