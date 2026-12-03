"""Đọc câu của khách AI thành tiếng: ElevenLabs (mặc định khi có khoá), OpenAI TTS hoặc Gemini TTS.

ElevenLabs — giọng theo tính cách khách, giọng điệu đổi theo cảm xúc ở từng lượt:
  - model mặc định eleven_flash_v2_5: đọc tiếng Việt, độ trễ thấp. Multilingual v2 (mặc định của API
    ElevenLabs) không có tiếng Việt nên luôn gửi model_id rõ ràng
  - chọn giọng một lần theo chân dung của phiên (`voice_profile`): nóng tính, dè dặt, phân tích, cả tin, người
    lớn tuổi mỗi loại một giọng nữ/nam và một nhịp nền (`PERSONA_TONES`); cả cuộc gọi giữ cùng một người nói
  - cảm xúc lấy từ `expression` mà model khách trả mỗi lượt theo câu trả lời của sale
    (practice_chat.EXPRESSION_RULES), cộng lên nhịp nền (`EXPRESSION_SHIFT`): stability thấp = biểu cảm hơn,
    style, speed
  - xin PCM 24 kHz rồi bọc WAV như nhánh Gemini: avatar và bản ghi âm cả cuộc gọi cần WAV mono 16-bit

Gemini, đã đo trên key của dự án (29/09/2026):
  - gemini-2.5-flash-preview-tts đọc đúng tiếng Việt kể cả con số ("52 triệu" → "năm mươi hai triệu"),
    trả PCM 16-bit 24kHz thô
  - dòng gemini-3.8-*-tts đọc to cả câu chỉ dẫn giọng điệu nếu có, và trả sẵn WAV
  → chỉ gửi đúng câu cần đọc, không kèm chỉ dẫn; xử lý cả hai định dạng trả về
"""

from __future__ import annotations

import base64
import io
import logging
import re
import unicodedata
import wave
from functools import lru_cache

import requests

from src.config import get_settings

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
OPENAI_TTS_URL = "https://api.openai.com/v1/audio/speech"
ELEVENLABS_TTS_URL = "https://api.elevenlabs.io/v1/text-to-speech/{voice}"
ELEVENLABS_RATE = 24000
logger = logging.getLogger(__name__)

# Giọng có sẵn của ElevenLabs (đã gọi thử tiếng Việt 2026-10-16 trên gói Free; giọng Voice Library cần gói trả phí).
# Bỏ Roger/Callum/George/Chris: đọc câu ngắn dài gấp đôi hoặc thừa khoảng lặng. Tính cách → (giọng nữ, giọng nam).
PERSONA_VOICES: dict[str, tuple[str, str]] = {
    "nong_tinh": ("FGY2WhTYpPnrIDTdsKH5", "TX3LPaxmHKxFdv7VOQHJ"),  # Laura · Liam: sắc, nhiều năng lượng
    "de_dat": ("EXAVITQu4vr4xnSDxMaL", "cjVigY5qzO86Huf0OWal"),     # Sarah · Eric: nhẹ, mềm
    "phan_tich": ("Xb7hH8MSUJpSbSDYk0k2", "onwK4e9ZLuTAKqWW03F9"),  # Alice · Daniel: rõ, chắc giọng
    "ca_tin": ("cgSgspJ2msm6clMCkdW9", "bIHbv24MWmeRgasZH58o"),     # Jessica · Will: tươi, thân thiện
    "lon_tuoi": ("pFZP5JQG7iQjIQuC4Bku", "nPczCjzI2devNBz1zQrb"),   # Lily · Brian: trầm, từ tốn
}
# Đo cùng giọng, cùng câu (2026-10-16): speed đổi thời lượng thật ±25–30% (0,8 ↔ 1,2), stability 0,2 làm cao độ
# dao động nhiều hơn ~25%; style 0,9 gần như không đổi gì mà làm giọng kém ổn định. Nên độ chênh dựa vào speed và
# stability, style chỉ thêm ít.
# Nhịp nền của từng tính cách (lượt «neutral»), đặt gần 1,0 để cảm xúc còn chỗ tăng/giảm trước khi chạm giới hạn.
# Khoá "" = chưa nhận ra tính cách.
PERSONA_TONES: dict[str, dict[str, float]] = {
    "": {"stability": 0.55, "style": 0.0, "speed": 1.0},
    "nong_tinh": {"stability": 0.45, "style": 0.15, "speed": 1.05},
    "de_dat": {"stability": 0.65, "style": 0.0, "speed": 0.9},
    "phan_tich": {"stability": 0.7, "style": 0.05, "speed": 0.96},
    "ca_tin": {"stability": 0.5, "style": 0.15, "speed": 1.0},
    "lon_tuoi": {"stability": 0.65, "style": 0.05, "speed": 0.88},
}
# Cảm xúc của lượt (cùng tập nhãn với CustomerExpression) cộng lên nhịp nền. Giá trị khởi điểm, chỉnh theo tai nghe.
EXPRESSION_SHIFT: dict[str, dict[str, float]] = {
    "neutral": {"stability": 0.0, "style": 0.0, "speed": 0.0},
    "interested": {"stability": -0.15, "style": 0.15, "speed": 0.1},
    "confused": {"stability": -0.1, "style": 0.1, "speed": -0.18},
    "skeptical": {"stability": -0.2, "style": 0.2, "speed": -0.12},
    "angry": {"stability": -0.35, "style": 0.35, "speed": 0.18},
}
LIMITS = {"stability": (0.2, 1.0), "style": (0.0, 1.0), "speed": (0.7, 1.2)}  # speed: giới hạn của ElevenLabs
# Flash v2.5 đôi khi đọc lan man: 2026-10-15/16 có 4/43 lần gọi câu ~1,5–2,5 s trả về 7–30 s, kể cả thông số ổn định.
# Đọc đúng chậm nhất (speed 0,7) vẫn trên 12 ký tự/giây; dài hơn ngưỡng này thì đọc lại một lần.
MIN_CHARS_PER_SECOND = 12
MIN_LIMIT_SECONDS = 4.0  # câu rất ngắn vẫn có khoảng lặng đầu/cuối

