"""API regression tests cho phòng luyện (tin nhắn và cuộc gọi), hai tiến trình độc lập:
- GET /api/v1/trainee/catalog có `projects`
- Auth bearer trainee + X-API-Key, tenant mismatch, forbidden extra body
- Chọn persona được giữ nguyên trong DB, không lộ hidden_goal ra response/report
- Tiến trình 1: tờ phao dựng từ tài liệu hiệu lực lúc mở phiên; mỗi lượt chỉ gọi khách AI, không fact-check
- Tiến trình 2: sau /end, RAG fact-check có trích dẫn + điểm từng lượt; lỗi giữ transcript và cho thử lại
- Model lỗi -> 503 và rollback, không ghi dở dang
- Lượt lặp / kết thúc bị chặn 409
"""

import json
from datetime import date
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from backend.config import get_settings
from backend.db import models as m
from backend.db.base import get_db
from backend.db.seed_persona_matrix import seed_persona_matrix
from backend.main import app
from backend.services.admin import InvalidInputError
from backend.services.evaluation import FAILED_MESSAGE, evaluate_session
from backend.services.scoring import validate_grade
from tests.test_api.test_admin_users import _user
from tests.test_api.test_lead import make_org

API = "/api/v1/trainee"


@pytest.fixture
def org(db, monkeypatch):
    data = make_org(db)
    # Matrix test deliberately opens 36 personas; quota behavior has dedicated tests.
    db.add(m.TenantSettings(tenant_id=data.tenant, max_sessions_per_day=100))
    app.dependency_overrides[get_db] = lambda: db
    # Cấu hình API key cho tenant
    data.other = db.scalar(select(m.Tenant.id).where(m.Tenant.id != data.tenant, m.Tenant.id.like("o_%")))
    db.commit()
    monkeypatch.setattr(get_settings(), "fact_check_api_keys", {
        data.tenant: f"key_{data.tenant}",
        data.other: f"key_{data.other}",
    })
    yield data
    app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def background_evaluation():
    """Tiến trình 2 chạy trên kết nối riêng ngoài transaction của test: chặn hàng đợi, test gọi evaluate_session."""
    with patch("backend.services.scoring.generate_grade", side_effect=ValueError("Scoring unavailable in legacy tests")), \
            patch("backend.services.evaluation.enqueue") as enqueue:
        yield enqueue


def _auth_headers(org, key_tenant=None):
    headers = dict(org.minh_headers)
    kt = key_tenant if key_tenant is not None else org.tenant
    if kt in get_settings().fact_check_api_keys:
        headers["X-API-Key"] = get_settings().fact_check_api_keys[kt]
    return headers


def test_persona_matrix_seed_is_scoped_idempotent_and_preserves_admin_edits(org):
    actor, _ = _user(org.db, org.tenant, "company_admin", "matrix_admin")
    foreign = m.CustomerPersona(tenant_id=org.other, name="Foreign", description="Keep", difficulty=1)
    legacy = m.CustomerPersona(tenant_id=org.tenant, name="Existing", description="Keep", difficulty=1)
    org.db.add_all([foreign, legacy])
    org.db.commit()
    assert seed_persona_matrix(org.db, actor) == 36
    personas = list(org.db.scalars(select(m.CustomerPersona).where(
        m.CustomerPersona.tenant_id == org.tenant, m.CustomerPersona.id != legacy.id,
    )))
    assert len(personas) == 36
    assert len({(p.traits["behavior_style"], p.traits["buying_intent"], p.traits["primary_objection"])
                for p in personas}) == 36
    assert all(p.project_id is None and p.is_active and p.created_by == actor.id for p in personas)
    changed = personas[0]
    changed.name, changed.description, changed.is_active = "Renamed", "Custom description", False
    org.db.commit()
    assert seed_persona_matrix(org.db, actor) == 0
    assert (changed.name, changed.description, changed.is_active) == ("Renamed", "Custom description", False)
    assert legacy.description == foreign.description == "Keep"
    assert org.db.scalar(select(func.count()).select_from(m.CustomerPersona).where(
        m.CustomerPersona.tenant_id == org.other)) == 1
    with pytest.raises(InvalidInputError, match="admin"):
        seed_persona_matrix(org.db, org.minh)


