from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest

from backend.db import models as m
from backend.services import platform_console as svc
from backend.services import platform_operations, platform_usage
from tests.test_api.test_platform import PASSWORD
from tests.test_api.test_platform import org as org

API = "/api/v1/platform"


@pytest.mark.asyncio
@pytest.mark.parametrize("path", ["companies", "plans", "rates", "usage", "audit", "operations", "notices", "operators"])
async def test_platform_console_rejects_company_roles(client, org, path):
    for headers in (org.ch, org.lh, org.sh):
        assert (await client.get(f"{API}/{path}", headers=headers)).status_code == 403


@pytest.mark.asyncio
async def test_profile_expiry_suspend_revocation_and_audit(client, org):
    path = f"{API}/tenants/{org.tenant}/profile"
    r = await client.patch(path, headers=org.ah, json={"contact_name": "Người Liên Hệ", "status": "trial", "ends_on": "2020-01-01", "reason": "Hết thời gian thử"})
    assert r.status_code == 200, r.text
    assert (await client.get("/api/v1/auth/me", headers=org.ch)).status_code == 401
    r = await client.patch(path, headers=org.ah, json={"ends_on": None, "status": "suspended", "reason": "Tạm ngưng dịch vụ"})
    assert r.status_code == 200
    assert not org.db.get(m.Tenant, org.tenant).is_active
    assert (await client.patch(path, headers=org.ah, json={"status": "active", "reason": "Khôi phục dịch vụ"})).status_code == 200
    assert (await client.get("/api/v1/auth/me", headers=org.ch)).status_code == 401
    logs = (await client.get(f"{API}/audit?tenant_id={org.tenant}", headers=org.ah)).json()
    assert logs["total"] == 3
    assert logs["items"][0]["operator_id"] == str(org.admin.id)
    assert all("password" not in str(row["changes"]).lower() for row in logs["items"])


@pytest.mark.asyncio
async def test_subroles_enforce_field_permissions(client, org):
    row = m.UserSecurity(user_id=org.admin.id, tenant_id=org.home, platform_access="support")
    org.db.add(row)
    org.db.flush()
    path = f"{API}/tenants/{org.tenant}/profile"
    assert (await client.patch(path, headers=org.ah, json={"notes": "Đã hỗ trợ", "reason": "Cập nhật liên hệ"})).status_code == 200
    for body in ({"limits": {"active_users": 5}}, {"data_retention_days": 1}, {"plan_code": None}):
        assert (await client.patch(path, headers=org.ah, json={**body, "reason": "Thử quyền sửa"})).status_code == 403
    assert (await client.get(f"{API}/operators", headers=org.ah)).status_code == 403
    row.platform_access = "billing"
    org.db.flush()
    assert (await client.patch(path, headers=org.ah, json={"limits": {"active_users": 5}, "reason": "Cấp hạn mức"})).status_code == 200
    assert (await client.patch(path, headers=org.ah, json={"status": "suspended", "reason": "Thử quyền sửa"})).status_code == 403
    row.platform_access = "viewer"
    org.db.flush()
    assert (await client.post(f"{API}/plans", headers=org.ah, json={"code": "X", "name": "Gói xem"})).status_code == 403


@pytest.mark.asyncio
async def test_plan_inheritance_temporary_limits_and_user_quota(client, org):
    code = "P" + uuid4().hex[:8]
    r = await client.post(f"{API}/plans", headers=org.ah, json={"code": code, "name": "Gói tiêu chuẩn", "limits": {"active_users": 3, "budget_usd": "1.25"}})
    assert r.status_code == 200, r.text
    body = {"plan_code": code, "limits": {}, "extra_limits": {"active_users": 2, "budget_usd": "0.75"}, "extra_until": (datetime.now(UTC) + timedelta(days=1)).isoformat(), "reason": "Cấp thêm tạm thời"}
    r = await client.patch(f"{API}/tenants/{org.tenant}/profile", headers=org.ah, json=body)
    assert r.status_code == 200, r.text
    assert r.json()["effective_limits"]["active_users"] == 5
    assert Decimal(r.json()["effective_limits"]["budget_usd"]) == Decimal("2")
    p = org.db.get(m.CompanyProfile, org.tenant)
    p.extra_until = datetime.now(UTC) - timedelta(seconds=1)
    org.db.flush()
    assert svc.effective_limits(org.db, org.tenant)["active_users"] == 3
    with pytest.raises(platform_usage.QuotaError):
        platform_usage.enforce_users(org.db, org.tenant)
    r = await client.patch(f"{API}/tenants/{org.tenant}/profile", headers=org.ah, json={"starts_on": "2030-12-31", "ends_on": "2030-01-01", "reason": "Ngày không hợp lệ"})
    assert r.status_code == 409


