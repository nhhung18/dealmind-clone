"""Langfuse Cloud AI tracing and observability. Export failures never fail business operations."""

import json
import logging
import re
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from uuid import UUID, uuid4

import httpx
from langfuse import Langfuse, propagate_attributes

from backend.config import get_settings
from backend.services.auth import AuthError
from backend.services.platform_console import MissingError

logger = logging.getLogger(__name__)
CURRENT = ContextVar("ai_trace", default=None)
REQUEST_ID = ContextVar("ai_request_id", default=None)
NAMES = {
    "practice.start", "practice.turn", "practice.end", "evaluation", "fact_check", "retrieval",
    "scoring", "document.index", "scenario", "scenario.build", "voice", "customer", "grader",
    "embedding", "stt", "tts", "avatar", "classification",
}
IDS = {
    "tenant_id", "session_id", "request_id", "usage_event_id", "actor_id", "job_id",
    "provider", "model", "error_code",
}
QUANTITIES = {"input_tokens", "cached_tokens", "output_tokens", "seconds", "characters", "requests"}
_export_state = {"last_error_at": None, "last_error_code": None}


class TracingUnavailableError(AuthError):
    status = 503


class TraceSpan:
    """Wrapper around Langfuse observation to provide uniform interface across callers."""

    def __init__(self, raw_span, *, id=None, trace_id=None, parent_id=None, name="", metadata=None):
        self.raw = raw_span
        self.id = str(id or getattr(raw_span, "id", uuid4()))
        self.trace_id = str(trace_id or getattr(raw_span, "trace_id", self.id))
        self.parent_run_id = str(parent_id) if parent_id else None
        self.name = name
        self.metadata = metadata or {}
        self.error = None
        self.extra = {"metadata": self.metadata}

    def add_metadata(self, data):
        clean = safe_metadata(data)
        self.metadata.update(clean)
        self.extra["metadata"] = self.metadata
        if self.raw:
            try:
                usage_details = {}
                if "input_tokens" in clean:
                    usage_details["input"] = int(clean["input_tokens"])
                if "output_tokens" in clean:
                    usage_details["output"] = int(clean["output_tokens"])
                if "cached_tokens" in clean:
                    usage_details["cache_read"] = int(clean["cached_tokens"])
                kwargs = {"metadata": clean}
                if usage_details:
                    kwargs["usage_details"] = usage_details
                if "cost_usd" in clean:
                    try:
                        kwargs["cost_details"] = {"total": float(clean["cost_usd"])}
                    except Exception:
                        pass
                self.raw.update(**kwargs)
            except Exception as exc:
                _export_failed(exc)


def safe_metadata(metadata):
    out = {"privacy": "metadata_only_v1"}
    if metadata.get("application") == "dealmind":
        out["application"] = "dealmind"
    if metadata.get("environment") in ("development", "production", "test"):
        out["environment"] = metadata["environment"]
    for key in IDS:
        value = str(metadata.get(key, ""))
        if re.fullmatch(r"[A-Za-z0-9_./:-]{1,120}", value):
            out[key] = value
    for key in QUANTITIES:
        value = metadata.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value < 10**15:
            out[key] = value
    value = str(metadata.get("cost_usd", ""))
    if re.fullmatch(r"\d+(?:\.\d{1,12})?", value):
        out["cost_usd"] = value
    return out


def _export_failed(exc):
    _export_state.update(last_error_at=datetime.now(UTC).isoformat(), last_error_code=type(exc).__name__)
    logger.warning("AI trace export unavailable (%s)", type(exc).__name__)


@lru_cache(maxsize=1)
def get_client():
    s = get_settings()
    if not s.langfuse_public_key.strip() or not s.langfuse_secret_key.strip() \
       or s.langfuse_public_key.startswith("your-"):
        return None
    try:
        return Langfuse(
            public_key=s.langfuse_public_key,
            secret_key=s.langfuse_secret_key,
            host=s.langfuse_host,
            debug=False,
        )
    except Exception as exc:
        _export_failed(exc)
        return None


def configuration():
    s = get_settings()
    configured = bool(
        s.langfuse_public_key.strip()
        and s.langfuse_secret_key.strip()
        and not s.langfuse_public_key.startswith("your-")
    )
    return {
        "enabled": s.langfuse_tracing,
        "configured": configured,
        "project": "dealmind",
        "environment": s.app_env,
        "host": s.langfuse_host,
        "privacy": "metadata_only_v1",
        **_export_state,
    }


def fail_current(code):
    run = CURRENT.get()
    if run:
        run.error = code
        run.add_metadata({"error_code": code})
        if run.raw:
            try:
                run.raw.update(level="ERROR", status_message=code)
            except Exception as exc:
                _export_failed(exc)


@contextmanager
def span(name, *, tenant_id=None, session_id=None, force_root=False, run_type="chain", **metadata):
    from backend.services.platform_events import ACTOR, JOB_ID, SESSION_ID

    actor = ACTOR.get()
    metadata = {
        **({"actor_id": str(actor.id)} if actor else {}),
        **({"job_id": str(JOB_ID.get())} if JOB_ID.get() else {}),
        **metadata,
    }
    if session_id is None:
        session_id = SESSION_ID.get()
    parent = CURRENT.get()
    tenant_id = tenant_id or (parent.metadata.get("tenant_id") if parent else None)
    s = get_settings()
    client = None
    try:
        if s.langfuse_tracing and tenant_id:
            client = get_client()
    except Exception as exc:
        _export_failed(exc)
        client = None

    name = name if name in NAMES else "scenario"
    inherited = parent.metadata if parent else {}
    if inherited.get("tenant_id") != tenant_id:
        inherited = {}
    inherited = {k: v for k, v in inherited.items() if k in ("tenant_id", "session_id", "request_id")}

    data = safe_metadata({
        **inherited,
        **metadata,
        "tenant_id": tenant_id,
        **({"session_id": str(session_id)} if session_id is not None else {}),
        "request_id": str(REQUEST_ID.get() or inherited.get("request_id") or uuid4()),
        "application": "dealmind",
        "environment": s.app_env,
    })

    as_type = "generation" if run_type == "llm" else "span"
    obs_cm = None
    prop_cm = None
    raw_span = None

    if client:
        try:
            is_root = force_root or not parent or inherited.get("tenant_id") != tenant_id
            if is_root:
                prop_cm = propagate_attributes(
                    user_id=tenant_id,
                    session_id=str(session_id) if session_id is not None else None,
                    environment=s.app_env,
                    tags=[s.app_env],
                )
                prop_cm.__enter__()
                obs_cm = client.start_as_current_observation(
                    name=name,
                    as_type=as_type,
                    metadata=data,
                    model=metadata.get("model"),
                )
                raw_span = obs_cm.__enter__()
            else:
                obs_cm = client.start_as_current_observation(
                    name=name,
                    as_type=as_type,
                    metadata=data,
                    model=metadata.get("model"),
                )
                raw_span = obs_cm.__enter__()
        except Exception as exc:
            _export_failed(exc)
            obs_cm = None
            raw_span = None

    parent_id = parent.id if (parent and not force_root and inherited.get("tenant_id") == tenant_id) else None
    run = TraceSpan(
        raw_span,
        id=getattr(raw_span, "id", None),
        trace_id=getattr(raw_span, "trace_id", None) or (parent.trace_id if parent_id else None),
        parent_id=parent_id,
        name=name,
        metadata=data,
    )

    token = CURRENT.set(run)
    try:
        yield run
    except BaseException as exc:
        run.error = type(exc).__name__
        run.add_metadata({"error_code": type(exc).__name__})
        if raw_span:
            try:
                raw_span.update(level="ERROR", status_message=type(exc).__name__)
            except Exception as e:
                _export_failed(e)
        raise
    finally:
        CURRENT.reset(token)
        if obs_cm:
            try:
                obs_cm.__exit__(None, None, None)
            except Exception as exc:
                _export_failed(exc)
        if prop_cm:
            try:
                prop_cm.__exit__(None, None, None)
            except Exception as exc:
                _export_failed(exc)


