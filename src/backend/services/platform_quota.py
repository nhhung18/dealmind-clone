"""One quota snapshot for company and platform, using the same counters as enforcement."""
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import func, select

from backend.db.models import PlatformAudit, PracticeSession, UsageEvent, User
from backend.services.platform_console import company, effective_limits, effective_plan
from backend.services.platform_usage import SERVICE_QUOTAS, service_quota_used
from backend.services.storage import get_storage

PUBLIC_LIMITS = ("active_users", "storage_bytes", "sessions_month", *SERVICE_QUOTAS)


def snapshot(db, tenant_id, *, internal=True):
    company(db, tenant_id)
    now = datetime.now(UTC)
    start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    reset = start.replace(year=start.year + (start.month == 12), month=start.month % 12 + 1)
    limits = effective_limits(db, tenant_id)
    def count(model, *filters):
        return db.scalar(select(func.count()).select_from(model).where(model.tenant_id == tenant_id, *filters)) or 0
    used = {"active_users": count(User, User.is_active, User.role != "admin"),
            "sessions_month": count(PracticeSession, PracticeSession.started_at >= start) +
                count(PlatformAudit, PlatformAudit.action == "usage.session_retained", PlatformAudit.created_at >= start),
            "concurrent_jobs": count(UsageEvent, UsageEvent.service != "scenario_action", UsageEvent.status == "running", UsageEvent.expires_at > now)}
    events = (UsageEvent.tenant_id == tenant_id, UsageEvent.created_at >= start)
    for key in SERVICE_QUOTAS:
        used[key] = service_quota_used(db, tenant_id, key, start)
    cost = db.scalar(select(func.coalesce(func.sum(UsageEvent.cost_usd), 0)).where(*events, UsageEvent.status != "running")) or Decimal(0)
    reserved = db.scalar(select(func.coalesce(func.sum(UsageEvent.reserved_usd), 0)).where(*events, UsageEvent.status == "running")) or Decimal(0)
    unknown = count(UsageEvent, UsageEvent.created_at >= start,
        ((UsageEvent.status != "running") & UsageEvent.cost_usd.is_(None)) |
        ((UsageEvent.status == "running") & UsageEvent.reserved_usd.is_(None)))
    used["budget_usd"] = cost + reserved
    try:
        used["storage_bytes"] = sum(o.size for o in get_storage().tenant_objects(tenant_id))
    except Exception:
        used["storage_bytes"] = None
    def value(v):
        return format(v.normalize(), "f") if isinstance(v, Decimal) else v
    metrics = {}
    for key in (*PUBLIC_LIMITS, "concurrent_jobs", "budget_usd") if internal else PUBLIC_LIMITS:
        maximum, quantity = limits.get(key), used[key]
        known = quantity is not None and not (key == "budget_usd" and unknown)
        remaining = max(Decimal(0), Decimal(str(maximum)) - Decimal(str(quantity))) if maximum is not None and known else None
        metrics[key] = {"used": value(quantity), "limit": maximum, "remaining": value(remaining),
                        "status": "unknown" if not known else "exhausted" if remaining == 0 else "available",
                        "resets_at": reset if key.endswith("_month") or key == "budget_usd" else None}
    plan = effective_plan(db, tenant_id)
    return {"tenant_id": tenant_id, "as_of": now, "period_start": start, "period_end": reset,
            "plan": {"code": plan.code, "name": plan.name} if plan else None, "metrics": metrics,
            **({"unpriced_events": unknown, "estimated_cost_usd": str(cost), "reserved_usd": str(reserved)} if internal else {})}
