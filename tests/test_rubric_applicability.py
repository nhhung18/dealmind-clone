"""Conditional scoring needs a grounded customer trigger; totals must survive native conversion."""
import json
from importlib import import_module
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import httpx
import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from openai import OpenAI
from sqlalchemy import text

from backend.db import models as m
from backend.services import lead, scoring
from tests.test_rubrics import API
from tests.test_rubrics import org as rubric_org
from tests.test_scoring import _completed, _turns

org = rubric_org


def context():
    axes = [SimpleNamespace(axis_key="anchor", label="Chống neo", description="Khi khách tự đưa một con số, không xác nhận vô căn cứ",
                            bands=[], criteria=[], scale_min=0, scale_max=3, scale_kind="numeric"),
            SimpleNamespace(axis_key="opening", label="Mở đầu", description="Chào khách", bands=[], criteria=[])]
    turns = [SimpleNamespace(turn_no=1, speaker="customer", text="Tỷ suất có phải 8% không?", hint_level=None),
             SimpleNamespace(turn_no=2, speaker="sale", text="Em chưa có căn cứ xác nhận con số này.", hint_level=None)]
    return axes, turns


def decisions(applicable=True, turn_no=1, quote="8%"):
    return {"axes": [
        {"axis_key": "anchor", "condition": "Khách tự nêu con số", "requires_customer_trigger": True,
         "applicable": applicable, "trigger": {"turn_no": turn_no, "quote": quote} if applicable else None,
         "reason": "Khách nêu số" if applicable else "Khách chỉ hỏi số liệu, chưa tự gợi ý con số cụ thể"},
        {"axis_key": "opening", "condition": "Mở đầu", "requires_customer_trigger": False,
         "applicable": True, "trigger": None, "reason": "Có cơ hội mở đầu"},
    ]}


def run(monkeypatch, applicable=True, provider="openai", decision_payload=None, customer_last=False):
    calls = []
    axes, turns = context()
    if customer_last:
        turns[0].turn_no = 3

    def respond(request):
        body = json.loads(request.content)
        calls.append(body)
        if len(calls) == 1:
            payload = decision_payload or decisions(applicable)
            if provider == "openai":
                assert body["response_format"]["json_schema"]["name"] == "Applicability"
        else:
            payload = {"confidence": "high", "flags": [], "turns": [{"turn_no": 2, "score": 80}], "axes": [
                {"axis_key": a.axis_key, "score": 2, "evidence": [{"turn_no": 2, "quote": turns[1].text,
                  "verdict": "good", "note": "Có căn cứ", "rewrite": None}]} for a in axes]}
        return httpx.Response(200, json={"id": "qa", "object": "chat.completion", "created": 0,
            "model": "qa", "choices": [{"index": 0, "finish_reason": "stop",
            "message": {"role": "assistant", "content": json.dumps(payload)}}]})

    monkeypatch.setattr(scoring, "provider", lambda: provider)
    monkeypatch.setattr(scoring, "completion_kwargs", lambda *a, **kw: {"model": "qa"})
    with OpenAI(api_key="test", http_client=httpx.Client(transport=httpx.MockTransport(respond))) as client:
        monkeypatch.setattr(scoring, "chat_client", lambda: client)
        grade = scoring.generate_grade(turns, axes, [])
    return grade, calls


@pytest.mark.parametrize("provider", ["openai", "custom"])
def test_missing_trigger_excludes_axis_even_if_grader_awards_points(monkeypatch, provider):
    grade, calls = run(monkeypatch, applicable=False, provider=provider)
    anchor = grade.axes[0]
    assert anchor.score is None and anchor.evidence == []
    assert "chưa tự gợi ý" in anchor.not_assessed_reason
    assert grade.axes[1].score == 2 and len(calls) == 2
    assert json.loads(calls[1]["messages"][1]["content"])["applicability"][0]["applicable"] is False
    assert scoring.calculate_total(grade, {"anchor": 15, "opening": 85}, [], 0) == 2


def test_real_customer_trigger_keeps_applicable_score(monkeypatch):
    grade, _ = run(monkeypatch)
    assert grade.axes[0].score == 2


def test_customer_trigger_at_last_turn_does_not_score_an_earlier_sale_response(monkeypatch):
    grade, _ = run(monkeypatch, decision_payload=decisions(turn_no=3), customer_last=True)
    assert grade.axes[0].score is None and "lượt cuối" in grade.axes[0].not_assessed_reason


@pytest.mark.parametrize("defect", ["sale_quote", "invented_quote", "missing_trigger", "missing_axis", "duplicate"])
def test_invalid_opportunity_never_reaches_scoring(monkeypatch, defect):
    data = decisions()
    if defect == "sale_quote":
        data["axes"][0]["trigger"] = {"turn_no": 2, "quote": "Em chưa có căn cứ"}
    elif defect == "invented_quote":
        data["axes"][0]["trigger"]["quote"] = "99%"
    elif defect == "missing_trigger":
        data["axes"][0]["trigger"] = None
    elif defect == "missing_axis":
        data["axes"].pop()
    else:
        data["axes"].append(data["axes"][0])
    with pytest.raises(ValueError):
        run(monkeypatch, decision_payload=data)


