"""ElevenLabs Scribe client: audio bytes → Vietnamese transcript and optional word timestamps.

Authentication, unavailable service and invalid audio remain separate errors so callers
can offer the right retry action without fabricating a transcript.
"""

from __future__ import annotations

import mimetypes
import time
from typing import Any

import requests


class STTError(RuntimeError):
    """Speech recognition failed."""


class STTUnavailableError(STTError):
    """Network, service availability, configuration or account limit error."""


class STTAuthError(STTError):
    """Invalid API key or missing Speech to Text permission."""


class STTBadAudioError(STTError):
    """Empty, oversized or unsupported audio."""


NO_TEXT_MESSAGE = "Không nghe ra câu nào — nói to, rõ hơn rồi gửi lại"
AUDIO_MIME = {".webm": "audio/webm", ".ogg": "audio/ogg", ".opus": "audio/ogg", ".wav": "audio/wav",
              ".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".mp4": "audio/mp4", ".flac": "audio/flac"}


def _mime(filename: str, content_type: str | None) -> str:
    if content_type and content_type != "application/octet-stream":
        return content_type
    ext = filename[filename.rfind("."):].lower() if "." in filename else ""
    return AUDIO_MIME.get(ext) or mimetypes.guess_type(filename)[0] or "application/octet-stream"


API_URL = "https://api.elevenlabs.io/v1/speech-to-text"
DEFAULT_TIMEOUT = (5.0, 60.0)
RETRY_STATUSES = {429, 500, 502, 503, 504}
# Account limits are availability errors; changing an otherwise valid API key will not fix them.
ACCOUNT_LIMIT_STATUSES = {"quota_exceeded", "detected_unusual_activity", "payment_required", "free_users_not_allowed"}


def _error(resp: requests.Response) -> tuple[str, str]:
    """(mã trạng thái ElevenLabs, thông điệp) từ body lỗi `{"detail": {"status", "message"}}` hoặc 422 của FastAPI."""
    try:
        detail = resp.json().get("detail", "")
    except (ValueError, AttributeError):
        return "", resp.text[:300]
    if isinstance(detail, dict):
        return str(detail.get("status", "")), str(detail.get("message", detail))[:300]
    return "", str(detail)[:300]


def transcribe_audio_via_elevenlabs(
    audio_file_bytes: bytes,
    *,
    api_key: str,
    model: str = "scribe_v2",
    filename: str = "turn_audio.webm",
    content_type: str | None = None,
    language_code: str = "vi",
    word_timestamps: bool = False,
    timeout: tuple[float, float] = DEFAULT_TIMEOUT,
    retries: int = 1,
    session: requests.Session | None = None,
) -> dict[str, Any]:
    """Trả `{text, words, model, language_code, language_probability, roundtrip_ms}`.

    `words` có dạng `{"w", "s", "e"}`, mốc theo GIÂY để src/services/asr.py chuyển sang mili giây;
    chỉ có khi `word_timestamps=True`. Không gắn thẻ tiếng động (`tag_audio_events=false`): phòng gọi cần đúng
    lời sale nói, không cần "(tiếng cười)".
    """
    if not api_key:
        raise STTUnavailableError("Chưa cấu hình ELEVENLABS_API_KEY trong .env")
    if not audio_file_bytes:
        raise STTBadAudioError("File audio rỗng")
    form = {
        "model_id": model,
        "language_code": language_code,
        "tag_audio_events": "false",
        "timestamps_granularity": "word" if word_timestamps else "none",
    }
    files = {"file": (filename, audio_file_bytes, _mime(filename, content_type))}
    headers = {"xi-api-key": api_key}
    http = session or requests

    last_error: STTError | None = None
    for attempt in range(retries + 1):
        if attempt:
            time.sleep(min(2.0, 0.5 * 2**attempt))
        t0 = time.perf_counter()
        try:
            resp = http.post(API_URL, data=form, files=files, headers=headers, timeout=timeout)
        except requests.exceptions.ReadTimeout as e:
            raise STTUnavailableError(f"ElevenLabs không trả kết quả trong {timeout[1]:.0f}s") from e
        except (requests.exceptions.ConnectTimeout, requests.exceptions.ConnectionError) as e:
            last_error = STTUnavailableError(f"Không kết nối được ElevenLabs: {e}")
            continue
        except requests.exceptions.RequestException as e:
            raise STTUnavailableError(f"Lỗi khi gọi ElevenLabs: {e}") from e

        if resp.status_code in (401, 402, 403):
            status, message = _error(resp)
            if resp.status_code == 402 or status in ACCOUNT_LIMIT_STATUSES:
                raise STTUnavailableError(f"Tài khoản ElevenLabs tạm không dùng được ({status}): {message}")
            raise STTAuthError(
                f"ElevenLabs từ chối khoá ({status or resp.status_code}): {message} — kiểm tra ELEVENLABS_API_KEY "
                "và quyền Speech to Text của khoá"
            )
        if resp.status_code in (400, 413, 415, 422):
            raise STTBadAudioError(f"ElevenLabs không xử lý được audio: {_error(resp)[1]}")
        if resp.status_code in RETRY_STATUSES:
            last_error = STTUnavailableError(f"ElevenLabs lỗi {resp.status_code}: {_error(resp)[1]}")
            continue
        if resp.status_code >= 400:
            raise STTUnavailableError(f"ElevenLabs lỗi {resp.status_code}: {_error(resp)[1]}")

        try:
            body = resp.json()
        except ValueError as e:
            raise STTUnavailableError("ElevenLabs trả về dữ liệu không phải JSON") from e
        if not isinstance(body, dict) or "text" not in body:
            raise STTUnavailableError(f"Phản hồi ElevenLabs không đúng định dạng: {str(body)[:200]}")
        words = [
            {"w": w["text"], "s": w["start"], "e": w["end"]}
            for w in body.get("words") or []
            if w.get("type") == "word" and w.get("start") is not None and w.get("end") is not None
        ]
        return {
            "text": str(body.get("text") or "").strip(),
            "words": words if word_timestamps else [],
            "model": model,
            "language_code": body.get("language_code"),
            "language_probability": body.get("language_probability"),
            "roundtrip_ms": int((time.perf_counter() - t0) * 1000),
        }

    assert last_error is not None
    raise last_error
