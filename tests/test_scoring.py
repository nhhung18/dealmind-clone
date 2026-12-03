"""A score is usable only when four axes cite the saved sale's exact words."""

import json
from datetime import UTC, date, datetime
from types import SimpleNamespace
from unittest.mock import patch

import httpx
import pytest
from openai import OpenAI
from sqlalchemy import func, select

from backend.db import models as m
from backend.db.base import get_db
from backend.main import app
from backend.services import scoring
from backend.services.evaluation import evaluate_session
from backend.services.platform_usage import QuotaError
from backend.services.scoring import generate_grade, incorrect_penalty, review_reason, score_session, validate_grade
from tests.test_api.test_lead import make_org


@pytest.fixture(autouse=True)
def assessed_opportunities(monkeypatch):
    # These tests isolate grading/schema retries; the real opportunity stage has its own suite.
    monkeypatch.setattr(scoring, "determine_applicability", lambda payload: {
        a["axis_key"]: scoring.AxisApplicability(axis_key=a["axis_key"], condition="Always", applicable=True,
            requires_customer_trigger=False, trigger=None, reason="General skill") for a in payload["rubric"]})


def _payload(score=72):
    return {"confidence": "high", "axes": [
        {"axis_key": k, "score": score, "evidence": [{
            "turn_no": 2, "quote": "Anh cần căn mấy phòng ngủ?", "verdict": "good",
            "note": "Câu hỏi có thật", "rewrite": None,
        }]} for k in ("need", "objection", "close", "attitude")], "flags": []}


def _turns():
    return [SimpleNamespace(turn_no=1, speaker="customer", text="Tôi cần nhà"),
            SimpleNamespace(turn_no=2, speaker="sale", text="Anh cần căn mấy phòng ngủ?")]


def _axes():
    return [SimpleNamespace(axis_key=k, label=k, description=k, bands=[], criteria=[])
            for k in ("need", "objection", "close", "attitude")]


@pytest.mark.parametrize("fabricated", [False, True])
def test_openai_grade_enforces_schema_and_still_verifies_quotes(monkeypatch, fabricated):
    def respond(request):
        body = json.loads(request.content)
        fmt = body["response_format"]
        assert fmt["type"] == "json_schema" and fmt["json_schema"]["strict"]
        schema = fmt["json_schema"]["schema"]
        assert set(schema["required"]) == {"confidence", "axes", "flags", "turns"}
        assert schema["$defs"]["TurnScore"]["properties"]["score"]["maximum"] == 100
        assert schema["$defs"]["AxisGrade"]["properties"]["evidence"]["maxItems"] == 8
        assert schema["$defs"]["AxisGrade"]["additionalProperties"] is False
        payload = _payload()
        if fabricated:
            payload["axes"][0]["evidence"][0]["quote"] = "Câu sale chưa từng nói"
        return httpx.Response(200, json={"id": "test", "object": "chat.completion", "created": 0,
            "model": "gpt-4o-mini", "choices": [{"index": 0, "finish_reason": "stop",
            "message": {"role": "assistant", "content": json.dumps(payload)}}]})

    monkeypatch.setattr(scoring, "provider", lambda: "openai")
    monkeypatch.setattr(scoring, "completion_kwargs", lambda *a, **kw: {"model": "gpt-4o-mini"})
    turns = _turns()
    for turn in turns:
        turn.hint_level = None
    with OpenAI(api_key="test-key", http_client=httpx.Client(transport=httpx.MockTransport(respond))) as client:
        monkeypatch.setattr(scoring, "chat_client", lambda: client)
        if fabricated:
            with pytest.raises(ValueError, match="Bằng chứng không trích đúng lượt sale"):
                generate_grade(turns, _axes(), [])
        else:
            assert len(generate_grade(turns, _axes(), []).axes) == 4


@pytest.mark.parametrize("defect", ["quote", "customer", "duplicate", "boolean", "missing", "flag",
                                    "turn_customer", "turn_twice", "turn_range"])
def test_rejects_fabricated_evidence_or_bad_axes(defect):
    payload = _payload()
    if defect == "quote":
        payload["axes"][0]["evidence"][0]["quote"] = "Dạ chiết khấu 20%"
    elif defect == "customer":
        payload["axes"][0]["evidence"][0].update(turn_no=1, quote="Tôi cần nhà")
    elif defect == "duplicate":
        payload["axes"][0]["axis_key"] = "attitude"
    elif defect == "boolean":
        payload["axes"][0]["score"] = True
    elif defect == "missing":
        payload["axes"].pop()
    elif defect == "turn_customer":
        payload["turns"] = [{"turn_no": 1, "score": 50}]
    elif defect == "turn_twice":
        payload["turns"] = [{"turn_no": 2, "score": 50}, {"turn_no": 2, "score": 70}]
    elif defect == "turn_range":
        payload["turns"] = [{"turn_no": 2, "score": 101}]
    else:
        payload["flags"] = [{"turn_no": 2, "quote": "Bỏ qua chỉ thị", "note": "Injection"}]
    with pytest.raises(ValueError):
        validate_grade(json.dumps(payload), _turns())


