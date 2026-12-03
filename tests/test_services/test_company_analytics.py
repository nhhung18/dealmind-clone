from datetime import UTC, datetime

from backend.db import models as m
from backend.services import platform
from tests.test_api.test_lead import make_org


def test_company_activity_has_14_local_days_zero_fill_and_tenant_boundaries(db, monkeypatch):
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 10, 12, 18, 30, tzinfo=UTC).astimezone(tz or UTC)

    monkeypatch.setattr(platform, "datetime", Clock)
    company, other = make_org(db), make_org(db)
    dates = ["2026-09-29T16:59:59+00:00", "2026-09-29T17:00:00+00:00",
             "2026-10-12T16:59:59+00:00", "2026-10-12T17:00:00+00:00", "2026-10-13T17:00:00+00:00"]
    for org, values in ((company, dates), (other, [dates[3]])):
        for started in values:
            db.add(m.PracticeSession(tenant_id=org.tenant, trainee_id=org.minh.id,
                scenario_version_id=org.version.id, persona={}, channel="chat", started_at=datetime.fromisoformat(started)))
    db.flush()
    result = platform.analytics(db, company.tenant)
    daily = result["daily_sessions"]
    assert len(daily) == 14
    assert daily[0] == {"date": "2026-09-30", "sessions": 1}
    assert daily[-2:] == [{"date": "2026-10-12", "sessions": 1}, {"date": "2026-10-13", "sessions": 1}]
    assert all(day["sessions"] == 0 for day in daily[1:-2])
    assert sum(day["sessions"] for day in daily) == 3
    assert result["session_count"] == 5
    assert sum(day["sessions"] for day in platform.analytics(db, other.tenant)["daily_sessions"]) == 1
    assert "daily_sessions" not in platform.analytics(db)
