from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from backend.db import models as m
from backend.db.base import get_db
from backend.db.demo_practice import _seed_scenarios
from backend.main import app
from tests.test_api.test_admin_users import _user

API = "/api/v1/lead"
AXES = ("need", "objection", "close", "attitude")
WEIGHTS = {"need": 30, "objection": 30, "close": 25, "attitude": 15}


def _session(db, org, trainee, axes, *, days_ago=1, final=False, info_errors=0):
    """Một phiên đã chấm của `trainee`; điểm tổng theo trọng số."""
    started = datetime.now(UTC) - timedelta(days=days_ago)
    session = m.PracticeSession(
        tenant_id=org.tenant, trainee_id=trainee.id, scenario_version_id=org.version.id, persona={"name": "Khách"},
        channel="chat", status="completed", started_at=started, ended_at=started + timedelta(minutes=6),
    )
    db.add(session)
    db.flush()
    for n, (speaker, text) in enumerate([("customer", "Giá bao nhiêu em?"), ("sale", "Dạ 3 tỷ anh ạ.")], 1):
        db.add(m.SessionTurn(tenant_id=org.tenant, session_id=session.id, turn_no=n, speaker=speaker, text=text))
    db.flush()
    total = round(sum(axes[k] * WEIGHTS[k] for k in AXES) / 100)
    db.add(m.SessionScore(
        tenant_id=org.tenant, session_id=session.id, rubric_id=org.rubric.id, total_machine=total,
        total_final=total if final else None, confidence="high", info_errors=info_errors,
        status="final" if final else "provisional", finalized_at=started + timedelta(days=1) if final else None,
    ))
    db.flush()
    for k in AXES:
        db.add(m.SessionAxisScore(tenant_id=org.tenant, session_id=session.id, rubric_id=org.rubric.id, axis_key=k,
                                  machine_score=axes[k], final_score=axes[k] if final else None))
    for _ in range(info_errors):
        db.add(m.FactCheck(tenant_id=org.tenant, session_id=session.id, turn_no=2, claim="Giá 3 tỷ",
                           verdict="NOT_FOUND", project_id=org.project_id, explanation="Không thấy trong tài liệu."))
    db.flush()
    return session


def make_org(db):
    """Tenant có 2 nhóm: lead Lan kèm Minh + An, lead Dũng kèm Bình. Tenant khác có một lead."""
    tenant, other = f"t_{uuid4().hex[:10]}", f"o_{uuid4().hex[:10]}"
    db.add_all([m.Tenant(id=tenant, name=tenant), m.Tenant(id=other, name=other)])
    db.flush()
    lead, lead_headers = _user(db, tenant, "lead", "lan")
    lead2, lead2_headers = _user(db, tenant, "lead", "dung")
    minh, minh_headers = _user(db, tenant, "trainee", "minh")
    an, _ = _user(db, tenant, "trainee", "an")
    binh, _ = _user(db, tenant, "trainee", "binh")
    _, outsider_headers = _user(db, other, "lead", "ngoai")
    team = m.Team(tenant_id=tenant, name="Nhóm Lan", lead_id=lead.id)
    team2 = m.Team(tenant_id=tenant, name="Nhóm Dũng", lead_id=lead2.id)
    db.add_all([team, team2])
    db.flush()
    minh.team_id = an.team_id = team.id
    binh.team_id = team2.id
    project_id = "SUNRISE_RESIDENCE"
    db.add(m.Project(tenant_id=tenant, id=project_id, name="Sunrise Residence", status="selling"))
    rubric = m.RubricVersion(tenant_id=tenant, version=1, pass_mark=65, is_active=True)
    db.add(rubric)
    db.flush()
    db.add_all(m.RubricAxis(tenant_id=tenant, rubric_id=rubric.id, axis_key=k, label=k, weight=w, description=k)
               for k, w in WEIGHTS.items())
    db.flush()
    db.add_all([m.TeamProject(tenant_id=tenant, team_id=team.id, project_id=project_id),
                m.TeamProject(tenant_id=tenant, team_id=team2.id, project_id=project_id)])
    db.flush()
    scenario, version = _seed_scenarios(db, tenant, lead)[project_id]
    return SimpleNamespace(
        db=db, tenant=tenant, lead=lead, headers=lead_headers, lead2=lead2, lead2_headers=lead2_headers,
        minh=minh, minh_headers=minh_headers, an=an, binh=binh, outsider_headers=outsider_headers,
        team=team, project_id=project_id, rubric=rubric, scenario=scenario, version=version,
    )