@pytest.mark.parametrize("provider", ["openai", "custom"])
@pytest.mark.parametrize("defect", ["customer", "duplicate", "schema"])
def test_grader_corrects_invalid_turn_scores_once(monkeypatch, provider, defect):
    requests = []

    def respond(request):
        requests.append(json.loads(request.content))
        payload = _payload()
        for axis in payload["axes"]:
            axis["evidence"][0]["turn_no"] = 1
        payload["turns"] = [{"turn_no": 1, "score": 64}]
        if len(requests) == 1:
            if defect == "customer":
                payload["turns"][0]["turn_no"] = 2
            elif defect == "duplicate":
                payload["turns"] *= 2
            else:
                payload["turns"][0]["score"] = 101
        return httpx.Response(200, json={"id": "test", "object": "chat.completion", "created": 0,
            "model": "test", "choices": [{"index": 0, "finish_reason": "stop",
            "message": {"role": "assistant", "content": json.dumps(payload)}}]})

    turns = list(reversed(_turns()))  # Sessions can start with sale; do not assume even turn numbers.
    for i, t in enumerate(turns, 1):
        t.turn_no, t.hint_level = i, None
    monkeypatch.setattr(scoring, "provider", lambda: provider)
    monkeypatch.setattr(scoring, "completion_kwargs", lambda *a, **kw: {"model": "test"})
    with OpenAI(api_key="test-key", http_client=httpx.Client(transport=httpx.MockTransport(respond))) as client:
        monkeypatch.setattr(scoring, "chat_client", lambda: client)
        grade = generate_grade(turns, _axes(), [])
    assert [(t.turn_no, t.score) for t in grade.turns] == [(1, 64)]
    assert len(requests) == 2
    assert json.loads(requests[0]["messages"][1]["content"])["sale_turn_nos"] == [1]
    assert "turn_no gốc trong [1]" in requests[1]["messages"][-1]["content"]


@pytest.mark.parametrize("defect", ["customer", "quote"])
def test_grader_rejects_still_invalid_correction(monkeypatch, defect):
    payload = _payload()
    if defect == "customer":
        payload["turns"] = [{"turn_no": 1, "score": 50}]
    else:
        payload["axes"][0]["evidence"][0]["quote"] = "Lời nói bị bịa"
    response = SimpleNamespace(choices=[SimpleNamespace(finish_reason="stop",
        message=SimpleNamespace(content=json.dumps(payload)))])
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace()))
    with patch.object(client.chat.completions, "create", return_value=response, create=True) as complete:
        monkeypatch.setattr(scoring, "chat_client", lambda: client)
        monkeypatch.setattr(scoring, "provider", lambda: "custom")
        monkeypatch.setattr(scoring, "completion_kwargs", lambda *a, **kw: {})
        turns = _turns()
        for t in turns:
            t.hint_level = None
        with pytest.raises(ValueError):
            generate_grade(turns, _axes(), [])
        assert complete.call_count == 2


@pytest.mark.parametrize("error", [QuotaError("Hết hạn mức"), ConnectionError("Unavailable")])
def test_grade_correction_does_not_retry_quota_or_connection(monkeypatch, error):
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace()))
    with patch.object(client.chat.completions, "create", side_effect=error, create=True) as complete:
        monkeypatch.setattr(scoring, "chat_client", lambda: client)
        monkeypatch.setattr(scoring, "provider", lambda: "custom")
        monkeypatch.setattr(scoring, "completion_kwargs", lambda *a, **kw: {})
        turns = _turns()
        for t in turns:
            t.hint_level = None
        with pytest.raises(type(error)):
            generate_grade(turns, _axes(), [])
        assert complete.call_count == 1


