import json
import tempfile
import uuid
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import ValidationError

from src.config import get_settings
from src.models.turn import ClientMetrics, TurnResponse
from src.services.turn_pipeline import TurnPipeline
from src.services.turn_store import TurnStore


async def legacy_turn_guard():
    if get_settings().app_env == "production":
        raise HTTPException(403, "Dùng API luyện tập đã xác thực; pipeline demo không lưu quyền sở hữu tenant")


router = APIRouter(tags=["turns"], dependencies=[Depends(legacy_turn_guard)])

_ALLOWED_SUFFIXES = {".webm", ".ogg", ".opus", ".wav", ".m4a", ".mp3", ".mp4"}
_CHUNK_BYTES = 1024 * 1024


def get_turn_pipeline(request: Request) -> TurnPipeline:
    pipeline = getattr(request.app.state, "turn_pipeline", None)
    if pipeline is None:
        raise HTTPException(status_code=503, detail="Turn pipeline chưa khởi tạo")
    return pipeline


def get_turn_store(request: Request) -> TurnStore:
    store = getattr(request.app.state, "turn_store", None)
    if store is None:
        raise HTTPException(status_code=503, detail="Turn store chưa khởi tạo")
    return store


def _parse_metrics(raw: str, session_id: str) -> ClientMetrics:
    try:
        metrics = ClientMetrics.model_validate_json(raw)
    except ValidationError as e:
        raise HTTPException(
            status_code=422,
            detail=json.loads(e.json(include_url=False, include_context=False)),
        ) from e
    if metrics.session_id != session_id:
        raise HTTPException(
            status_code=422,
            detail=f"metrics.session_id ({metrics.session_id}) khác session_id trên URL ({session_id})",
        )
    return metrics


async def _save_upload(upload: UploadFile, dst: Path, max_bytes: int) -> None:
    written = 0
    with dst.open("wb") as f:
        while chunk := await upload.read(_CHUNK_BYTES):
            written += len(chunk)
            if written > max_bytes:
                raise HTTPException(
                    status_code=413,
                    detail=f"Audio vượt {max_bytes // (1024 * 1024)}MB",
                )
            f.write(chunk)
    if written == 0:
        raise HTTPException(status_code=400, detail="File audio rỗng")


@router.post("/sessions/{session_id}/turns", response_model=TurnResponse)
async def submit_turn(
    session_id: str,
    audio: Annotated[UploadFile, File(description="Audio của sale trong lượt này, WebM/Opus từ MediaRecorder")],
    metrics: Annotated[str, Form(description="Chuỗi JSON theo schema ClientMetrics (Payload #2)")],
    pipeline: Annotated[TurnPipeline, Depends(get_turn_pipeline)],
    store: Annotated[TurnStore, Depends(get_turn_store)],
    customer_text: Annotated[
        str | None, Form(description="Câu của khách ở lượt này. Tạm nhận từ client cho tới khi có persona engine")
    ] = None,
) -> TurnResponse:
    """Nhận audio + client metrics của một lượt, chạy VAD/ASR, trả dữ liệu đã fuse (Payload #4)."""
    client_metrics = _parse_metrics(metrics, session_id)

    cached = store.get(session_id, client_metrics.idempotency_key)
    if cached is not None:
        return cached.model_copy(update={"replayed": True})

    suffix = Path(audio.filename or "").suffix.lower()
    max_bytes = int(get_settings().max_audio_mb * 1024 * 1024)
    with tempfile.TemporaryDirectory(prefix="turn_") as tmp:
        audio_path = Path(tmp) / f"input{suffix if suffix in _ALLOWED_SUFFIXES else '.bin'}"
        await _save_upload(audio, audio_path, max_bytes)
        fused = await run_in_threadpool(pipeline.process, client_metrics, audio_path, customer_text)

    response = TurnResponse(turn_id=f"turn_{uuid.uuid4().hex[:12]}", fused=fused)
    store.put(client_metrics.idempotency_key, response)
    return response


@router.get("/sessions/{session_id}/turns", response_model=list[TurnResponse])
async def list_turns(session_id: str, store: Annotated[TurnStore, Depends(get_turn_store)]) -> list[TurnResponse]:
    """Các lượt đã fuse của một phiên, theo thứ tự turn_index. Khối 3 (LLM) sẽ đọc từ đây."""
    return store.list_session(session_id)
