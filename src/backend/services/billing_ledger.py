"""Reconcile each provider invoice independently of current subscription rights."""
import re
from datetime import UTC, datetime
from urllib.parse import urlencode

from sqlalchemy import select

from backend.db.models import PlatformPayment, TenantSubscription
from backend.services import billing
from backend.services.platform_console import audit, company


def provider_id(value, prefix):
    value = value.get("id") if isinstance(value, dict) else value
    if not isinstance(value, str) or not re.fullmatch(prefix + r"_[A-Za-z0-9_]+", value):
        raise billing.BillingError("Mã đối soát Stripe không hợp lệ")
    return value


def subscription_id(invoice):
    return invoice.get("parent", {}).get("subscription_details", {}).get("subscription") or invoice.get("subscription")


def invoice_details(invoice, sub, code, price):
    return {"subscription_id": sub.get("id") or subscription_id(invoice), "plan_code": code,
            "price_id": price.get("id"), "price_minor": price.get("unit_amount")}


def record_invoice_event(db, row, invoice_id, sid):
    invoice_id, sid = provider_id(invoice_id, "in"), provider_id(sid, "sub")
    invoice = billing.stripe_request("GET", "invoices/" + invoice_id)
    if (invoice.get("id") != invoice_id or invoice.get("customer") != row.customer_id
        or subscription_id(invoice) != sid):
        raise billing.BillingError("Hóa đơn không khớp công ty hoặc đăng ký")
    if invoice.get("status") != "paid" or invoice.get("amount_paid", 0) <= 0:
        raise billing.BillingError("Hóa đơn chưa xác nhận thanh toán")
    existing = db.scalar(select(PlatformPayment).where(PlatformPayment.tenant_id == row.tenant_id,
        PlatformPayment.reference == invoice_id))
    if existing:
        if existing.amount_minor != invoice["amount_paid"] or existing.currency.lower() != invoice.get("currency"):
            raise billing.BillingError("Hóa đơn không khớp sổ thanh toán đã ghi")
        return existing
    sub = billing.stripe_request("GET", "subscriptions/" + sid + "?expand[]=latest_invoice")
    if (sub.get("customer") != row.customer_id or sub.get("metadata", {}).get("tenant_id") != row.tenant_id
        or sub.get("metadata", {}).get("app") != "dealmind"):
        raise billing.BillingError("Đăng ký không thuộc công ty")
    source = ("stripe_live" if invoice["livemode"] else "stripe_test") if isinstance(invoice.get("livemode"), bool) else "stripe_unknown"
    if isinstance(sub.get("livemode"), bool) and isinstance(invoice.get("livemode"), bool) and sub["livemode"] != invoice["livemode"]:
        raise billing.BillingError("Môi trường hóa đơn không khớp đăng ký Stripe")
    # Current invoice still uses the entitlement path's stricter price/proration checks.
    if invoice_id == (sub.get("latest_invoice") or {}).get("id") and row.subscription_id in (None, sid):
        billing.sync_subscription(db, row, sid)
        payment = db.scalar(select(PlatformPayment).where(PlatformPayment.tenant_id == row.tenant_id,
            PlatformPayment.reference == invoice_id))
        if not payment:
            raise billing.BillingError("Phiên Checkout chưa sẵn sàng để đối soát hóa đơn; cần thử lại")
        return payment
    if row.subscription_id is None:
        billing.sync_subscription(db, row, sid)
    snapshots = {}
    for paid in db.scalars(select(PlatformPayment).where(PlatformPayment.tenant_id == row.tenant_id)):
        data = paid.provider_details or {}
        if data.get("subscription_id") == sid and data.get("price_id"):
            snapshots[data["price_id"]] = data
    current = sub.get("items", {}).get("data", [])
    if len(current) != 1:
        raise billing.BillingError("Đăng ký không khớp gói dịch vụ")
    price = current[0].get("price", {})
    if sid == row.subscription_id and price.get("unit_amount") == row.price_minor:
        snapshots[price.get("id")] = {"plan_code": row.plan_code, "price_minor": row.price_minor}
    approved = (row.upgrade or {}) if sid == row.subscription_id else {}
    while approved:
        snapshots[approved.get("price_id")] = approved
        snapshots[approved.get("source_price_id")] = {"plan_code": approved.get("source_plan_code") or sub["metadata"].get("plan_code"),
            "price_minor": approved.get("source_price_minor")}
        approved = approved.get("source_upgrade") or {}
    lines = invoice.get("lines", {})
    data = lines.get("data", [])
    if lines.get("has_more") or not data or invoice.get("currency") != row.currency.lower():
        raise billing.BillingError("Chi tiết hóa đơn chưa đủ để đối soát")
    chosen = None
    periods = set()
    for line in data:
        pid = line.get("pricing", {}).get("price_details", {}).get("price") or (line.get("price") or {}).get("id")
        snap = snapshots.get(pid)
        if not snap or not snap.get("plan_code") or not isinstance(snap.get("price_minor"), int):
            raise billing.BillingError("Giá hóa đơn lịch sử chưa có snapshot được cấp phép")
        amount = line.get("amount")
        if type(amount) is not int or abs(amount) > snap["price_minor"] or line.get("quantity", 1) != 1:
            raise billing.BillingError("Số tiền hóa đơn lịch sử không khớp snapshot")
        if amount > 0:
            if chosen:
                raise billing.BillingError("Hóa đơn có nhiều gói chưa hỗ trợ")
            chosen = {**snap, "price_id": pid}
        period = line.get("period", {})
        periods.add((period.get("start"), period.get("end")))
    if not chosen or len(periods) != 1 or sum(line["amount"] for line in data) != invoice["amount_paid"]:
        raise billing.BillingError("Hóa đơn lịch sử không khớp số tiền hoặc kỳ dịch vụ")
    start, end = periods.pop()
    if type(start) is not int or type(end) is not int or start >= end:
        raise billing.BillingError("Kỳ dịch vụ không hợp lệ")
    payment = PlatformPayment(tenant_id=row.tenant_id, reference=invoice_id, amount_minor=invoice["amount_paid"],
        currency=invoice["currency"].upper(), source=source, created_by=row.created_by, note="Stripe subscription",
        paid_on=datetime.fromtimestamp(invoice["status_transitions"]["paid_at"], UTC).date(),
        period_start=datetime.fromtimestamp(start, UTC).date(), period_end=datetime.fromtimestamp(end, UTC).date(),
        provider_details={"subscription_id": sid, "plan_code": chosen["plan_code"],
                          "price_id": chosen["price_id"], "price_minor": chosen["price_minor"]})
    db.add(payment)
    audit(db, None, "billing.invoice_paid", invoice_id, tenant_id=row.tenant_id,
        changes={"plan_code": chosen["plan_code"], "amount_minor": invoice["amount_paid"], "source": source})
    db.flush()
    # A delayed paid period can extend its own current plan, never restore an older plan.
    if sid == row.subscription_id and chosen["plan_code"] == row.plan_code and chosen["price_minor"] == row.price_minor:
        until = datetime.fromtimestamp(end, UTC)
        if not row.paid_until or until > row.paid_until:
            row.paid_until = until
            billing.profile(db, row.tenant_id, create=True).plan_code = row.plan_code
    return payment


