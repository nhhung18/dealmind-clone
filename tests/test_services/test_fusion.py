from src.models.turn import ClientMetrics, DegradedMode, TimingMetrics, Word
from src.services.asr import ASRResult, Transcript
from src.services.fusion import fuse_turn


def make_metrics(**overrides) -> ClientMetrics:
    payload = {
        "session_id": "ses_1",
        "turn_index": 0,
        "idempotency_key": "ses_1-t0",
        "clock": {"t_customer_end": 1000.0, "t_record_start": 1000.0},
        "vision": {
            "status": "ok",
            "eye_contact_ratio": 0.7,
            "gaze_away_events": [{"start_ms": 0, "end_ms": 400}, {"start_ms": 1000, "end_ms": 1600}],
        },
    }
    payload.update(overrides)
    return ClientMetrics.model_validate(payload)


def test_fillers_speech_rate_and_vision():
    words = [Word(w="Dạ", s=0, e=200), Word(w="ờ,", s=250, e=500), Word(w="sổ_hồng", s=600, e=1000), Word(w="ạ.", s=1000, e=1100)]
    fused = fuse_turn(
        metrics=make_metrics(),
        timing=TimingMetrics(latency_ms=800, first_speech_ms=800, speech_ms=3000),
        asr=ASRResult(transcript=Transcript(text="Dạ ờ, sổ_hồng ạ.", words=words, provider="mock")),
        audio_duration_ms=4000,
    )
    assert fused.text_metrics.filler_count == 1
    assert fused.text_metrics.fillers == ["ờ"]
    assert [w.is_filler for w in fused.words] == [False, True, False, False]
    # 4 âm tiết không tính filler (Dạ, sổ, hồng, ạ) trong 3s nói → 80 âm tiết/phút
    assert fused.timing.speech_rate_spm == 80.0
    assert fused.vision.gaze_away_ms == 1000
    assert fused.degraded_modes == []
    assert fused.needs_human_review is False


def test_missing_streams_are_flagged():
    metrics = make_metrics(
        vision={"status": "skipped", "reason": "low_face_presence"},
        client_flags={"offline_replayed": True},
    )
    fused = fuse_turn(metrics=metrics, timing=None, asr=ASRResult(transcript=None, errors=["mock: timeout"]), audio_duration_ms=None)
    assert set(fused.degraded_modes) == {
        DegradedMode.VISION_SKIPPED,
        DegradedMode.VAD_SKIPPED,
        DegradedMode.ASR_FAILED,
        DegradedMode.OFFLINE_REPLAYED,
    }
    assert fused.needs_human_review is True
    assert fused.sale_text is None
    assert any("low_face_presence" in d for d in fused.diagnostics)


def test_secondary_asr_is_flagged():
    transcript = Transcript(text="Dạ", words=[Word(w="Dạ", s=0, e=200)], provider="backup")
    fused = fuse_turn(
        metrics=make_metrics(),
        timing=None,
        asr=ASRResult(transcript=transcript, used_secondary=True),
        audio_duration_ms=1000,
    )
    assert DegradedMode.ASR_SECONDARY in fused.degraded_modes
    assert fused.asr_provider == "backup"
