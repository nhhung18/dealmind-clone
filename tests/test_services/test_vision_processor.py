"""Khuôn mặt phân tích trên CPU server sau cuộc gọi: số đo bị giới hạn, server tự viết mọi chữ trong báo cáo."""
import json
import math
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.config import get_settings
from src.services.vision_processor import (
    BLENDSHAPES,
    FaceObservations,
    analyze_frames,
    head_pose,
    open_landmarker,
    summarize,
)

FACE = Path(__file__).resolve().parents[1] / "fixtures" / "face_small.jpg"  # khách mẫu đang cười, 240px


def _mediapipe_loads() -> bool:
    try:
        import mediapipe  # noqa: F401
        return True
    except (ImportError, OSError):  # máy chạy test thiếu libEGL/libxcb; image production đã cài (Dockerfile)
        return False


needs_mediapipe = pytest.mark.skipif(not _mediapipe_loads(), reason="mediapipe chưa nạp được trên máy chạy test")


def observation(smile=0.1, brow=0.1, mouth=0.1):
    values = dict.fromkeys(BLENDSHAPES, 0.1)
    for name, value in (("mouthSmile", smile), ("browDown", brow), ("mouthFrown", mouth)):
        values[name + "Left"] = values[name + "Right"] = value
    return values


def payload(away=()):
    return {"duration_ms": 3500, "processing_ms": 200, "reason": None,
            "samples": [{"timestamp_ms": i * 500, "head": {"yaw": 40.0 if i in away else 2.0, "pitch": 5.0},
                         "blendshapes": observation(smile=0.8 if i in (0, 1) else 0.1, brow=0.9 if i in (3, 4) else 0.1)}
                        for i in range(7)]}


def test_observed_expressions_are_not_emotions_or_aus():
    result = summarize(FaceObservations.model_validate_json(json.dumps(payload())))
    assert result["status"] == "ok" and result["provider"] == "server_cpu"
    assert result["measurement_origin"] == "server" and result["model"]["running_mode"] == "VIDEO"
    assert result["friendly_ratio"] == pytest.approx(2 / 7, abs=0.001)
    assert result["frown_ratio"] == pytest.approx(2 / 7, abs=0.001)
    assert result["looking_away_ratio"] == 0
    assert result["au_means"] == result["emotion_distribution"] == {}
    assert result["valence_mean"] is result["arousal_mean"] is result["dominant_emotion"] is None
    [moment] = result["negative_moments"]
    assert moment["trigger"] == "browDown" and moment["peak_ms"] == 1500
    assert moment["end_ms"] <= 3500


def test_looking_away_comes_from_head_pose_and_needs_two_frames_in_a_row():
    result = summarize(FaceObservations.model_validate(payload(away=(5, 6))))
    assert result["looking_away_ratio"] == pytest.approx(2 / 7, abs=0.001)
    assert any(m["trigger"] == "lookAway" and m["start_ms"] == 2500 for m in result["negative_moments"])
    assert "nhìn ra ngoài khung 29%" in result["summary"]
    single = summarize(FaceObservations.model_validate(payload(away=(6,))))
    assert not any(m["trigger"] == "lookAway" for m in single["negative_moments"])


def test_head_pose_from_the_face_transformation_matrix():
    identity = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
    assert (head_pose(identity).yaw, head_pose(identity).pitch) == (0, 0)
    a = math.radians(30)
    turned = [[math.cos(a), 0, math.sin(a), 0], [0, 1, 0, 0], [-math.sin(a), 0, math.cos(a), 0], [0, 0, 0, 1]]
    assert head_pose(turned).yaw == pytest.approx(30, abs=0.2) and abs(head_pose(turned).pitch) < 0.2


@pytest.mark.parametrize("reason", ["model_unavailable", "camera_unavailable", None])
def test_no_samples_is_a_visible_skip(reason):
    data = payload() | {"samples": [], "reason": reason}
    assert summarize(FaceObservations.model_validate(data))["status"] == "vision_skipped"


def test_no_face_and_single_frame_noise():
    data = payload()
    for sample in data["samples"]:
        sample["blendshapes"] = None
    assert summarize(FaceObservations.model_validate(data))["status"] == "no_face_detected"
    data = payload()
    for sample in data["samples"]:
        sample["blendshapes"] = observation()
    data["samples"][3]["blendshapes"] = observation(mouth=0.9)
    assert summarize(FaceObservations.model_validate(data))["negative_moments"] == []


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -0.1, 1.1, True, "0.5"])
def test_bad_coefficient_is_rejected(bad):
    data = payload()
    data["samples"][0]["blendshapes"]["mouthSmileLeft"] = bad
    with pytest.raises(ValidationError):
        FaceObservations.model_validate(data)


@pytest.mark.parametrize("field,value", [("summary", "forged summary"), ("video", "raw image"),
    ("tenant_id", "another tenant"), ("duration_ms", 120_001), ("processing_ms", -1), ("reason", "Fear")])
def test_extra_fields_and_unbounded_values_are_rejected(field, value):
    with pytest.raises(ValidationError):
        FaceObservations.model_validate(payload() | {field: value})


def test_missing_blendshape_bad_head_timestamps_and_sample_limit():
    data = payload()
    del data["samples"][0]["blendshapes"]["mouthSmileLeft"]
    with pytest.raises(ValidationError):
        FaceObservations.model_validate(data)
    data = payload()
    data["samples"][0]["head"] = {"yaw": 400.0, "pitch": 0.0}
    with pytest.raises(ValidationError):
        FaceObservations.model_validate(data)
    for stamps in ([0, 0], [500, 0], [0, 3501]):
        with pytest.raises(ValidationError):
            FaceObservations.model_validate(payload() | {"samples": [
                {"timestamp_ms": t, "blendshapes": None} for t in stamps]})
    with pytest.raises(ValidationError):
        FaceObservations.model_validate(payload() | {"duration_ms": 61_000, "samples": [
            {"timestamp_ms": i * 1000, "blendshapes": None} for i in range(61)]})


@needs_mediapipe
def test_real_face_landmarker_on_cpu_reads_a_smiling_face_looking_at_the_camera():
    jpeg = FACE.read_bytes()
    with open_landmarker(get_settings().vision_model_path) as landmarker:
        observed = analyze_frames(landmarker, [(0, jpeg), (500, jpeg), (1000, jpeg)], 1500)
        # Cùng một landmarker cho cả phiên: lượt sau cộng dồn mốc thời gian (chế độ VIDEO cần tăng dần)
        again = analyze_frames(landmarker, [(0, jpeg)], 600, offset_ms=2500)
    assert all(s.blendshapes is not None and s.head is not None for s in observed.samples + again.samples)
    result = summarize(observed)
    assert result["status"] == "ok" and result["face_presence_ratio"] == 1
    assert result["friendly_ratio"] == 1 and result["looking_away_ratio"] == 0
