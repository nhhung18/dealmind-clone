"""The shared project page returns the same project with different authorized result scopes."""

from datetime import UTC, datetime, timedelta

import pytest

from backend.db import models as m
from backend.db.base import get_db
from backend.main import app
from backend.services import auth
from tests.test_api.test_admin_users import _user
from tests.test_api.test_lead import _enqueue, _session, make_org


@pytest.fixture
def org(db):
    data = make_org(db)
    app.dependency_overrides[get_db] = lambda: db
    yield data
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_project_context_is_tenant_bound_and_assignment_required(client, org):
    db = org.db
    other = org.outsider_headers
    # Existing second company uses the same project code; IDs alone are never authorization.
    outsider = auth.user_for_token(db, org.outsider_headers["Authorization"].split()[1])
    db.add(m.Project(tenant_id=outsider.tenant_id, id=org.project_id, name="Other company project"))
    db.add(m.Project(tenant_id=org.tenant, id="UNASSIGNED", name="Unassigned project"))
    db.flush()
    base = "/api/v1/projects"
    assert (await client.get(base)).status_code == 401
    lead_projects = (await client.get(base, headers=org.headers)).json()
    assert [p["id"] for p in lead_projects] == [org.project_id]
    assert (await client.get(f"{base}/UNASSIGNED/overview", headers=org.headers)).status_code == 404
    assert (await client.get(f"{base}/{org.project_id}/overview", headers=other)).status_code == 404
    # Header công ty từ request bị bỏ qua: vẫn là dự án của công ty người đăng nhập.
    forged = {**org.headers, "X-Tenant-ID": outsider.tenant_id}
    response = await client.get(f"{base}/{org.project_id}/overview", headers=forged)
    assert response.status_code == 200 and response.json()["name"] == "Sunrise Residence"
    # Quản trị hệ thống không xem dữ liệu nội bộ công ty, kể cả khi chỉ định công ty.
    _, admin_headers = _user(db, org.tenant, "admin", "sys")
    for headers in (admin_headers, {**admin_headers, "X-Tenant-ID": outsider.tenant_id}):
        assert (await client.get(base, headers=headers)).status_code == 403
        assert (await client.get(f"{base}/{org.project_id}/overview", headers=headers)).status_code == 403
    _, company_admin_headers = _user(db, org.tenant, "company_admin", "quantri")
    assert {p["id"] for p in (await client.get(base, headers=company_admin_headers)).json()} == {
        org.project_id, "UNASSIGNED"}


@pytest.mark.asyncio
async def test_role_specific_counts_and_documents_do_not_leak_other_sales(client, org):
    db = org.db
    axes = {"need": 70, "objection": 60, "close": 55, "attitude": 75}
    s1 = _session(db, org, org.minh, axes)
    _session(db, org, org.an, axes)
    s3 = _session(db, org, org.binh, axes)
    _enqueue(db, org, s1)
    _enqueue(db, org, s3)
    today = datetime.now(UTC).date()
    for trainee in (org.minh, org.binh):
        db.add(m.Assignment(tenant_id=org.tenant, trainee_id=trainee.id, scenario_id=org.scenario.id,
                            scenario_version_id=org.version.id, assigned_by=org.lead.id,
                            reason="Practice", target_sessions=1, due_on=today + timedelta(days=7)))
    for id, status, end in (("READY", "ready", today + timedelta(days=1)),
                            ("ERROR", "error", today + timedelta(days=1)),
                            ("OLD", "ready", today - timedelta(days=1))):
        db.add(m.Document(tenant_id=org.tenant, project_id=org.project_id, id=id, title=id, version="1",
                          index_status=status, effective_from=today - timedelta(days=2), effective_to=end,
                          source_path="test.md", must_read=True))
    private = m.Scenario(tenant_id=org.tenant, project_id=org.project_id, team_id=org.binh.team_id,
                         name="Other team's scenario", created_by=org.lead2.id)
    db.add(private)
    db.flush()
    version = m.ScenarioVersion(tenant_id=org.tenant, scenario_id=private.id, version=1, status="approved",
                                built_by=org.lead2.id, approved_by=org.lead2.id,
                                approved_at=datetime.now(UTC), gate_passed=True)
    db.add(version)
    db.flush()
    private.live_version_id = version.id
    db.flush()
    url = f"/api/v1/projects/{org.project_id}/overview"
    sale = (await client.get(url, headers=org.minh_headers)).json()
    lead = (await client.get(url, headers=org.headers)).json()
    assert (sale["session_count"], sale["scored_count"], sale["review_pending_count"], sale["assignment_count"]) == (1, 1, 1, 1)
    assert (lead["session_count"], lead["scored_count"], lead["review_pending_count"], lead["assignment_count"]) == (2, 2, 1, 1)
    assert [d["id"] for d in sale["documents"]] == ["READY"]
    assert {d["id"] for d in lead["documents"]} == {"READY", "ERROR", "OLD"}
    assert len(sale["teams"]) == len(lead["teams"]) == 1
    assert len(sale["scenarios"]) == len(lead["scenarios"]) == 1
    _, company_admin_headers = _user(db, org.tenant, "company_admin", "quantri")
    owner = (await client.get(url, headers=company_admin_headers)).json()
    assert (owner["session_count"], owner["scored_count"], owner["review_pending_count"], owner["assignment_count"]) == (3, 3, 2, 2)
    assert len(owner["teams"]) == 2
    assert len(owner["scenarios"]) == 2
