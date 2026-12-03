"""Client ElevenLabs Scribe với HTTP giả — không gọi mạng, không tốn hạn mức."""

from types import SimpleNamespace

import pytest

from src.services.elevenlabs_stt import (
    API_URL,
    STTAuthError,
    STTBadAudioError,
    STTUnavailableError,
    transcribe_audio_via_elevenlabs,
)

BODY = {
    "language_code": "vie",
    "language_probability": 0.99,
    "text": " Dạ em chào anh. ",
    "words": [
        {"text": "Dạ", "type": "word", "start": 0.1, "end": 0.3},
        {"text": " ", "type": "spacing", "start": 0.3, "end": 0.35},
        {"text": "em", "type": "word", "start": 0.35, "end": 0.5},
        {"text": "(tiếng ồn)", "type": "audio_event", "start": 0.5, "end": 0.9},
    ],
}


class FakeSession:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls: list[dict] = []

    def post(self, url, **kw):
        self.calls.append({"url": url, **kw})
        status, body = self.replies.pop(0)
        return SimpleNamespace(status_code=status, json=lambda: body, text=str(body))


def call(session, **kw):
    return transcribe_audio_via_elevenlabs(b"webm", api_key="xi-test", filename="turn.webm", session=session, **kw)


def test_sends_vietnamese_scribe_request_and_maps_words_in_seconds():
    http = FakeSession((200, BODY))
    out = call(http, word_timestamps=True)
    sent = http.calls[0]
    assert sent["url"] == API_URL and sent["headers"] == {"xi-api-key": "xi-test"}
    assert sent["data"] == {"model_id": "scribe_v2", "language_code": "vi", "tag_audio_events": "false",
                            "timestamps_granularity": "word"}
    assert sent["files"]["file"] == ("turn.webm", b"webm", "audio/webm")
    assert out["text"] == "Dạ em chào anh." and out["model"] == "scribe_v2" and out["language_code"] == "vie"
    assert out["words"] == [{"w": "Dạ", "s": 0.1, "e": 0.3}, {"w": "em", "s": 0.35, "e": 0.5}]
    assert isinstance(out["roundtrip_ms"], int)


def test_text_only_requests_no_timestamps():
    http = FakeSession((200, BODY))
    out = call(http)
    assert http.calls[0]["data"]["timestamps_granularity"] == "none" and out["words"] == []


def test_missing_key_or_audio_fail_before_network():
    with pytest.raises(STTUnavailableError, match="ELEVENLABS_API_KEY"):
        transcribe_audio_via_elevenlabs(b"x", api_key="", session=FakeSession())
    with pytest.raises(STTBadAudioError):
        transcribe_audio_via_elevenlabs(b"", api_key="xi-test", session=FakeSession())


@pytest.mark.parametrize(
    ("status", "body", "error"),
    [
        (401, {"detail": {"status": "missing_permissions", "message": "needs speech_to_text"}}, STTAuthError),
        (401, {"detail": {"status": "invalid_api_key", "message": "Invalid API key"}}, STTAuthError),
        (401, {"detail": {"status": "quota_exceeded", "message": "out of credits"}}, STTUnavailableError),
        (402, {"detail": {"status": "payment_required", "message": "pay"}}, STTUnavailableError),
        (422, {"detail": [{"loc": ["body", "file"], "msg": "invalid audio"}]}, STTBadAudioError),
    ],
)
def test_errors_are_split_by_how_to_handle_them(status, body, error):
    with pytest.raises(error):
        call(FakeSession((status, body)))


def test_transient_errors_are_retried_once(monkeypatch):
    monkeypatch.setattr("src.services.elevenlabs_stt.time.sleep", lambda s: None)
    http = FakeSession((503, {"detail": "busy"}), (200, BODY))
    assert call(http)["text"] == "Dạ em chào anh." and len(http.calls) == 2
    with pytest.raises(STTUnavailableError, match="429"):
        call(FakeSession((429, {"detail": "busy"}), (429, {"detail": "busy"})))
