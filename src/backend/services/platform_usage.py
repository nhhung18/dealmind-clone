"""Tenant quotas and durable, content-free provider telemetry."""

import json
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from time import perf_counter
from uuid import uuid4

from openai import APIConnectionError, AuthenticationError
from sqlalchemy import Numeric, case, cast, func, select, text

from backend.client_ip import CLIENT_IP
from backend.config import get_settings
from backend.db.base import get_sessionmaker
from backend.db.models import CompanyProfile, PlatformAudit, PracticeSession, ServiceRate, Tenant, UsageEvent, User
from backend.services.auth import AuthError
from backend.services.platform_console import company, effective_limits

TENANT = ContextVar("usage_tenant", default=None)
SERVICE = ContextVar("usage_service", default="scenario")
HTTP_ATTEMPTS = ContextVar("usage_http_attempts", default=None)
SERVICE_QUOTAS = {
    "voice_seconds_month": ("stt", "seconds", "Đã hết hạn mức nhận dạng giọng nói trong tháng"),
    "tts_characters_month": ("tts", "_tts_characters", "Đã hết hạn mức tổng hợp giọng nói trong tháng"),
    "scenario_runs_month": ("scenario_action", "requests", "Đã hết hạn mức xử lý kịch bản trong tháng"),
    "ingestion_tokens_month": ("ingestion", "input_tokens", "Đã hết hạn mức nạp tài liệu trong tháng"),
}


@contextmanager
def service_scope(service):
    token = SERVICE.set(service)
    try:
        yield
    finally:
        SERVICE.reset(token)


class QuotaError(AuthError):
    status = 429


class ServiceDisabledError(AuthError):
    status = 403


@contextmanager
def tenant_scope(tenant_id):
    token = TENANT.set(tenant_id)
    try:
        yield
    finally:
        TENANT.reset(token)


def available(db, tenant_id, *, lock=False):
    if lock:
        db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
                   {"key": "capacity:" + tenant_id})
    query = select(Tenant).where(Tenant.id == tenant_id)
    tenant = db.scalar(query)
    row = db.get(CompanyProfile, tenant_id)
    today = datetime.now(UTC).date()
    if not tenant or not tenant.is_active or (row and (
        row.status in ("suspended", "terminated") or row.deleted_at or row.deletion_due_at
        or (row.starts_on and row.starts_on > today) or (row.ends_on and row.ends_on < today)
    )):
        raise ServiceDisabledError("Công ty chưa bắt đầu, đã hết hạn hoặc bị tạm ngưng")
    return effective_limits(db, tenant_id)


def enforce_users(db, tenant_id, *, adding=1):
    limits = available(db, tenant_id, lock=True)
    maximum = limits.get("active_users")
    if maximum is not None:
        used = db.scalar(select(func.count()).select_from(User).where(User.tenant_id == tenant_id,
                         User.role != "admin", User.is_active)) or 0
        if used + adding > maximum:
            raise QuotaError("Đã hết hạn mức tài khoản hoạt động của công ty")


