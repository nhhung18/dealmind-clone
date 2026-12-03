"""API contract cho luồng chấm từng lượt nói: Payload #2 (Client → Server) và Payload #4 (Fusion → LLM)."""

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class DegradedMode(StrEnum):
    VISION_SKIPPED = "vision_skipped"
    VAD_SKIPPED = "vad_skipped"
    ASR_SECONDARY = "asr_secondary"
    ASR_FAILED = "asr_failed"
    LLM_FALLBACK = "llm_fallback"
    OFFLINE_REPLAYED = "offline_replayed"


# ---------- Payload #2: Client → Server (trường `metrics` trong multipart) ----------


class ClientClock(BaseModel):
    """Epoch ms, lấy từ cùng một đồng hồ client: performance.timeOrigin + performance.now()."""

    t_customer_start: float | None = Field(default=None, ge=0, description="Persona Player bắt đầu phát câu của khách")
    t_customer_end: float = Field(..., ge=0, description="Persona Player phát xong câu của khách")
    t_record_start: float = Field(..., ge=0, description="MediaRecorder bắt đầu ghi (sự kiện onstart)")

    @model_validator(mode="after")
    def _customer_start_before_end(self) -> "ClientClock":
        if self.t_customer_start is not None and self.t_customer_start > self.t_customer_end:
            raise ValueError("t_customer_start phải <= t_customer_end")
        return self


class AudioInfo(BaseModel):
    mime: str = "audio/webm;codecs=opus"
    duration_ms: int | None = Field(default=None, ge=0)
    sample_rate: int | None = Field(default=None, gt=0)


class HeadPose(BaseModel):
    yaw_mean: float | None = None
    pitch_mean: float | None = None
    yaw_std: float | None = Field(default=None, ge=0)


class GazeAwayEvent(BaseModel):
    start_ms: int = Field(..., ge=0)
    end_ms: int = Field(..., ge=0)
    direction: Literal["down", "up", "left", "right", "unknown"] = "unknown"

    @model_validator(mode="after")
    def _end_after_start(self) -> "GazeAwayEvent":
        if self.end_ms < self.start_ms:
            raise ValueError("end_ms phải >= start_ms")
        return self


class VisionMetrics(BaseModel):
    status: Literal["ok", "skipped"]
    reason: str | None = Field(default=None, description="Lý do skip, ví dụ low_face_presence")
    model: str | None = None
    fps_effective: float | None = Field(default=None, ge=0)
    face_present_ratio: float | None = Field(default=None, ge=0, le=1)
    eye_contact_ratio: float | None = Field(default=None, ge=0, le=1)
    head_pose_deg: HeadPose | None = None
    blink_per_min: float | None = Field(default=None, ge=0)
    gaze_away_events: list[GazeAwayEvent] = Field(default_factory=list)


class ClientFlags(BaseModel):
    echo_cancellation: bool = True
    offline_replayed: bool = False
    retry_count: int = Field(default=0, ge=0)


class ClientMetrics(BaseModel):
    """Payload #2 — chuỗi JSON gửi kèm file audio của một lượt nói."""

    session_id: str = Field(..., min_length=1, max_length=128)
    turn_index: int = Field(..., ge=0)
    idempotency_key: str = Field(..., min_length=1, max_length=128)
    clock: ClientClock
    audio: AudioInfo = Field(default_factory=AudioInfo)
    vision: VisionMetrics | None = None
    client_flags: ClientFlags = Field(default_factory=ClientFlags)


# ---------- Payload #4: dữ liệu đã fuse ----------
# Mọi offset *_ms tính từ đầu file audio của lượt (t_record_start = 0), cùng trục với word timestamps của ASR.


class SpeechSegment(BaseModel):
    start_ms: int
    end_ms: int


class Pause(BaseModel):
    start_ms: int
    dur_ms: int


class TimingMetrics(BaseModel):
    latency_ms: int | None = Field(
        default=None, description="Âm: sale nói chen trước khi khách dứt câu. None: không phát hiện tiếng nói"
    )
    first_speech_ms: int | None = None
    speech_ms: int = 0
    speech_rate_spm: float | None = Field(default=None, description="Âm tiết/phút trên thời lượng có tiếng nói")
    pauses: list[Pause] = Field(default_factory=list)
    speech_segments: list[SpeechSegment] = Field(default_factory=list)


class Word(BaseModel):
    w: str
    s: int
    e: int
    conf: float | None = Field(default=None, ge=0, le=1)
    is_filler: bool = False


class TextMetrics(BaseModel):
    word_count: int
    filler_count: int
    fillers: list[str]


class FusedVision(BaseModel):
    eye_contact_ratio: float | None
    face_present_ratio: float | None
    head_pose_deg: HeadPose | None
    gaze_away_ms: int
    gaze_away_events: list[GazeAwayEvent]


class FusedTurnData(BaseModel):
    """Payload #4 — một lượt nói đã gộp Audio timing (VAD) + Vision (client) + Text (ASR)."""

    session_id: str
    turn_index: int
    customer_text: str | None
    sale_text: str | None
    audio_duration_ms: int | None
    timing: TimingMetrics | None
    text_metrics: TextMetrics | None
    vision: FusedVision | None
    words: list[Word]
    asr_provider: str | None
    degraded_modes: list[DegradedMode]
    needs_human_review: bool
    diagnostics: list[str] = Field(default_factory=list, description="Lý do của từng nhánh fallback, để debug")


class TurnResponse(BaseModel):
    turn_id: str
    status: Literal["fused"] = "fused"
    replayed: bool = Field(default=False, description="True nếu idempotency_key này đã được xử lý trước đó")
    fused: FusedTurnData
