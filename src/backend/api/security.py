"""Personal security: never accepts a tenant or a target user from the client."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import Field
from sqlalchemy.orm import Session

from backend.api.activity import actor_scope
from backend.api.auth import bearer
from backend.db.base import get_db
from backend.db.models import User
from backend.models.platform_schemas import Input
from backend.models.schemas import Password
from backend.services import platform_notices, security
from backend.services.auth import AuthError

router = APIRouter(prefix="/auth", tags=["security"])
Me, DB = Depends(actor_scope), Depends(get_db)


class PasswordChange(Input):
    password: Password
    new_password: Password


class Activation(Input):
    token: str = Field(min_length=32, max_length=128)
    password: Password


def run(action, *args, **kwargs):
    try:
        return action(*args, **kwargs)
    except AuthError as exc:
        raise HTTPException(exc.status, str(exc)) from exc


@router.get("/security")
def status(user: User = Me, db: Session = DB):
    return security.flags(db, user)


@router.post("/security/password", status_code=204)
def password(body: PasswordChange, user: User = Me, db: Session = DB):
    run(security.change_password, db, user, body.password, body.new_password)
    return Response(status_code=204)


@router.get("/security/sessions")
def sessions(credentials: HTTPAuthorizationCredentials = Depends(bearer), user: User = Me, db: Session = DB):
    return security.sessions(db, user, credentials.credentials)


@router.delete("/security/sessions/{session_id}", status_code=204)
def revoke(session_id: UUID, user: User = Me, db: Session = DB):
    run(security.revoke_session, db, user, session_id)
    return Response(status_code=204)


@router.post("/activate", status_code=204)
def activate(body: Activation, db: Session = DB):
    run(security.activate, db, body.token, body.password)
    return Response(status_code=204)


@router.get("/notices")
def notices(user: User = Me, db: Session = DB):
    return platform_notices.listing(db, user)


@router.post("/notices/read-all", status_code=204)
def read_all_notices(user: User = Me, db: Session = DB):
    run(platform_notices.mark, db, user)
    return Response(status_code=204)


@router.post("/notices/{notice_id}/read", status_code=204)
def read_notice(notice_id: UUID, user: User = Me, db: Session = DB):
    run(platform_notices.mark, db, user, notice_id)
    return Response(status_code=204)


@router.get("/quota")
def quota(user: User = Me, db: Session = DB):
    if user.role == "admin":
        raise HTTPException(403, "Dùng trang công ty của nền tảng để xem hạn mức")
    from backend.services.platform_quota import snapshot
    return run(snapshot, db, user.tenant_id, internal=False)