@pytest.mark.asyncio
@pytest.mark.parametrize("channel", ["chat", "voice"])
async def test_all_36_matrix_personas_reach_catalog_llm_and_session_snapshot(client, org, channel):
    actor, _ = _user(org.db, org.tenant, "company_admin", "matrix_admin")
    assert seed_persona_matrix(org.db, actor) == 36
    catalog = await client.get(f"{API}/catalog", headers=org.minh_headers)
    assert catalog.status_code == 200
    personas = catalog.json()["personas"]
    assert len(personas) == 36
    assert len({tuple(sorted(p["matrix"].items())) for p in personas}) == 36
    assert all(p["traits"]["behavior_style"] and p["traits"]["buying_intent"] for p in personas)
    assert all("hidden_goal" not in p and "hidden_goal" not in p["traits"] for p in personas)
    captured = []

    def reply(persona, history, sale_text, cheat_sheet, step):
        from backend.services.practice_chat import format_persona_context
        context = format_persona_context(persona)
        assert persona["traits"]["behavior_style"] in context
        assert persona["traits"]["buying_intent"] in context
        assert persona["traits"]["primary_objection"] in context
        captured.append(persona)
        assert history == [] and step["node"]["kind"] == "root"
        return "Chào em, anh muốn tìm hiểu dự án.", "neutral", None, None

    with patch("backend.services.practice_chat.generate_scenario_customer_turn", side_effect=reply):
        for persona in personas:
            response = await client.post(f"{API}/practice-chat/start", headers=_auth_headers(org), json={
                "project_id": org.project_id, "persona_id": persona["id"], "audio_consent": channel == "voice", "channel": channel,
                "mode": "guided", "session_date": "2026-10-02",
            })
            assert response.status_code == 200, response.text
            body = response.json()
            session = org.db.get(m.PracticeSession, body["session_id"])
            assert session.channel == channel
            assert body["customer"] is None and body["next_turn_no"] == 1
            response = await client.post(f"{API}/practice-chat/{session.id}/turn", headers=_auth_headers(org),
                json={"sale_text": "Em chào anh, anh quan tâm điều gì ạ?", "expected_turn_no": 1})
            assert response.status_code == 200, response.text
            assert session.persona == captured[-1]
            assert body["persona"]["name"] == persona["name"]

    assert len(captured) == 36
    saved = dict(session.persona)
    selected = org.db.get(m.CustomerPersona, session.persona_id)
    selected.description = "Changed after start"
    org.db.commit()
    with patch("backend.services.practice_chat.generate_scenario_customer_turn", return_value=("Anh muốn hỏi thêm.", "neutral", None, None)) as customer, \
            patch("backend.services.evaluation.fact_check") as checker:
        turn = await client.post(f"{API}/practice-chat/{session.id}/turn", headers=_auth_headers(org), json={
            "sale_text": "Dạ em chào anh.", "expected_turn_no": 3,
        })
        assert turn.status_code == 200
        assert customer.call_args.args[0] == saved
        assert customer.call_args.args[3] == session.settings["cheat_sheet"]
        checker.assert_not_called()
        assert "fact_check" not in turn.json()
    assert (await client.post(f"{API}/practice-chat/{session.id}/end", headers=_auth_headers(org), json={})).status_code == 200


@pytest.mark.asyncio
async def test_catalog_returns_projects_with_approved_scenarios(client, org):
    res = await client.get(f"{API}/catalog", headers=org.minh_headers)
    assert res.status_code == 200
    body = res.json()
    assert "projects" in body
    assert "personas" in body
    assert "assignments" in body
    project_ids = [p["id"] for p in body["projects"]]
    assert org.project_id in project_ids


@pytest.mark.asyncio
async def test_persona_project_and_session_ownership_boundaries(client, org):
    db = org.db
    db.add(m.Project(tenant_id=org.tenant, id="OTHER", name="Other"))
    db.flush()
    wrong_project = m.CustomerPersona(tenant_id=org.tenant, project_id="OTHER", name="Other", description="Other", difficulty=1)
    inactive = m.CustomerPersona(tenant_id=org.tenant, name="Inactive", description="Inactive", difficulty=1, is_active=False)
    foreign = m.CustomerPersona(tenant_id=org.other, name="Foreign", description="Foreign", difficulty=1)
    valid = m.CustomerPersona(tenant_id=org.tenant, name="Valid", description="Valid", difficulty=1)
    db.add_all([wrong_project, inactive, foreign, valid])
    _, other_user_headers = _user(db, org.tenant, "trainee", "another")
    db.commit()
    headers = _auth_headers(org)
    payload = {"project_id": org.project_id, "mode": "solo", "session_date": "2026-10-02"}
    with patch("backend.services.practice_chat._call_customer_llm", return_value="Xin chào") as opening:
        for persona, status in [(wrong_project, 422), (inactive, 422), (foreign, 404)]:
            response = await client.post(f"{API}/practice-chat/start", headers=headers, json={**payload, "persona_id": str(persona.id)})
            assert response.status_code == status
        opening.assert_not_called()
        response = await client.post(f"{API}/practice-chat/start", headers=headers, json={**payload, "persona_id": str(valid.id)})
        assert response.status_code == 200
    session_id = response.json()["session_id"]
    other_user_headers["X-API-Key"] = headers["X-API-Key"]
    assert (await client.post(f"{API}/practice-chat/{session_id}/turn", headers=other_user_headers, json={"expected_turn_no": 1, "sale_text": "Hello"})).status_code == 404
    assert (await client.post(f"{API}/practice-chat/{session_id}/end", headers=other_user_headers, json={})).status_code == 404
    assert (await client.post(f"{API}/practice-chat/{session_id}/turn", headers=headers, json={"expected_turn_no": 1, "sale_text": "Hello", "verdict": "CORRECT"})).status_code == 422
    assert (await client.post(f"{API}/practice-sessions/{session_id}/turns", headers=headers, json={"speaker": "customer", "text": "Fake reply"})).status_code == 409
    report = (await client.get(f"{API}/sessions/{session_id}", headers=org.minh_headers)).json()
    assert len(report["turns"]) == 0
    assert "hidden_goal" not in report


