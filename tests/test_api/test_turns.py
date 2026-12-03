import json

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from src.api.turns import get_turn_pipeline, get_turn_store
from src.main import app
from src.models.turn import SpeechSegment
from src.services.asr import ASRRouter, MockASRProvider
from src.services.audio_processor import AudioProcessor
from src.services.turn_pipeline import TurnPipeline
from src.services.turn_store import TurnStore
from tests.audio_utils import make_wav_bytes

SESSION = "ses_test"
# 4s: 0.5s im lặng + 3s tín hiệu + 0.5s im lặng, để qua được bước kiểm tra chất lượng audio.
AUDIO = make_wav_bytes([(0.5, 0.0), (3.0, 0.3), (0.5, 0.0)])


class FakeVAD:
    """Segment cố định để kiểm được số liệu timing chính xác."""

    def detect(self, samples, sample_rate):
        return [SpeechSegment(start_ms=1200, end_ms=2000), SpeechSegment(start_ms=3100, end_ms=3500)]


def metrics_json(**overrides) -> str:
    payload = {
        "session_id": SESSION,
        "turn_index": 3,
        "idempotency_key": f"{SESSION}-t3",
        "clock": {"t_customer_start": 995_000.0, "t_customer_end": 1_000_000.0, "t_record_start": 1_000_000.0},
        "vision": {
            "status": "ok",
            "eye_contact_ratio": 0.68,
            "face_present_ratio": 0.93,
            "gaze_away_events": [{"start_ms": 500, "end_ms": 1500, "direction": "down"}],
        },
    }
    payload.update(overrides)
    return json.dumps(payload)


@pytest_asyncio.fixture
async def turn_client():
    pipeline = TurnPipeline(AudioProcessor(), FakeVAD(), ASRRouter([MockASRProvider()]))
    store = TurnStore()
    app.dependency_overrides[get_turn_pipeline] = lambda: pipeline
    app.dependency_overrides[get_turn_store] = lambda: store
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


async def post_turn(client, metrics: str, audio: bytes = AUDIO):
    return await client.post(
        f"/api/sessions/{SESSION}/turns",
        files={"audio": ("turn.wav", audio, "audio/wav")},
        data={"metrics": metrics, "customer_text": "Bao giờ thì có sổ hồng em?"},
    )


@pytest.mark.asyncio
async def test_submit_turn_fuses_all_streams(turn_client):
    response = await post_turn(turn_client, metrics_json())
    assert response.status_code == 200
    fused = response.json()["fused"]
    assert fused["degraded_modes"] == []
    assert fused["customer_text"] == "Bao giờ thì có sổ hồng em?"
    assert fused["timing"]["latency_ms"] == 1200
    assert fused["timing"]["speech_ms"] == 1200
    assert fused["timing"]["pauses"] == [{"start_ms": 2000, "dur_ms": 1100}]
    assert fused["timing"]["speech_rate_spm"] > 0
    assert fused["text_metrics"]["filler_count"] == 1
    assert fused["vision"]["gaze_away_ms"] == 1000
    assert fused["asr_provider"] == "mock"


@pytest.mark.asyncio
async def test_corrupt_audio_degrades_instead_of_failing(turn_client):
    response = await post_turn(turn_client, metrics_json(), audio=b"not an audio file")
    assert response.status_code == 200
    fused = response.json()["fused"]
    assert "vad_skipped" in fused["degraded_modes"]
    assert fused["timing"] is None
    assert any(d.startswith("audio:") for d in fused["diagnostics"])
    assert fused["sale_text"]  # ASR vẫn chạy được trên file gốc


@pytest.mark.asyncio
async def test_vision_skipped_is_flagged(turn_client):
    response = await post_turn(turn_client, metrics_json(vision={"status": "skipped", "reason": "low_face_presence"}))
    assert response.json()["fused"]["degraded_modes"] == ["vision_skipped"]


@pytest.mark.asyncio
async def test_replay_with_same_idempotency_key(turn_client):
    first = (await post_turn(turn_client, metrics_json())).json()
    second = (await post_turn(turn_client, metrics_json())).json()
    assert second["replayed"] is True
    assert second["turn_id"] == first["turn_id"]
    listed = (await turn_client.get(f"/api/sessions/{SESSION}/turns")).json()
    assert len(listed) == 1


@pytest.mark.asyncio
async def test_invalid_metrics_json(turn_client):
    response = await post_turn(turn_client, "{not json")
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_session_mismatch(turn_client):
    response = await post_turn(turn_client, metrics_json(session_id="other"))
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_empty_audio(turn_client):
    response = await post_turn(turn_client, metrics_json(), audio=b"")
    assert response.status_code == 400