@pytest.mark.asyncio
async def test_payment_dedup_and_exact_money(client, org):
    body = {"reference": "PAY-" + uuid4().hex, "amount_minor": 1999, "currency": "USD", "paid_on": "2026-10-01", "period_start": "2026-10-01", "period_end": "2026-10-31"}
    path = f"{API}/tenants/{org.tenant}/payments"
    r = await client.post(path, headers=org.ah, json=body)
    assert r.status_code == 201 and r.json()["amount_minor"] == 1999
    assert (await client.post(path, headers=org.ah, json=body)).status_code == 409
    assert len((await client.get(path, headers=org.ah)).json()) == 1
    assert (await client.post(path, headers=org.ah, json={**body, "amount_minor": 1.5})).status_code == 422


@pytest.mark.asyncio
async def test_notice_scope_expiry_and_cancel(client, org):
    now = datetime.now(UTC)
    body = {"title": "Bảo trì nền tảng", "body": "Thông báo kiểm thử", "starts_at": (now - timedelta(minutes=1)).isoformat(), "expires_at": (now + timedelta(days=1)).isoformat()}
    for tenant in (None, org.tenant, org.other):
        r = await client.post(f"{API}/notices", headers=org.ah, json={**body, "tenant_id": tenant})
        assert r.status_code == 201, r.text
    notices = (await client.get("/api/v1/auth/notices", headers=org.ch)).json()
    assert len(notices) == 2 and {n["tenant_id"] for n in notices} == {None, org.tenant}
    assert (await client.delete(f"{API}/notices/{notices[0]['id']}", headers=org.ah)).status_code == 204
    assert len((await client.get("/api/v1/auth/notices", headers=org.ch)).json()) == 1
    assert (await client.post(f"{API}/notices", headers=org.ah, json={**body, "expires_at": body["starts_at"]})).status_code == 422


@pytest.mark.asyncio
async def test_deletion_grace_cancel_and_no_reactivation(client, org):
    path = f"{API}/tenants/{org.tenant}"
    body = {"confirmation": org.tenant, "reason": "Chấm dứt hợp đồng"}
    assert (await client.post(f"{path}/deletion", headers=org.ah, json={**body, "grace_days": 6})).status_code == 422
    assert (await client.post(f"{path}/deletion", headers=org.ah, json={**body, "confirmation": "sai"})).status_code == 409
    r = await client.post(f"{path}/deletion", headers=org.ah, json=body)
    assert r.status_code == 200 and r.json()["status"] == "terminated"
    for suffix, values in (("/profile", {"status": "active", "reason": "Mở lại công ty"}), ("", {"is_active": True})):
        assert (await client.patch(path + suffix, headers=org.ah, json=values)).status_code == 409
    assert (await client.post(f"{path}/deletion/cancel", headers=org.ah, json={"reason": "Khách hàng gia hạn"})).status_code == 200
    assert svc.profile_out(org.db, org.tenant)["status"] == "suspended"
    assert not org.db.get(m.Tenant, org.tenant).is_active
    assert (await client.post(f"{API}/tenants/{org.home}/deletion", headers=org.ah, json={"confirmation": org.home, "reason": "Không được xóa"})).status_code == 409


@pytest.mark.asyncio
async def test_operator_self_lock_and_last_owner(client, org):
    assert (await client.patch(f"{API}/operators/{org.admin.id}", headers=org.ah, json={"access": "viewer", "reason": "Tự hạ quyền"})).status_code == 409
    r = await client.post(f"{API}/operators", headers=org.ah, json={"email": f"{uuid4().hex}@example.vn", "full_name": "Người Hỗ Trợ", "password": PASSWORD, "access": "support"})
    assert r.status_code == 201, r.text
    sec = org.db.get(m.UserSecurity, r.json()["id"])
    assert sec.must_change_password


@pytest.mark.asyncio
async def test_paged_company_filter_old_suspended_tenant(client, org):
    org.db.get(m.Tenant, org.other).is_active = False
    org.db.flush()
    r = await client.get(f"{API}/companies?q={org.other}&status=suspended&limit=1", headers=org.ah)
    assert r.status_code == 200 and r.json()["total"] == 1
    assert r.json()["items"][0]["id"] == org.other
    assert "text" not in str(r.json()["items"][0])


def test_retry_bounded_and_requires_active_company(org):
    target = "session:123"
    for _ in range(3):
        svc.audit(org.db, org.admin, "operations.retry", target, tenant_id=org.tenant, reason="Thử lại có kiểm soát")
    org.db.flush()
    with pytest.raises(svc.ConflictError):
        platform_operations.retry_allowed(org.db, org.tenant, target)


