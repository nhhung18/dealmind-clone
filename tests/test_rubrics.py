import copy
import json
from datetime import UTC, datetime
from importlib import import_module
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import httpx
import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from openai import OpenAI
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

from backend.db import models as m
from backend.db.base import get_db
from backend.main import app
from backend.models.schemas import RubricCreate
from backend.services import lead, rubrics, scoring, trainee
from backend.services.admin import InvalidInputError, UnavailableError, validate_rubric
from tests.test_api.test_admin_catalog import AXES
from tests.test_api.test_admin_users import _user
from tests.test_api.test_lead import make_org
from tests.test_scoring import _completed, _payload, _turns

API = "/api/v1/admin/rubric"


def body():
    return {"pass_mark": 70, "axes": copy.deepcopy(AXES), "penalties": []}


def grade_with_unassessed(score=80):
    payload = _payload(score)
    payload["axes"][1].update(score=None, evidence=[], not_assessed_reason="Khách chưa đưa ra phản đối")
    return scoring.validate_grade(json.dumps(payload), _turns())


def test_unassessed_axis_is_not_zero_and_requires_reason():
    grade = grade_with_unassessed()
    weights = {a["axis_key"]: a["weight"] for a in AXES}
    assert scoring.calculate_total(grade, weights, [], 0) == 80
    grade.axes[0].score = 60
    assert scoring.calculate_total(grade, weights, [], 0) == pytest.approx(500 / 7)
    for axis in grade.axes:
        axis.score = None
    with pytest.raises(ValueError, match="Chưa đủ cơ sở"):
        scoring.calculate_total(grade, weights, [], 0)
    payload = _payload()
    payload["axes"][0].update(score=None, evidence=[])
    with pytest.raises(ValueError, match="phải có lý do"):
        scoring.validate_grade(json.dumps(payload), _turns())
    payload = _payload()
    payload["axes"][0]["evidence"] = []
    with pytest.raises(ValueError, match="phải có dẫn chứng"):
        scoring.validate_grade(json.dumps(payload), _turns())


@pytest.fixture
def org(db):
    data = make_org(db)
    data.admin, data.admin_headers = _user(db, data.tenant, "company_admin", "admin")
    foreign = m.Tenant(id="other_" + uuid4().hex[:10], name="Other")
    db.add(foreign)
    db.flush()
    _, data.foreign_headers = _user(db, foreign.id, "company_admin", "admin")
    app.dependency_overrides[get_db] = lambda: db
    yield data
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_draft_persists_criteria_source_and_cannot_be_read_across_tenants(client, org):
    proposal = body()
    quote = "Sale hỏi ngân sách khách hàng."
    proposal["source"] = {"filename": "rubric.md", "content": quote, "warnings": ["Trọng số đề xuất"],
                          "excluded_metrics": ["Doanh thu cần CRM"]}
    proposal["axes"][0]["criteria"] = [{"name": "Ngân sách", "description": "Hỏi và xác nhận ngân sách",
                                         "source_quote": quote}]
    saved = await client.post(API, json=proposal, headers=org.admin_headers)
    assert saved.status_code == 201
    state = saved.json()
    assert state["active"]["id"] == str(org.rubric.id)
    draft_id = state["versions"][0]["id"]
    detail = (await client.get(f"{API}/{draft_id}", headers=org.admin_headers)).json()
    assert detail["axes"][0]["criteria"][0]["source_quote"] == quote
    assert detail["source"] == proposal["source"]
    assert detail["published_at"] is None
    assert (await client.get(f"{API}/{draft_id}", headers=org.foreign_headers)).status_code == 404
    assert (await client.post(f"{API}/{draft_id}/activate", headers=org.foreign_headers)).status_code == 404
    proposal["axes"][0]["criteria"][0]["source_quote"] = "Câu không có trong nguồn"
    assert (await client.post(API, json=proposal, headers=org.admin_headers)).status_code == 422
    unsupported = {**body(), "penalties": [{"rule": "Đạt doanh số", "effect": "+50", "note": ""}]}
    assert (await client.post(API, json=unsupported, headers=org.admin_headers)).status_code == 422


