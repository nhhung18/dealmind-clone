import os
from hmac import compare_digest

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import APIKeyHeader
from sqlalchemy.orm import Session

from backend.agents.graph import agent
from backend.config import get_settings
from backend.db.base import get_db
from backend.db.models import Tenant
from backend.models.schemas import (
    ChatRequest,
    ChatResponse,
    FactCheckRequest,
    FactCheckResponse,
    PingResponse,
)
from backend.services.auth import AuthError
from backend.services.fact_check import fact_check

router = APIRouter()
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def fact_check_tenant(api_key: str | None = Depends(api_key_header), db: Session = Depends(get_db)) -> str:
    keys = get_settings().fact_check_api_keys
    if not keys:
        raise HTTPException(status_code=503, detail="Fact-check API keys are not configured")
    for tenant_id, expected in keys.items():
        if api_key and compare_digest(api_key, expected):
            tenant = db.get(Tenant, tenant_id)
            if tenant is None or not tenant.is_active:
                raise HTTPException(status_code=403, detail="Company is unavailable or suspended")
            from backend.services.platform_usage import available
            try:
                available(db, tenant_id)
            except AuthError as exc:
                raise HTTPException(exc.status, str(exc)) from exc
            return tenant_id
    raise HTTPException(status_code=401, detail="Invalid API key")


@router.get("/ping", response_model=PingResponse)
async def ping() -> PingResponse:
    """Frontend gọi để biết đã nối được backend chưa. Không cần API key hay database."""
    return PingResponse(status="ok", version=os.getenv("APP_VERSION") or "dev")


@router.post("/fact-check", response_model=FactCheckResponse)
def check_claim(request: FactCheckRequest, tenant_id: str = Depends(fact_check_tenant)) -> dict:
    try:
        return fact_check(tenant_id, request.project_id, request.session_date, request.claim)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Fact-check is temporarily unavailable") from exc
    except AuthError as exc:
        raise HTTPException(exc.status, str(exc)) from exc


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    """Chat với AI agent."""
    if get_settings().app_env == "production":
        raise HTTPException(403, "Dùng API luyện tập đã xác thực để ghi nhận tenant và hạn mức")
    try:
        result = await agent.ainvoke({"query": request.message})
        return ChatResponse(
            response=result.get("response", ""),
            analysis=result.get("analysis", ""),
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/status")
async def agent_status():
    """Kiểm tra trạng thái agent."""
    return {"status": "ready", "agent": "LangGraph Agent v1.0"}