# Nhận tính cách từ chân dung (chữ tự do do lead nhập hoặc ma trận «Nóng tính: Nói nhanh…»). Thứ tự là ưu tiên:
# «Ngắt lời, đòi số liệu» là nóng tính trước khi là phân tích.
TONE_TERMS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("nong_tinh", ("nóng tính", "nóng nảy", "ngắt lời", "cắt lời", "hỏi dồn", "gay gắt", "nói nhanh", "sốt ruột")),
    ("de_dat", ("dè dặt", "e dè", "rụt rè", "ngần ngại", "chậm rãi", "nói chậm", "trả lời cụt", "im lâu")),
    ("phan_tich", ("phân tích", "số liệu", "con số", "giả định", "logic", "bình tĩnh")),
    ("ca_tin", ("cả tin", "dễ tin", "cởi mở", "dễ chịu", "nhiệt tình", "dễ bị thuyết phục")),
)
ELDER_TERMS = ("nghỉ hưu", "về hưu", "lớn tuổi", "cao tuổi", "người già", "con cháu")
ELDER_XUNG_HO = re.compile(r"^(?:cô|chú|bác|ông|bà)(?:\s|$|[–-])", re.IGNORECASE)
FEMALE = re.compile(r"^(?:chị|cô|bà)(?:\s|$|[–-])", re.IGNORECASE)  # cùng quy tắc chọn giọng của CallRoom
DIFFICULTY_TONE = {1: "ca_tin", 2: "de_dat", 3: "nong_tinh"}  # như persona_bridge khi không nhận ra tính cách


class TTSUnavailableError(RuntimeError):
    """Không đọc được thành tiếng — giao diện hiện chữ thay thế."""


def provider() -> str:
    """auto: ElevenLabs khi có khoá (đổi sắc thái theo cảm xúc), không thì OpenAI, rồi Gemini."""
    s = get_settings()
    if s.tts_provider != "auto":
        return s.tts_provider
    return "elevenlabs" if s.elevenlabs_api_key else "openai" if s.openai_api_key else "gemini"


def voice_for(xung_ho: str) -> str:
    s = get_settings()
    female = xung_ho == "chị"
    match provider():
        case "elevenlabs":
            return s.elevenlabs_voice_female if female else s.elevenlabs_voice_male
        case "openai":
            return s.openai_tts_voice_female if female else s.openai_tts_voice_male
        case _:
            return s.tts_voice_female if female else s.tts_voice_male


def _norm(text: object) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(text or "")).lower()).strip()


