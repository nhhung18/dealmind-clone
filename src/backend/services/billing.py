"""Stripe Checkout and paid entitlements, serialized by the company's row lock."""

import hashlib
import hmac
import json
import time
from datetime import UTC, datetime
from urllib.parse import urlsplit

import httpx
from sqlalchemy import select

from backend.config import get_settings
from backend.db.models import PlatformPayment, ServicePlan, TenantSubscription
from backend.services.auth import AuthError
from backend.services.platform_console import audit, company, effective_plan, profile

PLAN_CODES = ("PLAN_FREE", "PLAN_STANDARD", "PLAN_ENTERPRISE", "PLAN_SCALE")
CATALOG_CODES = PLAN_CODES


class BillingError(AuthError):
    status = 409


class StripeUnavailableError(AuthError):
    status = 503


def stripe_request(method, path, data=None, *, key=None):
    settings = get_settings()
    if not settings.stripe_secret_key:
        raise StripeUnavailableError("Chưa cấu hình Stripe secret key")
    try:
        response = httpx.request(method, "https://api.stripe.com/v1/" + path,
            headers={"Authorization": "Bearer " + settings.stripe_secret_key,
                     "Stripe-Version": "2025-06-30.basil", **({"Idempotency-Key": key} if key else {})},
            data=data, timeout=20)
        response.raise_for_status()
        result = response.json()
        if not isinstance(result, dict):
            raise ValueError("Invalid Stripe object")
        return result
    except (httpx.HTTPError, ValueError) as exc:
        # Do not forward Stripe responses, credentials, or customer data to the client.
        raise StripeUnavailableError("Không kết nối được Stripe. Vui lòng thử lại.") from exc


def return_url():
    settings = get_settings()
    url = urlsplit(settings.stripe_return_url)
    if (url.scheme not in ("https", "http") or not url.hostname or url.username or url.password
        or url.query or url.fragment or (url.scheme == "http" and
            (settings.app_env == "production" or url.hostname not in ("localhost", "127.0.0.1")))):
        raise StripeUnavailableError("STRIPE_RETURN_URL phải là URL trang gói dịch vụ, HTTPS khi production")
    return settings.stripe_return_url.rstrip("/")


def catalog(db):
    from backend.services.platform_quota import PUBLIC_LIMITS
    plans = {p.code: p for p in db.scalars(select(ServicePlan).where(
        ServicePlan.code.in_(CATALOG_CODES), ServicePlan.is_active))}
    return [{"code": p.code, "name": p.name, "currency": p.currency,
             "price_minor": p.price_minor, "limits": {k: v for k, v in p.limits.items() if k in PUBLIC_LIMITS},
             "self_service": p.code in PLAN_CODES} for c in CATALOG_CODES if (p := plans.get(c))]


def state(db, tenant_id, *, admin=False):
    row = db.get(TenantSubscription, tenant_id)
    plan = effective_plan(db, tenant_id)
    plans = catalog(db)
    upgrades = [p["code"] for p in plans if p["self_service"] and row and row.plan_code in PLAN_CODES
        and row.subscription_id and row.status == "active" and not row.cancel_at_period_end
        and row.paid_until and row.paid_until > datetime.now(UTC)
        and PLAN_CODES.index(p["code"]) > PLAN_CODES.index(row.plan_code)
        and p["currency"] == row.currency and p["price_minor"] > row.price_minor]
    return {"plans": plans, "plan_code": plan.code if plan else None, "upgrade_plan_codes": upgrades,
            "checkout_enabled": bool(get_settings().stripe_secret_key and get_settings().stripe_webhook_secret),
            "subscription": {"status": row.status, "paid_until": row.paid_until,
                "cancel_at_period_end": row.cancel_at_period_end,
                "can_manage": admin, "has_subscription": bool(row.subscription_id),
                "price_minor": row.price_minor, "currency": row.currency} if row else None}


