"""Company-defined criteria keep native scores and never mix rubric versions."""

import copy
import json
from importlib import import_module
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import func, select, text

from backend.db import models as m
from backend.models.schemas import RubricCreate
from backend.services import lead, rubrics, scoring, trainee
from backend.services.admin import InvalidInputError, validate_rubric
from backend.services.platform_usage import QuotaError
from tests.test_rubrics import API, fake_import
from tests.test_rubrics import org as rubric_org
from tests.test_scoring import _completed, _payload, _turns

org = rubric_org


def dynamic_body():
    return {"pass_mark": 8, "total_scale": 10, "penalties": [], "axes": [
        {"axis_key": "listening", "label": "Lắng nghe", "weight": 60,
         "description": "Hỏi và xác nhận nhu cầu khách", "scale_min": 1, "scale_max": 5,
         "scale_kind": "numeric", "bands": [
             {"range": "1–2", "label": "Yếu", "desc": "Không làm rõ nhu cầu"},
             {"range": "3–5", "label": "Đạt", "desc": "Hỏi, xác nhận và điều chỉnh tư vấn"}],
         "criteria": [{"name": "Xác nhận nhu cầu", "description": "Hỏi điều khách cần", "source_quote": ""}]},
        {"axis_key": "compliance", "label": "Tuân thủ", "weight": 40,
         "description": "Không đưa cam kết ngoài thẩm quyền", "scale_min": 0, "scale_max": 1,
         "scale_kind": "binary", "bands": [
             {"range": "0", "label": "Không đạt", "desc": "Cam kết không có căn cứ"},
             {"range": "1", "label": "Đạt", "desc": "Chỉ tư vấn trong phạm vi cho phép"}]}]}


def native_axes(body=None):
    return [SimpleNamespace(**a) for a in (body or dynamic_body())["axes"]]


def native_grade():
    payload = _payload()
    payload["axes"] = [dict(payload["axes"][0], axis_key="listening", score=4),
                       dict(payload["axes"][1], axis_key="compliance", score=1)]
    return scoring.validate_grade(json.dumps(payload), _turns(), native_axes())


def test_native_scales_weighting_penalties_and_unassessed():
    data = dynamic_body()
    parsed = RubricCreate.model_validate(data)
    validate_rubric(data["axes"], [], strict=True, total_scale=10, pass_mark=8)
    assert len(parsed.axes) == 2
    grade = native_grade()
    weights = {a.axis_key: a.weight for a in native_axes()}
    assert scoring.calculate_total(grade, weights, [], 0, native_axes(), 10) == 85
    penalty = [{"rule": "Nói sai thông tin dự án", "effect": "−1 điểm tổng"}]
    assert scoring.native_total(scoring.calculate_total(grade, weights, penalty, 1, native_axes(), 10), 10) == 7.5
    grade.axes[1].score = None
    grade.axes[1].evidence = []
    grade.axes[1].not_assessed_reason = "Chưa có cơ hội thể hiện"
    assert scoring.calculate_total(grade, weights, [], 0, native_axes(), 10) == 75
    grade.axes[0].score = None
    with pytest.raises(ValueError):
        scoring.calculate_total(grade, weights, [], 0, native_axes(), 10)


@pytest.mark.parametrize("defect", ["below", "above", "binary", "missing", "duplicate", "unknown"])
def test_grader_must_match_exact_pinned_keys_and_native_scales(defect):
    payload = native_grade().model_dump()
    if defect == "below":
        payload["axes"][0]["score"] = 0
    elif defect == "above":
        payload["axes"][0]["score"] = 6
    elif defect == "binary":
        payload["axes"][1]["score"] = 2
    elif defect == "missing":
        payload["axes"].pop()
    elif defect == "duplicate":
        payload["axes"].append(payload["axes"][0])
    else:
        payload["axes"][0]["axis_key"] = "need"
    with pytest.raises(ValueError):
        scoring.validate_grade(json.dumps(payload), _turns(), native_axes())


@pytest.mark.parametrize("defect", ["duplicate", "empty", "bad_key", "reversed", "binary", "gap", "overlap", "threshold", "penalty"])
def test_invalid_dynamic_configuration_is_rejected(defect):
    data = dynamic_body()
    a = data["axes"][0]
    if defect == "duplicate":
        data["axes"].append(copy.deepcopy(a))
    elif defect == "empty":
        data["axes"] = []
    elif defect == "bad_key":
        a["axis_key"] = "Tên có khoảng trắng"
    elif defect == "reversed":
        a["scale_min"] = 5
    elif defect == "binary":
        a["scale_kind"] = "binary"
    elif defect == "gap":
        a["bands"][0]["range"] = "2"
    elif defect == "overlap":
        a["bands"][0]["range"] = "1–3"
    elif defect == "threshold":
        data["pass_mark"] = 11
    else:
        data["penalties"] = [{"rule": "Nói sai thông tin dự án", "effect": "−11 điểm tổng"}]
    with pytest.raises(InvalidInputError):
        validate_rubric(data["axes"], data["penalties"], strict=True, total_scale=10, pass_mark=data["pass_mark"])