@pytest.mark.asyncio
async def test_usage_report_unpriced_and_reconcile_stale(client, org):
    event = m.UsageEvent(tenant_id=org.tenant, service="customer", provider="openai", model="test", units={}, rates={}, status="running", expires_at=datetime.now(UTC) - timedelta(minutes=1))
    org.db.add(event)
    org.db.flush()
    r = await client.post(f"{API}/usage/{event.id}/reconcile", headers=org.ah, json={"cost_usd": "0.12345678", "reason": "Đối soát hóa đơn"})
    assert r.status_code == 200 and r.json()["cost_usd"] == "0.12345678"
    report = (await client.get(f"{API}/usage?tenant_id={org.tenant}", headers=org.ah)).json()
    assert report["summary"]["estimated_cost_usd"] == "0.12345678"
    assert report["summary"]["unpriced"] == 0


@pytest.mark.asyncio
async def test_expired_addons_do_not_block_contact_updates(client, org):
    org.db.add(m.CompanyProfile(tenant_id=org.tenant, extra_limits={"active_users": 10},
                                extra_until=datetime.now(UTC) - timedelta(days=1)))
    org.db.flush()
    r = await client.patch(f"{API}/tenants/{org.tenant}/profile", headers=org.ah,
                           json={"contact_name": "Updated Contact", "reason": "Contact changed"})
    assert r.status_code == 200, r.text
    assert "active_users" not in r.json()["effective_limits"]


@pytest.mark.asyncio
async def test_contact_update_preserves_retention_when_fields_are_omitted(client, org):
    org.db.add(m.CompanyProfile(tenant_id=org.tenant, audio_retention_days=30, data_retention_days=90))
    org.db.flush()
    response = await client.patch(f"{API}/tenants/{org.tenant}/profile", headers=org.ah,
                                  json={"notes": "Updated notes", "reason": "Cập nhật hồ sơ"})
    assert response.status_code == 200
    assert response.json()["audio_retention_days"] == 30
    assert response.json()["data_retention_days"] == 90


@pytest.mark.asyncio
async def test_operations_includes_unpriced_completed_and_reconcile_permissions(client, org, monkeypatch):
    from backend.services import platform_health
    monkeypatch.setattr(platform_health, "checks", lambda db: [])
    now = datetime.now(UTC)
    events = [m.UsageEvent(tenant_id=org.tenant, service="customer", provider="openai", model="test",
                          status=status, cost_usd=cost, expires_at=expires)
              for status, cost, expires in [("success", None, now), ("success", Decimal("0.01"), now),
                                             ("running", None, now + timedelta(minutes=1)),
                                             ("running", None, now - timedelta(minutes=1))]]
    org.db.add_all(events)
    org.db.flush()
    response = await client.get(f"{API}/operations?tenant_id={org.tenant}", headers=org.ah)
    assert response.status_code == 200
    assert {row["id"] for row in response.json()["events"]} == {str(events[0].id), str(events[3].id)}
    security = m.UserSecurity(user_id=org.admin.id, tenant_id=org.home, platform_access="support")
    org.db.add(security)
    org.db.flush()
    payload = {"cost_usd": "0.12345678", "reason": "Đối soát hóa đơn"}
    path = f"{API}/usage/{events[0].id}/reconcile"
    assert (await client.post(path, headers=org.ah, json=payload)).status_code == 403
    security.platform_access = "billing"
    org.db.flush()
    assert (await client.post(path, headers=org.ah, json=payload)).status_code == 200
    assert events[0].cost_usd == Decimal("0.12345678")
    running = f"{API}/usage/{events[2].id}/reconcile"
    assert (await client.post(running, headers=org.ah, json=payload)).status_code == 409


@pytest.mark.asyncio
@pytest.mark.parametrize("service,provider,unit", [("stt", "elevenlabs", "characters"),
    ("tts", "gemini", "characters"), ("tts", "openai", "input_tokens"),
    ("embedding", "openai", "output_tokens"), ("customer", "openai", "seconds")])
async def test_rates_reject_units_not_emitted_by_service(client, org, service, provider, unit):
    response = await client.post(f"{API}/rates", headers=org.ah,
        json={"service": service, "provider": provider, "model": "test", "unit": unit, "usd_per_unit": "0.001"})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_dashboard_excludes_expired_companies_from_active_count(client, org):
    path = f"{API}/dashboard"
    before = (await client.get(path, headers=org.ah)).json()["active_tenant_count"]
    org.db.add(m.CompanyProfile(tenant_id=org.tenant, ends_on=datetime.now(UTC).date() - timedelta(days=1)))
    org.db.flush()
    assert (await client.get(path, headers=org.ah)).json()["active_tenant_count"] == before - 1
