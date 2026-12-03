"""Môi trường giọng nói cho trang luyện tập.

    GET  /api/voice/stt/status      trạng thái dịch vụ nhận giọng nói phòng gọi đang dùng (ElevenLabs)
    POST /api/voice/tts             đọc câu của khách thành tiếng (ElevenLabs, giọng theo cảm xúc; OpenAI/Gemini dự phòng)
    POST /api/voice/transcribe      nhận dạng audio thật: ElevenLabs Scribe
    POST /api/voice/vision          nhận khung hình JPEG của một lượt sale; phân tích trên CPU server sau cuộc gọi
"""

import logging
from time import perf_counter
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from sqlalchemy.orm import Session

from backend.api.provider_scope import provider_scope
from backend.db.base import get_db
from src.config import get_settings
from src.services.elevenlabs_stt import (
    NO_TEXT_MESSAGE,
    STTAuthError,
    STTBadAudioError,
    STTUnavailableError,
)
from src.services.stt import stt_status, transcribe_speech
from src.services.tts import TTSUnavailableError, synthesize, voice_profile
from src.services.tts import provider as tts_provider
from src.services.vision_processor import MAX_FRAMES, MAX_TURN_MS

router = APIRouter(prefix="/api/voice", tags=["voice"], dependencies=[Depends(provider_scope)])
logger = logging.getLogger(__name__)


@router.get("/stt/status")
def speech_status() -> dict[str, Any]:
    # tts_provider: phòng gọi ưu tiên giọng ElevenLabs (đổi sắc thái theo cảm xúc) hơn giọng có sẵn của trình duyệt
    return {**stt_status(get_settings()), "tts_provider": tts_provider()}


class TTSRequest(BaseModel):
    session_id: int | None = Field(default=None, gt=0)
    text: str = Field(min_length=1, max_length=800)
    xung_ho: Literal["anh", "chị", "anh/chị"] = "anh"  # chỉ dùng khi không có chân dung của phiên
    # Cảm xúc khách của lượt này (practice_chat trả mỗi lượt) — ElevenLabs đổi sắc thái giọng theo nhãn
    expression: Literal["neutral", "interested", "confused", "skeptical", "angry"] = "neutral"


@router.post("/tts", response_class=Response)
async def tts(req: TTSRequest, request: Request) -> Response:
    start = perf_counter()
    status = "error"
    # Giọng theo chân dung đã lưu của phiên (provider_scope đã kiểm phiên thuộc người gọi), không theo trình duyệt
    voice, tone = voice_profile(getattr(request.state, "practice_persona", None), req.xung_ho)
    try:
        wav = await run_in_threadpool(synthesize, req.text.strip(), voice, req.expression, tone)
        status = "ok"
    except TTSUnavailableError as e:
        raise HTTPException(503, f"Không đọc được thành tiếng: {e}") from e
    finally:
        logger.info("stage=tts elapsed_ms=%.2f status=%s", (perf_counter() - start) * 1000, status)
    return Response(content=wav, media_type="audio/wav", headers={"Cache-Control": "no-store"})


@router.post("/transcribe")
async def transcribe_audio(
    audio: Annotated[UploadFile, File(description="File âm thanh WebM, WAV, MP3 của người nói")],
) -> dict[str, Any]:
    """Nhận diện tiếng Việt bằng ElevenLabs Scribe."""
    settings = get_settings()
    max_bytes = int(settings.max_audio_mb * 1024 * 1024)
    data = await audio.read(max_bytes + 1)
    if not data:
        raise HTTPException(400, "File audio rỗng")
    if len(data) > max_bytes:
        raise HTTPException(413, f"Audio vượt {settings.max_audio_mb:.0f}MB")
    start = perf_counter()
    status = "error"
    provider = ""
    try:
        stt = await run_in_threadpool(
            transcribe_speech,
            data,
            settings,
            filename=audio.filename or "turn_audio.webm",
            content_type=audio.content_type,
            word_timestamps=False,  # Phòng gọi chỉ dùng text, không cần căn chỉnh từng từ.
        )
        status, provider = "ok", stt["provider"]
    except STTBadAudioError as e:
        raise HTTPException(422, f"Không đọc được audio: {e}") from e
    except STTAuthError as e:
        raise HTTPException(502, str(e)) from e
    except STTUnavailableError as e:
        raise HTTPException(503, f"Dịch vụ nhận giọng nói chưa dùng được: {e}") from e
    finally:
        logger.info("stage=stt elapsed_ms=%.2f status=%s provider=%s", (perf_counter() - start) * 1000, status, provider)
    text = str(stt.get("text", "")).strip()
    if not text:
        raise HTTPException(422, NO_TEXT_MESSAGE)
    return {
        "text": text,
        "provider": stt["provider"],
        "model": stt.get("model"),
        "roundtrip_ms": stt.get("roundtrip_ms", 0),
        "is_real": True,
    }


MAX_FRAME_BYTES = 80_000  # JPEG 320px chất lượng 0,7 thường 10–20 KB
JPEG_MAGIC = bytes((0xFF, 0xD8, 0xFF))


class FrameMeta(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    duration_ms: int = Field(ge=0, le=MAX_TURN_MS)
    timestamps: list[int] = Field(max_length=MAX_FRAMES)

    @model_validator(mode="after")
    def ordered(self):
        if any(t < 0 or t > self.duration_ms for t in self.timestamps) or any(
                b <= a for a, b in zip(self.timestamps, self.timestamps[1:])):
            raise ValueError("Mốc thời gian phải tăng dần và nằm trong lượt nói")
        return self


@router.post("/vision")
async def vision(
    request: Request,
    meta: Annotated[str, Form(max_length=4000)],
    frames: Annotated[list[UploadFile], File(description="Khung JPEG chụp khi sale nói")] = [],  # noqa: B006
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Lưu tạm khung hình của một lượt; Face Landmarker chạy trên CPU server SAU cuộc gọi rồi xoá ảnh."""
    try:
        parsed = FrameMeta.model_validate_json(meta)
    except ValidationError:
        raise HTTPException(422, "Thông tin khung hình không hợp lệ") from None
    if len(frames) != len(parsed.timestamps):
        raise HTTPException(422, "Số khung hình không khớp mốc thời gian")
    images = []
    for upload in frames:
        data = await upload.read(MAX_FRAME_BYTES + 1)
        if len(data) > MAX_FRAME_BYTES or not data.startswith(JPEG_MAGIC):
            raise HTTPException(422, "Khung hình phải là ảnh JPEG nhỏ hơn 80 KB")
        images.append(data)
    actor = getattr(request.state, "provider_actor", None)
    if actor is None:
        raise HTTPException(401, "Cần đăng nhập")
    from backend.services.media import save_frames
    return save_frames(db, actor, request.state.vision_target, parsed.duration_ms, list(zip(parsed.timestamps, images)))
