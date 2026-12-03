"""Personal notifications: tenant and recipient come exclusively from the verified session."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from backend.api.activity import actor_scope
from backend.db.base import get_db
from backend.db.models import User
from backend.models.schemas import NotificationListResponse, NotificationUnreadCount
from backend.services import notifications

router = APIRouter(prefix="/notifications", tags=["notifications"])
Me, DB = Depends(actor_scope), Depends(get_db)


@router.get("", response_model=NotificationListResponse)
def listing(user: User = Me, db: Session = DB, limit: int = Query(20, ge=1, le=100),
            offset: int = Query(0, ge=0), unread: bool = False):
    return notifications.listing(db, user, limit=limit, offset=offset, unread=unread)


@router.get("/unread-count", response_model=NotificationUnreadCount)
def unread_count(user: User = Me, db: Session = DB):
    return {"unread_count": notifications.unread_count(db, user)}


@router.post("/mark-all-read", status_code=204)
def mark_all_read(user: User = Me, db: Session = DB):
    notifications.mark_read(db, user)
    return Response(status_code=204)


@router.patch("/{notification_id}/read", status_code=204)
def mark_read(notification_id: UUID, user: User = Me, db: Session = DB):
    if not notifications.mark_read(db, user, notification_id):
        raise HTTPException(404, "Không tìm thấy thông báo")
    return Response(status_code=204)