def checkout(db, actor, plan_code):
    company(db, actor.tenant_id, lock=True)
    plan = db.get(ServicePlan, plan_code)
    if plan_code not in PLAN_CODES or not plan or not plan.is_active:
        raise BillingError("Gói dịch vụ không còn được mở đăng ký")
    if (plan_code == "PLAN_FREE") != (plan.price_minor == 0):
        raise BillingError("Giá gói không hợp lệ: Free phải miễn phí, gói trả phí phải có giá dương")
    row = db.get(TenantSubscription, actor.tenant_id)
    now = datetime.now(UTC)
    if row and row.subscription_id and (row.status not in ("canceled", "incomplete_expired")
                                        or row.paid_until and row.paid_until > now):
        raise BillingError("Công ty đã có đăng ký Stripe. Quản lý gia hạn và phương thức thanh toán trước khi đổi gói.")
    if row and row.checkout_id and row.checkout_expires_at and row.checkout_expires_at > now:
        pending = stripe_request("GET", "checkout/sessions/" + row.checkout_id)
        if pending.get("status") == "complete":
            raise BillingError("Thanh toán đang được đối soát. Hãy bấm Cập nhật thanh toán.")
        if pending.get("status") == "open":
            if (row.checkout_plan_code == plan_code and row.price_minor == plan.price_minor
                and row.currency == plan.currency):
                return {"url": row.checkout_url}
            stripe_request("POST", "checkout/sessions/" + row.checkout_id + "/expire")
    if plan.price_minor == 0:
        p = profile(db, actor.tenant_id, create=True)
        p.plan_code = plan.code
        audit(db, actor, "billing.free_selected", plan.code)
        db.commit()
        return {"url": None}
    settings = get_settings()
    if not settings.stripe_webhook_secret:
        raise StripeUnavailableError("Chưa cấu hình Stripe webhook secret")
    base = return_url()
    if not row:
        customer = stripe_request("POST", "customers", {
            "metadata[tenant_id]": actor.tenant_id, "metadata[app]": "dealmind"},
            key="dealmind-customer-" + actor.tenant_id)
        row = TenantSubscription(tenant_id=actor.tenant_id, customer_id=customer["id"], created_by=actor.id,
                                 price_minor=plan.price_minor, currency=plan.currency)
        db.add(row)
        db.flush()
    payload = {"mode": "subscription", "customer": row.customer_id,
        "success_url": base + "?checkout=success", "cancel_url": base + "?checkout=cancel",
        "client_reference_id": actor.tenant_id, "line_items[0][quantity]": "1",
        "line_items[0][price_data][currency]": plan.currency.lower(),
        "line_items[0][price_data][unit_amount]": str(plan.price_minor),
        "line_items[0][price_data][recurring][interval]": "month",
        "line_items[0][price_data][product_data][name]": plan.name,
        "subscription_data[metadata][tenant_id]": actor.tenant_id,
        "subscription_data[metadata][plan_code]": plan.code,
        "subscription_data[metadata][app]": "dealmind"}
    # Stable until the previous Checkout expires, including retries after a network timeout.
    attempt = row.subscription_id or row.checkout_id or "first"
    key = hashlib.sha256(f"{actor.tenant_id}:{attempt}:{plan.code}:{plan.currency}:{plan.price_minor}".encode()).hexdigest()
    session = stripe_request("POST", "checkout/sessions", payload, key="dealmind-checkout-" + key)
    row.checkout_id, row.checkout_url = session["id"], session["url"]
    row.checkout_expires_at = datetime.fromtimestamp(session["expires_at"], UTC)
    row.checkout_plan_code = plan.code
    row.subscription_id, row.paid_until, row.status = None, None, "pending"
    row.upgrade = None
    row.price_minor, row.currency = plan.price_minor, plan.currency
    audit(db, actor, "billing.checkout_created", session["id"], changes={"plan_code": plan.code})
    db.commit()
    return {"url": row.checkout_url}


