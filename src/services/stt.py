"""ElevenLabs Scribe speech recognition and configuration status for voice practice."""
from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from src.config import Settings
from src.services.elevenlabs_stt import STTBadAudioError, STTUnavailableError, transcribe_audio_via_elevenlabs

NOT_CONFIGURED = "Chưa cấu hình dịch vụ nhận giọng nói — đặt ELEVENLABS_API_KEY trong .env"


def transcribe_speech(data: bytes, settings: Settings, *, filename: str = "turn_audio.webm",
                      content_type: str | None = None, word_timestamps: bool = False) -> dict[str, Any]:
    """Recognize speech with the configured service; never return a fabricated fallback."""
    from backend.services.platform_usage import TENANT, metered
    from src.services.audio_processor import AudioProcessingError, AudioProcessor

    if not settings.elevenlabs_api_key:
        raise STTUnavailableError(NOT_CONFIGURED)
    seconds = 0
    if TENANT.get() is not None:
        with tempfile.TemporaryDirectory(prefix="dealmind-meter-") as folder:
            source, target = Path(folder) / "input.audio", Path(folder) / "decoded.wav"
            source.write_bytes(data)
            try:
                decoded = AudioProcessor(settings.ffmpeg_binary, settings.ffmpeg_timeout_s).to_wav(source, target)
                seconds = decoded.duration_ms / 1000
            except AudioProcessingError as exc:
                raise STTBadAudioError("Không đo được thời lượng audio") from exc
    with metered("stt", "elevenlabs", settings.elevenlabs_stt_model, {"seconds": seconds}) as units:
        result = transcribe_audio_via_elevenlabs(
            data, api_key=settings.elevenlabs_api_key, model=settings.elevenlabs_stt_model, filename=filename,
            content_type=content_type, word_timestamps=word_timestamps, timeout=(5.0, settings.elevenlabs_timeout_s))
        units["seconds"] = seconds
        return {**result, "provider": "elevenlabs"}


def stt_status(settings: Settings) -> dict[str, Any]:
    """Configuration status only; polling does not send audio or incur recognition charges."""
    base = {"provider": "elevenlabs", "provider_label": "ElevenLabs Scribe"}
    if not settings.elevenlabs_api_key:
        return {**base, "state": "chua_cau_hinh", "label": "Chưa cấu hình",
                "missing": ["ELEVENLABS_API_KEY"], "message": NOT_CONFIGURED}
    return {**base, "state": "san_sang", "label": "Sẵn sàng", "model": settings.elevenlabs_stt_model,
            "message": f"Nhận dạng bằng ElevenLabs {settings.elevenlabs_stt_model} trên cloud."}
