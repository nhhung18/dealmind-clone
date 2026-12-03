"""ASR providers for the turn pipeline: ElevenLabs Scribe or the explicit test mock.

Provider priority is configured by ASR_PRIMARY / ASR_SECONDARY.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from src.config import get_settings
from src.models.turn import Word
from src.services.elevenlabs_stt import transcribe_audio_via_elevenlabs


@dataclass(frozen=True)
class ASRInput:
    original_path: Path  # file gốc WebM/Opus; AWS Transcribe nhận trực tiếp định dạng này
    wav_path: Path | None  # WAV 16kHz mono, None nếu decode thất bại
    duration_ms: int | None
    language: str = "vi-VN"


@dataclass(frozen=True)
class Transcript:
    text: str
    words: list[Word]
    provider: str
    timestamps_estimated: bool = False  # provider không trả mốc từng từ, mốc được rải đều theo thời lượng


class ASRProvider(Protocol):
    name: str

    def transcribe(self, audio: ASRInput) -> Transcript: ...


class MockASRProvider:
    """Transcript cố định; timestamp rải đều trên 10–90% thời lượng audio thật để timeline khớp với VAD."""

    name = "mock"
    SCRIPT = [
        ("Dạ", 0.97),
        ("ờ,", 0.62),
        ("khoảng", 0.95),
        ("sáu", 0.96),
        ("tháng", 0.97),
        ("nữa", 0.94),
        ("là", 0.93),
        ("có", 0.96),
        ("sổ", 0.91),
        ("anh", 0.95),
        ("ạ.", 0.92),
    ]
    DEFAULT_DURATION_MS = 4_000

    def transcribe(self, audio: ASRInput) -> Transcript:
        duration_ms = audio.duration_ms or self.DEFAULT_DURATION_MS
        start_ms = duration_ms * 0.1
        step_ms = duration_ms * 0.8 / len(self.SCRIPT)
        words = [
            Word(w=token, s=round(start_ms + i * step_ms), e=round(start_ms + (i + 0.85) * step_ms), conf=conf)
            for i, (token, conf) in enumerate(self.SCRIPT)
        ]
        return Transcript(text=" ".join(token for token, _ in self.SCRIPT), words=words, provider=self.name)


def spread_words(tokens: list[str], duration_ms: int | None) -> list[Word]:
    """Rải đều các từ trên 10–90% thời lượng khi provider không trả mốc thời gian từng từ."""
    if not tokens:
        return []
    duration = duration_ms or 1000 * len(tokens) // 3
    start, step = duration * 0.1, duration * 0.8 / len(tokens)
    return [Word(w=t, s=round(start + i * step), e=round(start + (i + 0.85) * step)) for i, t in enumerate(tokens)]


def _transcript(out: dict, provider: str, duration_ms: int | None) -> Transcript:
    """JSON `{text, words: [{w, s, e}]}` (mốc theo GIÂY) → Transcript mốc mili giây; thiếu mốc thì rải đều."""
    text = str(out.get("text", "")).strip()
    words = [
        Word(w=str(w["w"]).strip(), s=round(float(w["s"]) * 1000), e=round(float(w["e"]) * 1000))
        for w in out.get("words") or []
        if str(w.get("w", "")).strip() and w.get("s") is not None and w.get("e") is not None
    ]
    if words:
        return Transcript(text=text, words=words, provider=provider)
    return Transcript(text=text, words=spread_words(text.split(), duration_ms), provider=provider,
                      timestamps_estimated=True)


class ElevenLabsProvider:
    """ElevenLabs Scribe trên cloud — gửi file gốc, nhận mốc từng từ; tính tiền theo thời lượng audio."""

    name = "elevenlabs"

    def __init__(self, api_key: str | None = None, model: str | None = None, timeout_s: float | None = None):
        settings = get_settings()
        self.api_key = settings.elevenlabs_api_key if api_key is None else api_key
        self.model = settings.elevenlabs_stt_model if model is None else model
        self.timeout_s = settings.elevenlabs_timeout_s if timeout_s is None else timeout_s

    def transcribe(self, audio: ASRInput) -> Transcript:
        path = audio.original_path
        out = transcribe_audio_via_elevenlabs(
            path.read_bytes(), api_key=self.api_key, model=self.model, filename=path.name, word_timestamps=True,
            timeout=(5.0, self.timeout_s),
        )
        return _transcript(out, self.name, audio.duration_ms)


ASR_PROVIDERS: dict[str, Callable[[], ASRProvider]] = {
    "mock": MockASRProvider,
    "elevenlabs": ElevenLabsProvider,
}


@dataclass(frozen=True)
class ASRResult:
    transcript: Transcript | None
    used_secondary: bool = False
    errors: list[str] = field(default_factory=list)


class ASRRouter:
    def __init__(self, providers: Sequence[ASRProvider]):
        if not providers:
            raise ValueError("ASRRouter cần ít nhất một provider")
        self._providers = list(providers)

    @property
    def provider_names(self) -> list[str]:
        return [p.name for p in self._providers]

    def transcribe(self, audio: ASRInput) -> ASRResult:
        errors: list[str] = []
        for i, provider in enumerate(self._providers):
            try:
                transcript = provider.transcribe(audio)
            except Exception as e:  # provider ngoài có thể ném lỗi mạng/SDK bất kỳ
                errors.append(f"{provider.name}: {e}")
                continue
            return ASRResult(transcript=transcript, used_secondary=i > 0, errors=errors)
        return ASRResult(transcript=None, errors=errors)


def build_asr_router(primary: str, secondary: str = "") -> ASRRouter:
    names = [name for name in (primary, secondary) if name]
    unknown = [name for name in names if name not in ASR_PROVIDERS]
    if unknown:
        raise ValueError(f"ASR provider chưa đăng ký: {unknown}. Đang có: {sorted(ASR_PROVIDERS)}")
    return ASRRouter([ASR_PROVIDERS[name]() for name in names])
