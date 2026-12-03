from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import select, text

from backend.db import models as m
from backend.db.base import get_db
from backend.main import app
from tests.test_api.test_lead import _enqueue, _session, make_org

API = "/api/v1/trainee"
LEAD = "/api/v1/lead"


@pytest.fixture
def org(db):
    """Cùng dữ liệu với test lead: Minh và An thuộc nhóm của lead Lan, Bình thuộc nhóm khác."""
    data = make_org(db)
    app.dependency_overrides[get_db] = lambda: db
    yield data
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_only_trainee_can_use_trainee_api(client, org):
    assert (await client.get(f"{API}/feedback")).status_code == 401
    assert (await client.get(f"{API}/feedback", headers=org.headers)).status_code == 403  # lead


@pytest.mark.asyncio
async def test_feedback_inbox_and_read(client, org):
    s = _session(org.db, org, org.minh, {"need": 70, "objection": 60, "close": 50, "attitude": 80})
    await client.post(f"{LEAD}/sessions/{s.id}/review", headers=org.headers,
                      json={"scores": {"close": 65}, "reason": "Đã hẹn gọi lại", "feedback": "Hẹn rõ ngày giờ nhé."})
    await client.post(f"{LEAD}/feedback", headers=org.headers, json={"to_user": str(org.minh.id), "body": "Luyện đều"})
    await client.post(f"{LEAD}/feedback", headers=org.headers, json={"to_user": str(org.an.id), "body": "Của An"})

    inbox = (await client.get(f"{API}/feedback", headers=org.minh_headers)).json()
    assert inbox["mentor"] == {"team_name": "Nhóm Lan", "lead_name": org.lead.full_name}
    assert inbox["unread"] == 2 and [e["body"] for e in inbox["entries"]] == ["Luyện đều", "Hẹn rõ ngày giờ nhé."]
    assert inbox["entries"][1]["override"]["new_score"] == 65

    other = org.db.scalar(select(m.Feedback.id).where(m.Feedback.to_user == org.an.id))
    assert (await client.post(f"{API}/feedback/{other}/read", headers=org.minh_headers)).status_code == 404
    first = inbox["entries"][0]["id"]
    assert (await client.post(f"{API}/feedback/{first}/read", headers=org.minh_headers)).json() == {"changed": 1}
    assert (await client.post(f"{API}/feedback/read-all", headers=org.minh_headers)).json() == {"changed": 1}
    assert (await client.get(f"{API}/feedback", headers=org.minh_headers)).json()["unread"] == 0
    # Lead thấy trạng thái đã đọc.
    lead_view = (await client.get(f"{LEAD}/feedback", headers=org.headers)).json()
    assert lead_view["unread"] == 1  # chỉ còn góp ý của An


def _doc(db, org, doc_id, *, must_read=True, effective_to=date(2099, 12, 31), chunks=()):
    db.add(m.Document(tenant_id=org.tenant, project_id=org.project_id, id=doc_id, title=doc_id.title(), version="1",
                      effective_from=date(2019, 1, 1), effective_to=effective_to, source_path=f"{doc_id}.md",
                      must_read=must_read, kind="price_list"))
    db.flush()
    for i, content in enumerate(chunks):
        db.execute(text(
            "INSERT INTO doc_chunks (tenant_id, project_id, document_id, chunk_index, source_line, content,"
            " embedding_model, embedding) VALUES (:t, :p, :d, :i, 1, :c, 'test', CAST(:e AS vector))"
        ), {"t": org.tenant, "p": org.project_id, "d": doc_id, "i": i, "c": content,
            "e": str([0.0] * m.knowledge.EMBEDDING_DIMENSIONS)})


