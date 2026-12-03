"""/api/voice: đọc câu khách thành tiếng (ElevenLabs / Gemini TTS giả) và nhận giọng ElevenLabs."""

import base64
import io
import wave
from types import SimpleNamespace

import pytest

from src.api import voice as api
from src.config import Settings
from src.services import stt, tts


def _gemini_only(**overrides) -> Settings:
    """Nhánh Gemini TTS: có OPENAI_API_KEY thì tts.py ưu tiên OpenAI, kể cả khóa giả của CI."""
    return Settings(_env_file=None, openai_api_key="", **overrides)


@pytest.mark.asyncio
async def test_tts_returns_wav_and_picks_voice_by_xung_ho(client, monkeypatch):
    monkeypatch.setattr(tts, "get_settings", _gemini_only)
    calls = []
    monkeypatch.setattr(api, "synthesize",
                        lambda text, voice, expression, tone="": calls.append((text, voice, expression)) or b"RIFFfake")
    r = await client.post("/api/voice/tts", json={"text": "  Giá bao nhiêu em?  ", "xung_ho": "chị"})
    assert r.status_code == 200
    assert r.headers["content-type"] == "audio/wav"
    assert r.content == b"RIFFfake"
    assert calls == [("Giá bao nhiêu em?", "Kore", "neutral")]
    r = await client.post("/api/voice/tts", json={"text": "Sao đắt thế?", "xung_ho": "chị", "expression": "angry"})
    assert r.status_code == 200 and calls[-1] == ("Sao đắt thế?", "Kore", "angry")
    assert (await client.post("/api/voice/tts", json={"text": "Alo", "expression": "happy"})).status_code == 422


@pytest.mark.asyncio
async def test_tts_unavailable_is_503(client, monkeypatch):
    def boom(text, voice, expression, tone=""):
        raise tts.TTSUnavailableError("hết hạn mức")

    monkeypatch.setattr(api, "synthesize", boom)
    r = await client.post("/api/voice/tts", json={"text": "Alo", "xung_ho": "anh"})
    assert r.status_code == 503 and "hết hạn mức" in r.json()["detail"]


@pytest.mark.asyncio
async def test_tts_rejects_empty_text(client):
    assert (await client.post("/api/voice/tts", json={"text": ""})).status_code == 422