def enforce_session(db, tenant_id):
    limits = available(db, tenant_id, lock=True)
    maximum = limits.get("sessions_month")
    if maximum is not None:
        start = datetime.now(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        live = select(func.count()).select_from(PracticeSession).where(
            PracticeSession.tenant_id == tenant_id, PracticeSession.started_at >= start).scalar_subquery()
        archived = select(func.count()).select_from(PlatformAudit).where(
            PlatformAudit.tenant_id == tenant_id, PlatformAudit.action == "usage.session_retained",
            PlatformAudit.created_at >= start).scalar_subquery()
        used = db.scalar(select(live + archived)) or 0
        if used >= maximum:
            raise QuotaError("Đã hết hạn mức phiên luyện trong tháng của công ty")


@contextmanager
def storage_write(store, key, size):
    from backend.services.storage import tenant_hash
    digest = key.split("/")[1]
    with get_sessionmaker()() as db:
        tenant_id = next((tid for tid in db.scalars(select(Tenant.id)) if tenant_hash(tid) == digest), None)
        if tenant_id is None:
            raise ServiceDisabledError("Không tìm thấy công ty của file tải lên")
        db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"), {"key": "storage:" + tenant_id})
        limits = available(db, tenant_id)
        maximum = limits.get("storage_bytes")
        if maximum is not None:
            objects = store.tenant_objects(tenant_id)
            used = sum(o.size for o in objects if o.object_name != key)
            if used + size > maximum:
                raise QuotaError("Đã hết dung lượng lưu trữ của công ty")
        yield
        db.commit()


def rates_for(db, service, provider, model):
    if service == "scenario_action":
        return {"requests": "0"}  # Logical workflow counter, not a provider request.
    service = "embedding" if service == "ingestion" else service
    rows = db.scalars(select(ServiceRate).where(ServiceRate.service == service, ServiceRate.provider == provider,
                                              ServiceRate.model == model)
                      .order_by(ServiceRate.created_at.desc(), ServiceRate.id.desc()))
    prices = {}
    for row in rows:
        prices.setdefault(row.unit, str(row.usd_per_unit))
    return prices


def cost_of(units, prices):
    quantities = {k: Decimal(str(v)) for k, v in units.items()
                  if k != "_tts_characters" and Decimal(str(v)) > 0}
    if not quantities or any(k not in prices for k in quantities):
        return None
    return sum((v * Decimal(prices[k]) for k, v in quantities.items()), Decimal(0)).quantize(Decimal("0.00000001"))


def service_quota_used(db, tenant_id, key, month):
    service, unit, _ = SERVICE_QUOTAS[key]
    quantity = UsageEvent.units[unit].astext
    if key == "tts_characters_month":
        quantity = func.coalesce(quantity, UsageEvent.units["characters"].astext)
    return db.scalar(select(func.coalesce(func.sum(cast(quantity, Numeric(24, 8))), 0)).where(
        UsageEvent.tenant_id == tenant_id, UsageEvent.created_at >= month,
        UsageEvent.service == service)) or Decimal(0)


TOKEN_UNITS = ("input_tokens", "cached_tokens", "cache_write_tokens", "output_tokens")


def ip_tokens_used(db, ip, since):
    """Token LLM của tài khoản test gọi từ IP này kể từ `since`; lượt đang chạy tính theo dự kiến."""
    terms = [func.coalesce(cast(UsageEvent.units[unit].astext, Numeric(24, 8)), 0) for unit in TOKEN_UNITS]
    return db.scalar(select(func.coalesce(func.sum(sum(terms[1:], terms[0])), 0))
                     .join(User, User.id == UsageEvent.actor_id)
                     .where(UsageEvent.client_ip == ip, UsageEvent.created_at >= since, User.is_test_account)) or Decimal(0)


def enforce_ip_tokens(db, actor_id, ip, estimate, now):
    limit = get_settings().showcase_ip_daily_tokens
    if not limit or not db.scalar(select(User.is_test_account).where(User.id == actor_id)):
        return
    db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"), {"key": "ip-tokens:" + ip})
    requested = sum(Decimal(str(estimate.get(unit, 0))) for unit in TOKEN_UNITS)
    if ip_tokens_used(db, ip, now - timedelta(hours=24)) + requested > limit:
        raise QuotaError("Đã dùng hết lượt dùng thử AI cho địa chỉ IP này trong 24 giờ; vui lòng quay lại sau")


@contextmanager
def scenario_action():
    with metered("scenario_action", "dealmind", "scenario-workflow", {"requests": 1}) as units:
        units["requests"] = 1
        yield


def begin_event(tenant_id, service, provider, model, estimate):
    now = datetime.now(UTC)
    with get_sessionmaker()() as db:
        db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
                   {"key": "usage:" + tenant_id})
        limits = available(db, tenant_id)
        prices = rates_for(db, service, provider, model)
        reserved = cost_of(estimate, prices)
        running = select(UsageEvent).where(UsageEvent.tenant_id == tenant_id, UsageEvent.service != "scenario_action", UsageEvent.status == "running",
                                          UsageEvent.expires_at > now)
        maximum = limits.get("concurrent_jobs")
        if service != "scenario_action" and maximum is not None and (db.scalar(select(func.count()).select_from(running.subquery())) or 0) >= maximum:
            raise QuotaError("Công ty đã đạt số tác vụ AI đồng thời cho phép")
        month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        budget = limits.get("budget_usd")
        if budget is not None:
            if reserved is None:
                raise QuotaError("Chưa đủ bảng giá để kiểm soát ngân sách AI; liên hệ quản trị nền tảng")
            month_events = (UsageEvent.tenant_id == tenant_id) & (UsageEvent.created_at >= month)
            unknown = ((UsageEvent.status == "running") & UsageEvent.reserved_usd.is_(None)) | (
                (UsageEvent.status != "running") & UsageEvent.cost_usd.is_(None))
            used, unpriced = db.execute(select(
                func.coalesce(func.sum(case((UsageEvent.status == "running", UsageEvent.reserved_usd),
                                            else_=UsageEvent.cost_usd)), 0),
                func.count().filter(unknown)).where(month_events)).one()
            if unpriced:
                raise QuotaError("Có chi phí chưa định giá trong tháng; cần đối soát trước khi dùng ngân sách")
            if used + reserved > Decimal(str(budget)):
                raise QuotaError("Đã hết ngân sách AI của công ty trong tháng")
        for key, (quota_service, unit, message) in SERVICE_QUOTAS.items():
            if service == quota_service and limits.get(key) is not None:
                quantity = estimate.get(unit, estimate.get("characters", 0) if service == "tts" else 0)
                if service_quota_used(db, tenant_id, key, month) + Decimal(str(quantity)) > limits[key]:
                    raise QuotaError(message)
        from backend.services.ai_tracing import REQUEST_ID
        from backend.services.platform_events import ACTOR, JOB_ID, SESSION_ID
        actor, ip = ACTOR.get(), CLIENT_IP.get()
        if actor and ip:
            enforce_ip_tokens(db, actor.id, ip, estimate, now)
        event = UsageEvent(request_id=REQUEST_ID.get(), actor_id=actor.id if actor else None, client_ip=ip,
                           session_id=SESSION_ID.get(), job_id=JOB_ID.get(), id=uuid4(), tenant_id=tenant_id, service=service, provider=provider, model=model,
                           units=estimate, rates=prices, reserved_usd=reserved, status="running",
                           expires_at=now + timedelta(minutes=15))
        db.add(event)
        db.commit()
        return event.id, prices


