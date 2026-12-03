"""API cho sale tập sự — chỉ vai trò trainee, chỉ dữ liệu của chính người đăng nhập."""

import logging
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.api.auth import current_user
from backend.api.routes import api_key_header, fact_check_tenant
from backend.config import get_settings
from backend.db.base import get_db
from backend.db.models import User
from backend.models.schemas import (
    AppealCreate,
    ChangedCount,
    FactCheckRequest,
    FactCheckResponse,
    MyAssignment,
    MyCertifications,
    MySessionRow,
    PracticeBriefingRequest,
    PracticeChatEndRequest,
    PracticeChatStartRequest,
    PracticeChatStartResponse,
    PracticeChatTurnRequest,
    PracticeChatTurnResponse,
    PracticeEnd,
    PracticeStart,
    PracticeStarted,
    PracticeTurn,
    SessionReport,
    StudyDocumentDetail,
    StudyDocuments,
    TraineeCatalog,
    TraineeInbox,
    TraineeProgress,
    TrainingPath,
    TurnAdded,
)
from backend.services import practice_briefing as briefing_svc
from backend.services import practice_chat as chat_svc
from backend.services import session_audio
from backend.services import trainee as svc
from backend.services.auth import AuthError


def require_trainee(user: User = Depends(current_user)) -> User:
    if user.role != "trainee":
        raise HTTPException(status_code=403, detail="Chỉ sale tập sự dùng được mục này")
    return user


def verify_practice_chat_tenant(me: User = Depends(require_trainee), api_key: str | None = Depends(api_key_header),
                               db: Session = Depends(get_db)) -> User:
    if api_key is not None and fact_check_tenant(api_key, db) != me.tenant_id:
        raise HTTPException(status_code=403, detail="API key tenant does not match user tenant")
    return me



router = APIRouter(prefix="/trainee", tags=["trainee"])
Me = Depends(require_trainee)
ChatMe = Depends(verify_practice_chat_tenant)
DB = Depends(get_db)


class AvatarTokenRequest(BaseModel):
    session_id: int = Field(gt=0)


class AvatarUpdate(BaseModel):
    status: Literal["connected", "ended"]


@router.post("/avatar-sessions", status_code=201)
def local_avatar(req: AvatarTokenRequest, me: User = Me, db: Session = DB):
    session = _run(svc._own_session, db, me, req.session_id)
    if session.status != "in_progress":
        raise HTTPException(409, "Phiên luyện đã kết thúc")
    from backend.services.platform_avatar import issue
    return _run(issue, db, me, req.session_id, "dh_live")


@router.patch("/avatar-sessions/{avatar_id}")
def avatar_status(avatar_id: UUID, body: AvatarUpdate, me: User = Me, db: Session = DB):
    from backend.services.platform_avatar import update
    return _run(update, db, me, avatar_id, body.status)


def _run(action, *args, **kwargs):
    try:
        return action(*args, **kwargs)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc


def _run_chat(action, db: Session, *args):
    try:
        from backend.services.ai_tracing import span
        from backend.services.platform_usage import tenant_scope
        operation = {"start_practice_chat": "practice.start", "practice_chat_turn": "practice.turn",
                     "end_practice_chat": "practice.end", "pre_call_briefing": "practice.briefing",
                     }.get(getattr(action, "__name__", ""), "practice.turn")
        session_id = args[1] if len(args) > 1 and isinstance(args[1], int) else None
        from backend.services.platform_events import activity
        with activity(args[0], session_id), tenant_scope(args[0].tenant_id), span(operation, tenant_id=args[0].tenant_id, session_id=session_id) as run:
            result = _run(action, db, *args)
            if run and operation == "practice.start" and hasattr(result, "session_id"):
                run.add_metadata({"session_id": str(result.session_id)})
            return result
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        logging.getLogger(__name__).error("Practice chat failed: %s", type(exc).__name__)
        raise HTTPException(status_code=503, detail="Dịch vụ luyện tập tạm thời không khả dụng") from exc


@router.get("/feedback", response_model=TraineeInbox)
def feedback(me: User = Me, db: Session = DB) -> dict:
    """Góp ý trưởng nhóm gửi cho bạn, mới nhất trước."""
    return svc.feedback_inbox(db, me)


@router.post("/feedback/read-all", response_model=ChangedCount)
def read_all(me: User = Me, db: Session = DB) -> ChangedCount:
    return ChangedCount(changed=svc.mark_feedback_read(db, me))