@pytest.mark.asyncio
async def test_activation_only_changes_new_session_pins(client, org):
    old = trainee.start_session(org.db, org.minh, project_id=org.project_id, channel="chat", mode="solo",
                                persona_id=None, scenario_id=org.scenario.id)
    saved = (await client.post(API, json=body(), headers=org.admin_headers)).json()
    draft_id = saved["versions"][0]["id"]
    assert saved["active"]["id"] == str(old.rubric_id)
    applied = await client.post(f"{API}/{draft_id}/activate", headers=org.admin_headers)
    assert applied.status_code == 200 and applied.json()["active"]["published_at"] is not None
    org.db.refresh(old)
    assert old.rubric_id == org.rubric.id
    new = trainee.start_session(org.db, org.minh, project_id=org.project_id, channel="chat", mode="solo",
                                persona_id=None, scenario_id=org.scenario.id)
    assert str(new.rubric_id) == draft_id


@pytest.mark.parametrize("defect", ["gap", "overlap", "range", "empty", "penalty"])
def test_new_rubrics_reject_ambiguous_bands_and_out_of_range_penalties(defect):
    data = body()
    if defect == "gap":
        data["axes"][0]["bands"][0]["range"] = "82–100"
    elif defect == "overlap":
        data["axes"][0]["bands"][0]["range"] = "80–100"
    elif defect == "range":
        data["axes"][0]["bands"][0]["range"] = "90–120"
    elif defect == "empty":
        data["axes"][0]["bands"] = []
    else:
        data["penalties"] = [{"rule": "Nói sai thông tin dự án", "effect": "−101 điểm tổng"}]
    with pytest.raises(InvalidInputError):
        validate_rubric(data["axes"], data["penalties"], strict=True)


@pytest.mark.asyncio
@pytest.mark.parametrize("already_scored", [False, True])
async def test_trial_uses_same_grader_without_writing_scores_or_queue(client, org, already_scored):
    session = _completed(org.db, org)
    if already_scored:
        with patch.object(scoring, "generate_grade", return_value=scoring.validate_grade(json.dumps(_payload()), _turns())):
            scoring.score_session(org.db, org.tenant, session.id)
    tables = [m.SessionScore, m.SessionAxisScore, m.ScoreEvidence, m.ReviewItem, m.RubricVersion, m.Notification]
    before = [org.db.scalar(select(func.count()).select_from(t)) for t in tables]
    old_status = session.scoring_status
    with patch.object(scoring, "generate_grade", return_value=grade_with_unassessed()) as grader:
        response = await client.post(f"{API}/trial", json={**body(), "session_id": session.id}, headers=org.admin_headers)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["total"] == 80 and result["axes"][1]["score"] is None
    assert result["original_total"] == (72 if already_scored else None)
    assert len(grader.call_args.args[0]) == 2 and grader.call_args.args[1][0].axis_key == "need"
    org.db.expire_all()
    assert session.scoring_status == old_status
    assert [org.db.scalar(select(func.count()).select_from(t)) for t in tables] == before
    with patch.object(scoring, "generate_grade") as denied:
        assert (await client.post(f"{API}/trial", json={**body(), "session_id": session.id}, headers=org.foreign_headers)).status_code == 404
        assert (await client.post(f"{API}/trial", json={**body(), "session_id": session.id}, headers=org.headers)).status_code == 403
        denied.assert_not_called()
    assert session.id in [s["id"] for s in (await client.get(f"{API}/sessions", headers=org.admin_headers)).json()]
    assert (await client.get(f"{API}/sessions", headers=org.foreign_headers)).json() == []


def fake_import(monkeypatch, proposal):
    response = SimpleNamespace(choices=[SimpleNamespace(finish_reason="stop", message=SimpleNamespace(content=json.dumps(proposal)))])
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kwargs: response)))
    monkeypatch.setattr(scoring, "provider", lambda: "custom")
    monkeypatch.setattr(scoring, "completion_kwargs", lambda *args, **kwargs: {})
    monkeypatch.setattr(scoring, "chat_client", lambda: client)


