"""Recorded collections, separated by currency and verified payment source."""

from datetime import UTC, datetime

from sqlalchemy import case, func, select

from backend.db.models import PlatformAudit, PlatformPayment, ServicePlan, Tenant
from backend.services.auth import AuthError


def report(db, *, tenant_id=None, since=None, until=None, mode="all", offset=0, limit=50):
    today = datetime.now(UTC).date()
    since, until = since or today.replace(day=1), until or today
    if since > until:
        raise AuthError("Ngày bắt đầu phải trước hoặc bằng ngày kết thúc")
    p = PlatformPayment
    filters = [p.paid_on >= since, p.paid_on <= until]
    if tenant_id:
        filters.append(p.tenant_id == tenant_id)
    sources = {"real": ("manual", "stripe_live"), "test": ("stripe_test",), "unknown": ("stripe_unknown",)}
    if mode in sources:
        filters.append(p.source.in_(sources[mode]))
    daily = db.execute(select(p.paid_on, p.currency, p.source, func.sum(p.amount_minor), func.count())
        .where(*filters).group_by(p.paid_on, p.currency, p.source).order_by(p.paid_on, p.currency, p.source)).all()
    totals = {}
    corrections = db.execute(select(p.currency, p.source, func.sum(p.refunded_minor),
        func.sum(p.amount_minor - p.refunded_minor), func.sum(case((p.adjustments != {}, 1), else_=0)))
        .where(*filters).group_by(p.currency, p.source).order_by(p.currency, p.source)).all()
    for _, currency, source, amount, count in daily:
        previous_amount, previous_count = totals.get((currency, source), (0, 0))
        totals[currency, source] = previous_amount + int(amount), previous_count + count
    rows = db.execute(select(p, Tenant.name).join(Tenant, Tenant.id == p.tenant_id).where(*filters)
        .order_by(p.paid_on.desc(), p.created_at.desc(), p.id.desc()).offset(offset).limit(limit)).all()

    plans = {sp.code: sp.name for sp in db.scalars(select(ServicePlan))}
    refs = [row.reference for row, _ in rows]
    audits = {}
    if refs:
        audit_rows = db.execute(select(PlatformAudit.tenant_id, PlatformAudit.target_id, PlatformAudit.changes).where(
            PlatformAudit.action == "billing.invoice_paid", PlatformAudit.target_id.in_(refs)
        )).all()
        for tid, target_id, changes in audit_rows:
            if isinstance(changes, dict) and changes.get("plan_code"):
                audits[tid, target_id] = changes["plan_code"]

    def plan_code(row):
        return (row.provider_details or {}).get("plan_code") or audits.get((row.tenant_id, row.reference))

    return {
        "since": since, "until": until, "mode": mode,
        "adjustments": [{"currency": currency, "source": source, "refunded_minor": str(refunded),
            "net_after_refunds_minor": str(net), "invoices_requiring_review": int(review)}
            for currency, source, refunded, net, review in corrections],
        "totals": [{"currency": currency, "source": source, "amount_minor": str(amount), "transactions": count}
                   for (currency, source), (amount, count) in sorted(totals.items())],
        "daily": [{"date": day, "currency": currency, "source": source, "amount_minor": str(amount), "transactions": count}
                  for day, currency, source, amount, count in daily],
        "total": sum(count for _, count in totals.values()), "offset": offset, "limit": limit,
        "items": [{"id": str(row.id), "tenant_id": row.tenant_id, "company_name": name,
                   "reference": row.reference, "amount_minor": str(row.amount_minor), "currency": row.currency,
                   "source": row.source, "paid_on": row.paid_on, "period_start": row.period_start,
                   "period_end": row.period_end, "note": row.note, "created_at": row.created_at,
                   "refunded_minor": str(row.refunded_minor), "adjustments": row.adjustments,
                   "plan_code": plan_code(row), "plan_name": plans.get(plan_code(row))}
                  for row, name in rows],
    }
