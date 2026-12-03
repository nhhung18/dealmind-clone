from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Event
from uuid import uuid4

import pytest
from sqlalchemy import delete
from sqlalchemy.orm import sessionmaker

from backend.db import models as m
from backend.services import platform_jobs as jobs
from backend.services.ai_tracing import REQUEST_ID
from backend.services.platform_events import activity


@pytest.fixture
def durable(engine, monkeypatch):
    factory = sessionmaker(engine, expire_on_commit=False)
    tenant = "jobs_" + uuid4().hex
    monkeypatch.setattr(jobs, "get_sessionmaker", lambda: factory)
    with factory() as db:
        db.add(m.Tenant(id=tenant, name="Job test"))
        db.commit()
    yield tenant, factory
    with factory() as db:
        db.execute(delete(m.PlatformJob).where(m.PlatformJob.tenant_id == tenant))
        db.execute(delete(m.Tenant).where(m.Tenant.id == tenant))
        db.commit()


def test_job_creation_serializes_and_records_attempts(durable):
    tenant, factory = durable
    def create(_):
        with factory() as db:
            row = jobs.create(db, tenant, "scenario", "target", payload={"private": "input"})
            job_id = row.id
            db.commit()
            return job_id
    with ThreadPoolExecutor(max_workers=3) as pool:
        ids = list(pool.map(create, range(3)))
    assert len(set(ids)) == 1
    with factory() as db:
        row = db.get(m.PlatformJob, ids[0])
        assert "payload" not in jobs.metadata(row) and "result" not in jobs.metadata(row)
        row.status = "failed"
        db.commit()
    second = create(0)
    with factory() as db:
        assert second != ids[0] and db.get(m.PlatformJob, second).attempt == 2


def test_two_workers_claim_once_and_keep_private_result_out_of_metadata(durable, monkeypatch):
    from src.api import scenario
    tenant, factory = durable
    started, release, calls = Event(), Event(), []
    def build(req):
        calls.append(req.project_id)
        started.set()
        assert release.wait(5)
        return {"private": "artifact"}
    monkeypatch.setattr(scenario, "api_build", build)
    with factory() as db:
        job = jobs.create(db, tenant, "scenario", "target", payload={"claims": [], "project_id": "target"})
        job_id = job.id
        db.commit()
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(jobs.run, job_id)
        assert started.wait(5)
        pool.submit(jobs.run, job_id).result(timeout=5)
        release.set()
        first.result(timeout=5)
    with factory() as db:
        row = db.get(m.PlatformJob, job_id)
        assert row.status == "succeeded" and row.result == {"private": "artifact"}
        assert "artifact" not in str(jobs.metadata(row))
    assert calls == ["target"]


def test_recovery_keeps_live_lease_and_never_reexecutes_expired_work(durable, monkeypatch):
    tenant, factory = durable
    now = datetime.now(UTC)
    dispatched = []
    monkeypatch.setattr(jobs, "dispatch", lambda *args: dispatched.append(args))
    with factory() as db:
        expired = jobs.create(db, tenant, "scoring", "111")
        live = jobs.create(db, tenant, "scoring", "222")
        queued = jobs.create(db, tenant, "scoring", "333")
        expired.status, expired.lease_until = "running", now - timedelta(seconds=1)
        live.status, live.lease_until = "running", now + timedelta(minutes=5)
        ids = expired.id, live.id, queued.id
        db.commit()
    assert jobs.recover() == 1
    with factory() as db:
        assert db.get(m.PlatformJob, ids[0]).status == "failed"
        assert db.get(m.PlatformJob, ids[0]).error_code == "WorkerInterrupted"
        assert db.get(m.PlatformJob, ids[1]).status == "running"
    assert dispatched == [(ids[2], "scoring")]


def test_usage_metadata_follows_actor_session_and_job(durable, monkeypatch):
    from types import SimpleNamespace

    from backend.services import platform_usage as usage
    tenant, factory = durable
    monkeypatch.setattr(usage, "get_sessionmaker", lambda: factory)
    request_id, actor_id, job_id = uuid4(), uuid4(), uuid4()
    token = REQUEST_ID.set(request_id)
    try:
        with activity(SimpleNamespace(id=actor_id, tenant_id=tenant, role="trainee"), session_id=77, job_id=job_id):
            event_id, prices = usage.begin_event(tenant, "tts", "test", "test", {"characters": 1})
            usage.finish_event(event_id, {}, prices, .1, RuntimeError("private exception text"))
        with factory() as db:
            event = db.get(m.UsageEvent, event_id)
            assert (event.request_id, event.actor_id, event.session_id, event.job_id) == (request_id, actor_id, 77, job_id)
            assert event.error_code == "RuntimeError"
            db.delete(event)
            db.commit()
    finally:
        REQUEST_ID.reset(token)


def test_scenario_with_deleted_actor_never_calls_provider(durable, monkeypatch):
    from src.api import scenario
    tenant, factory = durable
    monkeypatch.setattr(scenario, "api_build", lambda *args: pytest.fail("revoked actor must not call provider"))
    with factory() as db:
        job = jobs.create(db, tenant, "scenario", "revoked", payload={"claims": [], "project_id": "revoked"})
        job.actor_id = uuid4()
        job_id = job.id
        db.commit()
    jobs.run(job_id)
    with factory() as db:
        row = db.get(m.PlatformJob, job_id)
        assert row.status == "failed" and row.error_code == "PermissionError"