@pytest.mark.parametrize("scale,mark", [(1000, 751), (300, 151), (200, 151)])
def test_total_and_threshold_preserve_exact_native_pass_boundary(scale, mark):
    axis = SimpleNamespace(axis_key="custom", scale_min=0, scale_max=scale)
    grade = scoring.Grade(confidence="high", axes=[scoring.AxisGrade(axis_key="custom", score=mark, evidence=[])])
    total = scoring.calculate_total(grade, {"custom": 100}, [], 0, [axis], scale)
    assert total == scoring.normalized_total(mark, scale)
    assert scoring.native_total(total, scale) == mark
    grade.axes[0].score = mark - 1
    below = scoring.calculate_total(grade, {"custom": 100}, [], 0, [axis], scale)
    assert below < scoring.normalized_total(mark, scale)


def test_precision_migration_preserves_history_and_rejects_lossy_downgrade(db, monkeypatch):
    module = import_module("backend.db.migrations.versions.20261017_1b290f004ce1_preserve_fractional_rubric_totals")
    conn = db.connection()
    namespace = "score_precision_" + uuid4().hex
    conn.execute(text(f"CREATE SCHEMA {namespace}"))
    conn.execute(text(f"SET LOCAL search_path TO {namespace}"))
    try:
        conn.execute(text("CREATE TABLE session_scores (total_machine smallint NOT NULL, total_final smallint)"))
        conn.execute(text("INSERT INTO session_scores VALUES (88, NULL), (72, 75)"))
        monkeypatch.setattr(module, "op", Operations(MigrationContext.configure(conn)))
        module.upgrade()
        assert conn.execute(text("SELECT total_machine, total_final FROM session_scores ORDER BY total_machine")).all() == [(72, 75), (88, None)]
        conn.execute(text("UPDATE session_scores SET total_machine = 75.1 WHERE total_final IS NULL"))
        assert float(conn.scalar(text("SELECT total_machine FROM session_scores WHERE total_final IS NULL"))) == 75.1
        with pytest.raises(RuntimeError, match="fractional totals"):
            module.downgrade()
        conn.execute(text("UPDATE session_scores SET total_machine = 75 WHERE total_final IS NULL"))
        module.downgrade()
    finally:
        conn.execute(text("SET LOCAL search_path TO public"))


@pytest.mark.asyncio
async def test_fractional_score_survives_apis_lead_review_and_certification(client, org):
    body = {"pass_mark": 751, "total_scale": 1000, "penalties": [], "axes": [{
        "axis_key": "custom", "label": "Kỹ năng riêng", "description": "Chấm theo thang 1000", "weight": 100,
        "scale_min": 0, "scale_max": 1000, "scale_kind": "numeric",
        "bands": [{"range": "0–1000", "label": "Điểm", "desc": "Mức điểm theo hành vi"}],
    }]}
    saved = await client.post(API, json=body, headers=org.admin_headers)
    assert saved.status_code == 201
    rid = saved.json()["versions"][0]["id"]
    assert (await client.post(f"{API}/{rid}/activate", headers=org.admin_headers)).status_code == 200
    from uuid import UUID
    org.rubric = org.db.get(m.RubricVersion, UUID(rid))
    grade = scoring.Grade(confidence="high", axes=[scoring.AxisGrade(axis_key="custom", score=751, evidence=[
        scoring.Evidence(turn_no=2, quote=_turns()[1].text, verdict="good", note="Đúng hành vi")])])
    for _ in range(3):
        session = _completed(org.db, org)
        with patch.object(scoring, "generate_grade", return_value=grade):
            scoring.score_session(org.db, org.tenant, session.id)
        assert org.db.get(m.SessionScore, session.id).total_machine == 75.1
    lead.review_session(org.db, org.lead, session.id, scores={}, reason=None, feedback=None)
    report = await client.get(f"/api/v1/trainee/sessions/{session.id}", headers=org.minh_headers)
    assert report.status_code == 200 and report.json()["score"]["total_final"] == 751
    for endpoint in ("sessions", "progress", "catalog", "certifications"):
        assert (await client.get(f"/api/v1/trainee/{endpoint}", headers=org.minh_headers)).status_code == 200
    member = next(x for x in lead.team_overview(org.db, org.lead)["members"] if x["id"] == org.minh.id)
    assert member["score"] == 75.1
    criteria = lead._criteria(org.db, org.lead, [org.minh.id], [org.project_id])[(org.minh.id, org.project_id)]
    assert criteria["avg_score"] == 75.1 and criteria["score_ok"] is True
