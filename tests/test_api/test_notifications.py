"""Real PostgreSQL checks for delivery, ownership, triggers and non-fatal failures."""

import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import event, select
from sqlalchemy.exc import IntegrityError

from backend.db import models as m
from backend.db.base import get_db
from backend.main import app
from backend.services import notifications, scoring
from backend.services.notifications import NotificationDispatcher as Dispatch
from tests.test_api.test_admin_users import _user
from tests.test_api.test_lead import AXES, _session, make_org
from tests.test_scoring import _completed, _payload, _turns

API = "/api/v1/notifications"


@pytest.fixture
def org(db):
    data = make_org(db)
    app.dependency_overrides[get_db] = lambda: db
    yield data
    app.dependency_overrides.clear()


def deliver(org, recipient=None, **kwargs):
    return Dispatch.create_notification(org.db, org.tenant, recipient or org.minh.id, "system_alert",
                                        "Thông báo", "Nội dung riêng", "/trainee", **kwargs)


@pytest.mark.asyncio
async def test_auth_and_every_role_can_only_access_own_inbox(client, org):
    assert (await client.get(API)).status_code == 401
    assert (await client.get(f"{API}/unread-count")).status_code == 401
    assert (await client.patch(f"{API}/{uuid4()}/read")).status_code == 401
    assert (await client.post(f"{API}/mark-all-read")).status_code == 401
    for role in ("admin", "company_admin", "lead", "trainee"):
        user, headers = _user(org.db, org.tenant, role, f"inbox-{role}")
        row = deliver(org, user.id)
        response = await client.get(API, headers=headers, params={"tenant_id": "OTHER", "user_id": str(org.minh.id)})
        assert response.status_code == 200
        assert [n["id"] for n in response.json()["items"]] == [str(row.id)]
        assert (await client.patch(f"{API}/{row.id}/read", headers=headers)).status_code == 204
        assert (await client.get(f"{API}/unread-count", headers=headers)).json() == {"unread_count": 0}


@pytest.mark.asyncio
async def test_paging_unread_ordering_and_idempotent_reads_are_scoped(client, org):
    rows = [deliver(org) for _ in range(4)]
    teammate = deliver(org, org.an.id)
    mentor = deliver(org, org.lead.id)
    org.db.execute(m.Notification.__table__.update().where(m.Notification.tenant_id == org.tenant)
                   .values(created_at=datetime(2026, 10, 13, tzinfo=UTC)))
    org.db.commit()
    ordered = sorted((str(row.id) for row in rows), reverse=True)
    first = (await client.get(API, headers=org.minh_headers, params={"limit": 2})).json()
    assert first["unread_count"] == 4 and first["has_more"]
    assert [n["id"] for n in first["items"]] == ordered[:2]
    second = (await client.get(API, headers=org.minh_headers, params={"limit": 2, "offset": 2})).json()
    assert [n["id"] for n in second["items"]] == ordered[2:] and not second["has_more"]
    own = org.db.get(m.Notification, rows[0].id)
    assert (await client.patch(f"{API}/{own.id}/read", headers=org.minh_headers)).status_code == 204
    org.db.refresh(own)
    read_at = own.read_at
    assert read_at and own.is_read
    assert (await client.patch(f"{API}/{own.id}/read", headers=org.minh_headers)).status_code == 204
    org.db.refresh(own)
    assert own.read_at == read_at
    unread = (await client.get(API, headers=org.minh_headers, params={"unread": "true"})).json()
    assert unread["unread_count"] == len(unread["items"]) == 3
    assert all(not n["is_read"] for n in unread["items"])
    for forbidden in (teammate.id, mentor.id, uuid4()):
        assert (await client.patch(f"{API}/{forbidden}/read", headers=org.minh_headers)).status_code == 404
    assert (await client.patch(f"{API}/{own.id}/read", headers=org.outsider_headers)).status_code == 404
    assert (await client.get(API, headers=org.outsider_headers)).json()["items"] == []
    assert (await client.post(f"{API}/mark-all-read", headers=org.minh_headers)).status_code == 204
    assert (await client.post(f"{API}/mark-all-read", headers=org.minh_headers)).status_code == 204
    assert (await client.get(f"{API}/unread-count", headers=org.minh_headers)).json() == {"unread_count": 0}
    assert notifications.unread_count(org.db, org.lead) == 1
    assert not org.db.get(m.Notification, teammate.id).is_read
    for params in ({"limit": 0}, {"limit": 101}, {"offset": -1}, {"unread": "invalid"}):
        assert (await client.get(API, headers=org.minh_headers, params=params)).status_code == 422
    assert (await client.patch(f"{API}/invalid/read", headers=org.minh_headers)).status_code == 422