@pytest.mark.asyncio
async def test_practice_chat_auth_and_tenant_key_mismatch(client, org):
    url = f"{API}/practice-chat/start"
    payload = {
        "project_id": org.project_id,
        "persona_id": str(uuid4()),
        "mode": "solo",
        "session_date": "2026-10-02",
    }

    # 1. Không có bearer token -> 401
    assert (await client.post(url, json=payload)).status_code == 401

    # 2. User không phải trainee (lead Lan) -> 403
    lead_headers = dict(org.headers)
    lead_headers["X-API-Key"] = get_settings().fact_check_api_keys[org.tenant]
    assert (await client.post(url, headers=lead_headers, json=payload)).status_code == 403

    # Authenticated app sessions use their server-resolved tenant without an external integration key.
    assert (await client.post(url, headers=org.minh_headers, json=payload)).status_code == 404

    # 4. Trainee với X-API-Key sai -> 401
    bad_key_headers = dict(org.minh_headers)
    bad_key_headers["X-API-Key"] = "invalid-key"
    assert (await client.post(url, headers=bad_key_headers, json=payload)).status_code == 401

    # 5. Trainee tenant A dùng key của tenant B -> 403
    mismatch_headers = dict(org.minh_headers)
    mismatch_headers["X-API-Key"] = get_settings().fact_check_api_keys[org.other]
    assert (await client.post(url, headers=mismatch_headers, json=payload)).status_code == 403


@pytest.mark.asyncio
async def test_practice_chat_extra_body_fields_rejected(client, org):
    headers = _auth_headers(org)
    # Gửi field cấm như tenant, verdict, evidence
    payload = {
        "project_id": org.project_id,
        "persona_id": str(uuid4()),
        "mode": "solo",
        "session_date": "2026-10-02",
        "tenant": "attacker_tenant",
        "verdict": "CORRECT",
    }
    res = await client.post(f"{API}/practice-chat/start", headers=headers, json=payload)
    assert res.status_code == 422


@pytest.mark.asyncio
@pytest.mark.parametrize("channel", ["chat", "voice"])
async def test_monthly_session_limit_rejects_before_ai_or_session_creation(client, org, channel):
    org.db.add(m.CompanyProfile(tenant_id=org.tenant, limits={"sessions_month": 0}))
    persona = m.CustomerPersona(tenant_id=org.tenant, project_id=org.project_id,
        name="Quota customer", description="Customer", difficulty=1)
    org.db.add(persona)
    org.db.flush()
    before = org.db.scalar(select(func.count()).select_from(m.PracticeSession).where(
        m.PracticeSession.tenant_id == org.tenant))
    with patch("backend.services.practice_chat._call_customer_llm") as opening:
        response = await client.post(f"{API}/practice-chat/start", headers=_auth_headers(org), json={
            "project_id": org.project_id, "persona_id": str(persona.id), "mode": "guided",
            "audio_consent": channel == "voice", "channel": channel, "session_date": "2026-10-13",
        })
        assert response.status_code == 429 and "hạn mức phiên luyện" in response.json()["detail"]
        opening.assert_not_called()
    assert org.db.scalar(select(func.count()).select_from(m.PracticeSession).where(
        m.PracticeSession.tenant_id == org.tenant)) == before


@pytest.mark.asyncio
async def test_practice_chat_start_persona_selection_retained(client, org):
    headers = _auth_headers(org)
    persona = m.CustomerPersona(
        tenant_id=org.tenant,
        project_id=org.project_id,
        name="Bác Tâm Trầm Tính",
        description="Khách lớn tuổi cần con gái duyệt",
        difficulty=2,
        traits={"xung_ho": "bác – cháu", "primary_objection": "Phải hỏi ý con gái"},
        hidden_goal="Sẽ cọc nếu được thanh toán theo đợt giãn",
    )
    org.db.add(persona)
    org.db.flush()

    with patch("backend.services.practice_chat._call_customer_llm") as mock_opening:
        mock_opening.return_value = "Chào cháu, bác muốn xem căn 2 phòng ngủ cho con gái."
        res = await client.post(
            f"{API}/practice-chat/start",
            headers=headers,
            json={
                "project_id": org.project_id,
                "persona_id": str(persona.id),
                "mode": "guided",
                "session_date": "2026-10-02",
            },
        )
        assert res.status_code == 200
        body = res.json()
        assert body["customer"] is None and body["next_turn_no"] == 1
        mock_opening.assert_not_called()
        assert body["persona"]["id"] == str(persona.id)
        assert body["persona"]["name"] == "Bác Tâm Trầm Tính"
        assert body["persona"]["difficulty"] == 2
        # Không lộ hidden_goal ra response!
        assert "hidden_goal" not in body["persona"]
        assert body["done"] is False

        session_id = body["session_id"]
        db_session = org.db.get(m.PracticeSession, session_id)
        assert db_session is not None
        assert db_session.persona_id == persona.id
        assert db_session.persona["name"] == "Bác Tâm Trầm Tính"
        assert db_session.persona["hidden_goal"] == "Sẽ cọc nếu được thanh toán theo đợt giãn"
        assert db_session.settings["session_date"] == "2026-10-02"
        assert db_session.settings["project_id"] == org.project_id