@pytest.fixture
def org(db):
    data = make_org(db)
    app.dependency_overrides[get_db] = lambda: db
    yield data
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_only_lead_can_use_lead_api(client, org):
    assert (await client.get(f"{API}/team")).status_code == 401
    assert (await client.get(f"{API}/team", headers=org.minh_headers)).status_code == 403


@pytest.mark.asyncio
async def test_team_shows_only_own_members_with_scores(client, org):
    for days in (1, 2, 3):
        _session(org.db, org, org.minh, {"need": 70, "objection": 50, "close": 40, "attitude": 80}, days_ago=days,
                 info_errors=1)
    _session(org.db, org, org.an, {"need": 85, "objection": 80, "close": 75, "attitude": 90}, days_ago=10, final=True)
    _session(org.db, org, org.binh, {"need": 60, "objection": 60, "close": 60, "attitude": 60})

    body = (await client.get(f"{API}/team", headers=org.headers)).json()
    assert body["pass_mark"] == 65 and body["team_names"] == ["Nhóm Lan"]
    assert body["selling_projects"] == [{"id": "SUNRISE_RESIDENCE", "name": "Sunrise Residence"}]
    members = {mm["email"]: mm for mm in body["members"]}
    assert set(members) == {org.minh.email, org.an.email}  # Bình thuộc nhóm khác

    minh = members[org.minh.email]
    assert minh["total_sessions"] == 3 and minh["sessions_week"] == 3 and minh["info_errors"] == 3
    assert minh["axes"] == {"need": 70, "objection": 50, "close": 40, "attitude": 80}
    assert minh["status"] == "risk"  # nói sai 3 lần trong 30 ngày
    an = members[org.an.email]
    assert an["score"] == 82 and an["status"] == "idle"  # phiên gần nhất 10 ngày trước

    assert [mm["email"] for mm in (await client.get(f"{API}/team", headers=org.lead2_headers)).json()["members"]] \
        == [org.binh.email]
    assert (await client.get(f"{API}/team", headers=org.outsider_headers)).json()["members"] == []


def _enqueue(db, org, session, reason="borderline", *, days_ago=1, note=None):
    enq = datetime.now(UTC) - timedelta(days=days_ago)
    item = m.ReviewItem(tenant_id=org.tenant, session_id=session.id, reason=reason, note=note,
                        enqueued_at=enq, due_at=enq + timedelta(days=7))
    db.add(item)
    db.flush()
    return item