@pytest.mark.asyncio
async def test_import_endpoint_returns_reviewable_unsaved_draft_and_checks_role(client, org, monkeypatch):
    proposal = {**body(), "warnings": ["Mức điểm đề xuất"], "excluded_metrics": [], "source": None}
    proposal["axes"][0]["criteria"] = [{"name": "Ngân sách", "description": "Hỏi ngân sách", "source_quote": "Hỏi ngân sách"}]
    proposal["penalties"] = [{"points": 10, "note": "Trừ mỗi lỗi thông tin đã kiểm chứng"}]
    fake_import(monkeypatch, proposal)
    count = org.db.scalar(select(func.count()).select_from(m.RubricVersion))
    with patch.object(rubrics, "import_file", wraps=rubrics.import_file) as imported:
        forbidden = await client.post(f"{API}/import", files={"file": ("rubric.txt", "Hỏi ngân sách".encode())}, headers=org.headers)
        assert forbidden.status_code == 403
        imported.assert_not_called()
        accepted = await client.post(f"{API}/import", files={"file": ("rubric.txt", "Hỏi ngân sách".encode())}, headers=org.admin_headers)
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["source"]["content"] == "Hỏi ngân sách"
    assert accepted.json()["penalties"][0]["effect"] == "−10 điểm tổng"
    assert org.db.scalar(select(func.count()).select_from(m.RubricVersion)) == count


@pytest.mark.parametrize("points", [0, 10, 15, 100])
def test_import_converts_numeric_penalty_to_canonical_effect(monkeypatch, points):
    proposal = {**body(), "warnings": [], "excluded_metrics": [], "source": None,
                "penalties": [{"points": points, "note": "Mỗi lỗi đã kiểm chứng"}]}
    proposal["axes"][0]["criteria"] = [{"name": "Ngân sách", "description": "Hỏi ngân sách", "source_quote": "Hỏi ngân sách"}]
    fake_import(monkeypatch, proposal)
    result = rubrics.import_file(SimpleNamespace(tenant_id="test"), "rubric.txt", "Hỏi ngân sách".encode())
    assert result["penalties"] == [{"rule": "Nói sai thông tin dự án", "effect": f"−{points} điểm tổng",
                                    "note": "Mỗi lỗi đã kiểm chứng"}]
    assert scoring.incorrect_penalty(result["penalties"], 2) == points * 2


@pytest.mark.parametrize("points", [-1, 1001, 10.5, True, "10 điểm", None])
def test_import_rejects_invalid_numeric_penalties(monkeypatch, points):
    proposal = {**body(), "warnings": [], "excluded_metrics": [], "source": None,
                "penalties": [{"points": points, "note": ""}]}
    proposal["axes"][0]["criteria"] = [{"name": "Ngân sách", "description": "Hỏi ngân sách", "source_quote": ""}]
    fake_import(monkeypatch, proposal)
    with pytest.raises(UnavailableError):
        rubrics.import_file(SimpleNamespace(tenant_id="test"), "rubric.txt", "Hỏi ngân sách".encode())


def test_openai_import_requests_numeric_penalty_and_returns_usable_rubric(monkeypatch):
    proposal = {**body(), "warnings": [], "excluded_metrics": [], "source": None,
                "penalties": [{"points": 10, "note": "Mỗi lỗi"}]}
    proposal["axes"][0]["criteria"] = [{"name": "Ngân sách", "description": "Hỏi ngân sách", "source_quote": "Hỏi ngân sách"}]

    def respond(request):
        schema = json.loads(request.content)["response_format"]["json_schema"]["schema"]
        fields = schema["$defs"]["ImportedPenalty"]["properties"]
        assert fields["points"]["type"] == "integer" and fields["points"]["maximum"] == 1000
        assert "effect" not in fields
        return httpx.Response(200, json={"id": "test", "object": "chat.completion", "created": 0,
            "model": "test", "choices": [{"index": 0, "finish_reason": "stop",
                "message": {"role": "assistant", "content": json.dumps(proposal)}}]})

    monkeypatch.setattr(scoring, "provider", lambda: "openai")
    monkeypatch.setattr(scoring, "completion_kwargs", lambda *args, **kwargs: {"model": "test"})
    with OpenAI(api_key="test-key", http_client=httpx.Client(transport=httpx.MockTransport(respond))) as client:
        monkeypatch.setattr(scoring, "chat_client", lambda: client)
        result = rubrics.import_file(SimpleNamespace(tenant_id="test"), "rubric.txt", "Hỏi ngân sách".encode())
    assert scoring.incorrect_penalty(result["penalties"], 2) == 20