def _grade_for(sale_text: str, sale_turn: int, turn_score: int):
    payload = {"confidence": "high", "flags": [], "turns": [{"turn_no": sale_turn, "score": turn_score}], "axes": [
        {"axis_key": k, "score": 60, "evidence": [{"turn_no": sale_turn, "quote": sale_text, "verdict": "bad",
                                                    "note": "Sai chiết khấu", "rewrite": None}]}
        for k in ("need", "objection", "close", "attitude")]}
    turns = [SimpleNamespace(turn_no=sale_turn, speaker="sale", text=sale_text)]
    return validate_grade(json.dumps(payload), turns)


async def _start(client, org, persona, channel="chat", mode="solo"):
    with patch("backend.services.practice_chat._call_customer_llm", return_value="Dự án có ưu đãi gì em?"):
        res = await client.post(f"{API}/practice-chat/start", headers=_auth_headers(org), json={
            "project_id": org.project_id, "persona_id": str(persona.id), "mode": mode,
            "session_date": "2026-10-02", "audio_consent": channel == "voice", "channel": channel})
    assert res.status_code == 200, res.text
    return res.json()["session_id"]


def _persona(org, name="Khách Test"):
    persona = m.CustomerPersona(tenant_id=org.tenant, project_id=org.project_id, name=name, description="d", difficulty=1)
    org.db.add(persona)
    org.db.flush()
    return persona


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["guided", "solo"])
async def test_call_hint_follows_pinned_tree_and_replays_same_next_step(client, org, mode):
    persona = _persona(org)
    start = await client.post(f"{API}/practice-chat/start", headers=_auth_headers(org), json={
        "project_id": org.project_id, "persona_id": str(persona.id), "mode": mode,
        "channel": "voice", "audio_consent": True, "session_date": "2026-10-02"})
    assert start.status_code == 200, start.text
    session_id = start.json()["session_id"]
    session = org.db.get(m.PracticeSession, session_id)
    runtime = session.settings["scenario_runtime"]
    root = runtime["current_node"]
    edge = next(e for e in runtime["edges"] if e["source"] == root)
    if mode == "guided":
        assert start.json()["hint"]["node_key"] == root
        assert start.json()["hint"]["version_id"] == str(session.scenario_version_id)
        assert start.json()["hint"]["for_turn_no"] == 1
        assert "guardrails" not in start.json()["hint"]
    else:
        assert start.json().get("hint") is None
    body = {"expected_turn_no": 1, "sale_text": "Em chào anh", "hint_level": 3 if mode == "guided" else 0}
    with patch("backend.services.practice_chat.generate_scenario_customer_turn",
               return_value=("Anh muốn tìm hiểu thêm", "neutral", edge["id"], None)) as model:
        response = await client.post(f"{API}/practice-chat/{session_id}/turn", headers=_auth_headers(org), json=body)
        assert response.status_code == 200, response.text
        data = response.json()
        if mode == "guided":
            assert data["hint"]["node_key"] == edge["target"]
            assert data["hint"]["for_turn_no"] == 3
            assert data["hint"]["version_id"] == start.json()["hint"]["version_id"]
        else:
            assert data.get("hint") is None
        retry = await client.post(f"{API}/practice-chat/{session_id}/turn", headers=_auth_headers(org), json=body)
        assert retry.status_code == 200 and retry.json() == data
        model.assert_called_once()
    sale = org.db.scalar(select(m.SessionTurn).where(m.SessionTurn.session_id == session_id, m.SessionTurn.turn_no == 1))
    assert sale.hint_level == body["hint_level"]


@pytest.mark.asyncio
async def test_no_guidance_after_customer_hangup(client, org, background_evaluation):
    session_id = await _start(client, org, _persona(org), "voice", "guided")
    body = {"expected_turn_no": 1, "sale_text": "Em chào anh"}
    with patch("backend.services.practice_chat.generate_scenario_customer_turn",
               return_value=("Anh dừng cuộc gọi đây", "angry", None, "abuse")):
        response = await client.post(f"{API}/practice-chat/{session_id}/turn", headers=_auth_headers(org), json=body)
        assert response.status_code == 200 and response.json()["done"]
        assert response.json().get("hint") is None
        retry = await client.post(f"{API}/practice-chat/{session_id}/turn", headers=_auth_headers(org), json=body)
        assert retry.status_code == 200 and retry.json() == response.json()


@pytest.mark.asyncio
async def test_guided_terminal_turn_has_no_next_hint(client, org):
    session_id = await _start(client, org, _persona(org), "voice", "guided")
    session = org.db.get(m.PracticeSession, session_id)
    runtime = session.settings["scenario_runtime"]
    node_key = runtime["root"]
    turn_no = 1
    while True:
        edge = next((e for e in runtime["edges"] if e["source"] == node_key), None)
        body = {"expected_turn_no": turn_no, "sale_text": "Em xin tiếp tục tư vấn"}
        with patch("backend.services.practice_chat.generate_scenario_customer_turn",
                   return_value=("Anh hiểu rồi", "neutral", edge["id"] if edge else None, None)):
            response = await client.post(f"{API}/practice-chat/{session_id}/turn", headers=_auth_headers(org), json=body)
        assert response.status_code == 200, response.text
        if edge is None:
            assert response.json()["done"] and response.json().get("hint") is None
            retry = await client.post(f"{API}/practice-chat/{session_id}/turn", headers=_auth_headers(org), json=body)
            assert retry.status_code == 200 and retry.json() == response.json()
            break
        assert not response.json()["done"]
        assert response.json()["hint"]["node_key"] == edge["target"]
        node_key = edge["target"]
        turn_no += 2


