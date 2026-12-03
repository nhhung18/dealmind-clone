import hashlib
import hmac
import importlib
import json
import time
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy import delete, func, select, text

from backend.db import models as m
from backend.services import billing as svc
from backend.services import platform_console
from backend.services.auth import AuthError
from tests.test_api.test_platform import org as org

API = "/api/v1/billing"


@pytest.fixture(autouse=True)
def stripe_settings(monkeypatch):
    settings = SimpleNamespace(stripe_secret_key="sk_test_fixture", stripe_webhook_secret="whsec_fixture",
        stripe_return_url="http://localhost:3000/cong-ty/goi-dich-vu", app_env="test")
    monkeypatch.setattr(svc, "get_settings", lambda: settings)
    return settings


@pytest.fixture
def stripe(monkeypatch, org):
    # Existing invoice/proration fixtures exercise previously signed catalog prices.
    org.db.get(m.ServicePlan, "PLAN_STANDARD").price_minor = 2490000
    org.db.get(m.ServicePlan, "PLAN_ENTERPRISE").price_minor = 6990000
    org.db.flush()
    now = int(time.time())
    calls = []
    invoices = {}
    sub = {"id": "sub_test", "customer": "cus_test", "status": "active", "cancel_at_period_end": False,
        "metadata": {"tenant_id": org.tenant, "plan_code": "PLAN_STANDARD", "app": "dealmind"},
        "items": {"data": [{"id": "si_test", "quantity": 1, "current_period_start": now,
            "current_period_end": now + 2592000, "price": {"id": "price_standard", "currency": "vnd", "unit_amount": 2490000,
                "recurring": {"interval": "month", "interval_count": 1}}}]},
        "latest_invoice": {"id": "in_test", "status": "paid", "amount_paid": 2490000, "currency": "vnd",
            "status_transitions": {"paid_at": now},
            "lines": {"data": [{"amount": 2490000, "period": {"start": now, "end": now + 2592000}}]}}}
    checkout = {"id": "cs_test", "url": "https://checkout.stripe.com/c/pay/test", "expires_at": now + 1800,
                "status": "open", "customer": "cus_test", "client_reference_id": org.tenant, "subscription": "sub_test"}

    def request(method, path, data=None, *, key=None):
        calls.append((method, path, data, key))
        if path == "customers":
            return {"id": "cus_test"}
        if path == "products":
            return {"id": "prod_enterprise"}
        if path == "prices":
            return {"id": "price_enterprise"}
        if path == "prices/price_enterprise":
            return {"id": "price_enterprise", "product": "prod_enterprise", "unit_amount": 6990000, "currency": "vnd"}
        if path.startswith("subscriptions/"):
            return sub
        if path.startswith("invoices/"):
            iid = path.removeprefix("invoices/")
            invoice = sub["latest_invoice"] if iid == sub["latest_invoice"]["id"] else invoices[iid]
            return {"customer": "cus_test", "parent": {"subscription_details": {"subscription": "sub_test"}}, **invoice}
        if path == "billing_portal/sessions":
            return {"url": "https://billing.stripe.com/p/session/test"}
        if path.startswith("billing_portal/configurations?"):
            return {"data": []}
        if path == "billing_portal/configurations":
            return {"id": "bpc_dealmind"}
        if path.endswith("/expire"):
            return {"status": "expired"}
        return checkout

    monkeypatch.setattr(svc, "stripe_request", request)
    return SimpleNamespace(calls=calls, sub=sub, checkout=checkout, invoices=invoices)


def signed(event, timestamp=None):
    timestamp = str(timestamp if timestamp is not None else int(time.time()))
    body = json.dumps(event).encode()
    digest = hmac.new(b"whsec_fixture", timestamp.encode() + b"." + body, hashlib.sha256).hexdigest()
    return body, {"Stripe-Signature": f"t={timestamp},v1={digest}"}


def event(kind="checkout.session.completed", **changes):
    return {"id": "evt_test", "type": kind, "data": {"object": {
        "id": "cs_test", "customer": "cus_test", "subscription": "sub_test", **changes}}}


async def start(client, org):
    result = await client.post(API + "/checkout", headers=org.ch, json={"plan_code": "PLAN_STANDARD"})
    assert result.status_code == 200, result.text
    return result


async def paid_standard(client, org, stripe):
    await start(client, org)
    stripe.checkout["status"] = "complete"
    result = await client.post(API + "/refresh", headers=org.ch, json={})
    assert result.status_code == 200, result.text


@pytest.mark.asyncio
async def test_delayed_invoice_is_recorded_once_without_rolling_back_current_entitlements(client, org, stripe):
    await paid_standard(client, org, stripe)
    old = deepcopy(stripe.sub["latest_invoice"])
    old["lines"]["data"][0]["pricing"] = {"price_details": {"price": "price_standard"}}
    stripe.invoices[old["id"]] = old
    org.db.execute(delete(m.PlatformPayment).where(m.PlatformPayment.tenant_id == org.tenant))
    latest = stripe.sub["latest_invoice"]
    latest["id"] = "in_newer"
    latest["lines"]["data"][0]["period"]["end"] += 2592000
    body, headers = signed(event("invoice.paid", id=old["id"]))
    for _ in range(2):
        r = await client.post(API + "/webhook", content=body, headers=headers)
        assert r.status_code == 200, r.text
    payments = list(org.db.scalars(select(m.PlatformPayment).where(m.PlatformPayment.tenant_id == org.tenant)))
    assert {p.reference for p in payments} == {old["id"], "in_newer"}
    row = org.db.get(m.TenantSubscription, org.tenant)
    assert int(row.paid_until.timestamp()) == latest["lines"]["data"][0]["period"]["end"]
    assert row.plan_code == "PLAN_STANDARD"