def _observation_to_run(obs):
    meta = obs.get("metadata") or {}
    level = obs.get("level", "DEFAULT")
    start_time = obs.get("startTime")
    end_time = obs.get("endTime")
    status = "error" if level == "ERROR" else ("success" if end_time else "pending")
    elapsed = None
    if start_time and end_time:
        try:
            t0 = datetime.fromisoformat(start_time.replace("Z", "+00:00"))
            t1 = datetime.fromisoformat(end_time.replace("Z", "+00:00"))
            elapsed = max(0, int((t1 - t0).total_seconds() * 1000))
        except Exception:
            pass

    usage_details = obs.get("usageDetails") or {}
    def quantity(legacy, native, metadata):
        for value in (obs.get(legacy), usage_details.get(native), meta.get(metadata)):
            if value is not None:
                return value
        return None
    in_tokens = quantity("inputUsage", "input", "input_tokens")
    out_tokens = quantity("outputUsage", "output", "output_tokens")
    cached_tokens = quantity("cachedUsage", "cache_read", "cached_tokens")
    cost = obs.get("totalCost")

    cleaned_meta = safe_metadata({
        **meta,
        "tenant_id": obs.get("userId") or meta.get("tenant_id", "") or "Toàn cục",
        "session_id": obs.get("sessionId") or meta.get("session_id", ""),
        "input_tokens": in_tokens,
        "output_tokens": out_tokens,
        "cached_tokens": cached_tokens,
        "model": obs.get("providedModelName") or obs.get("model") or meta.get("model", ""),
        **({"cost_usd": str(cost)} if cost is not None else {}),
    })

    return {
        "id": str(obs.get("id")),
        "trace_id": str(obs.get("traceId") or obs.get("id")),
        "parent_id": str(obs.get("parentObservationId")) if obs.get("parentObservationId") else None,
        "name": obs.get("name") or "AI step",
        "status": status,
        "started_at": start_time,
        "latency_ms": elapsed,
        "metadata": cleaned_meta,
    }


def _scope_filters(config, target_env=None):
    filters = [
        {"type": "stringObject", "column": "metadata", "key": "application", "operator": "=", "value": "dealmind"},
    ]
    env = target_env or config.get("environment")
    if env and env != "all":
        filters.extend([
            {"type": "stringObject", "column": "metadata", "key": "environment", "operator": "=", "value": env},
            {"type": "stringOptions", "column": "environment", "operator": "any of", "value": [env]},
        ])
    return filters


def _belongs(obs, config, target_env=None):
    meta = obs.get("metadata") or {}
    env = target_env or config.get("environment")
    if meta.get("application") != "dealmind":
        return False
    if env and env != "all":
        if meta.get("environment") != env or obs.get("environment", env) != env:
            return False
    tenant = obs.get("userId") or meta.get("tenant_id")
    if not tenant:
        return False
    return True


def _read_observations(params):
    s = get_settings()
    for attempt in range(2):
        try:
            response = httpx.get(
                f"{s.langfuse_host.rstrip('/')}/api/public/v2/observations",
                auth=(s.langfuse_public_key, s.langfuse_secret_key), params=params, timeout=25.0,
            )
            if response.status_code != 200:
                raise TracingUnavailableError("Không đọc được trace từ Langfuse")
            return response.json()
        except (httpx.ConnectTimeout, httpx.ReadTimeout) as exc:
            if attempt == 1:
                _export_failed(exc)
                raise TracingUnavailableError("Quá thời gian kết nối tới Langfuse") from exc
        except TracingUnavailableError:
            raise
        except Exception as exc:
            _export_failed(exc)
            raise TracingUnavailableError("Không đọc được trace từ Langfuse") from exc
    raise TracingUnavailableError("Không đọc được trace từ Langfuse")