def portal(db, actor):
    row = db.get(TenantSubscription, actor.tenant_id)
    if not row:
        raise BillingError("Công ty chưa có khách hàng Stripe")
    # Own configuration prevents dashboard defaults from enabling unsupported plan changes.
    configurations = stripe_request("GET", "billing_portal/configurations?active=true&limit=100")
    config = next((c for c in configurations.get("data", [])
                   if c.get("metadata", {}).get("app") == "dealmind"), None)
    config = stripe_request("POST", "billing_portal/configurations" + ("/" + config["id"] if config else ""), {
        "metadata[app]": "dealmind", "features[invoice_history][enabled]": "true",
        "features[payment_method_update][enabled]": "true", "features[subscription_cancel][enabled]": "true",
        "features[subscription_cancel][mode]": "at_period_end",
        "features[subscription_cancel][proration_behavior]": "none",
        "features[subscription_update][enabled]": "false"},
        key=None if config else "dealmind-portal-config-v1")
    session = stripe_request("POST", "billing_portal/sessions", {
        "customer": row.customer_id, "return_url": return_url(), "configuration": config["id"]})
    return {"url": session["url"]}


def upgrade(db, actor, plan_code):
    company(db, actor.tenant_id, lock=True)
    row = db.get(TenantSubscription, actor.tenant_id)
    if not row or not row.subscription_id:
        raise BillingError("Công ty chưa có gói Stripe để nâng cấp")
    if not get_settings().stripe_webhook_secret:
        raise StripeUnavailableError("Chưa cấu hình Stripe webhook secret")
    sub = sync_subscription(db, row, row.subscription_id)
    company(db, actor.tenant_id, lock=True)
    db.refresh(row)
    if plan_code not in state(db, actor.tenant_id)["upgrade_plan_codes"]:
        raise BillingError("Chỉ nâng cấp lên gói cao hơn khi gói hiện tại đã thanh toán và đang gia hạn")
    approved = row.upgrade or {}
    awaiting_payment = (sub["items"]["data"][0]["price"].get("id") == approved.get("price_id")
                        and (row.plan_code != approved.get("plan_code")
                             or row.price_minor != approved.get("price_minor")))
    if sub.get("pending_update") or awaiting_payment:
        raise BillingError("Nâng cấp đang chờ thanh toán hoặc đối soát. Hãy mở Quản lý thanh toán hoặc Cập nhật thanh toán.")
    plan = db.get(ServicePlan, plan_code)
    item = sub["items"]["data"][0]
    if not item["price"].get("id"):
        raise BillingError("Chưa xác định được giá Stripe hiện tại")
    price_minor = plan.price_minor
    if approved.get("plan_code") == plan_code and approved.get("source_price_id") == item["price"]["id"]:
        # Reopening the confirmation must keep earlier links valid, even after Stripe's retry keys expire.
        price = stripe_request("GET", "prices/" + approved["price_id"])
        product = {"id": price["product"]}
        price_minor = approved["price_minor"]
        if price.get("unit_amount") != price_minor or price.get("currency") != row.currency.lower():
            raise BillingError("Giá nâng cấp đang chờ không khớp Stripe")
    else:
        fingerprint = hashlib.sha256(f"{plan.code}:{plan.name}:{plan.currency}:{plan.price_minor}".encode()).hexdigest()
        product = stripe_request("POST", "products", {"name": plan.name, "metadata[app]": "dealmind"},
                                 key="dealmind-upgrade-product-" + fingerprint)
        price = stripe_request("POST", "prices", {"product": product["id"], "currency": plan.currency.lower(),
            "unit_amount": str(plan.price_minor), "recurring[interval]": "month"},
            key="dealmind-upgrade-price-" + fingerprint)
    config = stripe_request("POST", "billing_portal/configurations", {
        "metadata[app]": "dealmind-upgrade", "features[subscription_update][enabled]": "true",
        "features[payment_method_update][enabled]": "true",
        "features[subscription_update][default_allowed_updates][0]": "price",
        "features[subscription_update][proration_behavior]": "always_invoice",
        "features[subscription_update][products][0][product]": product["id"],
        "features[subscription_update][products][0][prices][0]": price["id"]},
        key="dealmind-upgrade-config-v2-" + price["id"])
    session = stripe_request("POST", "billing_portal/sessions", {
        "customer": row.customer_id, "configuration": config["id"], "return_url": return_url(),
        "flow_data[type]": "subscription_update_confirm",
        "flow_data[subscription_update_confirm][subscription]": row.subscription_id,
        "flow_data[subscription_update_confirm][items][0][id]": item["id"],
        "flow_data[subscription_update_confirm][items][0][price]": price["id"],
        "flow_data[subscription_update_confirm][items][0][quantity]": "1",
        "flow_data[after_completion][type]": "redirect",
        "flow_data[after_completion][redirect][return_url]": return_url() + "?checkout=success"})
    # Keep the authorized price snapshot after payment; Stripe's subscription metadata keeps the old code.
    row.upgrade = {"plan_code": plan.code, "price_id": price["id"], "price_minor": price_minor,
        "source_plan_code": row.plan_code,
        "source_price_id": item["price"]["id"], "source_price_minor": row.price_minor,
        "source_upgrade": approved.get("source_upgrade") if approved.get("price_id") == price["id"] else row.upgrade}
    audit(db, actor, "billing.upgrade_opened", row.subscription_id, changes={"plan_code": plan.code})
    db.commit()
    return {"url": session["url"]}