@pytest.mark.asyncio
async def test_delayed_invoice_from_previous_subscription_is_recorded_without_changing_current_rights(client, org, stripe):
    await paid_standard(client, org, stripe)
    old = deepcopy(stripe.sub["latest_invoice"])
    old["id"] = "in_late_previous"
    old["lines"]["data"][0]["pricing"] = {"price_details": {"price": "price_standard"}}
    stripe.invoices[old["id"]] = old
    row = org.db.get(m.TenantSubscription, org.tenant)
    row.subscription_id, row.plan_code, row.price_minor = "sub_replacement", "PLAN_ENTERPRISE", 6990000
    row.paid_until += timedelta(days=30)
    expected = (row.subscription_id, row.plan_code, row.price_minor, row.paid_until, row.status)
    org.db.flush()
    body, headers = signed(event("invoice.paid", id=old["id"]))
    for _ in range(2):
        result = await client.post(API + "/webhook", content=body, headers=headers)
        assert result.status_code == 200, result.text
    assert (row.subscription_id, row.plan_code, row.price_minor, row.paid_until, row.status) == expected
    paid = org.db.scalar(select(m.PlatformPayment).where(m.PlatformPayment.tenant_id == org.tenant,
        m.PlatformPayment.reference == old["id"]))
    assert paid.provider_details["plan_code"] == "PLAN_STANDARD"
    assert org.db.scalar(select(func.count()).select_from(m.PlatformPayment).where(
        m.PlatformPayment.tenant_id == org.tenant)) == 2


@pytest.mark.asyncio
async def test_invoice_paid_can_arrive_before_checkout_completed(client, org, stripe):
    await start(client, org)
    stripe.checkout["status"] = "complete"
    body, headers = signed(event("invoice.paid", id="in_test"))
    r = await client.post(API + "/webhook", content=body, headers=headers)
    assert r.status_code == 200, r.text
    assert org.db.get(m.TenantSubscription, org.tenant).paid_until is not None


@pytest.mark.asyncio
async def test_invoice_paid_is_retried_when_checkout_binding_is_not_ready(client, org, stripe):
    await start(client, org)
    body, headers = signed(event("invoice.paid", id="in_test"))
    result = await client.post(API + "/webhook", content=body, headers=headers)
    assert result.status_code == 409
    assert org.db.scalar(select(func.count()).select_from(m.PlatformPayment).where(
        m.PlatformPayment.tenant_id == org.tenant)) == 0
    stripe.checkout["status"] = "complete"
    assert (await client.post(API + "/webhook", content=body, headers=headers)).status_code == 200


@pytest.mark.asyncio
async def test_refund_and_dispute_use_current_provider_state_and_keep_entitlements(client, org, stripe, monkeypatch):
    stripe.sub["livemode"] = stripe.sub["latest_invoice"]["livemode"] = False
    await paid_standard(client, org, stripe)
    row = org.db.get(m.TenantSubscription, org.tenant)
    until, code = row.paid_until, row.plan_code
    charge = {"id": "ch_test", "customer": "cus_test", "payment_intent": "pi_test", "currency": "vnd", "livemode": False, "amount_refunded": 400}
    dispute = {"id": "dp_test", "charge": "ch_test", "currency": "vnd", "amount": 1000, "status": "needs_response"}
    original = svc.stripe_request
    def provider(method, path, data=None, **kwargs):
        if path == "charges/ch_test":
            return charge
        if path == "disputes/dp_test":
            return dispute
        if path.startswith("invoice_payments?"):
            return {"data": [{"invoice": "in_test", "status": "paid"}], "has_more": False}
        return original(method, path, data, **kwargs)
    monkeypatch.setattr(svc, "stripe_request", provider)
    for kind, changes in (("charge.refunded", {"id": "ch_test", "amount_refunded": 1}),
                          ("charge.dispute.created", {"id": "dp_test", "charge": "ch_test"})):
        body, headers = signed(event(kind, **changes))
        for _ in range(2):
            r = await client.post(API + "/webhook", content=body, headers=headers)
            assert r.status_code == 200, r.text
    paid = org.db.scalar(select(m.PlatformPayment).where(m.PlatformPayment.tenant_id == org.tenant))
    assert paid.refunded_minor == 400
    assert paid.adjustments["ch_test"]["disputes"]["dp_test"]["status"] == "needs_response"
    dispute["status"] = "won"
    body, headers = signed(event("charge.dispute.created", id="dp_test", charge="ch_test"))
    assert (await client.post(API + "/webhook", content=body, headers=headers)).status_code == 200
    assert paid.adjustments["ch_test"]["disputes"]["dp_test"]["status"] == "won"
    assert (row.paid_until, row.plan_code) == (until, code)
    assert org.db.scalar(select(func.count()).select_from(m.PlatformPayment).where(m.PlatformPayment.tenant_id == org.tenant)) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("mode,expected", [(False, "stripe_test"), (True, "stripe_live"), (None, "stripe_unknown")])