def list_traces(*, tenant_id=None, session_id=None, request_id=None, status=None,
                environment=None, since=None, until=None, limit=50, page=1):
    config = configuration()
    now = datetime.now(UTC)
    since, until = since or now - timedelta(days=7), until or now + timedelta(seconds=1)
    if until <= since or until - since > timedelta(days=31):
        raise AuthError("Khoảng tracing phải từ 1 đến 31 ngày")

    active_env = environment or ("test" if config.get("environment") == "test" else "all")

    result = {
        "configuration": config,
        "items": [],
        "since": since.isoformat(),
        "until": until.isoformat(),
        "limit": limit,
        "page": page,
        "environment": active_env,
        "connection": "not_checked",
        "message": None,
    }
    if not config["configured"]:
        result.update(connection="not_configured", message="Chưa cấu hình khóa Langfuse trên máy chủ.")
        return result

    s = get_settings()
    params = {
        "fromStartTime": since.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "toStartTime": until.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "fields": "core,basic,metadata,metrics,usage,model",
        "limit": limit,
        "page": page,
        "isRootObservation": "true",
    }
    if tenant_id:
        params["userId"] = tenant_id
    if session_id:
        params["sessionId"] = str(session_id)
    if status == "error":
        params["level"] = "ERROR"
    elif status == "success":
        params["level"] = "DEFAULT"

    filters = _scope_filters(config, active_env) + [
        {"type": "datetime", "column": "startTime", "operator": ">=", "value": since.isoformat()},
        {"type": "datetime", "column": "startTime", "operator": "<", "value": until.isoformat()},
        {"type": "boolean", "column": "isRootObservation", "operator": "=", "value": True},
    ]
    for column, value in (("userId", tenant_id), ("sessionId", str(session_id) if session_id else None)):
        if value is not None:
            filters.append({"type": "string", "column": column, "operator": "=", "value": value})
    if request_id:
        filters.append({"type": "stringObject", "column": "metadata", "key": "request_id", "operator": "=", "value": str(request_id)})
    if status == "error":
        filters.append({"type": "stringOptions", "column": "level", "operator": "any of", "value": ["ERROR"]})
    elif status in ("pending", "success"):
        filters.extend([
            {"type": "stringOptions", "column": "level", "operator": "none of", "value": ["ERROR"]},
            {"type": "null", "column": "endTime", "operator": "is null" if status == "pending" else "is not null", "value": ""},
        ])
    params["filter"] = json.dumps(filters)

    url = f"{s.langfuse_host.rstrip('/')}/api/public/v2/observations"
    resp = None
    for attempt in range(2):
        try:
            resp = httpx.get(
                url,
                auth=(s.langfuse_public_key, s.langfuse_secret_key),
                params=params,
                timeout=25.0,
            )
            break
        except (httpx.ConnectTimeout, httpx.ReadTimeout) as exc:
            if attempt == 1:
                _export_failed(exc)
                result.update(connection="error", message="Không đọc được Langfuse (quá thời gian chờ kết nối); kiểm tra kết nối mạng máy chủ.")
                return result
        except Exception as exc:
            _export_failed(exc)
            result.update(connection="error", message="Không đọc được Langfuse; kiểm tra kết nối mạng máy chủ.")
            return result

    if resp is not None and resp.status_code == 200:
        data = resp.json().get("data", [])
        items = [_observation_to_run(o) for o in data if _belongs(o, config, active_env)]
        if tenant_id:
            items = [it for it in items if it["metadata"].get("tenant_id") == tenant_id]
        if session_id:
            items = [it for it in items if it["metadata"].get("session_id") == str(session_id)]
        if status:
            items = [it for it in items if it["status"] == status]
        if request_id:
            items = [it for it in items if it["metadata"].get("request_id") == str(request_id)]
        result["items"] = items
        result["connection"] = "connected"
    elif resp is not None and resp.status_code in (401, 403):
        result.update(connection="error", message="Khóa Langfuse không hợp lệ hoặc không có quyền truy cập.")
    elif resp is not None and resp.status_code == 404:
        result.update(connection="project_missing", message="Không tìm thấy dự án trên Langfuse.")
    elif resp is not None:
        result.update(connection="error", message=f"Không đọc được Langfuse (mã phản hồi {resp.status_code}).")

    return result