def sync_subscription(db, row, subscription_id=None):
    if not row.subscription_id:
        session = stripe_request("GET", "checkout/sessions/" + row.checkout_id)
        if session.get("customer") != row.customer_id or session.get("client_reference_id") != row.tenant_id:
            raise BillingError("Phiên thanh toán không khớp công ty")
        if session.get("status") == "expired":
            row.status, row.checkout_expires_at = "incomplete_expired", None
            db.commit()
            return
        if (session.get("status") != "complete" or not session.get("subscription")
            or subscription_id and subscription_id != session["subscription"]):
            return
        subscription_id = session["subscription"]
    sub = stripe_request("GET", "subscriptions/" + subscription_id + "?expand[]=latest_invoice")
    meta = sub.get("metadata", {})
    if (sub.get("customer") != row.customer_id or meta.get("tenant_id") != row.tenant_id
        or meta.get("app") != "dealmind" or (row.subscription_id and row.subscription_id != subscription_id)):
        raise BillingError("Đăng ký Stripe không khớp công ty")
    items = sub.get("items", {}).get("data", [])
    if len(items) != 1:
        raise BillingError("Gói Stripe không khớp danh mục dịch vụ")
    price = items[0].get("price", {})
    approved = row.upgrade or {}
    # A second upgrade must still reconcile the paid source plan before Stripe changes its price.
    source_approved = approved.get("source_upgrade") or {}
    if (price.get("id") == approved.get("source_price_id")
        and row.plan_code == source_approved.get("plan_code")
        and row.price_minor == source_approved.get("price_minor")):
        approved = source_approved
    authorized_upgrade = bool(approved.get("price_id") and price.get("id") == approved["price_id"])
    code = approved["plan_code"] if authorized_upgrade else meta.get("plan_code")
    price_minor = approved["price_minor"] if authorized_upgrade else row.price_minor
    if row.subscription_id and code != row.plan_code and not authorized_upgrade:
        raise BillingError("Gói Stripe đã thay đổi ngoài luồng đăng ký")
    plan = db.get(ServicePlan, code) if code in PLAN_CODES else None
    if not plan:
        raise BillingError("Gói Stripe không khớp danh mục dịch vụ")
    if (price.get("currency") != row.currency.lower() or price.get("unit_amount") != price_minor
        or items[0].get("quantity") != 1 or price.get("recurring", {}).get("interval") != "month"
        or price.get("recurring", {}).get("interval_count") != 1):
        raise BillingError("Giá hoặc chu kỳ Stripe không khớp gói dịch vụ")
    if not row.subscription_id and code != row.checkout_plan_code:
        raise BillingError("Gói Stripe không khớp đăng ký đang chờ")
    row.subscription_id = subscription_id
    if not authorized_upgrade:
        row.plan_code = code
    row.checkout_expires_at = None
    row.status = sub["status"]
    row.cancel_at_period_end = bool(sub.get("cancel_at_period_end"))
    invoice = sub.get("latest_invoice")
    if isinstance(invoice, dict) and invoice.get("status") == "paid" and invoice.get("amount_paid", 0) > 0:
        sub_mode, invoice_mode = sub.get("livemode"), invoice.get("livemode")
        if isinstance(sub_mode, bool) and isinstance(invoice_mode, bool) and sub_mode != invoice_mode:
            raise BillingError("Môi trường hóa đơn không khớp đăng ký Stripe")
        source = ("stripe_live" if invoice_mode else "stripe_test") if isinstance(invoice_mode, bool) else "stripe_unknown"
        prorated = authorized_upgrade and invoice.get("billing_reason") == "subscription_update"
        if invoice.get("currency") != row.currency.lower() or (not prorated and invoice.get("amount_paid") != price_minor):
            raise BillingError("Số tiền thanh toán không khớp gói dịch vụ")
        lines = invoice.get("lines", {}).get("data", [])
        if prorated:
            period = upgrade_period(invoice, items[0], row, approved)
        else:
            if (len(lines) != 1 or lines[0].get("amount") != price_minor
                or authorized_upgrade and lines[0].get("pricing", {}).get("price_details", {}).get("price") != approved["price_id"]):
                raise BillingError("Hóa đơn Stripe không khớp gói dịch vụ")
            period = lines[0]["period"]
        until = datetime.fromtimestamp(period["end"], UTC)
        if not row.paid_until or until > row.paid_until:
            row.paid_until = until
        p = profile(db, row.tenant_id, create=True)
        p.plan_code = code
        row.plan_code, row.price_minor = code, price_minor
        existing = db.scalar(select(PlatformPayment).where(PlatformPayment.tenant_id == row.tenant_id,
            PlatformPayment.reference == invoice["id"]))
        from backend.services.billing_ledger import invoice_details
        if not existing:
            db.add(PlatformPayment(tenant_id=row.tenant_id, reference=invoice["id"],
                amount_minor=invoice["amount_paid"], currency=invoice["currency"].upper(),
                provider_details=invoice_details(invoice, sub, code, price),
                paid_on=datetime.fromtimestamp(invoice["status_transitions"]["paid_at"], UTC).date(),
                period_start=datetime.fromtimestamp(period["start"], UTC).date(),
                period_end=until.date(), created_by=row.created_by, note="Stripe subscription", source=source))
            audit(db, None, "billing.invoice_paid", invoice["id"], tenant_id=row.tenant_id,
                changes={"plan_code": code, "amount_minor": invoice["amount_paid"], "currency": row.currency, "source": source})
        elif existing.source == "stripe_unknown" and source != "stripe_unknown":
            audit(db, None, "payment.source_reconciled", existing.id, tenant_id=row.tenant_id,
                changes={"reference": existing.reference, "before": existing.source, "after": source})
            existing.source = source
        if existing and not existing.provider_details:
            existing.provider_details = invoice_details(invoice, sub, code, price)
    db.commit()
    return sub