def track_usage_request(request):
    """Track all SDK retries without retaining URLs, headers, prompts or exception text."""
    attempts = HTTP_ATTEMPTS.get()
    if attempts is None:
        return
    attempt = {"connection_only": True, "failed": False}
    attempts.append(attempt)
    previous = request.extensions.get("trace")

    def trace(name, info):
        # Unknown/new transport events fail closed rather than assuming the request was never sent.
        if not name.startswith(("connection.connect_tcp.", "connection.connect_unix_socket.",
                                "connection.start_tls.", "connection.retry.")):
            attempt["connection_only"] = False
        if name in {"connection.connect_tcp.failed", "connection.connect_unix_socket.failed", "connection.start_tls.failed"}:
            attempt["failed"] = True
        if previous:
            previous(name, info)

    request.extensions["trace"] = trace


def finish_event(event_id, units, prices, elapsed, error):
    with get_sessionmaker()() as db:
        event = db.get(UsageEvent, event_id, with_for_update=True)
        if event is None:
            raise RuntimeError("MissingError usage reservation")
        if event.status != "running":
            return
        quota_units = {"_tts_characters": event.units["_tts_characters"]} if "_tts_characters" in event.units else {}
        event.units = {**(units or (event.units if event.service in ("stt", "ingestion", "scenario_action") else {})), **quota_units}
        event.cost_usd = cost_of(units, prices)
        attempts = HTTP_ATTEMPTS.get()
        # A final auth rejection cannot clear uncertainty from an earlier dispatched retry.
        if (not units and isinstance(error, AuthenticationError) and error.status_code == 401
                and (not attempts or all(a["connection_only"] and a["failed"] for a in attempts[:-1]))):
            event.cost_usd = Decimal("0")
            event.units = {}
        if (not units and isinstance(error, APIConnectionError) and attempts
                and all(a["connection_only"] and a["failed"] for a in attempts)):
            event.cost_usd = Decimal("0")
            event.units = {}
        event.latency_ms = max(0, int(elapsed * 1000))
        event.status = "error" if error else "success"
        event.error_code = type(error).__name__[:80] if error else None
        db.commit()


@contextmanager
def metered(service, provider, model, estimate):
    """Reserve before network work; persist incurred usage even if the caller rolls back."""
    tenant_id = TENANT.get()
    measured = {}
    if tenant_id is None:
        yield measured
        return
    event_id, prices = begin_event(tenant_id, service, provider, model, estimate)
    from backend.services.ai_tracing import span
    start, error = perf_counter(), None
    attempt_token = HTTP_ATTEMPTS.set([])
    try:
        run_type = "llm" if service in ("customer", "grader", "fact_check", "scenario") else "tool"
        with span(service, tenant_id=tenant_id, usage_event_id=str(event_id), provider=provider,
                  model=model, run_type=run_type) as run:
            try:
                yield measured
            finally:
                if run:
                    cost = cost_of(measured, prices)
                    run.add_metadata({**measured, **({"cost_usd": format(cost, "f")} if cost is not None else {})})
    except Exception as exc:
        error = exc
        raise
    finally:
        try:
            finish_event(event_id, measured, prices, perf_counter() - start, error)
        finally:
            HTTP_ATTEMPTS.reset(attempt_token)


def llm_estimate(messages, max_output):
    # UTF-8 bytes conservatively bound input tokens; include message framing overhead.
    return {"input_tokens": len(json.dumps(messages, ensure_ascii=False).encode("utf-8")) + 512,
            "output_tokens": max_output}