@pytest.mark.asyncio
@pytest.mark.parametrize("channel", ["chat", "voice"])
@pytest.mark.parametrize("expression", ["neutral", "interested", "confused", "skeptical", "angry"])
async def test_advertised20_vs_claim10_cheat_sheet_in_turn_then_cited_check_after_end(client, org, channel,
                                                                                     background_evaluation, expression):
    mock_quote = "Chính sách: Khách hàng được chiết khấu thanh toán sớm 20% tổng giá trị căn hộ."
    org.db.add(m.Document(tenant_id=org.tenant, project_id=org.project_id, id="CSBH", title="Chính sách demo", version="1",
                          effective_from=date(2026, 1, 1), effective_to=date(2026, 12, 31), source_path="chinh_sach.md"))
    org.db.flush()
    chunk = m.DocChunk(tenant_id=org.tenant, project_id=org.project_id, document_id="CSBH", chunk_index=0,
                       source_line=25, content=mock_quote, embedding_model=get_settings().embedding_model,
                       embedding="[" + ",".join(["0"] * 1024) + "]")
    org.db.add(chunk)
    org.db.commit()
    session_id = await _start(client, org, _persona(org, "Anh Hưng"), channel)
    session = org.db.get(m.PracticeSession, session_id)
    assert session.channel == channel
    # Tiến trình 1: tờ phao dựng một lần lúc mở phiên, trích nguyên văn tài liệu hiệu lực kèm nguồn.
    facts = session.settings["cheat_sheet"]["facts"]
    assert {"text": mock_quote, "source": "chinh_sach.md:25"} in facts

    headers = _auth_headers(org)
    sale_text = "Dạ dự án hiện tại chỉ chiết khấu 10% thôi anh ạ."
    body = {"expected_turn_no": 1, "sale_text": sale_text, "hint_level": 1}
    with patch("backend.services.evaluation.fact_check") as checker, \
         patch("backend.services.evaluation.classify_has_claim") as classifier, \
         patch("backend.services.practice_chat.generate_scenario_customer_turn") as mock_turn:
        mock_turn.return_value = ("Ủa em, tài liệu ghi chiết khấu 20% mà sao em lại nói có 10%?", expression, None, None)
        turn_res = await client.post(f"{API}/practice-chat/{session_id}/turn", headers=headers, json=body)
        assert turn_res.status_code == 200
        data = turn_res.json()
        assert data == {"sale_turn_no": 1, "done": False, "customer": {
            "text": "Ủa em, tài liệu ghi chiết khấu 20% mà sao em lại nói có 10%?", "turn_no": 2, "expression": expression}}
        assert mock_turn.call_args.args[3]["facts"] == facts
        checker.assert_not_called()
        classifier.assert_not_called()

        retry = await client.post(f"{API}/practice-chat/{session_id}/turn", headers=headers, json=body)
        assert retry.status_code == 200 and retry.json() == data
        assert mock_turn.call_count == 1  # saved result, no second model call
        stale = await client.post(f"{API}/practice-chat/{session_id}/turn", headers=headers,
                                  json={"expected_turn_no": 1, "sale_text": "Một tin nhắn khác"})
        assert stale.status_code == 409 and mock_turn.call_count == 1

    turns = org.db.scalars(select(m.SessionTurn).where(m.SessionTurn.session_id == session_id)
                           .order_by(m.SessionTurn.turn_no)).all()
    assert [(t.turn_no, t.speaker) for t in turns] == [(1, "sale"), (2, "customer")]
    assert org.db.scalar(select(func.count()).select_from(m.FactCheck).where(m.FactCheck.session_id == session_id)) == 0

    end = await client.post(f"{API}/practice-chat/{session_id}/end", headers=headers, json={})
    assert end.status_code == 200
    assert end.json()["status"] == "completed" and end.json()["scoring_status"] == "pending"
    background_evaluation.assert_called_once_with(org.tenant, session_id)

    # Tiến trình 2: RAG fact-check có trích dẫn + chấm 4 trục và điểm từng lượt, sau khi hội thoại kết thúc.
    fact = {"verdict": "INCORRECT", "document_id": "CSBH", "chunk_id": chunk.id, "source_path": "chinh_sach.md",
            "source_line": 25, "evidence_quote": mock_quote,
            "explanation": "Tài liệu ghi chiết khấu thanh toán sớm là 20%, phát ngôn 10% là sai."}
    with patch("backend.services.evaluation.classify_has_claim", return_value=True), \
         patch("backend.services.evaluation.fact_check", return_value=fact) as checker, \
         patch("backend.services.scoring.generate_grade", return_value=_grade_for(sale_text, 1, 25)):
        result = evaluate_session(org.db, org.tenant, session_id)
    assert result.scoring_status == "scored"
    checker.assert_called_once_with(org.tenant, org.project_id, date(2026, 10, 2), sale_text)
    fc = org.db.scalar(select(m.FactCheck).where(m.FactCheck.session_id == session_id, m.FactCheck.turn_no == 1))
    assert (fc.verdict, fc.chunk_id, fc.evidence_quote) == ("INCORRECT", chunk.id, mock_quote)
    org.db.refresh(turns[0])
    assert turns[0].score == 25
    evaluation_summary = org.db.get(m.PracticeSession, session_id).settings["evaluation"]
    assert (evaluation_summary["claims_checked"], evaluation_summary["incorrect"]) == (1, 1)
    assert evaluation_summary["customer_unsupported_numbers"] == []  # 20% có trong tờ phao, 10% do sale nói

    report = (await client.get(f"{API}/sessions/{session_id}", headers=org.minh_headers)).json()
    sale = next(t for t in report["turns"] if t["turn_no"] == 1)
    assert sale["score"] == 25 and sale["fact_checks"][0]["verdict"] == "INCORRECT"
    assert report["score"]["info_errors"] == 1 and report["scoring_status"] == "scored"