def test_import_keeps_nonstandard_criteria_and_native_scales(monkeypatch):
    proposal = {**dynamic_body(), "warnings": [], "excluded_metrics": ["Doanh thu cần dữ liệu CRM"], "source": None}
    fake_import(monkeypatch, proposal)
    result = rubrics.import_file(SimpleNamespace(tenant_id="test"), "rubric.md", b"Listening and compliance")
    assert [a["axis_key"] for a in result["axes"]] == ["listening", "compliance"]
    assert [(a["scale_min"], a["scale_max"], a["scale_kind"]) for a in result["axes"]] == [(1, 5, "numeric"), (0, 1, "binary")]
    assert result["total_scale"] == 10 and result["pass_mark"] == 8
    assert result["source"]["excluded_metrics"] == ["Doanh thu cần dữ liệu CRM"]


@pytest.mark.parametrize("recovers", [True, False])
def test_import_corrects_invalid_percentages_once_without_changing_native_scale(monkeypatch, recovers):
    good = {**dynamic_body(), "warnings": [], "excluded_metrics": [], "source": None}
    bad = copy.deepcopy(good)
    bad["axes"][0]["weight"], bad["axes"][1]["weight"] = 6, 4
    calls = []

    def complete(**kwargs):
        calls.append(copy.deepcopy(kwargs["messages"]))
        payload = good if len(calls) == 2 and recovers else bad
        return SimpleNamespace(choices=[SimpleNamespace(finish_reason="stop", message=SimpleNamespace(content=json.dumps(payload)))])

    monkeypatch.setattr(scoring, "provider", lambda: "custom")
    monkeypatch.setattr(scoring, "completion_kwargs", lambda *a, **kw: {})
    monkeypatch.setattr(scoring, "chat_client", lambda: SimpleNamespace(chat=SimpleNamespace(
        completions=SimpleNamespace(create=complete))))
    if recovers:
        result = rubrics.import_file(SimpleNamespace(tenant_id="test"), "rubric.md", b"Synthetic 60%/40%, total 10")
        assert [a["weight"] for a in result["axes"]] == [60, 40]
        assert result["total_scale"] == 10 and result["pass_mark"] == 8
    else:
        with pytest.raises(InvalidInputError, match="Tổng trọng số"):
            rubrics.import_file(SimpleNamespace(tenant_id="test"), "rubric.md", b"Synthetic 60%/40%, total 10")
    assert len(calls) == 2
    assert "đang là 10%" in calls[1][-1]["content"]
    assert calls[1][1]["content"] == calls[0][1]["content"]


def test_import_does_not_retry_quota_errors(monkeypatch):
    with patch.object(scoring, "provider", return_value="custom"), \
         patch.object(scoring, "completion_kwargs", return_value={}), \
         patch.object(scoring, "chat_client") as client:
        client.return_value.chat.completions.create.side_effect = QuotaError("Hết hạn mức")
        with pytest.raises(QuotaError):
            rubrics.import_file(SimpleNamespace(tenant_id="test"), "rubric.md", b"Synthetic rubric")
        assert client.return_value.chat.completions.create.call_count == 1