def test_openai_import_corrects_sdk_schema_validation_failure_once(monkeypatch):
    proposal = {**body(), "warnings": [], "excluded_metrics": [], "source": None}
    calls = []

    def respond(request):
        calls.append(json.loads(request.content))
        payload = {**proposal, "pass_mark": "invalid"} if len(calls) == 1 else proposal
        return httpx.Response(200, json={"id": "test", "object": "chat.completion", "created": 0,
            "model": "test", "choices": [{"index": 0, "finish_reason": "stop",
                "message": {"role": "assistant", "content": json.dumps(payload)}}]})

    monkeypatch.setattr(scoring, "provider", lambda: "openai")
    monkeypatch.setattr(scoring, "completion_kwargs", lambda *args, **kwargs: {"model": "test"})
    with OpenAI(api_key="test-key", http_client=httpx.Client(transport=httpx.MockTransport(respond))) as client:
        monkeypatch.setattr(scoring, "chat_client", lambda: client)
        result = rubrics.import_file(SimpleNamespace(tenant_id="test"), "rubric.txt", b"Synthetic rubric")
    assert result["pass_mark"] == 70
    assert len(calls) == 2
    assert "pass_mark" in calls[1]["messages"][-1]["content"]


@pytest.mark.parametrize("defect", [None, "quote", "no_criteria", "bad_weights", "unsupported", "incomplete"])
def test_import_validates_source_and_does_not_accept_unobservable_metrics(monkeypatch, defect):
    content = "Sale phải hỏi ngân sách. Doanh thu tháng lấy từ CRM."
    proposal = {**body(), "warnings": ["Trọng số và ngưỡng đạt do AI đề xuất"],
                "excluded_metrics": ["Doanh thu tháng: cần CRM"], "source": None}
    proposal["axes"][0]["criteria"] = [{"name": "Hỏi ngân sách", "description": "Hỏi ngân sách trước tư vấn",
                                         "source_quote": "Sale phải hỏi ngân sách."}]
    if defect == "quote":
        proposal["axes"][0]["criteria"][0]["source_quote"] = "Không tồn tại"
    elif defect == "no_criteria":
        proposal["axes"] = []
    elif defect == "bad_weights":
        proposal["axes"][0]["weight"] = 0
    elif defect == "unsupported":
        proposal["penalties"] = [{"rule": "Doanh thu thấp", "effect": "−10 điểm tổng", "note": ""}]
    elif defect == "incomplete":
        proposal.pop("axes")
    fake_import(monkeypatch, proposal)
    actor = SimpleNamespace(tenant_id="test")
    if defect and defect != "quote":
        with pytest.raises((InvalidInputError, UnavailableError)):
            rubrics.import_file(actor, "rubric.md", content.encode())
    else:
        result = rubrics.import_file(actor, "rubric.md", content.encode())
        assert result["source"]["content"] == content
        assert result["source"]["excluded_metrics"] == proposal["excluded_metrics"]
        if defect == "quote":
            assert result["axes"][0]["criteria"][0]["source_quote"] == ""
            assert any("đã bỏ trích dẫn" in w for w in result["source"]["warnings"])
        else:
            assert RubricCreate.model_validate(result).axes[0].criteria[0].source_quote in content


@pytest.mark.parametrize("filename,data", [("empty.txt", b""), ("bad.exe", b"text"), ("long.txt", b"a" * 40001), ("bad.pdf", b"invalid")],
                         ids=["empty", "extension", "too_long", "invalid_pdf"])