def persona_tone(persona: dict | None) -> str:
    """Tính cách để chọn giọng và nhịp nền: khoá của PERSONA_TONES ("" khi không có chân dung)."""
    if not persona:
        return ""
    traits = persona.get("traits") if isinstance(persona.get("traits"), dict) else {}
    about = _norm(" ".join(str(x or "") for x in (traits.get("background"), persona.get("description"))))
    if ELDER_XUNG_HO.match(_norm(traits.get("xung_ho"))) or any(t in about for t in ELDER_TERMS):
        return "lon_tuoi"
    # Ô «Phong cách hành vi» quyết định trước; không có thì đọc tên + mô tả (tên ma trận «Nóng tính · …»)
    for text in (_norm(traits.get("behavior_style")), _norm(f"{persona.get('name') or ''} {about}")):
        for tone, terms in TONE_TERMS:
            if any(term in text for term in terms):
                return tone
    return DIFFICULTY_TONE.get(persona.get("difficulty") if isinstance(persona.get("difficulty"), int) else 2, "")


def voice_profile(persona: dict | None, xung_ho: str = "anh") -> tuple[str, str]:
    """(giọng, tính cách) của khách trong phiên. Giới tính theo xưng hô trong chân dung (không có thì `xung_ho`);
    ElevenLabs chọn giọng riêng theo tính cách, nhà cung cấp khác chỉ có một giọng nữ/nam."""
    traits = (persona or {}).get("traits")
    xung_ho = str((traits if isinstance(traits, dict) else {}).get("xung_ho") or xung_ho)
    female = bool(FEMALE.match(xung_ho.strip()))
    tone = persona_tone(persona)
    if tone and provider() == "elevenlabs":
        voices = get_settings().elevenlabs_persona_voices.get(tone) or PERSONA_VOICES[tone]
        return voices[0 if female else 1], tone
    return voice_for("chị" if female else "anh"), tone


def voice_settings(expression: str = "neutral", tone: str = "") -> dict[str, float]:
    """voice_settings ElevenLabs = nhịp nền của tính cách + cảm xúc của lượt; nhãn lạ coi như neutral / ""."""
    base, shift = PERSONA_TONES.get(tone, PERSONA_TONES[""]), EXPRESSION_SHIFT.get(expression, EXPRESSION_SHIFT["neutral"])
    out = {"similarity_boost": 0.75}
    for key, (low, high) in LIMITS.items():
        out[key] = round(min(high, max(low, base[key] + shift[key])), 2)
    return out


def _pcm_to_wav(pcm: bytes, rate: int) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return buf.getvalue()


@lru_cache(maxsize=256)  # cùng một câu (phát lại, ghép bản ghi âm cả cuộc gọi) không gọi lại model
def synthesize(text: str, voice: str, expression: str = "neutral", tone: str = "") -> bytes:
    """Trả WAV mono. `expression` (cảm xúc của lượt) và `tone` (tính cách, từ voice_profile) chỉ ElevenLabs dùng."""
    from backend.services.platform_usage import metered
    s = get_settings()
    name = provider()
    model = {"elevenlabs": s.elevenlabs_tts_model, "openai": s.openai_tts_model}.get(name, s.tts_model)
    estimate = ({"characters": len(text)} if name in ("elevenlabs", "openai")
                else {"input_tokens": len(text.encode()) + 512, "output_tokens": 8192})
    estimate["_tts_characters"] = len(text)
    with metered("tts", name, model, estimate) as units:
        if name == "elevenlabs":
            return _elevenlabs(text, voice, expression, units, tone)
        return _synthesize(text, voice, units)


def _too_long(pcm: bytes, text: str) -> bool:
    seconds = len(pcm) / (2 * ELEVENLABS_RATE)
    return seconds > max(MIN_LIMIT_SECONDS, 1.0 + len(text) / MIN_CHARS_PER_SECOND)


def _elevenlabs(text: str, voice: str, expression: str, units: dict, tone: str = "") -> bytes:
    s = get_settings()
    if not s.elevenlabs_api_key:
        raise TTSUnavailableError("Chưa cấu hình ELEVENLABS_API_KEY")
    settings = voice_settings(expression, tone)
    pcm = _elevenlabs_pcm(text, voice, settings)
    units["characters"] = len(text)
    if _too_long(pcm, text):
        # Đọc lại một lần, giữ tốc độ của cảm xúc nhưng ổn định hơn; ElevenLabs tính tiền cả hai lần
        logger.warning("ElevenLabs TTS dài bất thường (%.1fs cho %d ký tự), đọc lại",
                       len(pcm) / (2 * ELEVENLABS_RATE), len(text))
        pcm = _elevenlabs_pcm(text, voice, {**settings, "stability": max(settings["stability"], 0.6), "style": 0.0})
        units["characters"] = 2 * len(text)
        if _too_long(pcm, text):
            # Không phát vài chục giây âm thanh lạ: phòng gọi chuyển sang giọng trình duyệt và hiện chữ
            raise TTSUnavailableError("ElevenLabs đọc sai câu (âm thanh dài bất thường) sau khi thử lại")
    return _pcm_to_wav(pcm, ELEVENLABS_RATE)