@pytest.mark.asyncio
async def test_documents_read_status_and_content(client, org):
    _doc(org.db, org, "bang-hang", chunks=[
        "# Bảng hàng\n## Giá\nGiá đã gồm VAT.",
        "# Bảng hàng\n## Giá\n| Căn | Giá |\n| A1 | 2 tỷ |",
        "# Bảng hàng\n## Giá\n| Căn | Giá |\n| A2 | 3 tỷ |",
    ])
    _doc(org.db, org, "chinh-sach-cu", effective_to=date(2020, 1, 1))  # hết hiệu lực: không hiện
    _doc(org.db, org, "tham-khao", must_read=False)

    listed = (await client.get(f"{API}/documents", headers=org.minh_headers)).json()
    assert [d["id"] for d in listed["documents"]] == ["bang-hang", "tham-khao"]
    assert listed["documents"][0]["read_at"] is None

    url = f"{API}/documents/{org.project_id}/bang-hang"
    detail = (await client.get(url, headers=org.minh_headers)).json()
    assert detail["content"] == "# Bảng hàng\n\n## Giá\nGiá đã gồm VAT.\n| Căn | Giá |\n| A1 | 2 tỷ |\n| A2 | 3 tỷ |"
    assert (await client.get(f"{API}/documents/{org.project_id}/chinh-sach-cu",
                             headers=org.minh_headers)).status_code == 404

    assert (await client.post(f"{url}/read", headers=org.minh_headers)).status_code == 204
    assert (await client.post(f"{url}/read", headers=org.minh_headers)).status_code == 204  # đọc lại không lỗi
    listed = (await client.get(f"{API}/documents", headers=org.minh_headers)).json()
    assert listed["documents"][0]["read_at"] is not None
    # Lead thấy tiến độ đọc tài liệu bắt buộc của Minh trong tiêu chí chứng nhận.
    cert = (await client.get(f"{LEAD}/certifications", headers=org.headers)).json()
    minh = next(mm for mm in cert["members"] if mm["id"] == str(org.minh.id))["projects"][0]
    assert (minh["docs_read"], minh["docs_required"], minh["docs_ok"]) == (1, 1, True)


@pytest.mark.asyncio
async def test_session_report_and_appeal(client, org):
    s = _session(org.db, org, org.minh, {"need": 70, "objection": 55, "close": 50, "attitude": 80})
    org.db.add(m.ScoreEvidence(tenant_id=org.tenant, session_id=s.id, turn_no=2, axis_key="objection", verdict="bad",
                               note="Trả lời giá mà không dẫn chính sách", rewrite="Dạ theo chính sách hiện hành…"))
    other = _session(org.db, org, org.an, {"need": 80, "objection": 80, "close": 80, "attitude": 80})
    org.db.flush()

    listed = (await client.get(f"{API}/sessions", headers=org.minh_headers)).json()
    assert [r["id"] for r in listed] == [s.id] and listed[0]["scenario_name"] == org.scenario.name
    report = (await client.get(f"{API}/sessions/{s.id}", headers=org.minh_headers)).json()
    assert report["turns"][1]["evidence"][0]["rewrite"] == "Dạ theo chính sách hiện hành…" and report["can_appeal"]
    assert (await client.get(f"{API}/sessions/{other.id}", headers=org.minh_headers)).status_code == 404
    # Lead vẫn không thấy gợi ý viết lại.
    lead_view = (await client.get(f"{LEAD}/sessions/{s.id}", headers=org.headers)).json()
    assert "rewrite" not in lead_view["turns"][1]["evidence"][0]

    url = f"{API}/sessions/{s.id}/appeal"
    assert (await client.post(url, json={"note": "ngắn"}, headers=org.minh_headers)).status_code == 422
    note = "Em đã dẫn đúng chính sách vay ở lượt 2, mong chị xem lại."
    assert (await client.post(url, json={"note": note}, headers=org.minh_headers)).status_code == 204
    assert (await client.post(url, json={"note": note}, headers=org.minh_headers)).status_code == 409  # đang chờ
    assert (await client.post(f"{API}/sessions/{other.id}/appeal", json={"note": note},
                              headers=org.minh_headers)).status_code == 404

    queue = (await client.get(f"{LEAD}/queue", headers=org.headers)).json()["items"]
    assert [(i["session_id"], i["reason"], i["note"]) for i in queue] == [(s.id, "appeal", note)]
    assert (await client.get(f"{API}/sessions/{s.id}", headers=org.minh_headers)).json()["can_appeal"] is False


