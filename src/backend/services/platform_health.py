"""Bounded, non-generating provider probes; never store headers or response bodies."""
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from time import perf_counter

import httpx
from sqlalchemy import select, text

from backend.config import get_settings
from backend.db.models import ServiceHealth
from backend.services.platform_console import row_out


def probe(service, url, headers, configured):
    if not configured:
        return {"service": service, "status": "not_configured", "latency_ms": None, "error_code": None}
    started = perf_counter()
    try:
        response = httpx.get(url, headers=headers, timeout=3, follow_redirects=False)
        status = "authenticated" if response.is_success else "error"
        error = None if response.is_success else "HTTP" + str(response.status_code)
    except httpx.HTTPError as exc:
        status, error = "error", type(exc).__name__
    return {"service": service, "status": status, "latency_ms": round((perf_counter() - started) * 1000), "error_code": error}


def checks(db):
    now = datetime.now(UTC)
    recent = list(db.scalars(select(ServiceHealth).where(ServiceHealth.checked_at > now - timedelta(seconds=60))
                           .order_by(ServiceHealth.checked_at.desc())))
    if not recent and db.scalar(text("SELECT pg_try_advisory_xact_lock(480004)")):
        cfg = get_settings()
        specs = [("openai", "https://api.openai.com/v1/models", {"Authorization": "Bearer " + cfg.openai_api_key}, bool(cfg.openai_api_key)),
                 ("gemini", "https://generativelanguage.googleapis.com/v1beta/models", {"x-goog-api-key": cfg.gemini_api_key}, bool(cfg.gemini_api_key)),
                 ("elevenlabs", "https://api.elevenlabs.io/v1/user", {"xi-api-key": cfg.elevenlabs_api_key}, bool(cfg.elevenlabs_api_key))]
        with ThreadPoolExecutor(max_workers=3) as pool:
            values = list(pool.map(lambda args: probe(*args), specs))
        for value in values:
            row = ServiceHealth(**value, checked_at=now)
            db.add(row)
            recent.append(row)
        db.commit()
    if not recent:
        return [{"service": name, "status": "checking", "latency_ms": None} for name in ("openai", "gemini", "elevenlabs")]
    latest = {}
    for row in recent:
        latest.setdefault(row.service, row_out(row))
    return list(latest.values())
