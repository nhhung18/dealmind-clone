import json
from datetime import UTC, date, datetime, timedelta
from unittest.mock import patch
from uuid import uuid4

import pytest
from sqlalchemy import delete, select
from sqlalchemy.exc import DBAPIError

from backend.config import get_settings
from backend.db import models as m
from backend.db.base import get_db
from backend.main import app
from backend.services import evaluation, lead, practice_chat, project_documents, scenario_publication, scoring, trainee
from backend.services.auth import AuthError
from src.scenario import store
from tests.test_api.test_lead import make_org
from tests.test_api.test_trainee import _doc


@pytest.fixture
def org(db):
    return make_org(db)


def test_project_access_is_required_inside_tenant_and_across_tenants(org):
    org.db.add(m.Project(tenant_id=org.tenant, id="HIDDEN", name="Hidden"))
    other = f"other_{uuid4().hex}"
    org.db.add(m.Tenant(id=other, name="Other"))
    org.db.flush()
    org.db.add(m.Project(tenant_id=other, id="HIDDEN", name="Same code"))
    org.db.flush()
    for actor in (org.lead, org.minh):
        with pytest.raises(AuthError):
            project_documents.project(org.db, actor, "HIDDEN")
    assert org.project_id in {p["id"] for p in trainee.catalog(org.db, org.minh)["projects"]}
    with pytest.raises(AuthError):
        trainee.start_session(org.db, org.minh, project_id="HIDDEN", channel="chat", mode="solo", persona_id=None)


def test_assignment_pins_version_and_does_not_autobind_free_practice(org):
    due = datetime.now(UTC).date() + timedelta(days=1)
    lead.create_assignments(org.db, org.lead, trainee_ids=[org.minh.id], scenario_id=org.scenario.id,
                            reason="Practice", target_sessions=2, due_on=due)
    assigned = trainee.my_assignments(org.db, org.minh)[0]
    assert assigned["scenario_version_id"] == org.version.id
    new = m.ScenarioVersion(tenant_id=org.tenant, scenario_id=org.scenario.id, version=2,
        built_by=org.lead.id, status="approved", approved_by=org.lead.id,
        approved_at=datetime.now(UTC), gate_passed=True)
    org.db.add(new)
    org.db.flush()
    org.scenario.live_version_id = new.id
    org.db.commit()
    chosen = trainee.start_session(org.db, org.minh, project_id=org.project_id,
        channel="chat", mode="solo", persona_id=None, assignment_id=assigned["id"])
    assert chosen.assignment_id == assigned["id"] and chosen.scenario_version_id == org.version.id
    assert chosen.rubric_id == org.rubric.id
    free = trainee.start_session(org.db, org.minh, project_id=org.project_id,
        channel="chat", mode="solo", persona_id=None)
    assert free.assignment_id is None and free.scenario_version_id == new.id
    assert free.rubric_id == org.rubric.id
    with pytest.raises(AuthError):
        trainee.start_session(org.db, org.an, project_id=org.project_id,
            channel="chat", mode="solo", persona_id=None, assignment_id=assigned["id"])
    lead.close_assignment(org.db, org.lead, assigned["id"])
    with pytest.raises(AuthError):
        trainee.start_session(org.db, org.minh, project_id=org.project_id,
            channel="chat", mode="solo", persona_id=None, assignment_id=assigned["id"])


def test_start_requires_active_tenant_rubric_before_creating_session(org):
    org.rubric.is_active = False
    org.db.commit()
    with pytest.raises(AuthError, match="khung đánh giá"):
        trainee.start_session(org.db, org.minh, project_id=org.project_id,
            channel="chat", mode="solo", persona_id=None)
    assert org.db.scalar(select(m.PracticeSession).where(m.PracticeSession.tenant_id == org.tenant)) is None


def test_document_read_version_invalidates_required_read(org):
    _doc(org.db, org, "D", chunks=["Current information"])
    org.db.add(m.TenantSettings(tenant_id=org.tenant, block_without_required_docs=True))
    org.db.commit()
    with pytest.raises(AuthError):
        trainee.require_required_documents(org.db, org.minh, org.project_id)
    trainee.mark_document_read(org.db, org.minh, org.project_id, "D")
    trainee.require_required_documents(org.db, org.minh, org.project_id)
    doc = org.db.get(m.Document, (org.tenant, org.project_id, "D"))
    doc.version = "2"
    org.db.commit()
    assert trainee.document_detail(org.db, org.minh, org.project_id, "D")["read_at"] is None
    with pytest.raises(AuthError):
        trainee.require_required_documents(org.db, org.minh, org.project_id)