def trace_detail(trace_id: str | UUID):
    config = configuration()
    if not config["configured"]:
        raise TracingUnavailableError("Chưa cấu hình Langfuse trên máy chủ")

    target_id = str(trace_id)
    active_env = "test" if config.get("environment") == "test" else "all"
    params = {
        "traceId": target_id,
        "fields": "core,basic,metadata,metrics,usage,model",
        "limit": 201,
        "filter": json.dumps(_scope_filters(config, active_env) + [
            {"type": "string", "column": "traceId", "operator": "=", "value": target_id},
        ]),
    }

    try:
        body = _read_observations(params)
        data = body.get("data", [])

        if not data:
            filter_query = _scope_filters(config, active_env) + [{"type": "string", "column": "id", "operator": "=", "value": target_id}]
            obs_data = _read_observations({
                    "filter": json.dumps(filter_query),
                    "fields": params["fields"],
                    "limit": 1,
                }).get("data", [])
            if obs_data and _belongs(obs_data[0], config, active_env) and obs_data[0].get("traceId"):
                real_tid = obs_data[0]["traceId"]
                params.update(traceId=real_tid, filter=json.dumps(_scope_filters(config, active_env) + [
                    {"type": "string", "column": "traceId", "operator": "=", "value": real_tid},
                ]))
                body = _read_observations(params)
                data = body.get("data", [])

        cursors = set()
        while data and len(data) < 201 and body.get("meta", {}).get("cursor"):
            cursor = body["meta"]["cursor"]
            if cursor in cursors:
                raise TracingUnavailableError("Phân trang Langfuse không tiến triển")
            cursors.add(cursor)
            params.update(cursor=cursor, limit=201 - len(data))
            body = _read_observations(params)
            page = body.get("data", [])
            if not page:
                break
            data.extend(page)

        data = [o for o in data if _belongs(o, config) and o.get("traceId") == params["traceId"]]

        if not data:
            raise MissingError("Không tìm thấy trace thuộc ứng dụng và môi trường này")
        root = next((o for o in data if o.get("isRootObservation") or not o.get("parentObservationId")), None)
        if root is None:
            params.pop("cursor", None)
            root_filters = json.loads(params["filter"]) + [
                {"type": "boolean", "column": "isRootObservation", "operator": "=", "value": True},
            ]
            roots = _read_observations({**params, "filter": json.dumps(root_filters), "limit": 1}).get("data", [])
            root = next((o for o in roots if _belongs(o, config) and o.get("traceId") == params["traceId"]
                         and (o.get("isRootObservation") or not o.get("parentObservationId"))), None)
        if root is None:
            raise MissingError("Không tìm thấy trace thuộc ứng dụng và môi trường này")
        tenant_id = (root.get("metadata") or {}).get("tenant_id")
        scoped = [o for o in data if (o.get("metadata") or {}).get("tenant_id") == tenant_id and o["id"] != root["id"]]
        runs = [_observation_to_run(o) for o in [root, *scoped[:199]]]
        runs.sort(key=lambda r: (r["started_at"] or "", r["id"]))

        return {
            "root": _observation_to_run(root),
            "runs": runs,
            "truncated": len(scoped) > 199 or len(data) > 200 or bool(body.get("meta", {}).get("cursor")),
        }
    except MissingError:
        raise
    except Exception as exc:
        if isinstance(exc, TracingUnavailableError):
            raise
        raise TracingUnavailableError("Không đọc được trace từ Langfuse") from exc
