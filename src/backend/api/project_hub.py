"""Shared project read API for people inside a company; tenant comes from the signed-in user."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.api.auth import current_user
from backend.db.base import get_db
from backend.db.models import User
from backend.services import project_hub as svc
from backend.services.auth import AuthError

router = APIRouter(prefix="/projects", tags=["projects"])


def project_viewer(user: User = Depends(current_user)) -> User:
    """Người trong công ty xem dự án của công ty mình; quản trị hệ thống không xem dữ liệu nội bộ."""
    if user.role == "admin":
        raise HTTPException(status_code=403, detail="Quản trị hệ thống không xem dữ liệu nội bộ công ty")
    return user


@router.get("")
def list_projects(viewer=Depends(project_viewer), db: Session = Depends(get_db)):
    return svc.list_projects(db, viewer)


@router.get("/{project_id}/overview")
def overview(project_id: str, viewer=Depends(project_viewer), db: Session = Depends(get_db)):
    try:
        return svc.overview(db, viewer, project_id)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc
