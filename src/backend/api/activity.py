"""Bind verified identity in the async dependency so worker threads inherit it."""
from fastapi import Depends, Request

from backend.api.auth import current_user
from backend.db.models import User
from backend.services.platform_events import activity
from backend.services.platform_usage import tenant_scope


async def actor_scope(request: Request, user: User = Depends(current_user)):
    request.state.auth_user = user
    request.state.auth_identity = (user.id, user.tenant_id, user.role)
    with activity(user), tenant_scope(user.tenant_id if user.role != "admin" else None):
        yield user