@pytest.mark.asyncio
async def test_unavailable_customer_model_no_partial_writes(client, org):
    persona = _persona(org)
    org.db.commit()
    count_before = org.db.scalar(select(func.count()).select_from(m.PracticeSession)) or 0
    with patch("backend.services.practice_chat._call_customer_llm", side_effect=Exception("LLM down")):
        res = await client.post(f"{API}/practice-chat/start", headers=_auth_headers(org), json={
            "project_id": org.project_id, "persona_id": str(persona.id), "mode": "solo", "session_date": "2026-10-02"})
        assert res.status_code == 200  # opening now needs no model
    assert (org.db.scalar(select(func.count()).select_from(m.PracticeSession)) or 0) == count_before + 1

    session_id = await _start(client, org, persona)
    with patch("backend.services.practice_chat.generate_scenario_customer_turn", side_effect=Exception("LLM down")):
        res = await client.post(f"{API}/practice-chat/{session_id}/turn", headers=_auth_headers(org),
                                json={"expected_turn_no": 1, "sale_text": "Em chào anh ạ."})
    assert res.status_code == 503
    assert org.db.scalar(select(func.count()).select_from(m.SessionTurn).where(m.SessionTurn.session_id == session_id)) == 0


@pytest.mark.asyncio
async def test_role_inversion_retries_without_saving_bad_speech_or_advancing_tree_twice(client, org):
    session_id = await _start(client, org, _persona(org))
    bad = json.dumps({"text": "Để em tư vấn sát hơn, anh đang băn khoăn về mức giá hay dòng tiền thanh toán?",
                      "expression": "neutral", "edge_id": "E1"})
    good = json.dumps({"text": "Anh đang xem giá và khoản phải chuẩn bị ban đầu.",
                       "expression": "interested", "edge_id": "E1"})
    url = f"{API}/practice-chat/{session_id}/turn"
    body = {"expected_turn_no": 1, "sale_text": "Anh đang quan tâm cái gì ạ?"}
    with patch("backend.services.practice_chat._call_customer_llm", side_effect=[bad, bad]) as model:
        response = await client.post(url, headers=_auth_headers(org), json=body)
        assert response.status_code == 503 and model.call_count == 2
    session = org.db.get(m.PracticeSession, session_id)
    assert session.settings["scenario_runtime"]["current_node"] == "N1"
    assert org.db.scalar(select(func.count()).select_from(m.SessionTurn).where(m.SessionTurn.session_id == session_id)) == 0
    with patch("backend.services.practice_chat._call_customer_llm", side_effect=[bad, good]) as model:
        response = await client.post(url, headers=_auth_headers(org), json=body)
        assert response.status_code == 200 and model.call_count == 2
    assert response.json()["customer"]["text"] == json.loads(good)["text"]
    assert session.settings["scenario_runtime"]["current_node"] == "N2"
    turns = list(org.db.scalars(select(m.SessionTurn).where(m.SessionTurn.session_id == session_id).order_by(m.SessionTurn.turn_no)))
    assert [(t.turn_no, t.speaker) for t in turns] == [(1, "sale"), (2, "customer")]
    assert turns[1].edge_key == "E1" and "Để em tư vấn" not in turns[1].text


@pytest.mark.asyncio
@pytest.mark.parametrize("reason", ["abuse", "dissatisfied"])
async def test_customer_hangup_closes_persists_and_replays_the_session(client, org, background_evaluation, reason):
    session_id = await _start(client, org, _persona(org), "voice")
    url = f"{API}/practice-chat/{session_id}/turn"
    body = {"expected_turn_no": 1, "sale_text": "Mày ngu quá, hỏi lắm thế!"}
    raw = json.dumps({"text": "Anh không muốn tiếp tục cuộc gọi này.", "expression": "angry",
                      "edge_id": None, "hangup_reason": reason})
    with patch("backend.services.practice_chat._call_customer_llm", return_value=raw) as model:
        response = await client.post(url, headers=_auth_headers(org), json=body)
        assert response.status_code == 200, response.text
        assert response.json()["done"] and response.json()["customer_hangup_reason"] == reason
        replay = await client.post(url, headers=_auth_headers(org), json=body)
        assert replay.json() == response.json()
        again = await client.post(url, headers=_auth_headers(org), json={**body, "expected_turn_no": 3})
        assert again.status_code == 409
        model.assert_called_once()
    session = org.db.get(m.PracticeSession, session_id)
    assert session.status == "completed" and session.ended_at is not None
    assert session.settings["customer_hangup"]["reason"] == reason
    assert session.settings["scenario_runtime"]["current_node"] == "N1"
    assert session.scoring_status == "pending"
    background_evaluation.assert_called_once_with(org.tenant, session_id)
    for path, headers in [(f"{API}/sessions/{session_id}", org.minh_headers),
                          (f"/api/v1/lead/sessions/{session_id}", org.headers)]:
        detail = await client.get(path, headers=headers)
        assert detail.status_code == 200 and detail.json()["customer_hangup_reason"] == reason
        assert len(detail.json()["turns"]) == 2


