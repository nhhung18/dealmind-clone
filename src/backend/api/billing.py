"""Company-admin writes, company-admin/lead reads; webhook uses Stripe authentication."""

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from backend.api.auth import current_user
from backend.db.base import get_db
from backend.db.models import User
from backend.models.platform_schemas import Input
from backend.models.schemas import ProjectCode
from backend.services import billing as svc
from backend.services.auth import AuthError

router = APIRouter(prefix="/billing", tags=["billing"])


class CheckoutInput(Input):
    plan_code: ProjectCode


def reader(user: User = Depends(current_user)):
    if user.role not in ("company_admin", "lead"):
        raise HTTPException(403, "Chỉ quản trị công ty và trưởng nhóm được xem gói dịch vụ")
    return user


def admin(user: User = Depends(reader)):
    if user.role != "company_admin":
        raise HTTPException(403, "Chỉ quản trị công ty được quản lý thanh toán")
    return user


def run(action, db, *args, **kwargs):
    try:
        return action(db, *args, **kwargs)
    except AuthError as exc:
        db.rollback()
        raise HTTPException(exc.status, str(exc)) from exc


@router.get("")
def state(user: User = Depends(reader), db: Session = Depends(get_db)):
    return run(svc.state, db, user.tenant_id, admin=user.role == "company_admin")


@router.post("/checkout")
def checkout(body: CheckoutInput, user: User = Depends(admin), db: Session = Depends(get_db)):
    return run(svc.checkout, db, user, body.plan_code)


@router.post("/portal")
def portal(user: User = Depends(admin), db: Session = Depends(get_db)):
    return run(svc.portal, db, user)


@router.post("/upgrade")
def upgrade(body: CheckoutInput, user: User = Depends(admin), db: Session = Depends(get_db)):
    return run(svc.upgrade, db, user, body.plan_code)


@router.post("/refresh")
def refresh(user: User = Depends(admin), db: Session = Depends(get_db)):
    return run(svc.refresh, db, user)


@router.post("/webhook")
async def webhook(request: Request, db: Session = Depends(get_db)):
    payload = await request.body()
    if len(payload) > 1024 * 1024:
        raise HTTPException(413, "Webhook quá lớn")
    try:
        event = svc.verify_event(payload, request.headers.get("stripe-signature", ""))
    except AuthError as exc:
        raise HTTPException(exc.status, str(exc)) from exc
    await run_in_threadpool(run, svc.webhook, db, event)
    return {"received": True}