@pytest.mark.parametrize("participant", ["recipient_id", "sender_id"])
def test_composite_foreign_keys_reject_cross_tenant_even_without_dispatcher(org, participant):
    other_tenant = f"other_{uuid4().hex}"
    org.db.add(m.Tenant(id=other_tenant, name="Other"))
    org.db.flush()
    foreign, _ = _user(org.db, other_tenant, "lead", "foreign")
    values = {"recipient_id": org.minh.id, "sender_id": org.lead.id, participant: foreign.id}
    with pytest.raises(IntegrityError), org.db.begin_nested():
        org.db.add(m.Notification(tenant_id=org.tenant, category="feedback", title="x", body="x", **values))
        org.db.flush()
    assert deliver(org) is not None


def test_dispatcher_defaults_and_failure_leave_caller_usable(org, caplog):
    org.db.commit()
    row = deliver(org, reference_type="assignment", reference_id="opaque-id")
    assert row.id and row.created_at and not row.is_read and row.read_at is None and row.sender_id is None
    assert row.reference_id == "opaque-id"
    assert Dispatch.create_notification(org.db, org.tenant, uuid4(), "feedback", "Title", "secret-body", None) is None
    assert "secret-body" not in caplog.text
    assert org.db.is_active and deliver(org) is not None


@pytest.mark.asyncio
async def test_all_business_triggers_and_scoring_retry(client, org, monkeypatch):
    r = await client.post("/api/v1/lead/assignments", headers=org.headers, json={
        "trainee_ids": [str(org.minh.id), str(org.an.id), str(org.minh.id)],
        "scenario_id": str(org.scenario.id), "reason": "Luyện xử lý phản đối", "target_sessions": 2,
        "due_on": (datetime.now(UTC) + timedelta(days=2)).date().isoformat()})
    assert r.status_code == 201 and r.json()["created"] == 2
    r = await client.post("/api/v1/lead/feedback", headers=org.headers,
                          json={"to_user": str(org.minh.id), "body": "Hãy hỏi thêm nhu cầu"})
    assert r.status_code == 201
    session = _session(org.db, org, org.minh, dict.fromkeys(AXES, 70))
    assert (await client.post(f"/api/v1/lead/sessions/{session.id}/review", headers=org.headers,
        json={"scores": {"close": 80}, "reason": "Có hẹn rõ", "feedback": "Tiếp tục phát huy"})).status_code == 204
    assert (await client.post(f"/api/v1/trainee/sessions/{session.id}/appeal", headers=org.minh_headers,
                             json={"note": "Nhờ xem lại điểm"})).status_code == 204
    mentor = (await client.get(API, headers=org.headers)).json()["items"]
    assert len(mentor) == 1 and mentor[0]["category"] == "review" and mentor[0]["sender_id"] == str(org.minh.id)
    assert (await client.get(API, headers=org.lead2_headers)).json()["items"] == []
    assert (await client.post(f"/api/v1/trainee/sessions/{session.id}/appeal", headers=org.minh_headers,
                             json={"note": "Lặp lại yêu cầu xem điểm"})).status_code == 409
    completed = _completed(org.db, org)
    monkeypatch.setattr(scoring, "generate_grade", lambda *a: scoring.validate_grade(json.dumps(_payload()), _turns()))
    assert scoring.score_session(org.db, org.tenant, completed.id).scoring_status == "scored"
    assert scoring.score_session(org.db, org.tenant, completed.id).scoring_status == "scored"
    inbox = (await client.get(API, headers=org.minh_headers)).json()["items"]
    assert sorted(n["category"] for n in inbox) == ["assignment", "feedback", "feedback", "review", "scoring"]
    assert all(n["tenant_id"] == org.tenant and n["recipient_id"] == str(org.minh.id) for n in inbox)
    assert next(n for n in inbox if n["category"] == "scoring")["action_url"] == f"/trainee/bao-cao?session={completed.id}"