def test_overdue_items_auto_finalize_machine_score_except_appeals(org):
    from backend.services.lead import auto_finalize_overdue

    axes = {"need": 70, "objection": 60, "close": 55, "attitude": 75}
    late, appeal, fresh = (_session(org.db, org, u, axes) for u in (org.minh, org.an, org.binh))
    i_late = _enqueue(org.db, org, late, days_ago=8)  # hạn 7 ngày → quá hạn 1 ngày
    i_appeal = _enqueue(org.db, org, appeal, "appeal", days_ago=9)
    i_fresh = _enqueue(org.db, org, fresh, days_ago=1)

    assert auto_finalize_overdue(org.db) >= 1  # DB dùng chung có thể có mục quá hạn của tenant khác
    for row in (i_late, i_appeal, i_fresh):
        org.db.refresh(row)
    score = org.db.get(m.SessionScore, late.id)
    org.db.refresh(score)
    assert (score.status, score.total_final, score.finalized_by) == ("final", score.total_machine, None)
    assert i_late.resolved_at is not None and i_late.resolved_by is None
    assert all(a.final_score == a.machine_score for a in org.db.scalars(
        select(m.SessionAxisScore).where(m.SessionAxisScore.session_id == late.id)))
    # Khiếu nại quá hạn vẫn chờ người; mục chưa tới hạn giữ nguyên.
    assert i_appeal.resolved_at is None and org.db.get(m.SessionScore, appeal.id).status == "provisional"
    assert i_fresh.resolved_at is None and org.db.get(m.SessionScore, fresh.id).status == "provisional"
    audit = org.db.scalars(select(m.AuditEntry).where(m.AuditEntry.tenant_id == org.tenant)).all()
    assert [(a.kind, a.actor_id, a.target_id, a.data["auto"]) for a in audit] == [("score", None, str(late.id), True)]
    # Chạy lại không chốt/ghi audit lặp.
    auto_finalize_overdue(org.db)
    assert len(org.db.scalars(select(m.AuditEntry).where(m.AuditEntry.tenant_id == org.tenant)).all()) == 1


@pytest.mark.asyncio
async def test_queue_lists_team_items_and_approve_finalizes(client, org):
    axes = {"need": 70, "objection": 60, "close": 55, "attitude": 75}
    s1 = _session(org.db, org, org.minh, axes)
    s2 = _session(org.db, org, org.an, axes)
    s3 = _session(org.db, org, org.binh, axes)  # nhóm khác
    i1 = _enqueue(org.db, org, s1)
    i2 = _enqueue(org.db, org, s2, "appeal", days_ago=9, note="Em dẫn đúng chính sách")
    i3 = _enqueue(org.db, org, s3)

    body = (await client.get(f"{API}/queue", headers=org.headers)).json()
    assert [i["id"] for i in body["items"]] == [i2.id, i1.id]  # quá hạn lên đầu
    first = body["items"][0]
    assert first["overdue"] and first["reason"] == "appeal" and first["note"] == "Em dẫn đúng chính sách"
    assert first["axes"] == axes and first["scenario_name"] == org.scenario.name and body["sessions_week"] == 2  # Bình (nhóm khác) không tính

    # Không duyệt được mục của nhóm khác (kể cả lẫn trong danh sách).
    assert (await client.post(f"{API}/queue/approve", json={"ids": [i1.id, i3.id]},
                              headers=org.headers)).status_code == 404
    assert (await client.post(f"{API}/queue/approve", json={"ids": [i1.id, i2.id]},
                              headers=org.headers)).json() == {"approved": 2}

    score = org.db.get(m.SessionScore, s1.id)
    org.db.refresh(score)
    assert (score.status, score.total_final, score.finalized_by) == ("final", score.total_machine, org.lead.id)
    assert all(a.final_score == a.machine_score for a in org.db.scalars(
        select(m.SessionAxisScore).where(m.SessionAxisScore.session_id == s1.id)))
    after = (await client.get(f"{API}/queue", headers=org.headers)).json()
    assert after["items"] == [] and after["reviewed_week"] == 2
    kinds = sorted(e.kind for e in org.db.scalars(select(m.AuditEntry).where(m.AuditEntry.tenant_id == org.tenant)))
    assert kinds == ["appeal", "score"]