def _elevenlabs_pcm(text: str, voice: str, settings: dict[str, float]) -> bytes:
    s = get_settings()
    body: dict = {"text": text, "model_id": s.elevenlabs_tts_model, "voice_settings": settings}
    if "_v2_5" in s.elevenlabs_tts_model:  # Flash/Turbo v2.5 nhận ép ngôn ngữ; v2 thì không
        body["language_code"] = "vi"
    try:
        resp = requests.post(
            ELEVENLABS_TTS_URL.format(voice=voice),
            params={"output_format": f"pcm_{ELEVENLABS_RATE}"},
            headers={"xi-api-key": s.elevenlabs_api_key, "Content-Type": "application/json"},
            json=body,
            timeout=(5, 30),
        )
    except requests.exceptions.RequestException as e:
        raise TTSUnavailableError(f"Không gọi được ElevenLabs TTS: {e}") from e
    if resp.status_code != 200:
        detail = resp.text[:300]
        if "missing_permissions" in detail:
            raise TTSUnavailableError("Khoá ElevenLabs chưa bật quyền Text to Speech")
        if "voice_not_found" in detail:
            raise TTSUnavailableError(f"Không tìm thấy giọng ElevenLabs «{voice}» — kiểm tra ELEVENLABS_VOICE_*")
        raise TTSUnavailableError(f"ElevenLabs TTS lỗi {resp.status_code}: {detail[:200]}")
    if not resp.content:
        raise TTSUnavailableError("ElevenLabs TTS trả về không có audio")
    return resp.content


def _synthesize(text, voice, units):
    s = get_settings()
    if provider() == "openai":
        openai_voice = voice if voice in {"alloy", "echo", "fable", "onyx", "nova", "shimmer"} else ("nova" if voice in {s.tts_voice_female, "Kore"} else "alloy")
        try:
            resp = requests.post(
                OPENAI_TTS_URL,
                headers={"Authorization": f"Bearer {s.openai_api_key}", "Content-Type": "application/json"},
                json={
                    "model": s.openai_tts_model,
                    "input": text,
                    "voice": openai_voice,
                    "response_format": "wav",
                },
                timeout=(5, 30),
            )
        except requests.exceptions.RequestException as e:
            raise TTSUnavailableError(f"Không gọi được OpenAI TTS: {e}") from e
        if resp.status_code != 200:
            raise TTSUnavailableError(f"OpenAI TTS lỗi {resp.status_code}: {resp.text[:200]}")
        units["characters"] = len(text)
        return resp.content

    if not s.gemini_api_key:
        raise TTSUnavailableError("Chưa cấu hình ELEVENLABS_API_KEY, OPENAI_API_KEY hoặc GEMINI_API_KEY")
    body = {
        "contents": [{"parts": [{"text": text}]}],
        "generationConfig": {
            "maxOutputTokens": 8192,
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}},
        },
    }
    try:
        resp = requests.post(
            GEMINI_URL.format(model=s.tts_model),
            headers={"x-goog-api-key": s.gemini_api_key},
            json=body,
            timeout=(5, 40),
        )
    except requests.exceptions.RequestException as e:
        raise TTSUnavailableError(f"Không gọi được Gemini TTS: {e}") from e
    if resp.status_code != 200:
        raise TTSUnavailableError(f"Gemini TTS lỗi {resp.status_code}: {resp.text[:200]}")
    try:
        payload = resp.json()
        part = payload["candidates"][0]["content"]["parts"][0]["inlineData"]
        audio = base64.b64decode(part["data"])
        usage = payload.get("usageMetadata", {})
        if isinstance(usage.get("promptTokenCount"), int) and isinstance(usage.get("candidatesTokenCount"), int):
            units.update(input_tokens=usage["promptTokenCount"], output_tokens=usage["candidatesTokenCount"])
    except (KeyError, IndexError, ValueError) as e:
        raise TTSUnavailableError("Gemini TTS trả về không có audio") from e
    mime = part.get("mimeType", "")
    if audio[:4] == b"RIFF" or "wav" in mime:
        return audio
    rate = int(m.group(1)) if (m := re.search(r"rate=(\d+)", mime)) else 24000
    return _pcm_to_wav(audio, rate)