@pytest.mark.asyncio
async def test_appeal_upgrades_open_borderline_item(client, org):
    s = _session(org.db, org, org.minh, {"need": 66, "objection": 64, "close": 60, "attitude": 70})
    item = _enqueue(org.db, org, s, "borderline")
    note = "Em nghĩ trục chốt bị chấm thấp, khách đã đồng ý hẹn xem nhà."
    assert (await client.post(f"{API}/sessions/{s.id}/appeal", json={"note": note},
                              headers=org.minh_headers)).status_code == 204
    org.db.refresh(item)
    assert (item.reason, item.note, item.resolved_at) == ("appeal", note, None)
    assert org.db.scalar(select(m.AuditEntry.kind).where(m.AuditEntry.tenant_id == org.tenant)) == "appeal"


@pytest.mark.asyncio
async def test_progress_oldest_first_with_final_scores(client, org):
    old = _session(org.db, org, org.minh, {"need": 50, "objection": 50, "close": 50, "attitude": 50}, days_ago=10,
                   final=True)
    new = _session(org.db, org, org.minh, {"need": 70, "objection": 60, "close": 55, "attitude": 80}, days_ago=1)
    _session(org.db, org, org.an, {"need": 90, "objection": 90, "close": 90, "attitude": 90})
    org.db.get(m.SessionAxisScore, (old.id, "close")).final_score = 65  # lead đã sửa trục chốt
    org.db.flush()
    body = (await client.get(f"{API}/progress", headers=org.minh_headers)).json()
    assert body["pass_mark"] == 65 and [p["session_id"] for p in body["points"]] == [old.id, new.id]
    assert body["points"][0]["axes"]["close"] == 65 and body["points"][1]["axes"]["need"] == 70


@pytest.mark.asyncio
async def test_my_certifications_match_lead_view(client, org):
    for days in (1, 2, 3):
        _session(org.db, org, org.minh, {"need": 80, "objection": 80, "close": 80, "attitude": 80}, days_ago=days)
    mine = (await client.get(f"{API}/certifications", headers=org.minh_headers)).json()
    assert mine["sessions_required"] == 3
    project = mine["projects"][0]
    assert (project["project_id"], project["avg_score"], project["score_ok"], project["reviewed"]) ==         (org.project_id, 80, True, False)
    lead_view = (await client.get(f"{LEAD}/certifications", headers=org.headers)).json()
    minh = next(mm for mm in lead_view["members"] if mm["id"] == str(org.minh.id))["projects"][0]
    assert {k: minh[k] for k in project if k in minh} == {k: project[k] for k in project if k in minh}


@pytest.mark.asyncio
async def test_training_path_states_and_lessons(client, org):
    _doc(org.db, org, "bang-hang")
    stages = []
    for pos, (code, need) in enumerate([("C1", 1), ("C2", 1)], start=1):
        stage = m.TrainingStage(tenant_id=org.tenant, position=pos, code=code, name=code, goal="g",
                                practice_scenario_id=org.scenario.id, required_sessions=need, min_score=70)
        org.db.add(stage)
        org.db.flush()
        stages.append(stage)
    doc_lesson = m.StageLesson(tenant_id=org.tenant, stage_id=stages[0].id, position=1, title="Bảng hàng",
                               project_id=org.project_id, document_id="bang-hang")
    c2_lesson = m.StageLesson(tenant_id=org.tenant, stage_id=stages[1].id, position=1, title="Hỏi mở")
    org.db.add_all([doc_lesson, c2_lesson])
    org.db.flush()

    path = (await client.get(f"{API}/path", headers=org.minh_headers)).json()["stages"]
    assert [s["state"] for s in path] == ["current", "locked"]
    assert (await client.post(f"{API}/lessons/{c2_lesson.id}/complete", headers=org.minh_headers)).status_code == 409

    assert (await client.post(f"{API}/lessons/{doc_lesson.id}/complete", headers=org.minh_headers)).status_code == 204
    assert org.db.get(m.DocumentRead, (org.minh.id, org.project_id, "bang-hang")) is not None
    _session(org.db, org, org.minh, {"need": 60, "objection": 60, "close": 60, "attitude": 60})  # dưới 70: chưa tính
    path = (await client.get(f"{API}/path", headers=org.minh_headers)).json()["stages"]
    assert path[0]["lessons"][0]["done"] and path[0]["sessions_done"] == 0 and path[0]["state"] == "current"

    _session(org.db, org, org.minh, {"need": 80, "objection": 80, "close": 80, "attitude": 80})
    path = (await client.get(f"{API}/path", headers=org.minh_headers)).json()["stages"]
    assert [s["state"] for s in path] == ["done", "current"] and path[0]["scenario_name"] == org.scenario.name
    assert (await client.post(f"{API}/lessons/{c2_lesson.id}/complete", headers=org.minh_headers)).status_code == 204
    assert (await client.post(f"{API}/lessons/{c2_lesson.id}/complete", headers=org.minh_headers)).status_code == 204