@pytest.mark.asyncio
async def test_session_detail_and_scope(client, org):
    s = _session(org.db, org, org.minh, {"need": 70, "objection": 60, "close": 55, "attitude": 75})
    org.db.add(m.ScoreEvidence(tenant_id=org.tenant, session_id=s.id, turn_no=2, axis_key="close", verdict="bad",
                               note="Chưa chốt bước tiếp theo"))
    _enqueue(org.db, org, s, "appeal", note="Xin chấm lại")
    other = _session(org.db, org, org.binh, {"need": 60, "objection": 60, "close": 60, "attitude": 60})

    detail = (await client.get(f"{API}/sessions/{s.id}", headers=org.headers)).json()
    assert detail["trainee_name"] == org.minh.full_name and detail["scenario_name"] == org.scenario.name
    assert [t["speaker"] for t in detail["turns"]] == ["customer", "sale"]
    assert [t["score"] for t in detail["turns"]] == [None, None]  # chưa chấm theo lượt
    assert detail["turns"][1]["evidence"] == [{"axis_key": "close", "verdict": "bad", "note": "Chưa chốt bước tiếp theo"}]
    assert detail["review"]["reason"] == "appeal" and detail["score"]["status"] == "provisional"
    assert {a["axis_key"]: (a["weight"], a["bad"]) for a in detail["axes"]}["close"] == (25, 1)

    assert (await client.get(f"{API}/sessions/{other.id}", headers=org.headers)).status_code == 404
    listed = (await client.get(f"{API}/sessions", headers=org.headers)).json()
    assert [r["id"] for r in listed] == [s.id]


@pytest.mark.asyncio
async def test_review_overrides_axis_with_reason_and_feedback(client, org):
    axes = {"need": 70, "objection": 60, "close": 50, "attitude": 80}
    s = _session(org.db, org, org.minh, axes, info_errors=1)
    score = org.db.get(m.SessionScore, s.id)
    score.total_machine -= 15  # máy đã trừ 15 điểm vì nói sai thông tin
    org.db.flush()
    _enqueue(org.db, org, s, "appeal")
    url = f"{API}/sessions/{s.id}/review"

    no_reason = await client.post(url, json={"scores": {"close": 70}}, headers=org.headers)
    assert no_reason.status_code == 422 and "lý do" in no_reason.json()["detail"]
    assert (await client.post(url, json={"scores": {"close": 101}, "reason": "x"}, headers=org.headers)).status_code == 422
    assert (await client.post(url, json={"scores": {"close": 70}, "reason": "Đã chốt lịch xem nhà"},
                              headers=org.lead2_headers)).status_code == 404  # lead nhóm khác

    ok = await client.post(url, json={"scores": {"close": 70, "need": 70}, "reason": "Đã chốt lịch xem nhà",
                                      "feedback": "Chốt tốt, nhớ dẫn tài liệu khi nói giá."}, headers=org.headers)
    assert ok.status_code == 204
    org.db.expire_all()
    score = org.db.get(m.SessionScore, s.id)
    # 70*.3 + 60*.3 + 70*.25 + 80*.15 = 68.5 → 68 (làm tròn) rồi giữ phần trừ 15 của máy.
    assert (score.status, score.total_final, score.finalized_by) == ("final", round(68.5 - 15), org.lead.id)
    overrides = org.db.scalars(select(m.ScoreOverride).where(m.ScoreOverride.session_id == s.id)).all()
    assert [(o.axis_key, o.old_score, o.new_score) for o in overrides] == [("close", 50, 70)]  # need không đổi
    feedback = org.db.scalar(select(m.Feedback).where(m.Feedback.session_id == s.id))
    assert feedback.to_user == org.minh.id and feedback.override_id == overrides[0].id
    assert org.db.scalar(select(m.ReviewItem).where(m.ReviewItem.session_id == s.id)).resolved_by == org.lead.id
    entry = org.db.scalar(select(m.AuditEntry).where(m.AuditEntry.tenant_id == org.tenant))
    assert entry.kind == "appeal" and "close 50 → 70" in entry.detail

    detail = (await client.get(f"{API}/sessions/{s.id}", headers=org.headers)).json()
    assert detail["review"] is None and detail["overrides"][0]["by_name"] == org.lead.full_name


