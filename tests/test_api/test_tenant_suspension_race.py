"""Independent transactions prove a login cannot mint a token across company suspension."""

from concurrent.futures import ThreadPoolExecutor
from threading import Event
from uuid import uuid4

from sqlalchemy import delete, event, select
from sqlalchemy.orm import Session

from backend.db import models as m
from backend.services import auth, platform


def test_suspension_serializes_with_login(engine):
    tenant_id = f"race_{uuid4().hex}"
    password = "MatKhau@123"
    email = f"{uuid4().hex}@race.vn"
    with Session(engine) as setup:
        setup.add(m.Tenant(id=tenant_id, name="Concurrency test"))
        setup.flush()
        user = m.User(tenant_id=tenant_id, email=email, full_name="Race User", role="trainee",
                      password_hash=auth.hash_password(password))
        admin = m.User(tenant_id=tenant_id, email=f"admin_{email}", full_name="System Admin", role="admin")
        setup.add_all([user, admin])
        setup.commit()
        admin_id = admin.id
    reached_lock = Event()

    def before_execute(connection, cursor, statement, parameters, context, executemany):
        if "FROM tenants" in statement and "FOR UPDATE" in statement:
            reached_lock.set()

    def concurrent_login():
        with Session(engine) as db:
            try:
                auth.login(db, email=email, password=password, hours=1)
            except auth.AccountDisabledError:
                return "disabled"
            return "logged_in"

    try:
        with Session(engine) as suspender, ThreadPoolExecutor(max_workers=1) as executor:
            # Hold the tenant lock before the login begins. Its password lookup may finish,
            # but it must wait for the suspension transaction before checking company state.
            suspender.scalar(select(m.Tenant).where(m.Tenant.id == tenant_id).with_for_update())
            event.listen(engine, "before_cursor_execute", before_execute)
            future = executor.submit(concurrent_login)
            try:
                assert reached_lock.wait(10), "Login did not reach the tenant lock"
                platform.update_tenant(suspender, suspender.get(m.User, admin_id), tenant_id, is_active=False)
                assert future.result(timeout=10) == "disabled"
            finally:
                event.remove(engine, "before_cursor_execute", before_execute)
                suspender.rollback()
        with Session(engine) as verify:
            assert not verify.scalars(select(m.AuthSession).where(m.AuthSession.tenant_id == tenant_id)).all()
    finally:
        # Only delete this test's UUID namespace, never existing company data.
        with Session(engine) as cleanup:
            cleanup.execute(delete(m.AuditEntry).where(m.AuditEntry.tenant_id == tenant_id))
            cleanup.execute(delete(m.AuthSession).where(m.AuthSession.tenant_id == tenant_id))
            cleanup.execute(delete(m.PlatformAudit).where(m.PlatformAudit.tenant_id == tenant_id))
            cleanup.execute(delete(m.CompanyProfile).where(m.CompanyProfile.tenant_id == tenant_id))
            cleanup.execute(delete(m.User).where(m.User.tenant_id == tenant_id))
            cleanup.execute(delete(m.Tenant).where(m.Tenant.id == tenant_id))
            cleanup.commit()