@pytest.mark.asyncio
async def test_dynamic_rubric_roundtrip_grade_review_history_and_version_isolation(client, org):
    old = _completed(org.db, org)
    with patch.object(scoring, "generate_grade", return_value=scoring.validate_grade(json.dumps(_payload(80)), _turns())):
        scoring.score_session(org.db, org.tenant, old.id)
    saved = await client.post(API, json=dynamic_body(), headers=org.admin_headers)
    assert saved.status_code == 201, saved.text
    draft_id = saved.json()["versions"][0]["id"]
    applied = await client.post(f"{API}/{draft_id}/activate", headers=org.admin_headers)
    assert applied.status_code == 200
    active = applied.json()["active"]
    assert active["total_scale"] == 10
    assert [a["axis_key"] for a in active["axes"]] == ["listening", "compliance"]
    started = trainee.start_session(org.db, org.minh, project_id=org.project_id, channel="chat", mode="solo",
                                    persona_id=None, scenario_id=org.scenario.id)
    assert str(started.rubric_id) == draft_id
    new = _completed(org.db, org)
    new.rubric_id = active["id"]
    org.db.flush()
    with patch.object(scoring, "generate_grade", return_value=native_grade()):
        scoring.score_session(org.db, org.tenant, new.id)
    assert new.scoring_status == "scored", new.scoring_error
    report = (await client.get(f"/api/v1/lead/sessions/{new.id}", headers=org.headers)).json()
    assert report["total_scale"] == 10 and report["pass_mark"] == 8
    assert report["margin"] == 0.7
    assert report["score"]["total_machine"] == 8.5
    assert [(a["axis_key"], a["machine_score"]) for a in report["axes"]] == [("listening", 4), ("compliance", 1)]
    sale_report = await client.get(f"/api/v1/trainee/sessions/{new.id}", headers=org.minh_headers)
    assert sale_report.status_code == 200, sale_report.text
    assert sale_report.json()["rubric_id"] == draft_id
    assert sale_report.json()["score"]["total_machine"] == 8.5
    assert [(a["axis_key"], a["machine_score"]) for a in sale_report.json()["axes"]] == [("listening", 4), ("compliance", 1)]
    history = (await client.get("/api/v1/trainee/sessions", headers=org.minh_headers)).json()
    assert next(s for s in history if s["id"] == old.id)["pass_mark"] == org.rubric.pass_mark
    assert next(s for s in history if s["id"] == new.id)["pass_mark"] == 80
    old_report = lead.session_payload(org.db, old)
    assert old_report["total_scale"] == 100 and old_report["score"]["total_machine"] == 80
    team = lead.team_overview(org.db, org.lead)
    member = next(m for m in team["members"] if m["id"] == org.minh.id)
    assert member["score"] == 85 and member["axes"] == {"listening": 75, "compliance": 100}
    assert team["axis_labels"] == {"listening": "Lắng nghe", "compliance": "Tuân thủ"}
    progress = trainee.progress(org.db, org.minh)
    assert [p["session_id"] for p in progress["points"]] == [new.id]
    assert progress["points"][0]["axes"]["listening"] == 75
    invalid = await client.post(f"/api/v1/lead/sessions/{new.id}/review",
                               json={"scores": {"listening": 6}, "reason": "Sai thang"}, headers=org.headers)
    assert invalid.status_code == 422
    reviewed = await client.post(f"/api/v1/lead/sessions/{new.id}/review",
                                json={"scores": {"listening": 5}, "reason": "Đủ bằng chứng"}, headers=org.headers)
    assert reviewed.status_code == 204, reviewed.text
    updated = lead.session_payload(org.db, new)
    assert updated["score"]["total_final"] == 10
    assert updated["axes"][0]["final_score"] == 5
    assert lead.session_payload(org.db, old)["score"]["total_machine"] == 80
    another = (await client.post(API, json=dynamic_body(), headers=org.admin_headers)).json()["versions"][0]["id"]
    await client.post(f"{API}/{another}/activate", headers=org.admin_headers)
    assert trainee.progress(org.db, org.minh)["points"] == []
    member = next(m for m in lead.team_overview(org.db, org.lead)["members"] if m["id"] == org.minh.id)
    assert member["score"] is None and member["axes"] is None
    assert lead.session_payload(org.db, new)["score"]["total_final"] == 10


@pytest.mark.asyncio
async def test_fractional_normalized_threshold_is_not_rounded_into_a_pass(client, org):
    data = dynamic_body()
    data.update(total_scale=200, pass_mark=151)
    saved = await client.post(API, json=data, headers=org.admin_headers)
    rubric_id = saved.json()["versions"][0]["id"]
    assert (await client.post(f"{API}/{rubric_id}/activate", headers=org.admin_headers)).status_code == 200
    session = _completed(org.db, org)
    session.rubric_id = rubric_id
    org.db.flush()
    grade = native_grade()
    grade.axes[1].score = None
    grade.axes[1].evidence = []
    grade.axes[1].not_assessed_reason = "Chưa có cơ hội đánh giá tuân thủ"
    with patch.object(scoring, "generate_grade", return_value=grade):
        scoring.score_session(org.db, org.tenant, session.id)
    for path, headers in [("/api/v1/trainee/progress", org.minh_headers),
                          ("/api/v1/lead/team", org.headers)]:
        response = await client.get(path, headers=headers)
        assert response.status_code == 200, response.text
        assert response.json()["pass_mark"] == 75.5
    history = (await client.get("/api/v1/trainee/sessions", headers=org.minh_headers)).json()
    row = next(s for s in history if s["id"] == session.id)
    assert row["total"] == 75 < row["pass_mark"] == 75.5
    queue = lead.review_queue(org.db, org.lead)
    assert next(s for s in queue["items"] if s["session_id"] == session.id)["pass_mark"] == 75.5
    report = trainee.session_report(org.db, org.minh, session.id)
    assert report["score"]["total_machine"] == 150 < report["pass_mark"] == 151
    data["pass_mark"] = 100
    another = (await client.post(API, json=data, headers=org.admin_headers)).json()["versions"][0]["id"]
    await client.post(f"{API}/{another}/activate", headers=org.admin_headers)
    row = next(s for s in trainee.my_sessions(org.db, org.minh) if s["id"] == session.id)
    assert row["pass_mark"] == 75.5  # Lịch sử giữ ngưỡng phiên cũ sau khi áp dụng bản mới.