async def test_paid_invoice_records_verified_source_and_can_reconcile_legacy_mode(client, org, stripe, mode, expected):
    if mode is not None:
        stripe.sub["livemode"] = stripe.sub["latest_invoice"]["livemode"] = mode
    await paid_standard(client, org, stripe)
    row = org.db.scalar(select(m.PlatformPayment).where(m.PlatformPayment.tenant_id == org.tenant))
    assert row.source == expected
    stripe.sub["livemode"] = stripe.sub["latest_invoice"]["livemode"] = False if mode is None else mode
    assert (await client.post(API + "/refresh", headers=org.ch, json={})).status_code == 200
    org.db.refresh(row)
    assert row.source == ("stripe_test" if mode is None else expected)
    assert org.db.scalar(select(func.count()).select_from(m.PlatformPayment).where(m.PlatformPayment.tenant_id == org.tenant)) == 1


@pytest.mark.asyncio
async def test_paid_invoice_rejects_mismatched_test_live_modes(client, org, stripe):
    await start(client, org)
    stripe.checkout["status"] = "complete"
    stripe.sub["livemode"], stripe.sub["latest_invoice"]["livemode"] = True, False
    assert (await client.post(API + "/refresh", headers=org.ch, json={})).status_code == 409
    assert org.db.scalar(select(func.count()).select_from(m.PlatformPayment).where(m.PlatformPayment.tenant_id == org.tenant)) == 0