def test_import_rejects_bad_files_before_calling_model(filename, data):
    with patch.object(scoring, "chat_client") as llm:
        with pytest.raises(InvalidInputError):
            rubrics.import_file(SimpleNamespace(tenant_id="test"), filename, data)
        llm.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize("content", [
    "Cách nấu cơm: vo gạo, thêm nước, bật nồi cơm.",
    "KPI tháng: doanh thu 500 triệu, số cuộc gọi 200, số hợp đồng 10. Không có hành vi hội thoại.",
])
async def test_irrelevant_document_returns_422_once_and_never_creates_draft(client, org, monkeypatch, content):
    proposal = {**body(), "axes": [], "warnings": ["Không có tiêu chí chấm hội thoại"],
                "excluded_metrics": [], "source": None}
    fake_import(monkeypatch, proposal)
    count = org.db.scalar(select(func.count()).select_from(m.RubricVersion))
    with patch.object(scoring, "chat_client", wraps=scoring.chat_client) as ai:
        response = await client.post(f"{API}/import", files={"file": ("khong_lien_quan.txt", content.encode())},
                                     headers=org.admin_headers)
        assert response.status_code == 422, response.text
        assert "Không tìm thấy tiêu chí" in response.json()["detail"]
        assert ai.call_count == 1
    assert org.db.scalar(select(func.count()).select_from(m.RubricVersion)) == count


def test_live_scoring_report_averages_and_lead_override_preserve_unassessed_axis(db):
    org = make_org(db)
    session = _completed(db, org)
    grade = grade_with_unassessed()
    with patch.object(scoring, "generate_grade", return_value=grade):
        scoring.score_session(db, org.tenant, session.id)
    row = db.get(m.SessionAxisScore, (session.id, "objection"))
    assert row.machine_score is None and row.not_assessed_reason == "Khách chưa đưa ra phản đối"
    payload = lead.session_payload(db, session)
    assert payload["axes"][1]["machine_score"] is None
    assert payload["score"]["total_machine"] == 80
    member = next(m for m in lead.team_overview(db, org.lead)["members"] if m["id"] == org.minh.id)
    assert member["axes"]["objection"] is None and member["axes"]["need"] == 80
    with pytest.raises(lead.InvalidInputError, match="chưa đủ cơ sở"):
        lead.review_session(db, org.lead, session.id, scores={"objection": 50}, reason="Sửa", feedback=None)
    lead.review_session(db, org.lead, session.id, scores={"need": 60}, reason="Chấm lại nhu cầu", feedback=None)
    assert db.get(m.SessionScore, session.id).total_final == pytest.approx(500 / 7)
    assert row.final_score is None
    with pytest.raises(IntegrityError), db.begin_nested():
        row.final_score = 40
        db.flush()


def test_migration_preserves_existing_rubrics_and_refuses_lossy_downgrade(db, monkeypatch):
    namespace = "rubric_migration_" + uuid4().hex
    connection = db.connection()
    connection.execute(text(f"CREATE SCHEMA {namespace}"))
    connection.execute(text(f"SET LOCAL search_path TO {namespace}, public"))
    migration = import_module("backend.db.migrations.versions.20261015_fcc6aeeece13_rubric_drafts_criteria_and_assessment")
    monkeypatch.setattr(migration, "op", Operations(MigrationContext.configure(connection)))
    try:
        connection.execute(text("CREATE TABLE rubric_versions (id int PRIMARY KEY, created_at timestamptz NOT NULL)"))
        connection.execute(text("CREATE TABLE rubric_axes (id int PRIMARY KEY)"))
        connection.execute(text("CREATE TABLE session_axis_scores (id int PRIMARY KEY, machine_score smallint NOT NULL, final_score smallint)"))
        created = datetime(2026, 10, 1, tzinfo=UTC)
        connection.execute(text("INSERT INTO rubric_versions VALUES (1, :created)"), {"created": created})
        connection.execute(text("INSERT INTO session_axis_scores VALUES (1, 72, 75)"))
        migration.upgrade()
        published, source = connection.execute(text("SELECT published_at, source FROM rubric_versions")).one()
        assert published == created and source == {}
        connection.execute(text("INSERT INTO session_axis_scores VALUES (2, NULL, NULL, 'No opportunity')"))
        with pytest.raises(RuntimeError, match="Cannot downgrade"):
            migration.downgrade()
        connection.execute(text("DELETE FROM session_axis_scores WHERE id = 2"))
        migration.downgrade()
        assert connection.execute(text("SELECT machine_score, final_score FROM session_axis_scores")).one() == (72, 75)
    finally:
        connection.execute(text("SET LOCAL search_path TO public"))