def upgrade_period(invoice, item, row, approved):
    """Accept only the old-price credit and authorized new-price debit for this subscription."""
    lines = invoice.get("lines", {})
    data = lines.get("data", [])
    sid = invoice.get("parent", {}).get("subscription_details", {}).get("subscription")
    if (invoice.get("customer") != row.customer_id or sid != row.subscription_id
        or lines.get("has_more") or len(data) != 2
        or invoice.get("amount_paid", 0) <= 0 or invoice.get("amount_paid") != invoice.get("total")
        or sum(line.get("amount", 0) for line in data) != invoice.get("total")):
        raise BillingError("Hóa đơn nâng cấp không khớp đăng ký")
    by_price = {line.get("pricing", {}).get("price_details", {}).get("price"): line for line in data}
    credit, debit = by_price.get(approved["source_price_id"]), by_price.get(approved["price_id"])
    if (not credit or not debit or not -approved["source_price_minor"] <= credit.get("amount", 0) <= 0
        or not 0 < debit.get("amount", 0) <= approved["price_minor"]):
        raise BillingError("Khoản chênh lệch nâng cấp không hợp lệ")
    for line in (credit, debit):
        details = line.get("parent", {}).get("subscription_item_details", {})
        period = line.get("period", {})
        if (details.get("subscription_item") != item["id"] or details.get("proration") is not True
            or line.get("quantity") != 1 or period != debit.get("period")
            or period.get("end") != item.get("current_period_end")
            or not item["current_period_start"] <= period.get("start", 0) < period["end"]):
            raise BillingError("Kỳ thanh toán nâng cấp không hợp lệ")
    return debit["period"]