@router.post("/feedback/{feedback_id}/read", response_model=ChangedCount)
def read_one(feedback_id: int, me: User = Me, db: Session = DB) -> ChangedCount:
    return ChangedCount(changed=_run(svc.mark_feedback_read, db, me, feedback_id))


@router.get("/documents", response_model=StudyDocuments)
def documents(me: User = Me, db: Session = DB) -> dict:
    """Tài liệu còn hiệu lực của dự án chưa đóng, kèm trạng thái bạn đã đọc."""
    return svc.documents(db, me)


@router.get("/documents/{project_id}/{document_id}", response_model=StudyDocumentDetail)
def document(project_id: str, document_id: str, me: User = Me, db: Session = DB) -> dict:
    return _run(svc.document_detail, db, me, project_id, document_id)


@router.post("/documents/{project_id}/{document_id}/read", status_code=204)
def read_document(project_id: str, document_id: str, me: User = Me, db: Session = DB) -> Response:
    """Đánh dấu đã đọc — tính vào điều kiện chứng nhận dự án."""
    _run(svc.mark_document_read, db, me, project_id, document_id)
    return Response(status_code=204)


@router.get("/sessions", response_model=list[MySessionRow])
def sessions(me: User = Me, db: Session = DB) -> list[dict]:
    """Phiên luyện của bạn, mới nhất trước."""
    return svc.my_sessions(db, me)


@router.get("/sessions/{session_id}", response_model=SessionReport)
def session_report(session_id: int, me: User = Me, db: Session = DB) -> dict:
    """Báo cáo một phiên: điểm, bằng chứng kèm gợi ý viết lại, fact-check, góp ý chỉnh điểm."""
    return _run(svc.session_report, db, me, session_id)


@router.get("/sessions/{session_id}/turns/{turn_no}/audio")
def session_turn_audio(session_id: int, turn_no: int, me: User = Me, db: Session = DB) -> Response:
    """Nghe lại ghi âm lượt nói của chính bạn trong phiên của mình (phòng gọi)."""
    data, content_type = _run(session_audio.trainee_turn_audio, db, me, session_id, turn_no)
    return Response(data, media_type=content_type, headers={"Cache-Control": "private, no-store",
                                                             "X-Content-Type-Options": "nosniff"})


@router.get("/sessions/{session_id}/recording")
def session_recording(session_id: int, me: User = Me, db: Session = DB) -> Response:
    """MP3 cả cuộc gọi (bạn + khách AI) của phiên gọi đã kết thúc."""
    data, missing = _run(session_audio.trainee_recording, db, me, session_id)
    return Response(data, media_type="audio/mpeg", headers={
        "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
        "Content-Disposition": f'inline; filename="phien-{session_id}.mp3"', "X-Recording-Missing-Turns": str(missing)})


@router.post("/sessions/{session_id}/appeal", status_code=204)
def appeal(session_id: int, body: AppealCreate, me: User = Me, db: Session = DB) -> Response:
    """Khiếu nại điểm — phiên vào hàng đợi duyệt của trưởng nhóm."""
    _run(svc.appeal, db, me, session_id, body.note)
    return Response(status_code=204)


@router.get("/progress", response_model=TraineeProgress)
def progress(me: User = Me, db: Session = DB) -> dict:
    """12 phiên đã chấm gần nhất, cũ nhất trước — cho biểu đồ tiến bộ."""
    return svc.progress(db, me)


@router.get("/certifications", response_model=MyCertifications)
def certifications(me: User = Me, db: Session = DB) -> dict:
    """Bốn điều kiện chứng nhận từng dự án đang mở bán và trạng thái đã cấp."""
    return svc.certifications(db, me)


@router.get("/path", response_model=TrainingPath)
def path(me: User = Me, db: Session = DB) -> dict:
    """Lộ trình theo chặng: bài học, tiến độ luyện và trạng thái từng chặng."""
    return svc.training_path(db, me)


@router.post("/lessons/{lesson_id}/complete", status_code=204)
def complete_lesson(lesson_id: UUID, me: User = Me, db: Session = DB) -> Response:
    """Đánh dấu xong bài học (bài gắn tài liệu thì ghi luôn là đã đọc tài liệu)."""
    _run(svc.complete_lesson, db, me, lesson_id)
    return Response(status_code=204)


@router.get("/catalog", response_model=TraineeCatalog)
def catalog(me: User = Me, db: Session = DB) -> dict:
    """Kho kịch bản: chân dung khách đang dùng, thành tích của bạn, bài được giao."""
    return svc.catalog(db, me)


