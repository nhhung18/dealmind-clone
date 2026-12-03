"""Log mỗi HTTP request: ai gọi, endpoint nào, kết quả, kèm request/response body đã che dữ liệu nhạy cảm.

Middleware ASGI thuần: chỉ chép lại tối đa `limit` byte mỗi chiều, không gom response nên SSE/audio vẫn stream.
"""
import json
import logging
import time
from urllib.parse import parse_qsl, urlencode

logger = logging.getLogger("dealmind.request")

SENSITIVE = ("password", "token", "secret", "authorization", "cookie", "api_key", "apikey", "credential")
TEXT_TYPES = ("application/json", "application/x-www-form-urlencoded", "text/plain", "application/problem+json")
SKIP_PATHS = ("/health", "/ready", "/favicon.ico")
MASK = "***"


def _sensitive(key: str) -> bool:
    return any(word in key.lower() for word in SENSITIVE)


def redact(value):
    if isinstance(value, dict):
        return {k: MASK if _sensitive(str(k)) else redact(v) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value


def redact_query(query: str) -> str:
    pairs = parse_qsl(query, keep_blank_values=True)
    return urlencode([(k, MASK if _sensitive(k) else v) for k, v in pairs], safe=MASK)


def render_body(raw: bytes, size: int, content_type: str, limit: int) -> str:
    """Body dạng text đã che trường nhạy cảm; body nhị phân/stream chỉ ghi loại và kích thước."""
    if not size:
        return "-"
    media = content_type.split(";")[0].strip().lower()
    if not media.endswith("json") and media not in TEXT_TYPES:
        return f"<{media or 'unknown'} {size} bytes>"
    if size > len(raw):  # đã bị cắt khi chép: không parse được JSON đầy đủ
        return raw[:limit].decode("utf-8", "replace") + f"...<{size} bytes>"
    text = raw.decode("utf-8", "replace")
    if media.endswith("json"):
        try:
            text = json.dumps(redact(json.loads(text)), ensure_ascii=False, separators=(",", ":"))
        except ValueError:
            pass
    elif media == "application/x-www-form-urlencoded":
        text = redact_query(text)
    return text if len(text) <= limit else text[:limit] + f"...<{size} bytes>"


def _header(headers, name: bytes) -> str:
    return next((v.decode("latin-1") for k, v in headers if k.lower() == name), "")


class RequestLogMiddleware:
    def __init__(self, app, limit: int = 2000):
        self.app = app
        self.limit = limit

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"] in SKIP_PATHS:
            return await self.app(scope, receive, send)
        started = time.perf_counter()
        # Chép thừa vài byte so với limit để phân biệt body vừa đủ và body bị cắt
        cap = self.limit + 1 if self.limit else 0
        req = {"raw": bytearray(), "size": 0}
        resp = {"raw": bytearray(), "size": 0, "status": 500, "type": ""}

        async def receive_logged():
            message = await receive()
            if message["type"] == "http.request":
                chunk = message.get("body", b"")
                req["size"] += len(chunk)
                if len(req["raw"]) < cap:
                    req["raw"] += chunk[:cap - len(req["raw"])]
            return message

        async def send_logged(message):
            if message["type"] == "http.response.start":
                resp["status"] = message["status"]
                resp["type"] = _header(message.get("headers", []), b"content-type")
            elif message["type"] == "http.response.body":
                chunk = message.get("body", b"")
                resp["size"] += len(chunk)
                if len(resp["raw"]) < cap:
                    resp["raw"] += chunk[:cap - len(resp["raw"])]
            await send(message)

        error = None
        try:
            await self.app(scope, receive_logged, send_logged)
        except Exception as exc:
            error = type(exc).__name__
            raise
        finally:
            self._log(scope, req, resp, started, error)

    def _log(self, scope, req, resp, started, error):
        state = scope.get("state") or {}
        identity = state.get("auth_identity")
        if identity:
            user_id, tenant_id, role = identity
            who = f"user={user_id} email={state.get('auth_email', '-')} tenant={tenant_id} role={role}"
        else:
            who = "user=anonymous"
        query = scope.get("query_string", b"").decode("latin-1")
        path = scope["path"] + (f"?{redact_query(query)}" if query else "")
        route = getattr(scope.get("route"), "path", None)
        status = resp["status"]
        parts = [f"request_id={state.get('request_id', '-')}", f"ip={state.get('client_ip') or '-'}", who, f"{scope['method']} {path}",
                 f"-> {status}", f"({(time.perf_counter() - started) * 1000:.0f} ms)"]
        if route and route != scope["path"]:
            parts.append(f"route={route}")
        if error:
            parts.append(f"error={error}")
        if self.limit:
            req_type = _header(scope.get("headers", []), b"content-type")
            parts.append(f"req={render_body(bytes(req['raw']), req['size'], req_type, self.limit)}")
            parts.append(f"resp={render_body(bytes(resp['raw']), resp['size'], resp['type'], self.limit)}")
        level = logging.ERROR if status >= 500 or error else logging.WARNING if status >= 400 else logging.INFO
        logger.log(level, " ".join(parts))
