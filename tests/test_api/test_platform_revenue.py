from datetime import date
from uuid import uuid4

import pytest

from backend.db import models as m
from tests.test_api.test_platform import org as org

API = "/api/v1/platform/revenue"


def payment(org, *, tenant=None, source="manual", amount=100, currency="VND", paid_on=date(2034, 1, 5)):
    row = m.PlatformPayment(tenant_id=tenant or org.tenant, created_by=org.admin.id,
        reference=uuid4().hex, amount_minor=amount, currency=currency, source=source,
        paid_on=paid_on, period_start=paid_on, period_end=paid_on)
    org.db.add(row)
    org.db.flush()
    return row


@pytest.mark.asyncio
async def test_revenue_totals_keep_currency_source_precision_and_ignore_pagination(client, org):
    payment(org, amount=9007199254740993)
    payment(org, source="stripe_live", amount=200)
    payment(org, source="stripe_test", amount=400)
    payment(org, source="stripe_unknown", amount=800)
    payment(org, currency="USD", amount=1999)
    payment(org, tenant=org.other, amount=999)
    payment(org, amount=123, paid_on=date(2033, 12, 31))
    query = {"tenant_id": org.tenant, "since": "2034-01-01", "until": "2034-01-31", "limit": 1}
    r = await client.get(API, headers=org.ah, params=query)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["total"] == 5 and len(data["items"]) == 1
    totals = {(r["currency"], r["source"]): r["amount_minor"] for r in data["totals"]}
    assert totals == {("VND", "manual"): "9007199254740993", ("VND", "stripe_live"): "200",
                      ("VND", "stripe_test"): "400", ("VND", "stripe_unknown"): "800", ("USD", "manual"): "1999"}
    full = (await client.get(API, headers=org.ah, params={**query, "limit": 10})).json()
    page = (await client.get(API, headers=org.ah, params={**query, "offset": 1})).json()
    assert page["items"][0]["id"] == full["items"][1]["id"]
    assert page["totals"] == full["totals"] == data["totals"]
    assert page["daily"] == full["daily"] == data["daily"]
    assert {(row["currency"], row["source"]): row["amount_minor"] for row in data["daily"]} == totals
    assert all(row["date"] == "2034-01-05" for row in data["daily"])
    assert all(row["tenant_id"] == org.tenant and "created_by" not in row for row in full["items"])
    for mode, expected in (("real", 3), ("test", 1), ("unknown", 1)):
        result = (await client.get(API, headers=org.ah, params={**query, "mode": mode})).json()
        assert result["total"] == expected
        assert {row["source"] for row in result["daily"]} == {row["source"] for row in result["totals"]}
    all_tenants = (await client.get(API, headers=org.ah, params={"since": "2034-01-05", "until": "2034-01-05"})).json()
    assert all_tenants["total"] == 6


@pytest.mark.asyncio
async def test_revenue_daily_sums_keep_actual_dates_and_include_both_range_endpoints(client, org):
    payment(org, source="stripe_live", amount=300, paid_on=date(2034, 1, 1))
    payment(org, source="stripe_live", amount=200, paid_on=date(2034, 1, 1))
    payment(org, source="stripe_test", amount=999, paid_on=date(2034, 1, 10))
    payment(org, source="manual", amount=700, paid_on=date(2034, 1, 11))
    r = await client.get(API, headers=org.ah, params={"tenant_id": org.tenant, "since": "2034-01-01", "until": "2034-01-11", "limit": 1})
    assert r.status_code == 200
    assert r.json()["daily"] == [
        {"date": "2034-01-01", "currency": "VND", "source": "stripe_live", "amount_minor": "500", "transactions": 2},
        {"date": "2034-01-10", "currency": "VND", "source": "stripe_test", "amount_minor": "999", "transactions": 1},
        {"date": "2034-01-11", "currency": "VND", "source": "manual", "amount_minor": "700", "transactions": 1},
    ]


@pytest.mark.asyncio
async def test_revenue_requires_platform_read_permission_and_valid_filters(client, org):
    assert (await client.get(API)).status_code == 401
    for headers in (org.ch, org.lh, org.sh):
        assert (await client.get(API, headers=headers)).status_code == 403
    for params in ({"since": "bad"}, {"mode": "live"}, {"limit": 201}, {"offset": -1}):
        assert (await client.get(API, headers=org.ah, params=params)).status_code == 422
    assert (await client.get(API, headers=org.ah, params={"since": "2034-02-01", "until": "2034-01-01"})).status_code == 400
    data = (await client.get(API, headers=org.ah, params={"tenant_id": "missing-company"})).json()
    assert data["total"] == 0 and data["items"] == [] and data["totals"] == []
    assert data["daily"] == []


@pytest.mark.asyncio
async def test_manual_payment_source_is_set_by_server_and_audited(client, org):
    path = f"/api/v1/platform/tenants/{org.tenant}/payments"
    body = {"reference": uuid4().hex, "amount_minor": 1999, "currency": "USD", "paid_on": "2034-01-05",
            "period_start": "2034-01-05", "period_end": "2034-02-05"}
    assert (await client.post(path, headers=org.ah, json={**body, "source": "stripe_live"})).status_code == 422
    r = await client.post(path, headers=org.ah, json=body)
    assert r.status_code == 201 and r.json()["source"] == "manual"


@pytest.mark.asyncio
async def test_revenue_items_include_plan_code_and_plan_name(client, org):
    ref = uuid4().hex
    p = payment(org, source="stripe_live", amount=2990000)
    p.reference = ref
    org.db.add(m.PlatformAudit(action="billing.invoice_paid", target_id=ref, tenant_id=org.tenant,
                               changes={"plan_code": "PLAN_STANDARD", "amount_minor": 2990000}))
    org.db.flush()
    r = await client.get(API, headers=org.ah, params={"tenant_id": org.tenant, "since": "2034-01-01", "until": "2034-01-31"})
    assert r.status_code == 200
    item = next(it for it in r.json()["items"] if it["reference"] == ref)
    assert item["plan_code"] == "PLAN_STANDARD"
    assert item["plan_name"] is not None