@pytest.mark.asyncio
async def test_customer_hangup_keeps_saved_call_when_scoring_enqueue_fails(client, org, background_evaluation):
    session_id = await _start(client, org, _persona(org))
    background_evaluation.side_effect = RuntimeError("queue unavailable")
    with patch("backend.services.practice_chat._call_customer_llm", return_value=json.dumps({
            "text": "Anh không tiếp tục nữa.", "expression": "angry", "edge_id": None, "hangup_reason": "abuse"})):
        response = await client.post(f"{API}/practice-chat/{session_id}/turn", headers=_auth_headers(org),
            json={"sale_text": "Mày ngu quá", "expected_turn_no": 1})
    assert response.status_code == 200 and response.json()["done"]
    session = org.db.get(m.PracticeSession, session_id)
    assert session.status == "completed" and session.scoring_status == "error"
    background_evaluation.side_effect = None
    ended = await client.post(f"{API}/practice-chat/{session_id}/end", headers=_auth_headers(org), json={})
    assert ended.status_code == 200 and ended.json()["scoring_status"] == "pending"


@pytest.mark.asyncio
async def test_repeated_and_ended_turn_blocked(client, org):
    headers = _auth_headers(org)
    session_id = await _start(client, org, _persona(org))
    with patch("backend.services.practice_chat.generate_scenario_customer_turn", return_value=("Giá bao nhiêu?", "neutral", None, None)):
        res = await client.post(f"{API}/practice-chat/{session_id}/turn", headers=headers,
                                json={"expected_turn_no": 1, "sale_text": "Dạ em chào anh."})
        assert res.status_code == 200

    # Lượt sale liên tiếp khi chưa có khách (giả lập db có lượt sale cuối)
    org.db.add(m.SessionTurn(tenant_id=org.tenant, session_id=session_id, turn_no=4, speaker="sale", text="Alo?"))
    org.db.flush()
    res_conflict = await client.post(f"{API}/practice-chat/{session_id}/turn", headers=headers,
                                     json={"expected_turn_no": 1, "sale_text": "Anh có nghe rõ không?"})
    assert res_conflict.status_code == 409
    org.db.execute(m.SessionTurn.__table__.delete().where(m.SessionTurn.session_id == session_id, m.SessionTurn.turn_no == 4))
    org.db.flush()

    assert (await client.post(f"{API}/practice-chat/{session_id}/end", headers=headers, json={})).status_code == 200
    res_after_end = await client.post(f"{API}/practice-chat/{session_id}/turn", headers=headers,
                                      json={"expected_turn_no": 1, "sale_text": "Nói tiếp"})
    assert res_after_end.status_code == 409
    # Retry end after a lost response remains successful without altering the row.
    assert (await client.post(f"{API}/practice-chat/{session_id}/end", headers=headers, json={})).status_code == 200


@pytest.mark.asyncio
async def test_end_returns_before_scoring_and_report_stays_unscored_until_evaluation(client, org, background_evaluation):
    headers = _auth_headers(org)
    session_id = await _start(client, org, _persona(org))
    with patch("backend.services.practice_chat.generate_scenario_customer_turn", return_value=("Dạ", "neutral", None, None)):
        await client.post(f"{API}/practice-chat/{session_id}/turn", headers=headers,
                          json={"expected_turn_no": 1, "sale_text": "Em tư vấn cho anh nhé."})
    with patch("backend.services.scoring.generate_grade") as grader:
        end = await client.post(f"{API}/practice-chat/{session_id}/end", headers=headers, json={})
    grader.assert_not_called()
    assert end.json()["scoring_status"] == "pending"
    db_session = org.db.get(m.PracticeSession, session_id)
    assert db_session.status == "completed" and db_session.ended_at is not None

    # Xem báo cáo khi hậu kiểm chưa xong: chưa có điểm, không bịa 4 trục
    report = (await client.get(f"{API}/sessions/{session_id}", headers=org.minh_headers)).json()
    assert report["score"] is None and report["axes"] == [] and report["scoring_status"] == "pending"


@pytest.mark.asyncio
async def test_phatic_turns_skip_fact_check_in_background_evaluation(client, org):
    session_id = await _start(client, org, _persona(org, "Chị Hương"))
    with patch("backend.services.practice_chat.generate_scenario_customer_turn", return_value=("Chào em, chị muốn hỏi căn 2 ngủ.", "neutral", None, None)):
        await client.post(f"{API}/practice-chat/{session_id}/turn", headers=_auth_headers(org),
                          json={"expected_turn_no": 1, "sale_text": "Dạ em chào chị ạ, em có thể hỗ trợ gì cho chị?"})
    await client.post(f"{API}/practice-chat/{session_id}/end", headers=_auth_headers(org), json={})
    with patch("backend.services.evaluation.classify_has_claim", return_value=False) as classifier, \
         patch("backend.services.evaluation.fact_check") as checker:
        evaluate_session(org.db, org.tenant, session_id)
    classifier.assert_called_once()
    checker.assert_not_called()
    assert org.db.scalar(select(func.count()).select_from(m.FactCheck).where(m.FactCheck.session_id == session_id)) == 0
    assert org.db.get(m.PracticeSession, session_id).settings["evaluation"]["claims_checked"] == 0


