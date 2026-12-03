from pathlib import Path

import pytest

from src.services.asr import ASRInput, ASRRouter, ElevenLabsProvider, MockASRProvider, build_asr_router

AUDIO = ASRInput(original_path=Path("turn.webm"), wav_path=None, duration_ms=5000)


class FailingProvider:
    name = "failing"

    def transcribe(self, audio: ASRInput):
        raise RuntimeError("timeout")


def test_router_falls_back_to_secondary():
    result = ASRRouter([FailingProvider(), MockASRProvider()]).transcribe(AUDIO)
    assert result.transcript.provider == "mock"
    assert result.used_secondary is True
    assert result.errors == ["failing: timeout"]


def test_router_returns_none_when_all_providers_fail():
    result = ASRRouter([FailingProvider(), FailingProvider()]).transcribe(AUDIO)
    assert result.transcript is None
    assert len(result.errors) == 2


def test_mock_timestamps_fit_audio_duration():
    words = MockASRProvider().transcribe(AUDIO).words
    assert all(0 <= w.s < w.e <= 5000 for w in words)
    assert [w.s for w in words] == sorted(w.s for w in words)


def test_build_router_rejects_unknown_provider():
    with pytest.raises(ValueError, match="aws"):
        build_asr_router("mock", "aws")


@pytest.mark.parametrize("timestamps", [True, False])
def test_elevenlabs_adapter_uses_original_audio_and_maps_word_timing(tmp_path, monkeypatch, timestamps):
    source = tmp_path / "turn.webm"
    source.write_bytes(b"original opus")
    sent = {}
    def recognize(data, **kwargs):
        sent.update(data=data, **kwargs)
        return {"text": "Dạ vâng", "words": [{"w": "Dạ", "s": 0.15, "e": 0.3}, {"w": "vâng", "s": 0.4, "e": 0.7}] if timestamps else []}
    monkeypatch.setattr("src.services.asr.transcribe_audio_via_elevenlabs", recognize)
    result = ElevenLabsProvider(api_key="test").transcribe(ASRInput(source, None, 2000))
    assert sent["data"] == b"original opus" and sent["word_timestamps"] is True
    assert result.provider == "elevenlabs" and result.text == "Dạ vâng"
    assert result.timestamps_estimated is not timestamps
    if timestamps:
        assert [(w.s, w.e) for w in result.words] == [(150, 300), (400, 700)]
    else:
        assert all(0 <= w.s < w.e <= 2000 for w in result.words)