def llm_units(result):
    usage = getattr(result, "usage", None)
    if not usage:
        return {}
    details = getattr(usage, "prompt_tokens_details", None)
    prompt, output = getattr(usage, "prompt_tokens", None), getattr(usage, "completion_tokens", None)
    if not isinstance(prompt, int) or not isinstance(output, int):
        return {}
    cached = getattr(details, "cached_tokens", 0)
    cached = cached if isinstance(cached, int) else 0
    written = getattr(details, "cache_write_tokens", 0)
    written = written if isinstance(written, int) else 0
    return {"input_tokens": max(0, prompt - cached - written), "cached_tokens": cached,
            "cache_write_tokens": written, "output_tokens": output}


def completion(client, provider, *, method="create", service=None, **kwargs):
    messages = list(kwargs.get("messages", []))
    schema = kwargs.get("response_format")
    if hasattr(schema, "model_json_schema"):
        messages = [*messages, {"schema": schema.model_json_schema()}]
    estimate = llm_estimate(messages, kwargs.get("max_completion_tokens", kwargs.get("max_tokens", 4000)))
    # Cache writes cost more than fresh input for these configured models.
    if provider == "openai" and kwargs.get("model") in ("gpt-5.6-terra", "gpt-6-luna"):
        estimate["cache_write_tokens"] = estimate.pop("input_tokens")
    with metered(service or SERVICE.get(), provider, kwargs.get("model", "unknown"), estimate) as units:
        result = getattr(client.chat.completions, method)(**kwargs)
        units.update(llm_units(result))
        return result


def usage_report(db, *, tenant_id=None, since=None, until=None):
    now = datetime.now(UTC)
    month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    since, until = since or month, until or now + timedelta(seconds=1)
    if until <= since or until - since > timedelta(days=366):
        raise AuthError("Khoảng báo cáo phải từ 1 đến 366 ngày")
    if tenant_id:
        company(db, tenant_id)
    completed = UsageEvent.status != "running"
    def quantity(key):
        return cast(UsageEvent.units[key].astext, Numeric(24, 8))
    def total(expr, condition=completed):
        return func.coalesce(func.sum(expr).filter(condition), 0)
    columns = [
        func.count().label("requests"),
        func.count().filter(UsageEvent.status == "error").label("errors"),
        func.count().filter((UsageEvent.status == "running") & (UsageEvent.expires_at > now)).label("running"),
        func.count().filter((UsageEvent.status == "running") & (UsageEvent.expires_at <= now)).label("stale"),
        func.count().filter(completed & UsageEvent.cost_usd.is_(None)).label("unpriced"),
        total(UsageEvent.cost_usd).label("estimated_cost_usd"),
        func.percentile_disc(.95).within_group(UsageEvent.latency_ms).filter(completed).label("p95_ms"),
        (total(quantity("input_tokens")) + total(quantity("cached_tokens"))
         + total(quantity("cache_write_tokens"))).label("input_tokens"),
        total(quantity("output_tokens")).label("output_tokens"),
        total(quantity("seconds"), UsageEvent.service == "stt").label("voice_seconds"),
    ]
    def aggregate(group=None, start=since, end=until):
        query = select(*columns).where(UsageEvent.created_at >= start, UsageEvent.created_at < end)
        if tenant_id:
            query = query.where(UsageEvent.tenant_id == tenant_id)
        if group is not None:
            query = query.add_columns(group.label("group_key")).group_by(group).order_by(group)
        rows = []
        for row in db.execute(query).mappings():
            d = dict(row)
            d["estimated_cost_usd"] = str(d["estimated_cost_usd"])
            d["input_tokens"], d["output_tokens"] = int(d["input_tokens"]), int(d["output_tokens"])
            d["voice_seconds"] = float(d["voice_seconds"])
            rows.append(d)
        return rows
    companies = aggregate(UsageEvent.tenant_id)
    current = aggregate(UsageEvent.tenant_id, month, now + timedelta(seconds=1))
    alerts = []
    for row in current:
        tid = row["group_key"]
        budget = effective_limits(db, tid).get("budget_usd")
        if budget is not None and Decimal(row["estimated_cost_usd"]) >= Decimal(str(budget)) * Decimal("0.8"):
            alerts.append({"tenant_id": tid, "message": "Đã dùng ít nhất 80% ngân sách AI tháng hiện tại"})
        if row["stale"]:
            alerts.append({"tenant_id": tid, "message": f"{row['stale']} tác vụ quá hạn cần kiểm tra"})
        if row["unpriced"]:
            alerts.append({"tenant_id": tid, "message": f"{row['unpriced']} lượt chưa định giá trong tháng, cần đối soát"})
    def grouped(rows, key):
        return [{key: str(row.pop("group_key")), **row} for row in rows]
    day = func.date(func.timezone("UTC", UsageEvent.created_at))
    return {"since": since, "until": until, "summary": aggregate()[0], "alerts": alerts,
            "companies": grouped(companies, "tenant_id"),
            "services": grouped(aggregate(UsageEvent.service), "service"),
            "daily": grouped(aggregate(day), "date")}