@pytest.mark.asyncio
async def test_feedback_history_stats_and_send(client, org):
    s = _session(org.db, org, org.minh, {"need": 70, "objection": 60, "close": 50, "attitude": 80})
    await client.post(f"{API}/sessions/{s.id}/review", headers=org.headers,
                      json={"scores": {"close": 65}, "reason": "Đã hẹn gọi lại", "feedback": "Hẹn rõ ngày giờ nhé."})
    other_s = _session(org.db, org, org.an, {"need": 80, "objection": 80, "close": 80, "attitude": 80})
    await client.post(f"{API}/sessions/{other_s.id}/review", json={}, headers=org.headers)

    url = f"{API}/feedback"
    assert (await client.post(url, json={"to_user": str(org.an.id), "body": "  Luyện thêm phản đối giá nhé.  "},
                              headers=org.headers)).status_code == 201
    assert (await client.post(url, json={"to_user": str(org.binh.id), "body": "x"},
                              headers=org.headers)).status_code == 404  # không thuộc nhóm
    mismatch = await client.post(url, json={"to_user": str(org.an.id), "session_id": s.id, "body": "x"},
                                 headers=org.headers)
    assert mismatch.status_code == 422  # phiên của Minh, không phải của An
    assert (await client.post(url, json={"to_user": str(org.an.id), "body": "   "}, headers=org.headers)).status_code == 422

    body = (await client.get(url, headers=org.headers)).json()
    assert (body["feedback_30d"], body["overrides_30d"], body["unread"], body["reviewed_30d"]) == (2, 1, 2, 2)
    assert body["override_rate"] == 50  # 1 trong 2 phiên đã chốt có sửa điểm
    newest, first = body["entries"]
    assert newest["to_name"] == org.an.full_name and newest["body"] == "Luyện thêm phản đối giá nhé."
    assert first["override"] == {"axis_key": "close", "axis_label": "close", "old_score": 50, "new_score": 65, "reason": "Đã hẹn gọi lại"}
    assert (await client.get(url, headers=org.lead2_headers)).json()["entries"] == []


@pytest.mark.asyncio
async def test_assignments_create_progress_remind_close(client, org):
    url = f"{API}/assignments"
    due = (datetime.now(UTC) + timedelta(days=5)).date().isoformat()
    body = {"trainee_ids": [str(org.minh.id), str(org.an.id)], "scenario_id": str(org.scenario.id),
            "reason": "Trục chốt dưới ngưỡng", "target_sessions": 2, "due_on": due}

    overview = (await client.get(url, headers=org.headers)).json()
    assert [s["name"] for s in overview["scenarios"]] == [org.scenario.name] and overview["assignments"] == []

    assert (await client.post(url, json={**body, "trainee_ids": [str(org.binh.id)]},
                              headers=org.headers)).status_code == 404  # không thuộc nhóm
    past = (datetime.now(UTC) - timedelta(days=1)).date().isoformat()
    assert (await client.post(url, json={**body, "due_on": past}, headers=org.headers)).status_code == 422
    assert (await client.post(url, json={**body, "scenario_id": str(uuid4())}, headers=org.headers)).status_code == 422
    assert (await client.post(url, json=body, headers=org.headers)).json() == {"created": 2}

    rows = (await client.get(url, headers=org.headers)).json()["assignments"]
    minh = next(r for r in rows if r["trainee_id"] == str(org.minh.id))
    # Một phiên hoàn thành gắn với bài được tính vào tiến độ.
    s = _session(org.db, org, org.minh, {"need": 70, "objection": 70, "close": 70, "attitude": 70})
    s.assignment_id = minh["id"]
    org.db.flush()
    rows = (await client.get(url, headers=org.headers)).json()["assignments"]
    assert next(r for r in rows if r["id"] == minh["id"])["done_sessions"] == 1

    assert (await client.post(f"{url}/{minh['id']}/remind", headers=org.headers)).status_code == 204
    reminder = org.db.scalar(select(m.Feedback).where(m.Feedback.to_user == org.minh.id))
    assert "còn 1/2 phiên" in reminder.body and org.scenario.name in reminder.body
    assert (await client.post(f"{url}/{minh['id']}/remind", headers=org.lead2_headers)).status_code == 404
    assert (await client.post(f"{url}/{minh['id']}/close", headers=org.headers)).status_code == 204
    closed = next(r for r in (await client.get(url, headers=org.headers)).json()["assignments"] if r["id"] == minh["id"])
    assert closed["closed_at"] is not None
    assert (await client.post(f"{url}/{minh['id']}/remind", headers=org.headers)).status_code == 422


