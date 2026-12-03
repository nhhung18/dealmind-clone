"""Bind verified tenant identity to paid legacy providers, including worker threads."""

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from backend.api.auth import bearer, current_user
from backend.config import get_settings
from backend.db.base import get_db
from backend.services.auth import AuthError
from backend.services.platform_usage import tenant_scope


async def provider_scope(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
                         db: Session = Depends(get_db)):
    if credentials is None and get_settings().app_env != "production":
        # shortcut: legacy demo calls are anonymous only outside production.
        yield None
        return
    actor = current_user(request, credentials, db)
    if actor.role not in ("trainee", "lead"):
        raise HTTPException(403, "Chức năng dành cho người luyện tập và trưởng nhóm")
    request.state.provider_actor = actor
    request.state.auth_user = actor
    request.state.auth_identity = (actor.id, actor.tenant_id, actor.role)
    session_id = None
    if request.method == "POST" and request.url.path in ("/api/voice/tts", "/api/voice/transcribe"):
        try:
            payload = await request.json() if request.url.path.endswith("/tts") else await request.form()
            raw = payload.get("session_id")
        except (ValueError, AttributeError):
            raise HTTPException(422, "Dữ liệu giọng nói không hợp lệ") from None
        try:
            if isinstance(raw, bool):
                raise ValueError
            session_id = int(raw)
            if str(session_id) != str(raw) or session_id <= 0:
                raise ValueError
        except (TypeError, ValueError):
            raise HTTPException(422, "Cần ID phiên luyện hợp lệ") from None
        from sqlalchemy import select

        from backend.db.models import PracticeSession
        practice = db.scalar(select(PracticeSession).where(PracticeSession.tenant_id == actor.tenant_id,
            PracticeSession.id == session_id, PracticeSession.trainee_id == actor.id))
        if not practice:
            raise HTTPException(404, "Không tìm thấy phiên luyện")
        if practice.status != "in_progress":
            raise HTTPException(409, "Phiên luyện đã kết thúc")
        request.state.practice_persona = practice.persona or {}  # TTS chọn giọng theo chân dung đã lưu của phiên
    from backend.services.ai_tracing import span
    if request.method == "POST" and request.url.path == "/api/voice/vision":
        from backend.services.media import vision_turn
        form = await request.form()
        try:
            request.state.vision_target = vision_turn(db, actor, int(form.get("session_id", "")), int(form.get("turn_no", "")))
            session_id = request.state.vision_target[0]
        except (TypeError, ValueError):
            raise HTTPException(422, "Cần ID phiên và lượt nói hợp lệ") from None
        except AuthError as exc:
            raise HTTPException(exc.status, str(exc)) from exc
    operation = "scenario" if request.url.path.startswith("/api/scenario") else "voice"
    from backend.services.platform_events import activity
    with activity(actor, session_id=session_id), tenant_scope(actor.tenant_id), span(operation, tenant_id=actor.tenant_id):
        try:
            yield actor
        except AuthError as exc:
            raise HTTPException(exc.status, str(exc)) from exc