@pytest.mark.asyncio
async def test_native_trial_does_not_persist_and_checks_range(client, org):
    session = _completed(org.db, org)
    count = org.db.scalar(select(func.count()).select_from(m.SessionScore))
    with patch.object(scoring, "generate_grade", return_value=native_grade()):
        response = await client.post(f"{API}/trial", json={**dynamic_body(), "session_id": session.id}, headers=org.admin_headers)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["total"] == 8.5 and result["total_scale"] == 10 and result["normalized_total"] == 85
    assert org.db.scalar(select(func.count()).select_from(m.SessionScore)) == count
    bad = native_grade()
    bad.axes[0].score = 90
    with patch.object(scoring, "generate_grade", return_value=bad):
        response = await client.post(f"{API}/trial", json={**dynamic_body(), "session_id": session.id}, headers=org.admin_headers)
    assert response.status_code == 503
    assert org.db.scalar(select(func.count()).select_from(m.SessionScore)) == count


def test_dynamic_migration_keeps_legacy_scores_and_refuses_lossy_downgrade(db):
    connection = db.connection()
    schema = "rubric_dynamic_" + uuid4().hex
    migration = import_module("backend.db.migrations.versions.20261015_7a14d9efeba6_dynamic_rubric_scales")
    connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    connection.execute(text(f'SET LOCAL search_path TO "{schema}"'))
    try:
        connection.execute(text("CREATE TABLE rubric_versions (id int PRIMARY KEY, pass_mark smallint, "
                                "CONSTRAINT rubric_versions_pass_mark_check CHECK(pass_mark BETWEEN 0 AND 100))"))
        connection.execute(text("CREATE TABLE rubric_axes (rubric_id int, axis_key text, "
                                "CONSTRAINT rubric_axes_axis_key_check CHECK(axis_key IN ('need','objection','close','attitude')))"))
        connection.execute(text("CREATE TABLE session_axis_scores (machine_score smallint, final_score smallint, "
                                "CONSTRAINT session_axis_scores_machine_score_check CHECK(machine_score BETWEEN 0 AND 100), "
                                "CONSTRAINT session_axis_scores_final_score_check CHECK(final_score BETWEEN 0 AND 100))"))
        connection.execute(text("CREATE TABLE score_overrides (old_score smallint, new_score smallint, "
                                "CONSTRAINT score_overrides_scores_check CHECK(old_score BETWEEN 0 AND 100 AND new_score BETWEEN 0 AND 100))"))
        connection.execute(text("INSERT INTO rubric_versions VALUES (1, 65)"))
        connection.execute(text("INSERT INTO rubric_axes VALUES (1,'need'),(1,'objection'),(1,'close'),(1,'attitude')"))
        connection.execute(text("INSERT INTO session_axis_scores VALUES (72,75)"))
        with patch.object(migration, "op", Operations(MigrationContext.configure(connection))):
            migration.upgrade()
            assert connection.execute(text("SELECT total_scale, pass_mark FROM rubric_versions")).one() == (100, 65)
            assert connection.execute(text("SELECT scale_min, scale_max, scale_kind FROM rubric_axes LIMIT 1")).one() == (0, 100, "numeric")
            assert connection.execute(text("SELECT axis_key FROM rubric_axes ORDER BY position")).scalars().all() == ["need", "objection", "close", "attitude"]
            assert connection.execute(text("SELECT machine_score, final_score FROM session_axis_scores")).one() == (72, 75)
            migration.downgrade()
            migration.upgrade()
            connection.execute(text("INSERT INTO rubric_axes (rubric_id,axis_key,scale_min,scale_max) VALUES (2,'listening',1,5)"))
            with pytest.raises(RuntimeError, match="Cannot downgrade"):
                migration.downgrade()
    finally:
        connection.execute(text("SET LOCAL search_path TO public"))