def upgraded_invoice(stripe, status="paid"):
    item = stripe.sub["items"]["data"][0]
    item["price"] = {**item["price"], "id": "price_enterprise", "unit_amount": 6990000}
    start, end = item["current_period_start"], item["current_period_end"]
    stripe.sub["latest_invoice"] = {"id": "in_upgrade", "status": status,
        "billing_reason": "subscription_update", "customer": "cus_test", "currency": "vnd",
        "parent": {"subscription_details": {"subscription": "sub_test"}},
        "amount_paid": 2250000 if status == "paid" else 0, "total": 2250000,
        "status_transitions": {"paid_at": start}, "lines": {"has_more": False, "data": [
            {"amount": amount, "quantity": 1, "pricing": {"price_details": {"price": price}},
             "parent": {"subscription_item_details": {"subscription_item": "si_test", "proration": True}},
             "period": {"start": start + (end - start) // 2, "end": end}}
            for price, amount in (("price_standard", -1245000), ("price_enterprise", 3495000))]}}


@pytest.mark.asyncio
async def test_upgrade_uses_stripe_confirmation_and_preserves_existing_entitlement(client, org, stripe):
    await paid_standard(client, org, stripe)
    row = org.db.get(m.TenantSubscription, org.tenant)
    until = row.paid_until
    result = await client.post(API + "/upgrade", headers=org.ch, json={"plan_code": "PLAN_ENTERPRISE"})
    assert result.status_code == 200, result.text
    assert result.json()["url"].startswith("https://billing.stripe.com/")
    assert row.plan_code == "PLAN_STANDARD" and row.price_minor == 2490000 and row.paid_until == until
    assert row.upgrade["price_id"] == "price_enterprise"
    config = next(c[2] for c in stripe.calls if c[1] == "billing_portal/configurations")
    assert config["features[subscription_update][proration_behavior]"] == "always_invoice"
    assert config["features[payment_method_update][enabled]"] == "true"
    session = next(c[2] for c in stripe.calls if c[1] == "billing_portal/sessions")
    assert session["customer"] == row.customer_id
    assert session["flow_data[type]"] == "subscription_update_confirm"
    assert session["flow_data[subscription_update_confirm][subscription]"] == row.subscription_id
    assert session["flow_data[subscription_update_confirm][items][0][price]"] == "price_enterprise"
    assert not any(c[0] == "POST" and c[1].startswith("subscriptions/") for c in stripe.calls)
    assert (await client.get(API, headers=org.ch)).json()["upgrade_plan_codes"] == ["PLAN_ENTERPRISE", "PLAN_SCALE"]
    org.db.get(m.ServicePlan, "PLAN_ENTERPRISE").price_minor = 9990000
    org.db.flush()
    assert (await client.post(API + "/upgrade", headers=org.ch, json={"plan_code": "PLAN_ENTERPRISE"})).status_code == 200
    assert row.upgrade["price_id"] == "price_enterprise" and row.upgrade["price_minor"] == 6990000
    assert sum(c[1] == "prices" for c in stripe.calls) == 1


@pytest.mark.asyncio
async def test_upgrade_paid_proration_grants_once_and_renewal_keeps_new_plan(client, org, stripe):
    await paid_standard(client, org, stripe)
    row = org.db.get(m.TenantSubscription, org.tenant)
    until = row.paid_until
    assert (await client.post(API + "/upgrade", headers=org.ch, json={"plan_code": "PLAN_ENTERPRISE"})).status_code == 200
    # Catalog changes after the customer's choice must not change the authorized price.
    org.db.get(m.ServicePlan, "PLAN_ENTERPRISE").price_minor = 9990000
    org.db.flush()
    upgraded_invoice(stripe)
    body, headers = signed(event("invoice.paid", id="in_upgrade"))
    for _ in range(2):
        response = await client.post(API + "/webhook", content=body, headers=headers)
        assert response.status_code == 200, response.text
    assert row.plan_code == "PLAN_ENTERPRISE" and row.price_minor == 6990000 and row.paid_until == until
    assert platform_console.effective_plan(org.db, org.tenant).code == "PLAN_ENTERPRISE"
    assert org.db.scalar(select(func.count()).select_from(m.PlatformPayment).where(
        m.PlatformPayment.tenant_id == org.tenant, m.PlatformPayment.reference == "in_upgrade")) == 1
    assert (await client.get(API, headers=org.ch)).json()["upgrade_plan_codes"] == ["PLAN_SCALE"]
    invoice = stripe.sub["latest_invoice"]
    invoice.update(id="in_enterprise_renewal", billing_reason="subscription_cycle", amount_paid=6990000, total=6990000)
    line = invoice["lines"]["data"][1]
    line.update(amount=6990000, period={"start": int(until.timestamp()), "end": int(until.timestamp()) + 2592000})
    invoice["lines"]["data"] = [line]
    response = await client.post(API + "/refresh", headers=org.ch, json={})
    assert response.status_code == 200, response.text
    assert row.paid_until > until and row.plan_code == "PLAN_ENTERPRISE"


@pytest.mark.asyncio
async def test_upgrade_unpaid_keeps_old_quota_and_blocks_another_change(client, org, stripe):
    await paid_standard(client, org, stripe)
    assert (await client.post(API + "/upgrade", headers=org.ch, json={"plan_code": "PLAN_ENTERPRISE"})).status_code == 200
    upgraded_invoice(stripe, "open")
    response = await client.post(API + "/refresh", headers=org.ch, json={})
    assert response.status_code == 200, response.text
    assert platform_console.effective_plan(org.db, org.tenant).code == "PLAN_STANDARD"
    assert org.db.get(m.TenantSubscription, org.tenant).price_minor == 2490000
    assert (await client.post(API + "/upgrade", headers=org.ch, json={"plan_code": "PLAN_ENTERPRISE"})).status_code == 409


@pytest.mark.asyncio
@pytest.mark.parametrize("invalid", ["customer", "subscription", "price", "period", "amount", "pagination", "item"])
async def test_upgrade_rejects_mismatched_proration_invoice(client, org, stripe, invalid):
    await paid_standard(client, org, stripe)
    assert (await client.post(API + "/upgrade", headers=org.ch, json={"plan_code": "PLAN_ENTERPRISE"})).status_code == 200
    upgraded_invoice(stripe)
    invoice = stripe.sub["latest_invoice"]
    debit = invoice["lines"]["data"][1]
    if invalid == "customer":
        invoice["customer"] = "cus_other"
    elif invalid == "subscription":
        invoice["parent"]["subscription_details"]["subscription"] = "sub_other"
    elif invalid == "price":
        debit["pricing"]["price_details"]["price"] = "price_other"
    elif invalid == "period":
        debit["period"]["end"] += 1
    elif invalid == "amount":
        invoice["amount_paid"] -= 1
    elif invalid == "pagination":
        invoice["lines"]["has_more"] = True
    else:
        debit["parent"]["subscription_item_details"]["subscription_item"] = "si_other"
    response = await client.post(API + "/refresh", headers=org.ch, json={})
    assert response.status_code == 409, response.text
    assert platform_console.effective_plan(org.db, org.tenant).code == "PLAN_STANDARD"


@pytest.mark.asyncio
async def test_upgrade_rejects_downgrade_cancelled_or_unapproved_changes(client, org, stripe):
    await paid_standard(client, org, stripe)
    for code in ("PLAN_FREE", "PLAN_STANDARD", "UNKNOWN"):
        assert (await client.post(API + "/upgrade", headers=org.ch, json={"plan_code": code})).status_code == 409
    assert (await client.post(API + "/upgrade", headers=org.ch,
        json={"plan_code": "PLAN_ENTERPRISE", "tenant_id": org.other, "price_minor": 1})).status_code == 422
    stripe.sub["cancel_at_period_end"] = True
    assert (await client.post(API + "/upgrade", headers=org.ch, json={"plan_code": "PLAN_ENTERPRISE"})).status_code == 409
    stripe.sub["cancel_at_period_end"] = False
    upgraded_invoice(stripe)
    response = await client.post(API + "/refresh", headers=org.ch, json={})
    assert response.status_code == 409
    assert platform_console.effective_plan(org.db, org.tenant).code == "PLAN_STANDARD"


@pytest.mark.asyncio
async def test_upgrade_requires_existing_paid_unexpired_subscription(client, org, stripe):
    org.db.commit()
    assert (await client.post(API + "/upgrade", headers=org.ch, json={"plan_code": "PLAN_ENTERPRISE"})).status_code == 409
    await paid_standard(client, org, stripe)
    row = org.db.get(m.TenantSubscription, org.tenant)
    row.paid_until = datetime.now(UTC) - timedelta(days=1)
    org.db.flush()
    invoice = stripe.sub["latest_invoice"]
    invoice["lines"]["data"][0]["period"]["end"] = int(row.paid_until.timestamp())
    response = await client.post(API + "/upgrade", headers=org.ch, json={"plan_code": "PLAN_ENTERPRISE"})
    assert response.status_code == 409, response.text


@pytest.mark.asyncio
async def test_roles_and_no_tenant_override(client, org, stripe):
    for headers in (org.ah, org.sh, {}):
        assert (await client.get(API, headers=headers)).status_code in (401, 403)
    for headers in (org.lh, org.ch):
        result = await client.get(API, headers=headers)
        assert result.status_code == 200
        assert [p["code"] for p in result.json()["plans"]] == list(svc.CATALOG_CODES)
    for path in ("checkout", "portal", "refresh", "upgrade"):
        assert (await client.post(API + "/" + path, headers=org.lh, json={"plan_code": "PLAN_STANDARD"})).status_code == 403
    assert (await client.post(API + "/checkout", headers=org.ch,
        json={"plan_code": "PLAN_STANDARD", "tenant_id": org.other, "price_minor": 1})).status_code == 422
    result = await client.post(API + "/checkout", headers={**org.ch, "X-Tenant-ID": org.other}, json={"plan_code": "PLAN_FREE"})
    assert result.status_code == 200
    assert org.db.get(m.CompanyProfile, org.tenant).plan_code == "PLAN_FREE"
    assert org.db.get(m.CompanyProfile, org.other) is None
    assert not stripe.calls


@pytest.mark.asyncio
async def test_lead_reads_paid_company_remaining_quota_without_tenant_override(client, org, monkeypatch):
    from backend.services import platform_quota

    monkeypatch.setattr(platform_quota, "get_storage", lambda: SimpleNamespace(tenant_objects=lambda _: []))
    org.db.add(m.CompanyProfile(tenant_id=org.tenant, plan_code="PLAN_STANDARD"))
    for tenant_id, seconds in ((org.tenant, 3600), (org.other, 7200)):
        org.db.add(m.UsageEvent(tenant_id=tenant_id, service="stt", provider="test", model="test",
            units={"seconds": seconds}, status="success", cost_usd=0, expires_at=datetime.now(UTC)))
    org.db.flush()
    for headers in (org.ch, {**org.lh, "X-Tenant-ID": org.other}):
        response = await client.get("/api/v1/auth/quota", headers=headers)
        assert response.status_code == 200, response.text
        quota = response.json()
        assert quota["tenant_id"] == org.tenant
        assert quota["plan"]["code"] == "PLAN_STANDARD"
        assert quota["metrics"]["voice_seconds_month"]["limit"] == 36000
        assert int(quota["metrics"]["voice_seconds_month"]["used"]) == 3600
        assert int(quota["metrics"]["voice_seconds_month"]["remaining"]) == 32400
        assert "budget_usd" not in quota["metrics"]
        assert "estimated_cost_usd" not in quota and "reserved_usd" not in quota


def test_voice_quota_migration_preserves_other_plan_settings(db, monkeypatch):
    migration = importlib.import_module("backend.db.migrations.versions.20261012_fef2d0eeb852_increase_paid_plan_voice_quotas")
    monkeypatch.setattr(migration.op, "execute", lambda sql: db.execute(text(sql)))
    plans = {code: db.get(m.ServicePlan, code) for code in svc.PLAN_CODES}
    before = {code: dict(plan.limits) for code, plan in plans.items()}
    for code, plan in plans.items():
        plan.limits = {**plan.limits, "voice_seconds_month": 123}
    db.flush()
    migration.upgrade()
    migration.upgrade()
    db.expire_all()
    for code, expected in (("PLAN_FREE", 123), ("PLAN_STANDARD", 36000), ("PLAN_ENTERPRISE", 180000)):
        assert plans[code].limits == {**before[code], "voice_seconds_month": expected}
    plans["PLAN_STANDARD"].limits = {**plans["PLAN_STANDARD"].limits, "voice_seconds_month": 999}
    db.flush()
    migration.downgrade()
    db.expire_all()
    assert plans["PLAN_STANDARD"].limits["voice_seconds_month"] == 999
    assert plans["PLAN_ENTERPRISE"].limits["voice_seconds_month"] == 3600


@pytest.mark.asyncio
async def test_checkout_pending_reused_no_entitlement(client, org, stripe):
    await start(client, org)
    assert org.db.get(m.CompanyProfile, org.tenant) is None
    row = org.db.get(m.TenantSubscription, org.tenant)
    assert row.status == "pending" and row.paid_until is None
    payload = next(c[2] for c in stripe.calls if c[1] == "checkout/sessions")
    assert payload["line_items[0][price_data][unit_amount]"] == "2490000"
    assert payload["line_items[0][price_data][currency]"] == "vnd"
    assert payload["subscription_data[metadata][tenant_id]"] == org.tenant
    assert payload["mode"] == "subscription"
    await start(client, org)
    assert sum(c[1] == "checkout/sessions" for c in stripe.calls) == 1
    assert (await client.post(API + "/portal", headers=org.ch, json={})).status_code == 200
    config = next(c[2] for c in stripe.calls if c[1] == "billing_portal/configurations")
    assert config["features[subscription_cancel][mode]"] == "at_period_end"
    assert config["features[subscription_update][enabled]"] == "false"


@pytest.mark.asyncio
async def test_signed_webhook_grants_once_and_old_event_cannot_regress(client, org, stripe):
    await start(client, org)
    stripe.checkout["status"] = "complete"
    body, headers = signed(event())
    for _ in range(2):
        result = await client.post(API + "/webhook", content=body, headers=headers)
        assert result.status_code == 200, result.text
    row = org.db.get(m.TenantSubscription, org.tenant)
    assert row.subscription_id == "sub_test" and row.paid_until > datetime.now(UTC)
    assert platform_console.effective_limits(org.db, org.tenant)["sessions_month"] == 250
    assert org.db.scalar(select(func.count()).select_from(m.PlatformPayment).where(m.PlatformPayment.tenant_id == org.tenant)) == 1
    assert org.db.get(m.CompanyProfile, org.other) is None
    assert (await client.post(API + "/checkout", headers=org.ch, json={"plan_code": "PLAN_FREE"})).status_code == 409
    stripe.sub["cancel_at_period_end"] = True
    body, headers = signed(event("customer.subscription.updated", id="sub_test", status="canceled"))
    assert (await client.post(API + "/webhook", content=body, headers=headers)).status_code == 200
    assert row.status == "active" and row.cancel_at_period_end
    # An old paid invoice must never grant the next unpaid subscription period.
    stripe.sub["items"]["data"][0]["current_period_end"] += 2592000
    await client.post(API + "/webhook", content=body, headers=headers)
    assert int(row.paid_until.timestamp()) == stripe.sub["latest_invoice"]["lines"]["data"][0]["period"]["end"]


@pytest.mark.asyncio
async def test_unpaid_then_refresh_recovers_and_price_changes_keep_contract(client, org, stripe):
    await start(client, org)
    stripe.checkout["status"] = "complete"
    stripe.sub["latest_invoice"]["status"] = "open"
    assert (await client.post(API + "/refresh", headers=org.ch, json={})).status_code == 200
    row = org.db.get(m.TenantSubscription, org.tenant)
    assert row.paid_until is None
    assert org.db.get(m.CompanyProfile, org.tenant) is None
    org.db.get(m.ServicePlan, "PLAN_STANDARD").price_minor = 3000000
    org.db.flush()
    stripe.sub["latest_invoice"]["status"] = "paid"
    assert (await client.post(API + "/refresh", headers=org.ch, json={})).status_code == 200
    assert row.price_minor == 2490000
    assert platform_console.effective_limits(org.db, org.tenant)["sessions_month"] == 250
    stripe.sub["status"] = "past_due"
    stripe.sub["latest_invoice"]["status"] = "open"
    row.paid_until = datetime.now(UTC) - timedelta(seconds=1)
    org.db.flush()
    result = await client.post(API + "/refresh", headers=org.ch, json={})
    assert result.status_code == 200
    assert result.json()["plan_code"] == "PLAN_FREE"
    assert platform_console.effective_limits(org.db, org.tenant)["sessions_month"] == 30
    assert (await client.get("/api/v1/auth/me", headers=org.ch)).status_code == 200


@pytest.mark.asyncio
@pytest.mark.parametrize("tamper", ["tenant", "customer", "price", "amount", "plan"])
async def test_payment_mismatch_never_grants(client, org, stripe, tamper):
    await start(client, org)
    stripe.checkout["status"] = "complete"
    if tamper == "tenant":
        stripe.sub["metadata"]["tenant_id"] = org.other
    elif tamper == "customer":
        stripe.sub["customer"] = "cus_wrong"
    elif tamper == "price":
        stripe.sub["items"]["data"][0]["price"]["unit_amount"] = 1
    elif tamper == "amount":
        stripe.sub["latest_invoice"]["amount_paid"] = 1
    else:
        stripe.sub["metadata"]["plan_code"] = "PLAN_ENTERPRISE"
    body, headers = signed(event())
    assert (await client.post(API + "/webhook", content=body, headers=headers)).status_code == 409
    assert org.db.get(m.TenantSubscription, org.tenant).paid_until is None
    assert org.db.get(m.CompanyProfile, org.tenant) is None


@pytest.mark.asyncio
async def test_cancel_expiry_and_new_checkout_stays_free_until_paid(client, org, stripe):
    await start(client, org)
    stripe.checkout["status"] = "complete"
    await client.post(API + "/refresh", headers=org.ch, json={})
    row = org.db.get(m.TenantSubscription, org.tenant)
    stripe.sub["status"] = "canceled"
    await client.post(API + "/refresh", headers=org.ch, json={})
    assert platform_console.effective_limits(org.db, org.tenant)["sessions_month"] == 250
    row.paid_until = datetime.now(UTC) - timedelta(days=1)
    org.db.flush()
    stripe.checkout.update(id="cs_new", status="open")
    await start(client, org)
    assert row.subscription_id is None
    assert platform_console.effective_limits(org.db, org.tenant)["sessions_month"] == 30
    body, headers = signed(event("customer.subscription.deleted", id="sub_test"))
    assert (await client.post(API + "/webhook", content=body, headers=headers)).status_code == 200
    assert row.subscription_id is None and row.checkout_expires_at is not None
    stripe.checkout.update(status="complete", subscription="sub_new")
    stripe.sub.update(id="sub_new", status="active")
    stripe.sub["latest_invoice"]["id"] = "in_new"
    body, headers = signed(event(id="cs_new", subscription="sub_new"))
    assert (await client.post(API + "/webhook", content=body, headers=headers)).status_code == 200
    assert row.subscription_id == "sub_new"


@pytest.mark.asyncio
async def test_renewal_extends_entitlement_and_ignores_other_subscriptions(client, org, stripe):
    await start(client, org)
    stripe.checkout["status"] = "complete"
    await client.post(API + "/refresh", headers=org.ch, json={})
    row = org.db.get(m.TenantSubscription, org.tenant)
    old_until = row.paid_until
    stripe.sub["latest_invoice"]["id"] = "in_renewal"
    stripe.sub["latest_invoice"]["lines"]["data"][0]["period"]["start"] += 2592000
    stripe.sub["latest_invoice"]["lines"]["data"][0]["period"]["end"] += 2592000
    body, headers = signed(event("invoice.paid", id="in_renewal", subscription=None,
        parent={"subscription_details": {"subscription": "sub_test"}}))
    assert (await client.post(API + "/webhook", content=body, headers=headers)).status_code == 200
    assert row.paid_until == old_until + timedelta(seconds=2592000)
    assert org.db.scalar(select(func.count()).select_from(m.PlatformPayment).where(m.PlatformPayment.tenant_id == org.tenant)) == 2
    calls = len(stripe.calls)
    body, headers = signed(event("customer.subscription.deleted", id="sub_other"))
    assert (await client.post(API + "/webhook", content=body, headers=headers)).status_code == 200
    assert len(stripe.calls) == calls and row.status == "active"


@pytest.mark.asyncio
async def test_pending_expiration_and_purge_guard(client, org, stripe, memory_storage):
    from backend.services.platform_maintenance import purge
    await start(client, org)
    org.db.add(m.CompanyProfile(tenant_id=org.tenant, status="suspended",
        deletion_requested_at=datetime.now(UTC) - timedelta(days=8),
        deletion_due_at=datetime.now(UTC) - timedelta(days=1)))
    org.db.get(m.Tenant, org.tenant).is_active = False
    org.db.flush()
    with pytest.raises(platform_console.ConflictError, match="Stripe"):
        purge(org.db, org.tenant, datetime.now(UTC), memory_storage)
    stripe.checkout["status"] = "expired"
    body, headers = signed(event("checkout.session.expired"))
    assert (await client.post(API + "/webhook", content=body, headers=headers)).status_code == 200
    assert org.db.get(m.TenantSubscription, org.tenant).status == "incomplete_expired"


@pytest.mark.parametrize("signature", ["", "t=abc,v1=bad", "t=1,v1=bad", "t=1", "bad"])
def test_invalid_signatures(signature):
    with pytest.raises(AuthError):
        svc.verify_event(b"{}", signature)


def test_raw_body_timestamp_and_rotated_signature():
    body, headers = signed(event())
    assert svc.verify_event(body, headers["Stripe-Signature"] + ",v1=bad")["type"] == "checkout.session.completed"
    with pytest.raises(AuthError):
        svc.verify_event(body + b" ", headers["Stripe-Signature"])
    body, headers = signed(event(), int(time.time()) - 301)
    with pytest.raises(AuthError):
        svc.verify_event(body, headers["Stripe-Signature"])


@pytest.mark.parametrize("url", ["https://evil.test/path?redirect=oops", "javascript:alert(1)", "http://example.com", "https://user:pass@example.com"])
def test_return_url_validation(stripe_settings, url):
    stripe_settings.stripe_return_url = url
    with pytest.raises(svc.StripeUnavailableError):
        svc.return_url()


def test_stripe_http_errors_are_redacted(monkeypatch):
    def fail(*args, **kwargs):
        raise httpx.ConnectError("sk_test_fixture customer private detail")
    monkeypatch.setattr(svc.httpx, "request", fail)
    with pytest.raises(svc.StripeUnavailableError, match="Không kết nối") as error:
        svc.stripe_request("GET", "customers/cus_test")
    assert "private" not in str(error.value) and "sk_test" not in str(error.value)


@pytest.mark.asyncio
@pytest.mark.parametrize("plan_code,expected_price", [("PLAN_STANDARD", 3390000), ("PLAN_SCALE", 29490000)])
async def test_finops_catalog_checkout_prices_include_scale(client, org, monkeypatch, plan_code, expected_price):
    org.db.commit()
    calls = []

    def request(method, path, data=None, **kwargs):
        calls.append((path, data))
        if path == "customers":
            return {"id": "cus_new_price"}
        return {"id": "cs_new_price", "url": "https://checkout.stripe.com/new-price",
                "expires_at": int(time.time()) + 1800}

    monkeypatch.setattr(svc, "stripe_request", request)
    result = await client.get(API, headers=org.ch)
    plans = {p["code"]: p for p in result.json()["plans"]}
    for code, price, sessions in (("PLAN_STANDARD", 3390000, 250),
                               ("PLAN_ENTERPRISE", 10190000, 800), ("PLAN_SCALE", 29490000, 2500)):
        assert plans[code]["price_minor"] == price
        assert "budget_usd" not in plans[code]["limits"]
        assert "concurrent_jobs" not in plans[code]["limits"]
        assert plans[code]["limits"]["sessions_month"] == sessions
        assert plans[code]["limits"]["voice_seconds_month"] > 0
        assert plans[code]["limits"]["scenario_runs_month"] > 0
    assert len(result.json()["plans"]) == 4
    assert plans["PLAN_SCALE"]["self_service"] is True
    assert not calls
    response = await client.post(API + "/checkout", headers=org.ch, json={"plan_code": plan_code})
    assert response.status_code == 200, response.text
    payload = next(data for path, data in calls if path == "checkout/sessions")
    assert payload["line_items[0][price_data][unit_amount]"] == str(expected_price)
    assert payload["subscription_data[metadata][plan_code]"] == plan_code


@pytest.mark.asyncio
async def test_scale_checkout_grants_only_after_paid_and_records_invoice_once(client, org, stripe):
    price = org.db.get(m.ServicePlan, "PLAN_SCALE").price_minor
    stripe.sub["metadata"]["plan_code"] = "PLAN_SCALE"
    stripe.sub["items"]["data"][0]["price"].update(id="price_scale", unit_amount=price)
    invoice = stripe.sub["latest_invoice"]
    invoice["amount_paid"] = invoice["lines"]["data"][0]["amount"] = price
    result = await client.post(API + "/checkout", headers=org.ch, json={"plan_code": "PLAN_SCALE"})
    assert result.status_code == 200, result.text
    assert org.db.get(m.CompanyProfile, org.tenant) is None
    stripe.checkout["status"] = "complete"
    body, headers = signed(event())
    for _ in range(2):
        result = await client.post(API + "/webhook", content=body, headers=headers)
        assert result.status_code == 200, result.text
    row = org.db.get(m.TenantSubscription, org.tenant)
    assert row.plan_code == "PLAN_SCALE" and row.price_minor == price
    limits = platform_console.effective_limits(org.db, org.tenant)
    assert limits["sessions_month"] == 2500 and limits["active_users"] == 110
    assert org.db.scalar(select(func.count()).select_from(m.PlatformPayment).where(
        m.PlatformPayment.tenant_id == org.tenant)) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("source_plan", ["PLAN_STANDARD", "PLAN_ENTERPRISE"])
async def test_scale_upgrade_from_paid_plan_preserves_source_then_renews_scale(client, org, stripe, monkeypatch, source_plan):
    await paid_standard(client, org, stripe)
    if source_plan == "PLAN_ENTERPRISE":
        result = await client.post(API + "/upgrade", headers=org.ch, json={"plan_code": source_plan})
        assert result.status_code == 200, result.text
        upgraded_invoice(stripe)
        assert (await client.post(API + "/refresh", headers=org.ch, json={})).status_code == 200
    row = org.db.get(m.TenantSubscription, org.tenant)
    source_price, source_id, until = row.price_minor, stripe.sub["items"]["data"][0]["price"]["id"], row.paid_until
    target_price = org.db.get(m.ServicePlan, "PLAN_SCALE").price_minor
    request = svc.stripe_request

    def scale_request(method, path, data=None, *, key=None):
        result = request(method, path, data, key=key)
        if path == "prices":
            return {"id": "price_scale"}
        if path == "prices/price_scale":
            return {"id": "price_scale", "product": "prod_enterprise", "unit_amount": target_price, "currency": "vnd"}
        return result

    monkeypatch.setattr(svc, "stripe_request", scale_request)
    for _ in range(2):  # Reopen confirmation while the source invoice is still current.
        response = await client.post(API + "/upgrade", headers=org.ch, json={"plan_code": "PLAN_SCALE"})
        assert response.status_code == 200, response.text
        assert row.plan_code == source_plan and row.price_minor == source_price and row.paid_until == until
    assert (await client.post(API + "/refresh", headers=org.ch, json={})).status_code == 200
    assert platform_console.effective_plan(org.db, org.tenant).code == source_plan
    approved = dict(row.upgrade)
    upgraded_invoice(stripe, "open")
    stripe.sub["items"]["data"][0]["price"].update(id="price_scale", unit_amount=target_price)
    invoice = stripe.sub["latest_invoice"]
    invoice["id"] = "in_scale_upgrade"
    credit, debit = invoice["lines"]["data"]
    credit["pricing"]["price_details"]["price"] = source_id
    credit["amount"] = -(source_price // 2)
    debit["pricing"]["price_details"]["price"] = "price_scale"
    debit["amount"] = target_price // 2
    invoice["total"] = credit["amount"] + debit["amount"]
    response = await client.post(API + "/refresh", headers=org.ch, json={})
    assert response.status_code == 200, response.text
    assert row.plan_code == source_plan and row.price_minor == source_price
    assert (await client.post(API + "/upgrade", headers=org.ch, json={"plan_code": "PLAN_SCALE"})).status_code == 409
    assert row.upgrade == approved
    invoice.update(status="paid", amount_paid=invoice["total"])
    body, headers = signed(event("invoice.paid", id=invoice["id"]))
    for _ in range(2):
        response = await client.post(API + "/webhook", content=body, headers=headers)
        assert response.status_code == 200, response.text
    assert row.plan_code == "PLAN_SCALE" and row.price_minor == target_price and row.paid_until == until
    assert platform_console.effective_limits(org.db, org.tenant)["sessions_month"] == 2500
    assert org.db.scalar(select(func.count()).select_from(m.PlatformPayment).where(
        m.PlatformPayment.tenant_id == org.tenant, m.PlatformPayment.reference == "in_scale_upgrade")) == 1
    # A paid source snapshot must not authorize a later out-of-flow downgrade.
    stripe.sub["items"]["data"][0]["price"].update(id=source_id, unit_amount=source_price)
    assert (await client.post(API + "/refresh", headers=org.ch, json={})).status_code == 409
    assert platform_console.effective_plan(org.db, org.tenant).code == "PLAN_SCALE"
    stripe.sub["items"]["data"][0]["price"].update(id="price_scale", unit_amount=target_price)
    invoice.update(id="in_scale_renewal", billing_reason="subscription_cycle", amount_paid=target_price, total=target_price)
    debit.update(amount=target_price, period={"start": int(until.timestamp()), "end": int(until.timestamp())+2592000})
    invoice["lines"]["data"] = [debit]
    response = await client.post(API + "/refresh", headers=org.ch, json={})
    assert response.status_code == 200, response.text
    assert row.paid_until > until and row.plan_code == "PLAN_SCALE"
    assert (await client.get(API, headers=org.ch)).json()["upgrade_plan_codes"] == []


@pytest.mark.asyncio
async def test_price_change_expires_pending_checkout_and_reuses_matching_new_price(client, org, stripe):
    await start(client, org)
    org.db.get(m.ServicePlan, "PLAN_STANDARD").price_minor = 2990000
    org.db.flush()
    await start(client, org)
    assert any(path == "checkout/sessions/cs_test/expire" for _, path, *_ in stripe.calls)
    payloads = [data for _, path, data, _ in stripe.calls if path == "checkout/sessions"]
    assert [p["line_items[0][price_data][unit_amount]"] for p in payloads] == ["2490000", "2990000"]
    await start(client, org)
    assert sum(path == "checkout/sessions" for _, path, *_ in stripe.calls) == 2