def refresh(db, actor):
    company(db, actor.tenant_id, lock=True)
    row = db.get(TenantSubscription, actor.tenant_id)
    if row and (row.subscription_id or row.checkout_id):
        sync_subscription(db, row, row.subscription_id)
    return state(db, actor.tenant_id, admin=True)


def verify_event(payload, signature):
    secret = get_settings().stripe_webhook_secret
    if not secret:
        raise StripeUnavailableError("Chưa cấu hình Stripe webhook secret")
    try:
        parts = [part.split("=", 1) for part in signature.split(",")]
        timestamp = next(value for key, value in parts if key == "t")
        if abs(time.time() - int(timestamp)) > 300:
            raise ValueError("Expired signature")
        digest = hmac.new(secret.encode(), timestamp.encode() + b"." + payload, hashlib.sha256).hexdigest()
        if not any(hmac.compare_digest(digest, value) for key, value in parts if key == "v1"):
            raise ValueError("Invalid signature")
        event = json.loads(payload)
        if (not isinstance(event, dict) or not isinstance(event.get("type"), str)
            or not isinstance(event.get("data"), dict) or not isinstance(event["data"].get("object"), dict)):
            raise ValueError("Invalid event")
        return event
    except (ValueError, StopIteration, TypeError) as exc:
        raise AuthError("Chữ ký hoặc dữ liệu Stripe không hợp lệ") from exc


def webhook(db, event):
    kind = event["type"]
    if kind in ("charge.refunded", "refund.created", "refund.updated", "refund.failed",
                "charge.dispute.created", "charge.dispute.updated", "charge.dispute.closed",
                "charge.dispute.funds_withdrawn", "charge.dispute.funds_reinstated"):
        from backend.services.billing_ledger import reconcile_adjustment
        reconcile_adjustment(db, event)
        return
    if kind not in ("checkout.session.completed", "checkout.session.async_payment_succeeded", "checkout.session.expired",
                    "invoice.paid", "invoice.payment_failed", "customer.subscription.updated", "customer.subscription.deleted"):
        return
    obj = event.get("data", {}).get("object", {})
    customer = obj.get("customer")
    row = db.scalar(select(TenantSubscription).where(TenantSubscription.customer_id == customer)) if customer else None
    if not row:
        return
    company(db, row.tenant_id, lock=True)
    db.refresh(row)
    if kind.startswith("checkout."):
        if obj.get("id") != row.checkout_id:
            return
        if kind == "checkout.session.expired":
            if not row.subscription_id:
                sync_subscription(db, row)
            return
        sid = obj.get("subscription")
    elif kind.startswith("customer.subscription."):
        sid = obj.get("id")
    else:
        sid = obj.get("parent", {}).get("subscription_details", {}).get("subscription") or obj.get("subscription")
    if not isinstance(sid, str):
        return
    if kind == "invoice.paid":
        from backend.services.billing_ledger import record_invoice_event
        record_invoice_event(db, row, obj.get("id"), sid)
        if row.subscription_id != sid:
            db.commit()
            return
    elif row.subscription_id and row.subscription_id != sid:
        return
    sync_subscription(db, row, sid)