@pytest.mark.asyncio
async def test_catalog_personas_stats_and_assignments(client, org):
    hard = m.CustomerPersona(tenant_id=org.tenant, project_id=org.project_id, name="Khách khó", description="d",
                             difficulty=3, traits={"primary_objection": "Giá cao"})
    off = m.CustomerPersona(tenant_id=org.tenant, name="Đã tắt", description="d", difficulty=1, is_active=False)
    org.db.add_all([hard, off])
    org.db.flush()
    for value in (60, 80):
        s = _session(org.db, org, org.minh, dict.fromkeys(("need", "objection", "close", "attitude"), value))
        s.persona_id = hard.id
    org.db.flush()
    due = (datetime.now(UTC) + timedelta(days=3)).date().isoformat()
    await client.post(f"{LEAD}/assignments", headers=org.headers, json={
        "trainee_ids": [str(org.minh.id)], "scenario_id": str(org.scenario.id), "reason": "Trục chốt yếu",
        "target_sessions": 2, "due_on": due})

    body = (await client.get(f"{API}/catalog", headers=org.minh_headers)).json()
    assert [p["name"] for p in body["personas"]] == ["Khách khó"]
    persona = body["personas"][0]
    assert (persona["attempts"], persona["best"], persona["primary_objection"]) == (2, 80, "Giá cao")
    assert persona["recommended"] == "Bài trưởng nhóm giao: Trục chốt yếu"
    assert [(a["reason"], a["done_sessions"], a["assigned_by_name"]) for a in body["assignments"]] == [
        ("Trục chốt yếu", 0, org.lead.full_name)]
    assert (await client.get(f"{API}/assignments", headers=org.minh_headers)).json()[0]["target_sessions"] == 2


@pytest.mark.asyncio
async def test_catalog_rubric_goals_and_hidden_rubric_setting(client, org):
    from tests.test_api.test_admin_users import _user

    session = _session(org.db, org, org.minh, dict.fromkeys(("need", "objection", "close", "attitude"), 70))
    rubric = (await client.get(f"{API}/catalog", headers=org.minh_headers)).json()["rubric"]
    assert rubric["pass_mark"] == 65 and rubric["hidden"] is False
    assert [(a["axis_key"], a["weight"], a["description"]) for a in rubric["axes"]] == [
        ("need", 30, "need"), ("objection", 30, "objection"), ("close", 25, "close"), ("attitude", 15, "attitude")]
    report = (await client.get(f"{API}/sessions/{session.id}", headers=org.minh_headers)).json()
    assert {a["weight"] for a in report["axes"]} == {30, 25, 15}

    _, admin = _user(org.db, org.tenant, "company_admin", "admin")
    res = await client.patch("/api/v1/admin/settings", headers=admin, json={"hide_rubric_from_trainee": True})
    assert res.status_code in (200, 204)
    assert (await client.get("/api/v1/admin/settings", headers=admin)).json()["hide_rubric_from_trainee"] is True
    rubric = (await client.get(f"{API}/catalog", headers=org.minh_headers)).json()["rubric"]
    assert rubric["hidden"] is True
    assert all(a["weight"] is None and a["description"] is None and a["label"] for a in rubric["axes"])
    report = (await client.get(f"{API}/sessions/{session.id}", headers=org.minh_headers)).json()
    assert {a["weight"] for a in report["axes"]} == {None}
    assert all(a["machine_score"] == 70 for a in report["axes"])  # điểm vẫn hiện
    # Lead vẫn thấy đủ trọng số.
    detail = (await client.get(f"/api/v1/lead/sessions/{session.id}", headers=org.headers)).json()
    assert {a["weight"] for a in detail["axes"]} == {30, 25, 15}


