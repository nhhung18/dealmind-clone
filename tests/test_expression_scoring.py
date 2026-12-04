"""Prototype chấm thể hiện qua camera (eval/expression_scoring): chỉ hành vi quan sát được, hiệu chỉnh theo người/camera,
thiếu dữ liệu thì không chấm. Dữ liệu là phiên mô phỏng, không phải người thật."""

import json

import pytest

from eval.expression_scoring.prototype import Sample, Turn, score_samples, score_stored
from eval.expression_scoring.run import simulated, stored_vision
from eval.expression_scoring.simulated import ARCHETYPES, session


@pytest.fixture(scope="module")
def rows():
    return {row["session"]: row for row in simulated(seeds=3)}


def test_attentive_sale_scores_full_block_and_never_affects_the_session_score(rows):
    a = rows["chu_dong"]["muc_a"]
    assert a["status"] == "ok" and a["block_score"] >= 90
    assert a["rubric_points_of_100"] == pytest.approx(a["block_score"] * 0.1, abs=0.05)
    assert all(row[level]["affects_score"] is False for row in rows.values() for level in ("muc_a", "muc_b"))


def test_reading_notes_lowers_gaze_and_is_explained(rows):
    a = rows["doc_kich_ban"]["muc_a"]
    assert a["criteria"]["huong_nhin"] < 60
    assert any("liên tục" in note for note in a["notes"])


def test_tension_on_objection_turns_only_affects_stability(rows):
    a = rows["cang_khi_bi_phan_doi"]["muc_a"]
    assert a["criteria"]["on_dinh"] == 0
    assert a["criteria"]["huong_nhin"] >= 90 and a["criteria"]["mo_dau_ket"] == 100


def test_calibration_removes_camera_placement_bias_that_absolute_thresholds_have(rows):
    row = rows["camera_lech"]
    assert row["muc_a"]["criteria"]["huong_nhin"] >= 90
    assert row["muc_b"]["criteria"]["huong_nhin"] <= 10, "production thresholds read an offset camera as looking away"


def test_poor_light_is_not_scored_instead_of_penalised(rows):
    for level in ("muc_a", "muc_b"):
        result = rows["thieu_sang"][level]
        assert result["status"] == "khong_du_du_lieu"
        assert result["block_score"] is None and result["rubric_points_of_100"] is None
        assert set(result["criteria"].values()) == {None}


def test_no_emotion_or_psychological_labels_in_output(rows):
    text = json.dumps(rows, ensure_ascii=False).lower()
    for word in ("emotion", "cảm xúc", "tự tin", "confidence", "lo lắng", "tức giận", "happy", "valence"):
        assert word not in text


def test_missing_objection_turns_drops_stability_and_reweights():
    turns = [Turn(turn_no=t.turn_no, pressure=False, samples=t.samples) for t in session("chu_dong")]
    result = score_samples(turns)
    assert result["criteria"]["on_dinh"] is None
    assert result["block_score"] == round((result["criteria"]["huong_nhin"] * 0.4 + result["criteria"]["mo_dau_ket"] * 0.3) / 0.7)


def test_too_few_samples_or_turns_is_not_scored():
    one = [Turn(turn_no=1, samples=[Sample(timestamp_ms=i * 500, face=True, yaw=0, pitch=0) for i in range(60)])]
    assert score_samples(one)["status"] == "khong_du_du_lieu"
    assert score_stored([], {})["status"] == "khong_du_du_lieu"


def test_stored_summaries_use_the_production_summary_and_previous_customer_expression():
    turns = session("cang_khi_bi_phan_doi")
    stored = [{"turn_no": t.turn_no, "vision": stored_vision(t)} for t in turns]
    assert {s["vision"]["source"] for s in stored} == {"mediapipe"}
    calm = score_stored(stored, {})
    assert calm["criteria"]["on_dinh"] is None, "no customer pressure recorded, no stability criterion"
    pressured = score_stored(stored, {str(t.turn_no - 1): "angry" for t in turns if t.pressure})
    assert pressured["criteria"]["on_dinh"] == 0


def test_every_archetype_is_documented_and_deterministic():
    assert set(ARCHETYPES) == {"chu_dong", "doc_kich_ban", "cang_khi_bi_phan_doi", "camera_lech", "thieu_sang"}
    assert session("camera_lech", 3) == session("camera_lech", 3)