@pytest.mark.asyncio
async def test_certification_criteria_grant_and_revoke(client, org):
    url = f"{API}/certifications"
    good = {"need": 80, "objection": 80, "close": 80, "attitude": 80}
    for days in (1, 2, 3):
        _session(org.db, org, org.minh, good, days_ago=days, final=(days == 3))
    org.db.add(m.Document(tenant_id=org.tenant, project_id=org.project_id, id="bang-hang", title="Bảng hàng",
                          version="1", effective_from=datetime(2026, 1, 1).date(),
                          effective_to=datetime(2026, 12, 31).date(), source_path="bh.md", must_read=True))
    org.db.flush()

    def status(body, user):
        member = next(mm for mm in body["members"] if mm["id"] == str(user.id))
        return member["projects"][0]

    minh = status((await client.get(url, headers=org.headers)).json(), org.minh)
    assert (minh["sessions_counted"], minh["avg_score"], minh["score_ok"], minh["reviewed"]) == (3, 80, True, False)
    assert (minh["docs_read"], minh["docs_required"], minh["eligible"]) == (0, 1, False)
    body = {"user_id": str(org.minh.id), "project_id": org.project_id}
    refused = await client.post(url, json=body, headers=org.headers)
    assert refused.status_code == 422 and "đọc đủ tài liệu" in refused.json()["detail"]

    # Đủ điều kiện: một phiên được người duyệt + đã đọc tài liệu bắt buộc.
    org.db.get(m.SessionScore, org.db.scalars(select(m.PracticeSession.id).where(
        m.PracticeSession.trainee_id == org.minh.id)).first()).finalized_by = org.lead.id
    org.db.add(m.DocumentRead(tenant_id=org.tenant, user_id=org.minh.id, project_id=org.project_id,
                              document_id="bang-hang", read_version="1"))
    org.db.flush()
    assert status((await client.get(url, headers=org.headers)).json(), org.minh)["eligible"] is True
    assert (await client.post(url, json=body, headers=org.lead2_headers)).status_code == 404
    assert (await client.post(url, json=body, headers=org.headers)).status_code == 204
    granted = status((await client.get(url, headers=org.headers)).json(), org.minh)
    assert granted["certified"] and granted["certified_by_name"] == org.lead.full_name

    revoke = f"{url}/{org.minh.id}/{org.project_id}"
    assert (await client.delete(revoke, headers=org.headers)).status_code == 204
    assert status((await client.get(url, headers=org.headers)).json(), org.minh)["certified"] is False
    assert (await client.delete(revoke, headers=org.headers)).status_code == 404
    assert (await client.post(url, json=body, headers=org.headers)).status_code == 204  # cấp lại sau thu hồi
    details = org.db.scalars(select(m.AuditEntry.detail).where(
        m.AuditEntry.tenant_id == org.tenant, m.AuditEntry.target_type == "certification")).all()
    assert len(details) == 3 and details[1].startswith("Thu hồi")


@pytest.mark.asyncio
async def test_session_detail_returns_turn_scores(client, org):
    s = _session(org.db, org, org.minh, {"need": 70, "objection": 60, "close": 55, "attitude": 75})
    org.db.get(m.SessionTurn, (s.id, 2)).score = 25
    org.db.flush()
    turns = (await client.get(f"{API}/sessions/{s.id}", headers=org.headers)).json()["turns"]
    assert [(t["speaker"], t["score"]) for t in turns] == [("customer", None), ("sale", 25)]
    bad = org.db.get(m.SessionTurn, (s.id, 2))
    bad.score = 101
    with pytest.raises(IntegrityError):
        org.db.flush()  # CHECK session_turns_score_check