@pytest.mark.asyncio
async def test_failed_background_check_keeps_transcript_and_retry_requeues(client, org, background_evaluation):
    headers = _auth_headers(org)
    session_id = await _start(client, org, _persona(org))
    with patch("backend.services.practice_chat.generate_scenario_customer_turn", return_value=("Thật không em?", "neutral", None, None)):
        await client.post(f"{API}/practice-chat/{session_id}/turn", headers=headers,
                          json={"expected_turn_no": 1, "sale_text": "Dạ bàn giao quý 4 năm nay ạ."})
    await client.post(f"{API}/practice-chat/{session_id}/end", headers=headers, json={})

    with patch("backend.services.evaluation.classify_has_claim", return_value=True), \
         patch("backend.services.evaluation.fact_check", side_effect=RuntimeError("Gemini down")):
        failed = evaluate_session(org.db, org.tenant, session_id)
    assert (failed.status, failed.scoring_status, failed.scoring_error) == ("completed", "error", FAILED_MESSAGE)
    assert org.db.scalar(select(func.count()).select_from(m.SessionTurn).where(m.SessionTurn.session_id == session_id)) == 2

    retry = await client.post(f"{API}/practice-chat/{session_id}/end", headers=headers, json={})
    assert retry.json()["scoring_status"] == "pending" and retry.json()["scoring_error"] is None
    assert background_evaluation.call_count == 2
    not_found = {"verdict": "NOT_FOUND", "document_id": None, "chunk_id": None, "source_path": None,
                 "source_line": None, "evidence_quote": None, "explanation": "Tài liệu không nêu"}
    with patch("backend.services.evaluation.classify_has_claim", return_value=True), \
         patch("backend.services.evaluation.fact_check", return_value=not_found):
        evaluate_session(org.db, org.tenant, session_id)  # chấm vẫn lỗi theo fixture, nhưng fact-check đã lưu
    fc = org.db.scalar(select(m.FactCheck).where(m.FactCheck.session_id == session_id))
    assert fc.verdict == "NOT_FOUND"
    # Lần thử lại sau đó không fact-check lại transcript đã chốt.
    org.db.get(m.PracticeSession, session_id).scoring_status = "pending"
    org.db.commit()
    with patch("backend.services.evaluation.fact_check") as checker:
        evaluate_session(org.db, org.tenant, session_id)
    checker.assert_not_called()


def test_cheat_sheet_keeps_only_approved_claims_of_effective_document_versions(org):
    from backend.services.cheat_sheet import build_cheat_sheet

    db = org.db
    db.add_all([
        m.Document(tenant_id=org.tenant, project_id=org.project_id, id="GIA", title="Bảng giá", version="2",
                   effective_from=date(2026, 1, 1), effective_to=date(2026, 12, 31), source_path="bang_gia.md"),
        m.Document(tenant_id=org.tenant, project_id=org.project_id, id="CU", title="Bảng giá cũ", version="1",
                   effective_from=date(2025, 1, 1), effective_to=date(2025, 12, 31), source_path="bang_gia_cu.md"),
    ])
    draft = m.ScenarioVersion(tenant_id=org.tenant, scenario_id=org.scenario.id, version=9, built_by=org.lead.id)
    db.add(draft)  # claim chỉ thêm được khi phiên bản còn nháp (trigger forbid_change_to_frozen_tree)
    db.flush()
    claim = dict(tenant_id=org.tenant, version_id=draft.id, category="gia", project_id=org.project_id,
                 source_span="trích nguyên văn đủ dài")
    db.add_all([
        m.ScenarioClaim(claim_key="C001", text="Căn 2PN giá từ 3,2 tỷ", document_id="GIA", document_version="2", **claim),
        m.ScenarioClaim(claim_key="C002", text="Căn 2PN giá từ 2,9 tỷ", document_id="GIA", document_version="1", **claim),
        m.ScenarioClaim(claim_key="C003", text="Giá cũ năm 2025", document_id="CU", document_version="1", **claim),
        m.ScenarioClaim(claim_key="C004", text="Cam kết lợi nhuận 8%/năm", document_id="GIA", document_version="2",
                        is_forbidden_to_promise=True, **claim),
        m.ScenarioClaim(claim_key="C005", text="Tặng gói nội thất 150 triệu", document_id="GIA", document_version="2",
                        rejected_reason="Không có trong tài liệu", **claim),
    ])
    db.commit()
    sheet = build_cheat_sheet(db, org.tenant, org.project_id, draft.id, date(2026, 10, 2))
    assert sheet["on"] == "2026-10-02" and sheet["truncated"] is False
    assert sheet["facts"] == [
        {"text": "Căn 2PN giá từ 3,2 tỷ", "source": "bang_gia.md"},
        {"text": "Sale KHÔNG được hứa: Cam kết lợi nhuận 8%/năm", "source": "bang_gia.md"},
    ]
