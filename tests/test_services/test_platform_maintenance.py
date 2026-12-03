import hashlib
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from backend.db import models as m
from backend.services import platform_maintenance as maintenance
from backend.services.storage import key_for
from tests.test_api.test_lead import _session, make_org


class Store:
    def __init__(self, keys):
        self.keys = set(keys)

    def tenant_objects(self, tenant):
        from backend.services.storage import tenant_hash
        return [SimpleNamespace(object_name=k) for k in self.keys if k.split("/")[1] == tenant_hash(tenant)]

    def delete(self, key):
        self.keys.discard(key)


def test_retention_preview_execution_and_cross_tenant_audio_guard(db):
    org = make_org(db)
    old = _session(db, org, org.minh, dict.fromkeys(("need", "objection", "close", "attitude"), 70), days_ago=40)
    recent = _session(db, org, org.minh, dict.fromkeys(("need", "objection", "close", "attitude"), 70), days_ago=1)
    old_id, recent_id = old.id, recent.id
    turn = db.get(m.SessionTurn, (old.id, 2))
    key = key_for("audio", org.tenant, f"{old.id}/2.wav")
    outsider = key_for("audio", "other", "1.wav")
    turn.audio_path = key
    db.add(m.CompanyProfile(tenant_id=org.tenant, audio_retention_days=7, data_retention_days=30))
    db.flush()
    store = Store([key, outsider])
    report = maintenance.run(db, tenant_id=org.tenant)
    assert report[0]["sessions"] == report[0]["audio_files"] == 1
    assert key in store.keys and db.get(m.PracticeSession, old_id)
    maintenance.run(db, execute=True, store=store, tenant_id=org.tenant)
    db.expire_all()
    assert db.get(m.PracticeSession, old_id) is None and db.get(m.PracticeSession, recent_id)
    assert store.keys == {outsider}


def test_full_purge_handles_frozen_tree_and_preserves_billing_and_other_tenants(db, tmp_path, monkeypatch):
    from src.scenario import store as studio
    monkeypatch.setattr(studio, "PROJECTS", tmp_path)
    org = make_org(db)
    _session(db, org, org.minh, dict.fromkeys(("need", "objection", "close", "attitude"), 70))
    now = datetime.now(UTC)
    folder = tmp_path / ("u-" + hashlib.sha256(org.tenant.encode()).hexdigest()[:16] + "-project")
    folder.mkdir()
    (folder / "claims.json").write_text("private claims")
    outsider_folder = tmp_path / "u-other-project"
    outsider_folder.mkdir()
    tenant = db.get(m.Tenant, org.tenant)
    tenant.is_active = False
    db.add(m.CompanyProfile(tenant_id=org.tenant, status="terminated", deletion_requested_at=now - timedelta(days=8), deletion_due_at=now - timedelta(days=1)))
    db.flush()
    own, other = key_for("uploads", org.tenant, "doc.md"), key_for("uploads", "other", "doc.md")
    store = Store([own, other])
    maintenance.run(db, execute=True, tenant_id=org.tenant, store=store, now=now)
    db.expire_all()
    assert db.get(m.CompanyProfile, org.tenant).deleted_at == now
    assert db.scalar(select(m.User.id).where(m.User.tenant_id == org.tenant)) is None
    assert db.scalar(select(m.Scenario.id).where(m.Scenario.tenant_id == org.tenant)) is None
    assert db.scalar(select(m.User.id).where(m.User.tenant_id != org.tenant)) is not None
    assert store.keys == {other}
    assert not folder.exists() and outsider_folder.exists()
    assert db.scalar(select(m.PlatformAudit.id).where(m.PlatformAudit.tenant_id == org.tenant)) is not None


def test_purge_refuses_early_or_active_company(db):
    org = make_org(db)
    now = datetime.now(UTC)
    db.add(m.CompanyProfile(tenant_id=org.tenant, deletion_requested_at=now, deletion_due_at=now + timedelta(days=7)))
    db.flush()
    with pytest.raises(maintenance.ConflictError):
        maintenance.purge(db, org.tenant, now, Store([]))


def test_blocked_purge_is_reported_and_does_not_stop_other_company_retention(db, monkeypatch):
    org = make_org(db)
    now = datetime.now(UTC)
    blocked, following = "a_blocked_" + org.tenant, "z_retention_" + org.tenant
    db.add_all([m.Tenant(id=blocked, name="Blocked"), m.Tenant(id=following, name="Following")])
    db.flush()
    db.add_all([m.CompanyProfile(tenant_id=blocked, deletion_requested_at=now - timedelta(days=8),
        deletion_due_at=now - timedelta(days=1)), m.CompanyProfile(tenant_id=following)])
    db.commit()
    original_scalars = db.scalars
    def isolated_profiles(query, *args, **kwargs):
        if query.column_descriptions[0].get("entity") is m.CompanyProfile:
            query = query.where(m.CompanyProfile.tenant_id.in_((blocked, following)))
        return original_scalars(query, *args, **kwargs)
    monkeypatch.setattr(db, "scalars", isolated_profiles)
    report = {row["tenant_id"]: row for row in maintenance.run(db, execute=True, now=now, store=Store([]))}
    assert report[blocked]["executed"] is False and report[blocked]["blocked"]
    assert report[following]["action"] == "retention"
    assert db.get(m.Tenant, blocked) is not None


def test_retention_does_not_reset_monthly_session_quota(db):
    from backend.services.platform_usage import QuotaError, enforce_session
    org = make_org(db)
    session = _session(db, org, org.minh, dict.fromkeys(("need", "objection", "close", "attitude"), 70))
    now = datetime.now(UTC)
    session.started_at = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    session.ended_at = session.started_at + timedelta(minutes=10)
    db.add(m.CompanyProfile(tenant_id=org.tenant, data_retention_days=1, limits={"sessions_month": 1}))
    db.flush()
    with pytest.raises(QuotaError):
        enforce_session(db, org.tenant)
    maintenance.run(db, execute=True, tenant_id=org.tenant, store=Store([]), now=now.replace(day=3))
    db.expire_all()
    assert db.scalar(select(m.PracticeSession.id).where(m.PracticeSession.tenant_id == org.tenant)) is None
    with pytest.raises(QuotaError):
        enforce_session(db, org.tenant)