@pytest.mark.asyncio
async def test_studio_publication_reaches_catalog_and_preserves_sources(client, org, monkeypatch, tmp_path):
    monkeypatch.setattr(store, "PROJECTS", tmp_path / "projects")
    monkeypatch.setattr(get_settings(), "embedding_model", "test")
    quote = "Price includes tax and service fees."
    _doc(org.db, org, "D", chunks=[quote])
    org.db.commit()
    source = project_documents.studio_source(org.db, org.lead, org.project_id, ["D"], date.today())
    assert len(source["documents"]) == 1
    filename = next(iter(source["documents"]))
    artifact = {"id": "authored", "project_id": source["studio_id"], "version": "draft", "title": "Authored tree",
        "root": "N001", "nodes": [{"id": "N001", "kind": "root", "title": "Greeting",
        "utterance_template": "Hello, here is {{C001}}", "tone": {"label": "trung_tinh", "intensity": 2},
        "allowed_claims": ["C001"], "is_terminal": False},
        {"id": "N002", "kind": "close", "title": "Book visit", "utterance_template": "Em hẹn anh xem nhà nhé.",
         "tone": {"label": "trung_tinh", "intensity": 2}, "is_terminal": True}],
        "edges": [{"id": "E001", "source": "N001", "target": "N002", "intent": "Muốn xem nhà",
                   "condition": "Khách muốn xem nhà", "examples": ["Anh muốn xem nhà.", "Anh cần xem thực tế."]}],
        "claims": [{"id": "C001", "text": quote, "source_span": quote, "source_doc": filename,
                    "project_id": source["studio_id"], "category": "gia", "approved": True}]}
    version = store.save_tree(source["studio_id"], artifact, {"passed": True, "verdict": "Passed", "counts": {}, "metrics": []})
    published = scenario_publication.publish(org.db, org.lead, source["studio_id"], version, "")
    assert scenario_publication.publish(org.db, org.lead, source["studio_id"], version, "") == published
    assert scenario_publication.publish(org.db, org.lead, source["studio_id"], "." + version, "") == published
    row = org.db.get(m.ScenarioVersion, published["scenario_version_id"])
    assert row.status == "approved" and row.approved_by == org.lead.id
    assert row.artifact["claims"][0]["source_span"] == quote
    claim = org.db.scalar(select(m.ScenarioClaim).where(m.ScenarioClaim.version_id == row.id))
    assert claim.document_id == "D" and claim.project_id == org.project_id
    catalog = trainee.catalog(org.db, org.minh)
    project = next(p for p in catalog["projects"] if p["id"] == org.project_id)
    assert row.id in {s["version_id"] for s in project["scenarios"]}
    lead.create_assignments(org.db, org.lead, trainee_ids=[org.minh.id], scenario_id=published["scenario_id"],
        reason="Practice this tree", target_sessions=1, due_on=date.today() + timedelta(days=1))
    assignment = trainee.my_assignments(org.db, org.minh)[0]
    persona = m.CustomerPersona(tenant_id=org.tenant, project_id=org.project_id,
        name="Anh Nam", description="Khách muốn xem nhà", difficulty=1)
    org.db.add(persona)
    org.db.commit()
    app.dependency_overrides[get_db] = lambda: org.db
    try:
        with patch.object(practice_chat, "_call_customer_llm") as model:
            opened = await client.post("/api/v1/trainee/practice-chat/start", headers=org.minh_headers, json={
                "project_id": org.project_id, "persona_id": str(persona.id), "assignment_id": str(assignment["id"]),
                "mode": "guided", "session_date": "2026-10-14"})
            assert opened.status_code == 200, opened.text
            assert opened.json()["customer"] is None and opened.json()["next_turn_no"] == 1
            model.assert_not_called()
        sid = opened.json()["session_id"]
        session = org.db.get(m.PracticeSession, sid)
        assert session.scenario_version_id == row.id and session.assignment_id == assignment["id"]
        # Lead publishes a newer tree, but this assignment/session continues on the approved snapshot.
        artifact["nodes"][0]["title"] = "New greeting"
        newer = store.save_tree(source["studio_id"], artifact, {"passed": True})
        scenario_publication.publish(org.db, org.lead, source["studio_id"], newer, "")
        assert session.settings["scenario_runtime"]["nodes"][0]["title"] == "Greeting"
        url = f"/api/v1/trainee/practice-chat/{sid}/turn"
        body = {"sale_text": "Em chào anh, anh quan tâm điều gì?", "expected_turn_no": 1}
        with patch.object(practice_chat, "_call_customer_llm", return_value=json.dumps({
                "text": "Anh muốn xem nhà.", "expression": "interested", "edge_id": "E999"})):
            assert (await client.post(url, headers=org.minh_headers, json=body)).status_code == 503
        assert org.db.scalar(select(m.SessionTurn).where(m.SessionTurn.session_id == sid)) is None
        assert session.settings["scenario_runtime"]["current_node"] == "N001"
        with patch.object(practice_chat, "_call_customer_llm", return_value=json.dumps({
                "text": "Anh muốn xem nhà.", "expression": "interested", "edge_id": "E001"})) as model:
            response = await client.post(url, headers=org.minh_headers, json=body)
            assert response.status_code == 200, response.text
            assert not response.json()["done"]
            assert (await client.post(url, headers=org.minh_headers, json=body)).json() == response.json()
            model.assert_called_once()
        assert session.settings["scenario_runtime"]["current_node"] == "N002"
        final = {"sale_text": "Em hẹn anh xem nhà vào sáng mai nhé.", "expected_turn_no": 3}
        with patch.object(practice_chat, "_call_customer_llm", return_value=json.dumps({
                "text": "Được, mai anh qua.", "expression": "neutral", "edge_id": None})) as model:
            response = await client.post(url, headers=org.minh_headers, json=final)
            assert response.status_code == 200 and response.json()["done"]
            assert (await client.post(url, headers=org.minh_headers, json=final)).json() == response.json()
            assert (await client.post(url, headers=org.minh_headers, json={**final, "expected_turn_no": 5})).status_code == 409
            model.assert_called_once()
        turns = list(org.db.scalars(select(m.SessionTurn).where(m.SessionTurn.session_id == sid).order_by(m.SessionTurn.turn_no)))
        assert [(t.speaker, t.node_key, t.edge_key) for t in turns] == [
            ("sale", "N001", None), ("customer", None, "E001"), ("sale", "N002", None), ("customer", None, None)]
        assert session.end_node_key == "N002"
        with patch.object(evaluation, "enqueue"):
            ended = await client.post(f"/api/v1/trainee/practice-chat/{sid}/end", headers=org.minh_headers, json={})
            assert ended.status_code == 200 and ended.json()["scoring_status"] == "pending"
        grade = scoring.validate_grade(json.dumps({"confidence": "high", "axes": [
            {"axis_key": k, "score": 80, "evidence": [{"turn_no": 1, "quote": body["sale_text"],
                "verdict": "good", "note": "Chào và hỏi nhu cầu", "rewrite": None}]}
            for k in ("need", "objection", "close", "attitude")],
            "turns": [{"turn_no": 1, "score": 80}, {"turn_no": 3, "score": 80}]}), turns)
        with patch.object(evaluation, "classify_has_claim", return_value=False), \
                patch.object(scoring, "generate_grade", return_value=grade) as grader:
            assert evaluation.evaluate_session(org.db, org.tenant, sid).scoring_status == "scored"
        assert grader.call_args.args[3]["version_id"] == str(row.id)
        for path, headers in [(f"/api/v1/trainee/sessions/{sid}", org.minh_headers),
                              (f"/api/v1/lead/sessions/{sid}", org.headers)]:
            report = await client.get(path, headers=headers)
            assert report.status_code == 200, report.text
            assert report.json()["score"]["total_machine"] == 80
    finally:
        app.dependency_overrides.clear()
    with pytest.raises(DBAPIError, match="snapshot cannot change"):
        with org.db.begin_nested():
            row.artifact = {"tampered": True}
            org.db.flush()
    artifact["claims"][0]["source_span"] = "This quote was never in the original source."
    bad = store.save_tree(source["studio_id"], artifact, {"passed": True})
    with pytest.raises(AuthError):
        scenario_publication.publish(org.db, org.lead, source["studio_id"], bad, "")


