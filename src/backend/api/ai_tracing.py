"""Platform-only safe projection of Langfuse traces."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from pydantic import AwareDatetime

from backend.api.platform import _run, platform_permission
from backend.services import ai_tracing

router = APIRouter(prefix="/platform/traces", tags=["platform-tracing"])
Allowed = Depends(platform_permission("tracing"))


@router.get("")
def traces(response: Response, tenant_id: str | None = Query(default=None, max_length=120),
           session_id: int | None = Query(default=None, ge=1), request_id: UUID | None = None,
           status: Literal["success", "error", "pending"] | None = None,
           since: AwareDatetime | None = None, until: AwareDatetime | None = None,
           limit: int = Query(default=50, ge=1, le=500),
           page: int = Query(default=1, ge=1), admin=Allowed):
    response.headers["Cache-Control"] = "no-store"
    return _run(ai_tracing.list_traces, tenant_id=tenant_id, session_id=session_id,
                request_id=request_id, status=status, since=since, until=until, limit=limit, page=page)


@router.get("/{trace_id}")
def trace(trace_id: str, response: Response, admin=Allowed):
    response.headers["Cache-Control"] = "no-store"
    return _run(ai_tracing.trace_detail, trace_id)