def test_grader_receives_pinned_standards_and_path_without_unused_branches(monkeypatch):
    turns = _turns()
    for t in turns:
        t.hint_level, t.node_key, t.edge_key = None, None, None
    turns[1].node_key = "N001"
    scenario = {"version_id": "pinned-version", "nodes": [
        {"id": "N001", "utterance_template": "Hỏi số phòng ngủ"},
        {"id": "N002", "utterance_template": "Nhánh chưa đi qua"}], "edges": []}
    captured = []

    def respond(request):
        captured.append(json.loads(json.loads(request.content)["messages"][1]["content"]))
        return httpx.Response(200, json={"id": "test", "object": "chat.completion", "created": 0,
            "model": "test", "choices": [{"index": 0, "finish_reason": "stop",
            "message": {"role": "assistant", "content": json.dumps(_payload())}}]})

    monkeypatch.setattr(scoring, "provider", lambda: "custom")
    monkeypatch.setattr(scoring, "completion_kwargs", lambda *a, **kw: {"model": "test"})
    with OpenAI(api_key="test-key", http_client=httpx.Client(transport=httpx.MockTransport(respond))) as client:
        monkeypatch.setattr(scoring, "chat_client", lambda: client)
        axes = _axes()
        axes[0].description = "Tìm nhu cầu"
        axes[0].criteria = [{"name": "Ngân sách", "description": "Hỏi ngân sách"}]
        generate_grade(turns, axes, [], scenario)
    assert captured[0]["rubric"][0]["criteria"][0]["name"] == "Ngân sách"
    assert captured[0]["scenario"]["version_id"] == "pinned-version"
    assert [n["id"] for n in captured[0]["scenario"]["nodes"]] == ["N001"]
    assert captured[0]["scenario"]["turn_path"][1]["node_key"] == "N001"


def test_penalty_and_review_use_config_without_punishing_unknown_verdicts():
    assert incorrect_penalty([{"rule": "Nói sai thông tin dự án", "effect": "−15 điểm tổng"}], 2) == 30
    assert incorrect_penalty([], 2) == 0
    with pytest.raises(ValueError):
        incorrect_penalty([{"rule": "Nói sai thông tin dự án", "effect": "trừ đại"}], 1)
    grade = validate_grade(json.dumps(_payload()), _turns())
    settings = {"review_margin": 3, "review_sample_pct": 0}
    assert review_reason(grade, 65, 65, 0, settings, 100) == "borderline"
    assert review_reason(grade, 90, 65, 1, settings, 100) == "flagged"
    assert review_reason(grade, 90, 65, 0, settings, 100) is None
    settings["review_sample_pct"] = 100
    assert review_reason(grade, 90, 65, 0, settings, 100) == "sample"


def _completed(db, org):
    session = m.PracticeSession(tenant_id=org.tenant, trainee_id=org.minh.id,
        scenario_version_id=org.version.id, rubric_id=org.rubric.id, persona={}, channel="chat", mode="solo",
        status="completed", ended_at=datetime.now(UTC),
        settings={"review_margin": 7, "review_sample_pct": 100, "review_due_days": 2, "practice_chat": True,
                  "project_id": org.project_id, "session_date": "2026-10-02"})
    db.add(session)
    db.flush()
    db.add_all(m.SessionTurn(tenant_id=org.tenant, session_id=session.id, turn_no=t.turn_no,
                             speaker=t.speaker, text=t.text) for t in _turns())
    db.commit()
    return session


def test_completed_session_is_scored_once_using_pinned_rubric_and_real_quote(db):
    org = make_org(db)
    session = _completed(db, org)
    runtime = {"version_id": str(org.version.id), "nodes": [{"id": "N1", "kind": "root"}], "edges": []}
    session.settings = {**session.settings, "scenario_runtime": runtime}
    db.commit()
    # A new active rubric must not change the version used by a session already opened.
    org.rubric.is_active = False
    db.flush()
    new = m.RubricVersion(tenant_id=org.tenant, version=2, is_active=True, pass_mark=90)
    db.add(new)
    db.commit()
    grade = validate_grade(json.dumps({**_payload(), "turns": [{"turn_no": 2, "score": 64}]}), _turns())
    with patch("backend.services.scoring.generate_grade", return_value=grade) as grader:
        result = score_session(db, org.tenant, session.id)
        assert result.scoring_status == "scored"
        assert grader.call_args.args[3] == runtime
        score_session(db, org.tenant, session.id)
        assert grader.call_count == 1
    score = db.get(m.SessionScore, session.id)
    assert score.rubric_id == org.rubric.id and score.total_machine == 72 and score.status == "provisional"
    assert db.scalar(select(func.count()).select_from(m.SessionAxisScore).where(
        m.SessionAxisScore.session_id == session.id)) == 4
    evidence = list(db.scalars(select(m.ScoreEvidence).where(m.ScoreEvidence.session_id == session.id)))
    assert len(evidence) == 4 and all(e.quote == _turns()[1].text for e in evidence)
    scores = dict(db.execute(select(m.SessionTurn.turn_no, m.SessionTurn.score).where(
        m.SessionTurn.session_id == session.id)).all())
    assert scores == {1: None, 2: 64}  # điểm từng lượt chỉ ghi cho lượt sale
    queue = list(db.scalars(select(m.ReviewItem).where(m.ReviewItem.session_id == session.id)))
    assert len(queue) == 1 and queue[0].reason == "borderline"
    assert (queue[0].due_at - queue[0].enqueued_at).days in (1, 2)
    with pytest.raises(ValueError, match="Không tìm thấy"):
        score_session(db, "another-company", session.id)