@pytest.mark.asyncio
async def test_revoked_project_blocks_turn_and_end_before_model(client, org):
    app.dependency_overrides[get_db] = lambda: org.db
    try:
        persona = m.CustomerPersona(tenant_id=org.tenant, project_id=org.project_id,
            name="Customer", description="Description", difficulty=1)
        org.db.add(persona)
        org.db.flush()
        with patch("backend.services.practice_chat._call_customer_llm", return_value="Hello"):
            opened = await client.post("/api/v1/trainee/practice-chat/start", headers=org.minh_headers,
                json={"project_id": org.project_id, "persona_id": str(persona.id),
                      "mode": "solo", "session_date": "2026-10-03"})
        assert opened.status_code == 200, opened.text
        sid = opened.json()["session_id"]
        org.db.execute(delete(m.TeamProject).where(m.TeamProject.tenant_id == org.tenant,
            m.TeamProject.team_id == org.team.id, m.TeamProject.project_id == org.project_id))
        org.db.commit()
        with patch("backend.services.practice_chat.generate_customer_turn") as reply, \
             patch("backend.services.evaluation.classify_has_claim") as classifier, \
             patch("backend.services.scoring.generate_grade") as grade:
            turn = await client.post(f"/api/v1/trainee/practice-chat/{sid}/turn", headers=org.minh_headers,
                                     json={"sale_text": "Hello there", "expected_turn_no": 2})
            ended = await client.post(f"/api/v1/trainee/practice-chat/{sid}/end", headers=org.minh_headers, json={})
            assert turn.status_code == ended.status_code == 404
            reply.assert_not_called()
            classifier.assert_not_called()
            grade.assert_not_called()
    finally:
        app.dependency_overrides.clear()