def reconcile_adjustment(db, event):
    obj, kind = event["data"]["object"], event["type"]
    cid = provider_id(obj.get("id") if kind == "charge.refunded" else obj.get("charge"), "ch")
    charge = billing.stripe_request("GET", "charges/" + cid)
    if charge.get("id") != cid:
        raise billing.BillingError("Khoản thanh toán không khớp Stripe")
    row = db.scalar(select(TenantSubscription).where(TenantSubscription.customer_id == charge.get("customer")))
    if not row:
        return
    company(db, row.tenant_id, lock=True)
    db.refresh(row)
    pi = provider_id(charge.get("payment_intent"), "pi")
    links = billing.stripe_request("GET", "invoice_payments?" + urlencode({"payment[type]": "payment_intent", "payment[payment_intent]": pi, "limit": 100}))
    ids = {provider_id(p.get("invoice"), "in") for p in links.get("data", []) if p.get("status") == "paid"}
    if links.get("has_more") or len(ids) != 1:
        raise billing.BillingError("Cần đối soát thủ công liên kết khoản thanh toán và hóa đơn")
    iid = ids.pop()
    invoice = billing.stripe_request("GET", "invoices/" + iid)
    payment = record_invoice_event(db, row, iid, subscription_id(invoice))
    if not payment or payment.source == "manual" or invoice.get("customer") != charge.get("customer"):
        raise billing.BillingError("Không tìm thấy hóa đơn Stripe của công ty")
    # Current-invoice reconciliation may commit; serialize the adjustment update again.
    company(db, row.tenant_id, lock=True)
    db.refresh(payment)
    mode = "stripe_live" if charge.get("livemode") else "stripe_test"
    if not isinstance(charge.get("livemode"), bool) or payment.source not in (mode, "stripe_unknown"):
        raise billing.BillingError("Môi trường khoản điều chỉnh không khớp hóa đơn")
    if charge.get("currency") != payment.currency.lower():
        raise billing.BillingError("Tiền tệ khoản điều chỉnh không khớp hóa đơn")
    changes = dict(payment.adjustments or {})
    before = json_snapshot(changes)
    amount = charge.get("amount_refunded", 0)
    if type(amount) is not int or not 0 <= amount <= payment.amount_minor:
        raise billing.BillingError("Số tiền hoàn không hợp lệ")
    changes[cid] = {**changes.get(cid, {}), "refunded_minor": amount}
    if kind.startswith("charge.dispute."):
        did = provider_id(obj.get("id"), "dp")
        dispute = billing.stripe_request("GET", "disputes/" + did)
        if (dispute.get("id") != did or dispute.get("charge") != cid or dispute.get("currency") != charge.get("currency")
            or type(dispute.get("amount")) is not int or not 0 < dispute["amount"] <= payment.amount_minor):
            raise billing.BillingError("Tranh chấp không khớp khoản thanh toán")
        changes[cid] = {**changes[cid], "disputes": {**changes[cid].get("disputes", {}),
            did: {"status": dispute["status"], "amount_minor": dispute["amount"]}}}
    payment.refunded_minor = sum(c.get("refunded_minor", 0) for c in changes.values())
    if payment.refunded_minor > payment.amount_minor:
        raise billing.BillingError("Tổng tiền hoàn vượt hóa đơn")
    payment.adjustments = changes
    if before != json_snapshot(changes):
        audit(db, None, "billing.adjustment_reconciled", iid, tenant_id=row.tenant_id,
            changes={"refunded_minor": payment.refunded_minor, "adjustments": changes, "entitlements": "unchanged"})
    db.commit()


def json_snapshot(value):
    import json
    return json.dumps(value, sort_keys=True)