def _scenario(db, org, *, team=None, by=None, name="Kịch bản nhóm"):
    s = m.Scenario(tenant_id=org.tenant, project_id=org.project_id, team_id=team.id if team else None, name=name,
                   created_by=(by or org.lead).id)
    db.add(s)
    db.flush()
    return s


@pytest.mark.asyncio
async def test_scenarios_lists_shared_and_own_team_only(client, org):
    _session(org.db, org, org.minh, {"need": 70, "objection": 60, "close": 55, "attitude": 75})
    _session(org.db, org, org.binh, {"need": 70, "objection": 60, "close": 55, "attitude": 75})
    mine = _scenario(org.db, org, team=org.team, name="Của nhóm Lan")
    other_team = org.db.scalar(select(m.Team).where(m.Team.lead_id == org.lead2.id))
    _scenario(org.db, org, team=other_team, by=org.lead2, name="Của nhóm Dũng")
    shared_by_other = _scenario(org.db, org, by=org.lead2, name="Dùng chung của Dũng")

    body = (await client.get(f"{API}/scenarios", headers=org.headers)).json()
    assert body["teams"] == [{"id": str(org.team.id), "name": "Nhóm Lan"}]
    rows = {r["name"]: r for r in body["scenarios"]}
    assert set(rows) == {org.scenario.name, "Của nhóm Lan", "Dùng chung của Dũng"}
    seeded = rows[org.scenario.name]
    assert seeded["live_version"] == 1 and seeded["latest_status"] == "approved"
    assert seeded["team_sessions"] == 1  # phiên của Bình (nhóm khác) không tính
    assert rows["Của nhóm Lan"]["team_name"] == "Nhóm Lan" and rows["Của nhóm Lan"]["versions"] == 0
    assert rows["Của nhóm Lan"]["editable"] and not rows["Dùng chung của Dũng"]["editable"]

    assert (await client.patch(f"{API}/scenarios/{shared_by_other.id}", json={"name": "X"},
                               headers=org.headers)).status_code == 403
    assert (await client.get(f"{API}/scenarios", headers=org.outsider_headers)).json()["scenarios"] == []
    assert (await client.patch(f"{API}/scenarios/{mine.id}", json={"name": "X"},
                               headers=org.outsider_headers)).status_code == 404


@pytest.mark.asyncio
async def test_update_scenario_renames_and_changes_scope_with_audit(client, org):
    s = _scenario(org.db, org, team=org.team)
    url = f"{API}/scenarios/{s.id}"
    assert (await client.patch(url, json={"name": "  Khách hỏi tiến độ  ", "team_id": None},
                               headers=org.headers)).status_code == 204
    org.db.refresh(s)
    assert s.name == "Khách hỏi tiến độ" and s.team_id is None  # tự tạo nên vẫn sửa được khi đã dùng chung
    assert (await client.patch(url, json={"team_id": str(org.team.id)}, headers=org.headers)).status_code == 204
    org.db.refresh(s)
    assert s.team_id == org.team.id

    other_team = org.db.scalar(select(m.Team).where(m.Team.lead_id == org.lead2.id))
    assert (await client.patch(url, json={"team_id": str(other_team.id)}, headers=org.headers)).status_code == 422
    assert (await client.patch(url, json={"name": " "}, headers=org.headers)).status_code == 422
    assert (await client.patch(url, json={"role": "x"}, headers=org.headers)).status_code == 422
    audits = org.db.scalars(select(m.AuditEntry.detail).where(
        m.AuditEntry.tenant_id == org.tenant, m.AuditEntry.target_id == str(s.id))).all()
    assert len(audits) == 2 and "dùng chung" in audits[0]