@router.get("/assignments", response_model=list[MyAssignment])
def assignments(me: User = Me, db: Session = DB) -> list[dict]:
    """Bài trưởng nhóm đang giao cho bạn."""
    return svc.my_assignments(db, me)


@router.post("/practice-sessions", response_model=PracticeStarted, status_code=201)
def start_practice(body: PracticeStart, me: User = Me, db: Session = DB) -> PracticeStarted:
    """Mở phiên luyện trên kịch bản đang dùng của dự án (chưa chấm điểm — phần AI làm sau)."""
    session = _run(svc.start_session, db, me, project_id=body.project_id, channel=body.channel, mode=body.mode,
                   persona_id=body.persona_id, assignment_id=body.assignment_id, scenario_id=body.scenario_id)
    name = svc.lead._scenario_of(db, session)[0]
    return PracticeStarted(id=session.id, scenario_name=name, assignment_id=session.assignment_id)


@router.post("/practice-sessions/{session_id}/turns", response_model=TurnAdded, status_code=201)
def add_turn(session_id: int, body: PracticeTurn, me: User = Me, db: Session = DB) -> TurnAdded:
    turn_no = _run(svc.add_turn, db, me, session_id, speaker=body.speaker, text=body.text,
                   hint_level=body.hint_level, started_ms=body.started_ms, duration_ms=body.duration_ms,
                   interrupted=body.interrupted)
    return TurnAdded(turn_no=turn_no)


@router.post("/practice-sessions/{session_id}/end", status_code=204)
def end_practice(session_id: int, body: PracticeEnd, me: User = Me, db: Session = DB) -> Response:
    _run(svc.end_session, db, me, session_id, status=body.status)
    return Response(status_code=204)


@router.post("/practice-chat/start", response_model=PracticeChatStartResponse)
def practice_chat_start(
    body: PracticeChatStartRequest, me: User = ChatMe, db: Session = DB
) -> PracticeChatStartResponse:
    """Ghim cây và chân dung khách; chờ Sale mở lời ở nút gốc."""
    return _run_chat(chat_svc.start_practice_chat, db, me, body)


@router.post("/practice-chat/briefing", response_model=briefing_svc.PracticeBriefingResponse)
def practice_chat_briefing(
    body: PracticeBriefingRequest,
    me: User = ChatMe,
    db: Session = DB,
):
    """Tài liệu hỗ trợ trước cuộc gọi: trạng thái bật/tắt của lead và tờ phao dựng từ đúng kịch bản phiên sẽ dùng."""
    return _run_chat(briefing_svc.pre_call_briefing, db, me, body)


@router.post("/practice-chat/{id}/turn", response_model=PracticeChatTurnResponse, response_model_exclude_none=True)
def practice_chat_turn(
    id: int, body: PracticeChatTurnRequest, me: User = ChatMe, db: Session = DB
) -> PracticeChatTurnResponse:
    """Gửi lượt nói của sale: kiểm chứng thông tin, lưu lượt, sinh câu phản hồi của khách."""
    return _run_chat(chat_svc.practice_chat_turn, db, me, id, body)


@router.post("/practice-chat/{id}/turns/{turn_no}/audio", status_code=204)
async def practice_chat_turn_audio(
    id: int, turn_no: int, audio: Annotated[UploadFile, File()], me: User = ChatMe, db: Session = DB
) -> Response:
    """Lưu ghi âm lượt sale vừa nói (phòng gọi) vào MinIO để trưởng nhóm nghe lại."""
    data = await audio.read(int(get_settings().max_audio_mb * 1024 * 1024) + 1)
    await run_in_threadpool(_run, session_audio.save_turn_audio, db, me, id, turn_no, data,
                            audio.content_type or "")
    return Response(status_code=204)


@router.post("/practice-chat/{id}/end")
def practice_chat_end(
    id: int, body: PracticeChatEndRequest = PracticeChatEndRequest(), me: User = ChatMe, db: Session = DB
) -> dict:
    """Lưu kết thúc, chấm điểm; gọi lại để thử chấm nếu lần trước lỗi."""
    return _run_chat(chat_svc.end_practice_chat, db, me, id)


@router.post("/fact-check", response_model=FactCheckResponse)
def authenticated_fact_check(body: FactCheckRequest, me: User = Me, db: Session = DB) -> dict:
    from backend.services.fact_check import fact_check
    from backend.services.tenancy import require_project

    _run(require_project, db, me, body.project_id)
    try:
        return fact_check(me.tenant_id, body.project_id, body.session_date, body.claim)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Fact-check is temporarily unavailable") from exc