def test_appeal_fallback_excludes_inactive_and_foreign_leads(org):
    org.lead2.is_active = False
    org.minh.team_id = None
    org.db.commit()
    Dispatch.notify_appeal(org.db, org.tenant, org.minh.id, None, 123, "Xem lại")
    recipients = list(org.db.scalars(select(m.Notification.recipient_id).where(m.Notification.tenant_id == org.tenant)))
    assert recipients == [org.lead.id]


@pytest.mark.parametrize("failure", [True, False])
def test_failed_or_skipped_scoring_does_not_send_success(org, monkeypatch, failure):
    session = _completed(org.db, org)

    def failed_grade(*args):
        raise ValueError("grader unavailable")

    monkeypatch.setattr(scoring, "generate_grade", failed_grade)
    if not failure:
        session.status = "abandoned"
        org.db.commit()
    result = scoring.score_session(org.db, org.tenant, session.id)
    assert result.scoring_status == ("error" if failure else "skipped")
    assert notifications.unread_count(org.db, org.minh) == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ["assignment", "feedback", "override", "appeal", "scoring"])
async def test_notification_insert_failure_cannot_fail_business(client, org, monkeypatch, operation):
    session = _session(org.db, org, org.minh, dict.fromkeys(AXES, 70))
    org.db.commit()

    def fail(connection, cursor, statement, parameters, context, executemany):
        if statement.startswith("INSERT INTO notifications"):
            raise RuntimeError("notification unavailable")

    bind = org.db.get_bind()
    event.listen(bind, "before_cursor_execute", fail)
    try:
        if operation == "assignment":
            response = await client.post("/api/v1/lead/assignments", headers=org.headers, json={
                "trainee_ids": [str(org.minh.id)], "scenario_id": str(org.scenario.id), "reason": "Luyện thêm",
                "target_sessions": 1, "due_on": (datetime.now(UTC) + timedelta(days=1)).date().isoformat()})
            assert response.status_code == 201
            assert org.db.scalar(select(m.Assignment.id).where(m.Assignment.tenant_id == org.tenant))
        elif operation == "feedback":
            response = await client.post("/api/v1/lead/feedback", headers=org.headers,
                                         json={"to_user": str(org.minh.id), "body": "Góp ý vẫn lưu"})
            assert response.status_code == 201 and org.db.get(m.Feedback, response.json()["id"])
        elif operation == "override":
            response = await client.post(f"/api/v1/lead/sessions/{session.id}/review", headers=org.headers,
                json={"scores": {"close": 90}, "reason": "Lý do", "feedback": "Góp ý"})
            assert response.status_code == 204
            assert org.db.scalar(select(m.ScoreOverride.new_score).where(m.ScoreOverride.session_id == session.id)) == 90
        elif operation == "appeal":
            response = await client.post(f"/api/v1/trainee/sessions/{session.id}/appeal", headers=org.minh_headers,
                                         json={"note": "Khiếu nại vẫn lưu"})
            assert response.status_code == 204
            assert org.db.scalar(select(m.ReviewItem.reason).where(m.ReviewItem.session_id == session.id)) == "appeal"
        else:
            completed = _completed(org.db, org)
            monkeypatch.setattr(scoring, "generate_grade", lambda *a: scoring.validate_grade(json.dumps(_payload()), _turns()))
            assert scoring.score_session(org.db, org.tenant, completed.id).scoring_status == "scored"
            assert org.db.get(m.SessionScore, completed.id)
        assert org.db.is_active
        assert notifications.unread_count(org.db, org.minh) == 0
    finally:
        event.remove(bind, "before_cursor_execute", fail)