@pytest.mark.asyncio
async def test_archive_scenario_blocks_open_assignments_and_hides_from_assign(client, org):
    url = f"{API}/scenarios/{org.scenario.id}"
    assignment = m.Assignment(tenant_id=org.tenant, trainee_id=org.minh.id, scenario_id=org.scenario.id,
                              assigned_by=org.lead.id, reason="Yếu chốt", target_sessions=2,
                              due_on=datetime.now(UTC).date())
    org.db.add(assignment)
    org.db.flush()
    assert (await client.post(f"{url}/archive", headers=org.headers)).status_code == 422

    assignment.closed_at = datetime.now(UTC)
    org.db.flush()
    assert (await client.post(f"{url}/archive", headers=org.headers)).status_code == 204
    body = (await client.get(f"{API}/scenarios", headers=org.headers)).json()
    assert body["scenarios"][-1]["archived_at"] is not None  # đã lưu trữ xếp cuối
    assert (await client.get(f"{API}/assignments", headers=org.headers)).json()["scenarios"] == []

    assert (await client.post(f"{url}/restore", headers=org.headers)).status_code == 204
    org.db.refresh(org.scenario)
    assert org.scenario.archived_at is None


@pytest.mark.asyncio
async def test_scenario_open_assignments_count_every_team(client, org):
    org.db.add(m.Assignment(tenant_id=org.tenant, trainee_id=org.binh.id, scenario_id=org.scenario.id,
                            assigned_by=org.lead2.id, reason="Nhóm Dũng giao", target_sessions=1,
                            due_on=datetime.now(UTC).date()))
    org.db.flush()
    row = (await client.get(f"{API}/scenarios", headers=org.headers)).json()["scenarios"][0]
    assert row["open_assignments"] == 1  # bài của nhóm khác vẫn chặn lưu trữ kịch bản dùng chung
    assert (await client.post(f"{API}/scenarios/{org.scenario.id}/archive", headers=org.headers)).status_code == 422


@pytest.mark.asyncio
async def test_candidates_lists_unassigned_trainees_and_approve_joins_team(client, org):
    new, new_headers = _user(org.db, org.tenant, "trainee", "moi")
    locked, _ = _user(org.db, org.tenant, "trainee", "khoa")
    locked.is_active = False
    _user(org.db, org.tenant, "lead", "lead_khac")  # lead chưa có nhóm không phải ứng viên
    org.db.flush()

    body = (await client.get(f"{API}/candidates", headers=org.headers)).json()
    assert body["teams"] == [{"id": str(org.team.id), "name": "Nhóm Lan"}]
    assert [c["email"] for c in body["candidates"]] == [new.email]
    assert (await client.get(f"{API}/candidates", headers=org.outsider_headers)).json()["candidates"] == []
    assert (await client.get(f"{API}/candidates", headers=new_headers)).status_code == 403

    url = f"{API}/candidates/{new.id}/approve"
    other_team = org.db.scalar(select(m.Team).where(m.Team.lead_id == org.lead2.id))
    assert (await client.post(url, json={"team_id": str(other_team.id)}, headers=org.headers)).status_code == 422
    future = (datetime.now(UTC) + timedelta(days=3)).date().isoformat()
    assert (await client.post(url, json={"team_id": str(org.team.id), "hired_on": future},
                              headers=org.headers)).status_code == 422
    assert (await client.post(f"{API}/candidates/{locked.id}/approve", json={"team_id": str(org.team.id)},
                              headers=org.headers)).status_code == 404

    hired = (datetime.now(UTC) - timedelta(days=5)).date()
    assert (await client.post(url, json={"team_id": str(org.team.id), "hired_on": hired.isoformat()},
                              headers=org.headers)).status_code == 204
    org.db.refresh(new)
    assert new.team_id == org.team.id and new.hired_on == hired
    assert new.email in {mm["email"] for mm in (await client.get(f"{API}/team", headers=org.headers)).json()["members"]}
    assert (await client.post(url, json={"team_id": str(org.team.id)}, headers=org.lead2_headers)).status_code == 422
    assert (await client.post(url, json={"team_id": str(other_team.id)}, headers=org.lead2_headers)).status_code == 404
    audit = org.db.scalar(select(m.AuditEntry).where(m.AuditEntry.tenant_id == org.tenant,
                                                     m.AuditEntry.target_id == str(new.id)))
    assert audit.actor_id == org.lead.id and "Nhóm Lan" in audit.detail
