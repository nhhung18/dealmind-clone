"""Late Fusion: gộp Audio timing (VAD) + Vision (client) + Text (ASR) thành FusedTurnData (Payload #4)."""

import re
import unicodedata

from src.models.turn import (
    ClientMetrics,
    DegradedMode,
    FusedTurnData,
    FusedVision,
    TextMetrics,
    TimingMetrics,
    VisionMetrics,
    Word,
)
from src.services.asr import ASRResult

# Âm ngập ngừng. Không gồm từ đệm lịch sự như "dạ", "ạ" vì đó là văn phong đúng của sale.
FILLERS = frozenset({"ờ", "ơ", "ừ", "ừm", "ưm", "ờm", "ùm", "à", "hmm", "hm", "um", "uh"})
_EDGE_PUNCT = ".,!?…;:\"'()[]{}-–—“”‘’"
_SYLLABLE_SPLIT = re.compile(r"[\s_]+")


def normalize_token(token: str) -> str:
    return unicodedata.normalize("NFC", token).strip(_EDGE_PUNCT + " ").lower()


def count_syllables(words: list[Word]) -> int:
    """Tiếng Việt: mỗi âm tiết cách nhau bởi dấu cách; một số ASR nối từ ghép bằng '_' (sổ_hồng)."""
    return sum(len([p for p in _SYLLABLE_SPLIT.split(normalize_token(w.w)) if p]) for w in words if not w.is_filler)


def fuse_vision(vision: VisionMetrics | None) -> FusedVision | None:
    if vision is None or vision.status != "ok":
        return None
    return FusedVision(
        eye_contact_ratio=vision.eye_contact_ratio,
        face_present_ratio=vision.face_present_ratio,
        head_pose_deg=vision.head_pose_deg,
        gaze_away_ms=sum(ev.end_ms - ev.start_ms for ev in vision.gaze_away_events),
        gaze_away_events=vision.gaze_away_events,
    )


def fuse_turn(
    metrics: ClientMetrics,
    timing: TimingMetrics | None,
    asr: ASRResult,
    audio_duration_ms: int | None,
    customer_text: str | None = None,
    diagnostics: list[str] | None = None,
) -> FusedTurnData:
    """degraded_modes suy ra hoàn toàn từ dữ liệu đầu vào: thiếu luồng nào thì gắn cờ luồng đó."""
    diagnostics = list(diagnostics or [])
    degraded: list[DegradedMode] = []

    vision = fuse_vision(metrics.vision)
    if vision is None:
        degraded.append(DegradedMode.VISION_SKIPPED)
        reason = metrics.vision.reason if metrics.vision else "client không gửi vision"
        diagnostics.append(f"vision: {reason or 'client đánh dấu skipped'}")

    if timing is None:
        degraded.append(DegradedMode.VAD_SKIPPED)

    words: list[Word] = []
    text_metrics = None
    transcript = asr.transcript
    if transcript is None:
        degraded.append(DegradedMode.ASR_FAILED)
    else:
        if asr.used_secondary:
            degraded.append(DegradedMode.ASR_SECONDARY)
        if transcript.timestamps_estimated:
            diagnostics.append(f"asr: {transcript.provider} không trả mốc từng từ — mốc được rải đều theo thời lượng")
        words = [w.model_copy(update={"is_filler": normalize_token(w.w) in FILLERS}) for w in transcript.words]
        fillers = [normalize_token(w.w) for w in words if w.is_filler]
        text_metrics = TextMetrics(word_count=len(words), filler_count=len(fillers), fillers=fillers)
        if timing is not None and timing.speech_ms > 0:
            timing = timing.model_copy(
                update={"speech_rate_spm": round(count_syllables(words) * 60_000 / timing.speech_ms, 1)}
            )

    if metrics.client_flags.offline_replayed:
        degraded.append(DegradedMode.OFFLINE_REPLAYED)

    return FusedTurnData(
        session_id=metrics.session_id,
        turn_index=metrics.turn_index,
        customer_text=customer_text,
        sale_text=transcript.text if transcript else None,
        audio_duration_ms=audio_duration_ms,
        timing=timing,
        text_metrics=text_metrics,
        vision=vision,
        words=words,
        asr_provider=transcript.provider if transcript else None,
        degraded_modes=degraded,
        # Không có transcript thì LLM không chấm được nội dung → chuyển người chấm.
        needs_human_review=transcript is None,
        diagnostics=diagnostics,
    )