@pytest.mark.asyncio
async def test_practice_session_lifecycle(client, org):
    persona = m.CustomerPersona(tenant_id=org.tenant, project_id=org.project_id, name="Khách khó", description="d",
                                difficulty=3)
    org.db.add(persona)
    org.db.flush()
    due = (datetime.now(UTC) + timedelta(days=3)).date().isoformat()
    await client.post(f"{LEAD}/assignments", headers=org.headers, json={
        "trainee_ids": [str(org.minh.id)], "scenario_id": str(org.scenario.id), "reason": "Luyện chốt",
        "target_sessions": 1, "due_on": due})

    url = f"{API}/practice-sessions"
    assert (await client.post(url, json={"project_id": "KHONG_CO", "channel": "chat"},
                              headers=org.minh_headers)).status_code == 404
    assignment_id = (await client.get(f"{API}/assignments", headers=org.minh_headers)).json()[0]["id"]
    started = await client.post(url, headers=org.minh_headers, json={
        "project_id": org.project_id, "channel": "chat", "mode": "guided", "persona_id": str(persona.id),
        "assignment_id": assignment_id})
    assert started.status_code == 201
    body = started.json()
    assert body["scenario_name"] == org.scenario.name and body["assignment_id"] is not None
    sid = body["id"]

    turns = f"{url}/{sid}/turns"
    assert (await client.post(turns, json={"speaker": "customer", "text": "Giá bao nhiêu em?"},
                              headers=org.minh_headers)).json() == {"turn_no": 1}
    assert (await client.post(turns, json={"speaker": "sale", "text": "Dạ 3 tỷ ạ.", "hint_level": 2},
                              headers=org.minh_headers)).json() == {"turn_no": 2}
    assert (await client.post(f"{url}/{sid}/end", json={}, headers=org.minh_headers)).status_code == 204
    assert (await client.post(turns, json={"speaker": "sale", "text": "muộn"},
                              headers=org.minh_headers)).status_code == 409

    session = org.db.get(m.PracticeSession, sid)
    org.db.refresh(session)
    assert (session.status, session.mode, session.persona["name"]) == ("completed", "guided", "Khách khó")
    report = (await client.get(f"{API}/sessions/{sid}", headers=org.minh_headers)).json()
    assert report["score"] is None and report["can_appeal"] is False
    assert [t["text"] for t in report["turns"]] == ["Giá bao nhiêu em?", "Dạ 3 tỷ ạ."]
    # Phiên gắn bài được giao → trưởng nhóm thấy tiến độ bài.
    rows = (await client.get(f"{LEAD}/assignments", headers=org.headers)).json()["assignments"]
    assert rows[0]["done_sessions"] == 1


@pytest.mark.asyncio
async def test_practice_session_without_sale_turn_is_abandoned(client, org):
    sid = (await client.post(f"{API}/practice-sessions", json={"project_id": org.project_id, "channel": "voice"},
                             headers=org.minh_headers)).json()["id"]
    await client.post(f"{API}/practice-sessions/{sid}/turns", json={"speaker": "customer", "text": "Alo?"},
                      headers=org.minh_headers)
    await client.post(f"{API}/practice-sessions/{sid}/end", json={"status": "completed"}, headers=org.minh_headers)
    session = org.db.get(m.PracticeSession, sid)
    org.db.refresh(session)
    assert session.status == "abandoned" and session.ended_at is not None
    assert (await client.post(f"{API}/practice-sessions/{sid}/end", json={},
                              headers=org.minh_headers)).status_code == 409