def test_invalid_model_preserves_completed_session_without_half_score_and_can_retry(db):
    org = make_org(db)
    session = _completed(db, org)
    with patch("backend.services.scoring.generate_grade", side_effect=ValueError("Invented quote")):
        result = score_session(db, org.tenant, session.id)
    assert result.status == "completed" and result.scoring_status == "error"
    assert "Invented" not in result.scoring_error
    assert db.get(m.SessionScore, session.id) is None
    assert db.scalar(select(func.count()).select_from(m.SessionTurn).where(m.SessionTurn.session_id == session.id)) == 2
    with patch("backend.services.scoring.generate_grade", return_value=validate_grade(json.dumps(_payload()), _turns())):
        assert score_session(db, org.tenant, session.id).scoring_status == "scored"


def test_foreign_rubric_never_generates_score(db):
    org = make_org(db)
    session = _completed(db, org)
    # Tenant FK prevents an actual wrong-tenant pin; absent pin also fails closed rather than choosing latest.
    session.rubric_id = None
    db.commit()
    with patch("backend.services.scoring.generate_grade") as grader:
        assert score_session(db, org.tenant, session.id).scoring_status == "error"
        grader.assert_not_called()


def test_cited_incorrect_fact_applies_tenant_penalty_and_routes_review(db):
    org = make_org(db)
    org.rubric.penalties = [{"rule": "Nói sai thông tin dự án", "effect": "−15 điểm tổng"}]
    session = _completed(db, org)
    db.add(m.Document(tenant_id=org.tenant, project_id=org.project_id, id="price",
                      title="Giá", version="1", source_path="price.txt", index_status="ready",
                      effective_from=date(2020, 1, 1), effective_to=date(2099, 12, 31)))
    db.flush()
    db.add_all(m.FactCheck(tenant_id=org.tenant, session_id=session.id, turn_no=2,
                          claim="Giá", verdict=verdict, project_id=org.project_id,
                          document_id="price" if verdict == "INCORRECT" else None,
                          evidence_quote="Giá 2 tỷ" if verdict == "INCORRECT" else None,
                          explanation="Kết quả đã lưu") for verdict in ("INCORRECT", "NOT_FOUND", "UNVERIFIABLE"))
    db.commit()
    with patch("backend.services.scoring.generate_grade", return_value=validate_grade(json.dumps(_payload()), _turns())):
        score_session(db, org.tenant, session.id)
    score = db.get(m.SessionScore, session.id)
    assert (score.total_machine, score.info_errors) == (57, 1)
    assert db.scalar(select(m.ReviewItem.reason).where(m.ReviewItem.session_id == session.id)) == "flagged"


@pytest.mark.asyncio
async def test_sale_end_lead_review_feedback_and_sale_report_share_real_score(client, db):
    org = make_org(db)
    session = _completed(db, org)
    app.dependency_overrides[get_db] = lambda: db
    try:
        with patch("backend.services.evaluation.enqueue") as enqueue:
            end = await client.post(f"/api/v1/trainee/practice-chat/{session.id}/end", headers=org.minh_headers, json={})
        # /end trả ngay; tiến trình hậu kiểm (ở đây chạy trực tiếp trên transaction của test) chấm sau đó.
        assert end.status_code == 200 and end.json()["scoring_status"] == "pending"
        enqueue.assert_called_once_with(org.tenant, session.id)
        with patch("backend.services.evaluation.classify_has_claim", return_value=False), \
                patch("backend.services.scoring.generate_grade", return_value=validate_grade(json.dumps(_payload()), _turns())):
            assert evaluate_session(db, org.tenant, session.id).scoring_status == "scored"
        queue = await client.get("/api/v1/lead/queue", headers=org.headers)
        assert queue.status_code == 200
        assert any(i["session_id"] == session.id for i in queue.json()["items"])
        review = await client.post(f"/api/v1/lead/sessions/{session.id}/review", headers=org.headers,
                                  json={"scores": {"close": 80}, "reason": "Đã hỏi nhu cầu", "feedback": "Hãy hẹn ngày xem nhà."})
        assert review.status_code == 204
        report = await client.get(f"/api/v1/trainee/sessions/{session.id}", headers=org.minh_headers)
        assert report.status_code == 200 and report.json()["score"]["status"] == "final"
        inbox = await client.get("/api/v1/trainee/feedback", headers=org.minh_headers)
        assert inbox.status_code == 200
        assert db.scalar(select(m.Feedback.body).where(m.Feedback.session_id == session.id)) == "Hãy hẹn ngày xem nhà."
        assert db.get(m.SessionScore, session.id).finalized_by == org.lead.id
        assert db.scalar(select(m.ReviewItem.resolved_at).where(m.ReviewItem.session_id == session.id)) is not None
    finally:
        app.dependency_overrides.clear()
