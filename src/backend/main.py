import asyncio
import logging
import mimetypes
import traceback
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from backend import client_ip
from backend.api.activity import actor_scope
from backend.api.admin import router as admin_router
from backend.api.admin_users import router as admin_users_router
from backend.api.ai_tracing import router as ai_tracing_router
from backend.api.auth import router as auth_router
from backend.api.billing import router as billing_router
from backend.api.health import router as health_router
from backend.api.lead import router as lead_router
from backend.api.notifications import router as notifications_router
from backend.api.platform import router as platform_router
from backend.api.platform_console import router as platform_console_router
from backend.api.project_documents import router as project_documents_router
from backend.api.project_hub import router as project_hub_router
from backend.api.routes import router
from backend.api.security import router as security_router
from backend.api.trainee import router as trainee_router
from backend.config import get_settings
from backend.request_log import RequestLogMiddleware
from src.api.scenario import router as scenario_router
from src.api.turns import router as turns_router
from src.api.voice import router as voice_router
from src.services.turn_pipeline import build_turn_pipeline
from src.services.turn_store import TurnStore

ROOT_DIR = Path(__file__).resolve().parents[2]
mimetypes.add_type("text/javascript", ".js")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    logging.basicConfig(level=settings.log_level)
    print(f"Starting {settings.app_name} in {settings.app_env} mode")
    from backend.services.project_documents import recover_interrupted
    from backend.services.storage import get_storage
    try:
        await asyncio.to_thread(get_storage().ensure_ready)  # MinIO: tạo bucket nếu chưa có
    except Exception as exc:
        logging.getLogger(__name__).warning("Object storage unavailable (%s)", type(exc).__name__)
    try:
        await asyncio.to_thread(recover_interrupted)
    except Exception as exc:
        logging.getLogger(__name__).warning("Document recovery unavailable (%s)", type(exc).__name__)
    try:  # Adopt legacy completed sessions that have no durable job yet.
        from backend.services.evaluation import recover_pending
        await asyncio.to_thread(recover_pending)
    except Exception as exc:
        logging.getLogger(__name__).warning("Evaluation recovery unavailable (%s)", type(exc).__name__)
    try:
        from backend.services.platform_jobs import recover
        await asyncio.to_thread(recover)
    except Exception as exc:
        logging.getLogger(__name__).warning("Job recovery unavailable (%s)", type(exc).__name__)
    def finalize_overdue():
        from backend.db.base import get_sessionmaker
        from backend.services.lead import auto_finalize_overdue
        with get_sessionmaker()() as db:
            return auto_finalize_overdue(db)

    async def recover_jobs():
        while True:
            await asyncio.sleep(60)
            try:
                await asyncio.to_thread(recover)
            except Exception as exc:
                logging.getLogger(__name__).warning("Job recovery unavailable (%s)", type(exc).__name__)
            try:  # Điểm tạm quá hạn duyệt: tự chốt điểm máy (trừ khiếu nại)
                await asyncio.to_thread(finalize_overdue)
            except Exception as exc:
                logging.getLogger(__name__).warning("Overdue score finalization unavailable (%s)", type(exc).__name__)
    job_recovery = asyncio.create_task(recover_jobs())
    app.state.turn_pipeline = build_turn_pipeline(settings)
    app.state.turn_store = TurnStore()
    yield
    job_recovery.cancel()
    try:
        await job_recovery
    except asyncio.CancelledError:
        pass
    from backend.services.ai_tracing import get_client
    try:
        client = get_client()
        if client:
            await asyncio.to_thread(client.flush)
    except Exception:
        logging.getLogger(__name__).warning("AI trace flush unavailable")
    print("Shutting down...")


app = FastAPI(
    title="AI20K Agent",
    description="AI Agent built with LangGraph",
    version="1.0.0",
    lifespan=lifespan,
)

settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins.split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(billing_router, prefix="/api/v1")
app.include_router(health_router)
app.include_router(admin_users_router, prefix="/api/v1", dependencies=[Depends(actor_scope)])
app.include_router(admin_router, prefix="/api/v1", dependencies=[Depends(actor_scope)])
app.include_router(platform_router, prefix="/api/v1", dependencies=[Depends(actor_scope)])
app.include_router(platform_console_router, prefix="/api/v1", dependencies=[Depends(actor_scope)])
app.include_router(ai_tracing_router, prefix="/api/v1", dependencies=[Depends(actor_scope)])
app.include_router(security_router, prefix="/api/v1")
app.include_router(notifications_router, prefix="/api/v1")
app.include_router(project_hub_router, prefix="/api/v1", dependencies=[Depends(actor_scope)])
app.include_router(lead_router, prefix="/api/v1", dependencies=[Depends(actor_scope)])
app.include_router(project_documents_router, prefix="/api/v1", dependencies=[Depends(actor_scope)])
app.include_router(trainee_router, prefix="/api/v1", dependencies=[Depends(actor_scope)])
app.include_router(turns_router, prefix="/api")
app.include_router(scenario_router)
app.include_router(voice_router)
app.mount("/live", StaticFiles(directory=ROOT_DIR / "web" / "live", html=True), name="live")
app.mount("/scenario", StaticFiles(directory=ROOT_DIR / "web" / "scenario", html=True), name="scenario")


@app.middleware("http")
async def ai_request_context(request, call_next):
    from backend.services.ai_tracing import REQUEST_ID

    request_id = uuid4()
    token = REQUEST_ID.set(request_id)
    request.state.request_id = str(request_id)
    request.state.client_ip = client_ip.resolve(request.client.host if request.client else None,
                                                request.headers.get("x-forwarded-for"))
    ip_token = client_ip.CLIENT_IP.set(request.state.client_ip)
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        response.headers["X-Request-ID"] = str(request_id)
        return response
    finally:  # Log request/response do RequestLogMiddleware đảm nhiệm
        identity = getattr(request.state, "auth_identity", None)
        if status >= 400 and identity:
            from backend.services.platform_events import http_failure
            try:
                await asyncio.to_thread(http_failure, identity, request_id, request.method,
                                       getattr(request.scope.get("route"), "path", "unknown"), status)
            except Exception:
                logging.getLogger(__name__).warning("Request failure audit unavailable")
        client_ip.CLIENT_IP.reset(ip_token)
        REQUEST_ID.reset(token)


# Thêm sau cùng để bọc ngoài mọi middleware: đọc được request_id và danh tính đã gắn vào request.state
app.add_middleware(RequestLogMiddleware, limit=settings.request_log_body_limit)


@app.exception_handler(Exception)
async def server_error(request, exc):
    request_id = getattr(request.state, "request_id", "")
    # Stack gồm file/dòng/hàm, không kèm message exception vì có thể chứa dữ liệu nhạy cảm
    stack = "".join(traceback.format_list(traceback.extract_tb(exc.__traceback__)))
    logging.getLogger(__name__).error("Request %s %s %s failed (%s)\n%s", request_id, request.method,
                                      request.url.path, type(exc).__name__, stack)
    return JSONResponse({"detail": "Dịch vụ tạm thời gặp lỗi", "request_id": request_id}, status_code=500,
                        headers={"X-Request-ID": request_id})


@app.get("/", include_in_schema=False)
async def root():
    return RedirectResponse("/scenario/")


@app.get("/health")
async def health():
    return {"status": "ok", "env": settings.app_env}