def test_synthesize_wraps_raw_pcm_in_wav(monkeypatch):
    pcm = b"\x00\x01" * 2400
    body = {"candidates": [{"content": {"parts": [{"inlineData": {
        "mimeType": "audio/L16;codec=pcm;rate=24000", "data": base64.b64encode(pcm).decode()}}]}}]}
    sent = {}

    def fake_post(url, headers, json, timeout):
        sent.update(url=url, headers=headers, json=json)
        return SimpleNamespace(status_code=200, json=lambda: body, text="")

    monkeypatch.setattr(tts, "get_settings", lambda: _gemini_only(GEMINI_API_KEY="gk"))
    monkeypatch.setattr(tts.requests, "post", fake_post)
    tts.synthesize.cache_clear()
    wav = tts.synthesize("Dạ em chào anh", "Charon")
    tts.synthesize.cache_clear()
    with wave.open(io.BytesIO(wav)) as w:
        assert (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (24000, 1, 2)
        assert w.readframes(w.getnframes()) == pcm
    assert sent["headers"]["x-goog-api-key"] == "gk"
    # chỉ gửi đúng câu cần đọc — model TTS đọc to cả câu chỉ dẫn nếu có
    assert sent["json"]["contents"] == [{"parts": [{"text": "Dạ em chào anh"}]}]
    assert sent["json"]["generationConfig"]["speechConfig"]["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"] == "Charon"


def test_synthesize_without_key_is_unavailable(monkeypatch):
    monkeypatch.setattr(tts, "get_settings", lambda: _gemini_only(GEMINI_API_KEY=""))
    tts.synthesize.cache_clear()
    with pytest.raises(tts.TTSUnavailableError):
        tts.synthesize("Alo", "Kore")


@pytest.mark.asyncio
async def test_transcribe_rejects_empty(client):
    r = await client.post("/api/voice/transcribe", files={"audio": ("turn.webm", b"", "audio/webm")})
    assert r.status_code == 400


@pytest.mark.asyncio
async def test_transcribe_requires_service_key(client, monkeypatch):
    monkeypatch.setattr(api, "get_settings", lambda: Settings(_env_file=None, elevenlabs_api_key=""))
    r = await client.post("/api/voice/transcribe", files={"audio": ("turn.webm", b"audio", "audio/webm")})
    assert r.status_code == 503 and "ELEVENLABS_API_KEY" in r.json()["detail"]


@pytest.mark.asyncio
async def test_transcribe_elevenlabs_success(client, monkeypatch, caplog):
    caplog.set_level("INFO", logger="src.api.voice")
    sent = {}
    def recognize(data, **kwargs):
        sent.update(data=data, **kwargs)
        return {"text": "Dạ em chào anh", "model": kwargs["model"], "roundtrip_ms": 900}
    monkeypatch.setattr(api, "get_settings", lambda: Settings(_env_file=None, elevenlabs_api_key="xi-test"))
    monkeypatch.setattr(stt, "transcribe_audio_via_elevenlabs", recognize)
    r = await client.post("/api/voice/transcribe", files={"audio": ("turn.webm", b"audio", "audio/webm")})
    assert r.status_code == 200
    assert r.json() == {"text": "Dạ em chào anh", "provider": "elevenlabs", "model": "scribe_v2", "roundtrip_ms": 900, "is_real": True}
    assert sent["data"] == b"audio" and sent["api_key"] == "xi-test"
    assert sent["word_timestamps"] is False and sent["content_type"] == "audio/webm"
    assert "status=ok provider=elevenlabs" in caplog.text
    assert "Dạ em chào anh" not in caplog.text


@pytest.mark.asyncio
@pytest.mark.parametrize(("error", "status"), [("STTAuthError", 502), ("STTUnavailableError", 503), ("STTBadAudioError", 422)])
async def test_transcribe_service_failure_does_not_fabricate_text(client, monkeypatch, error, status):
    from src.services import elevenlabs_stt
    def fail(*args, **kwargs):
        raise getattr(elevenlabs_stt, error)("service failed")
    monkeypatch.setattr(api, "get_settings", lambda: Settings(_env_file=None, elevenlabs_api_key="xi-test"))
    monkeypatch.setattr(stt, "transcribe_audio_via_elevenlabs", fail)
    r = await client.post("/api/voice/transcribe", files={"audio": ("turn.webm", b"audio", "audio/webm")})
    assert r.status_code == status and "service failed" in r.json()["detail"]
    assert "text" not in r.json()


@pytest.mark.asyncio
async def test_transcribe_no_speech_is_rejected(client, monkeypatch):
    monkeypatch.setattr(api, "get_settings", lambda: Settings(_env_file=None, elevenlabs_api_key="xi-test"))
    monkeypatch.setattr(stt, "transcribe_audio_via_elevenlabs", lambda *a, **k: {"text": "  "})
    r = await client.post("/api/voice/transcribe", files={"audio": ("turn.webm", b"audio", "audio/webm")})
    assert r.status_code == 422 and "Không nghe ra câu nào" in r.json()["detail"]


@pytest.mark.asyncio
@pytest.mark.parametrize("key", ["", "xi-test"])
async def test_stt_status_checks_configuration_without_external_requests(client, monkeypatch, key):
    monkeypatch.setattr(api, "get_settings", lambda: Settings(_env_file=None, elevenlabs_api_key=key))
    monkeypatch.setattr(stt, "transcribe_audio_via_elevenlabs", lambda *a, **k: pytest.fail("Status must not send audio"))
    d = (await client.get("/api/voice/stt/status")).json()
    assert d["provider"] == "elevenlabs"
    assert d["state"] == ("san_sang" if key else "chua_cau_hinh")
    if not key:
        assert d["missing"] == ["ELEVENLABS_API_KEY"]


def _elevenlabs(**overrides) -> Settings:
    return Settings(_env_file=None, **{"openai_api_key": "", "gemini_api_key": "", "elevenlabs_api_key": "el-key", **overrides})


def test_elevenlabs_reads_vietnamese_and_changes_tone_by_customer_expression(monkeypatch):
    pcm = b"\x01\x00" * 2400
    sent = []

    def fake_post(url, params, headers, json, timeout):
        sent.append({"url": url, "params": params, "headers": headers, "json": json})
        return SimpleNamespace(status_code=200, content=pcm, text="")

    monkeypatch.setattr(tts, "get_settings", _elevenlabs)
    monkeypatch.setattr(tts.requests, "post", fake_post)
    tts.synthesize.cache_clear()
    voice = tts.voice_for("chị")
    assert voice == _elevenlabs().elevenlabs_voice_female and tts.voice_for("anh") == _elevenlabs().elevenlabs_voice_male
    wav = tts.synthesize("Sao em nói 10% mà tài liệu ghi 8%?", voice, "angry")
    with wave.open(io.BytesIO(wav)) as w:
        assert (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (24000, 1, 2)
        assert w.readframes(w.getnframes()) == pcm
    first = sent[0]
    assert first["url"].endswith(f"/v1/text-to-speech/{voice}") and first["params"] == {"output_format": "pcm_24000"}
    assert first["headers"]["xi-api-key"] == "el-key"
    # Multilingual v2 (mặc định của API) không có tiếng Việt: luôn gửi model và ép ngôn ngữ
    assert first["json"]["model_id"] == "eleven_flash_v2_5" and first["json"]["language_code"] == "vi"
    assert first["json"]["text"] == "Sao em nói 10% mà tài liệu ghi 8%?"
    assert first["json"]["voice_settings"] == tts.voice_settings("angry")
    # Cùng câu nhưng cảm xúc khác là một lần đọc khác; cùng câu cùng cảm xúc lấy từ cache
    tts.synthesize("Sao em nói 10% mà tài liệu ghi 8%?", voice, "neutral")
    tts.synthesize("Sao em nói 10% mà tài liệu ghi 8%?", voice, "angry")
    assert [s["json"]["voice_settings"] for s in sent] == [tts.voice_settings("angry"), tts.voice_settings("neutral")]
    # Cùng câu, cùng cảm xúc nhưng tính cách khác là nhịp khác
    tts.synthesize("Sao em nói 10% mà tài liệu ghi 8%?", voice, "angry", "de_dat")
    assert sent[-1]["json"]["voice_settings"] == tts.voice_settings("angry", "de_dat") != sent[0]["json"]["voice_settings"]
    tts.synthesize.cache_clear()


# Chân dung như trong DB: ma trận ghi «Tên: cách nói», lead nhập chữ tự do (backend/db/demo_seed.py)
def persona(behavior=None, background=None, xung_ho="anh – em", difficulty=2, name="Khách", description=""):
    traits = {k: v for k, v in {"behavior_style": behavior, "background": background, "xung_ho": xung_ho}.items() if v}
    return {"name": name, "description": description, "difficulty": difficulty, "traits": traits}


@pytest.mark.parametrize("p,tone", [
    (persona("Nóng tính: Nói nhanh, hỏi dồn, cắt lời."), "nong_tinh"),
    (persona("Ngắt lời, đòi số liệu"), "nong_tinh"),              # nóng tính trước phân tích
    (persona("Phân tích: Bình tĩnh, hỏi từng lớp."), "phan_tich"),
    (persona("Chậm rãi, hỏi lại nhiều lần"), "de_dat"),
    (persona("Trả lời cụt, im lâu"), "de_dat"),
    (persona("Hỏi nhiều, cởi mở"), "ca_tin"),
    (persona("Nóng tính: Nói nhanh.", "Đã nghỉ hưu, mua cho con cháu."), "lon_tuoi"),  # tuổi quyết định giọng
    (persona(xung_ho="bác – cháu"), "lon_tuoi"),
    (persona(name="Cả tin · Thăm dò · Quan tâm giá"), "ca_tin"),  # không có ô hành vi: đọc tên ma trận
    (persona(difficulty=3), "nong_tinh"),                          # không nhận ra: theo độ khó
    (None, ""),
])
def test_persona_tone_reads_free_text_traits(p, tone):
    assert tts.persona_tone(p) == tone


def test_voice_profile_picks_a_voice_per_personality_and_gender(monkeypatch):
    monkeypatch.setattr(tts, "get_settings", _elevenlabs)
    hot_female = persona("Nóng tính: Nói nhanh.", xung_ho="chị – em")
    assert tts.voice_profile(hot_female) == (tts.PERSONA_VOICES["nong_tinh"][0], "nong_tinh")
    assert tts.voice_profile(persona("Nóng tính: Nói nhanh.")) == (tts.PERSONA_VOICES["nong_tinh"][1], "nong_tinh")
    assert tts.voice_profile(persona("Dè dặt"))[0] != tts.voice_profile(persona("Cả tin"))[0]
    # Không có chân dung: theo xưng hô trình duyệt gửi, giọng mặc định
    assert tts.voice_profile(None, "chị") == (_elevenlabs().elevenlabs_voice_female, "")
    # Ghi đè bằng giọng tiếng Việt trong Voice Library
    vi = lambda: _elevenlabs(elevenlabs_persona_voices={"nong_tinh": ("vi-nu", "vi-nam")})  # noqa: E731
    monkeypatch.setattr(tts, "get_settings", vi)
    assert tts.voice_profile(hot_female) == ("vi-nu", "nong_tinh")
    assert tts.voice_profile(persona("Dè dặt"))[0] == tts.PERSONA_VOICES["de_dat"][1]
    # Nhà cung cấp khác chỉ có một giọng nữ/nam
    monkeypatch.setattr(tts, "get_settings", lambda: _gemini_only(gemini_api_key="g"))
    assert tts.voice_profile(hot_female) == ("Kore", "nong_tinh")


def test_voice_settings_combine_personality_and_turn_emotion_within_limits():
    hot, shy = tts.voice_settings("neutral", "nong_tinh"), tts.voice_settings("neutral", "de_dat")
    assert hot["speed"] > shy["speed"] and hot["stability"] < shy["stability"]
    for tone in tts.PERSONA_TONES:
        calm, angry, confused = (tts.voice_settings(e, tone) for e in ("neutral", "angry", "confused"))
        assert angry["stability"] < calm["stability"] and angry["style"] > calm["style"] and angry["speed"] > calm["speed"]
        assert confused["speed"] < calm["speed"]
        for s in (calm, angry, confused):
            assert all(low <= s[k] <= high for k, (low, high) in tts.LIMITS.items())
    assert tts.voice_settings("happy", "unknown") == tts.voice_settings()
    # Độ chênh dựa vào tốc độ — thông số đo được làm thời lượng đổi thật: giận và bối rối cách nhau rõ
    for tone in tts.PERSONA_TONES:
        assert tts.voice_settings("angry", tone)["speed"] - tts.voice_settings("confused", tone)["speed"] >= 0.3


def _pcm_seconds(seconds: float) -> bytes:
    return b"\x01\x00" * int(seconds * tts.ELEVENLABS_RATE)


@pytest.mark.parametrize("replies,ok,calls", [
    ([2.0], True, 1),            # bình thường: một lần gọi
    ([30.0, 2.0], True, 2),      # đọc lan man → đọc lại một lần, giọng ổn định hơn
    ([30.0, 25.0], False, 2),    # vẫn lan man → báo lỗi để phòng gọi dùng giọng trình duyệt, không phát 30 giây lạ
])
def test_elevenlabs_rereads_once_when_audio_is_abnormally_long(monkeypatch, replies, ok, calls):
    text = "Sao em nói giá này là thấp nhất? Bên kia báo rẻ hơn nhiều mà!"
    sent, queue = [], list(replies)

    def fake_post(url, params, headers, json, timeout):
        sent.append(json["voice_settings"])
        return SimpleNamespace(status_code=200, content=_pcm_seconds(queue.pop(0)), text="")

    monkeypatch.setattr(tts, "get_settings", _elevenlabs)
    monkeypatch.setattr(tts.requests, "post", fake_post)
    units = {}
    if ok:
        with wave.open(io.BytesIO(tts._elevenlabs(text, "v", "angry", units, "nong_tinh"))) as w:
            assert w.getnframes() == int(replies[-1] * tts.ELEVENLABS_RATE)
    else:
        with pytest.raises(tts.TTSUnavailableError, match="dài bất thường"):
            tts._elevenlabs(text, "v", "angry", units, "nong_tinh")
    assert len(sent) == calls and units["characters"] == calls * len(text)  # tính phí đúng số lần đọc
    assert sent[0] == tts.voice_settings("angry", "nong_tinh")
    if calls == 2:
        assert sent[1]["stability"] >= 0.6 and sent[1]["style"] == 0 and sent[1]["speed"] == sent[0]["speed"]


def test_abnormal_length_threshold_keeps_slow_but_correct_reads():
    text = "Dạ, căn này giá bao nhiêu vậy em? Đã gồm VAT chưa?"
    assert not tts._too_long(_pcm_seconds(3.8), text)        # đọc chậm nhất đo được (speed 0,8)
    assert tts._too_long(_pcm_seconds(8.5), text)            # lần lan man ngắn nhất đo được với câu dài hơn
    assert not tts._too_long(_pcm_seconds(3.6), "Alo?")      # câu rất ngắn kèm khoảng lặng cuối


@pytest.mark.parametrize("body,message", [
    ('{"detail":{"status":"missing_permissions","message":"missing text_to_speech"}}', "quyền Text to Speech"),
    ('{"detail":{"status":"voice_not_found"}}', "ELEVENLABS_VOICE_"),
])
def test_elevenlabs_errors_explain_what_to_fix(monkeypatch, body, message):
    monkeypatch.setattr(tts, "get_settings", _elevenlabs)
    monkeypatch.setattr(tts.requests, "post", lambda *a, **k: SimpleNamespace(status_code=401, content=b"", text=body))
    tts.synthesize.cache_clear()
    with pytest.raises(tts.TTSUnavailableError, match=message):
        tts.synthesize("Alo", "voice-x", "neutral")
    tts.synthesize.cache_clear()


def test_provider_auto_prefers_elevenlabs_then_openai_then_gemini(monkeypatch):
    for settings, expected in (
        (_elevenlabs(openai_api_key="sk"), "elevenlabs"),
        (Settings(_env_file=None, elevenlabs_api_key="", openai_api_key="sk"), "openai"),
        (Settings(_env_file=None, elevenlabs_api_key="", openai_api_key=""), "gemini"),
        (_elevenlabs(tts_provider="openai", openai_api_key="sk"), "openai"),
    ):
        monkeypatch.setattr(tts, "get_settings", lambda s=settings: s)
        assert tts.provider() == expected


@pytest.mark.asyncio
async def test_voice_status_tells_the_call_room_which_tts_is_used(client, monkeypatch):
    monkeypatch.setattr(tts, "get_settings", _elevenlabs)
    r = await client.get("/api/voice/stt/status")
    assert r.status_code == 200 and r.json()["tts_provider"] == "elevenlabs"
