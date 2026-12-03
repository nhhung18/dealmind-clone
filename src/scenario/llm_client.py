"""Client LLM dùng chung cho mọi lời gọi model của agent kịch bản.

Hai nhà cung cấp, chọn bằng LLM_PROVIDER trong .env:

    openai — GPT-4.1 / GPT-5.x / GPT-6 Luna
    gemini — gọi qua endpoint tương thích OpenAI của Google, dùng SDK openai

Key đọc qua Settings (pydantic-settings đọc `.env`), không qua `os.environ`:
`OpenAI()` không truyền key thì chỉ đọc biến môi trường của tiến trình, còn `.env`
chỉ đi vào Settings — chạy `uvicorn src.main:app` thường thì mọi lời gọi model hỏng.

Chỗ Gemini khác OpenAI, đã đo thực tế trên endpoint tương thích (29/09/2026):
  - không nhận tham số `seed` (lỗi 400) → chỉ gửi seed cho OpenAI
  - token "suy nghĩ" tính vào max_completion_tokens → cộng thêm khoảng dư, không thì JSON bị cắt
  - model Flash hay trả 503 "high demand" → SDK tự thử lại, vẫn lỗi thì gọi model dự phòng
  - dòng gemini-2.5 đã đóng với người dùng mới → mặc định dùng dòng 3.x

Dòng GPT-5.x của OpenAI là model suy nghĩ, đã đo trên key dự án (29/09/2026, gpt-5.6-luna/terra/sol):
  - temperature khác 1 bị từ chối (400), trừ khi reasoning_effort="none"
  - reasoning_effort nhận none/low/…, không nhận "minimal" (gpt-5 bản 5.0 thì ngược lại)
  - token suy nghĩ nằm trong max_completion_tokens và tính tiền như output
    → vai chạy trong phiên luyện để "none", trích claim / dựng cây để "low" kèm khoảng dư
"""

from __future__ import annotations

import logging
import os
from functools import lru_cache
from types import SimpleNamespace
from typing import Any, Literal

from openai import DefaultHttpxClient, InternalServerError, NotFoundError, OpenAI

from src.config import get_settings

logger = logging.getLogger(__name__)

Role = Literal["extract", "build", "grader", "customer", "router"]
SEED = 20260927
GEMINI_THINKING_HEADROOM = 2048
OPENAI_REASONING_HEADROOM = 4096
# Mức suy nghĩ mặc định — ghi đè cho mọi vai bằng OPENAI_REASONING_EFFORT
DEFAULT_EFFORT: dict[str, str] = {"extract": "low", "build": "low", "grader": "none", "customer": "none", "router": "none"}

DEFAULT_MODELS: dict[str, dict[str, str]] = {
    # GPT-4.1 mini giữ độ trễ phù hợp cho phiên luyện; từng vai vẫn ghi đè qua SCENARIO_*_MODEL.
    "openai": {
        "extract": "gpt-4.1-mini",
        "build": "gpt-4.1-mini",
        "grader": "gpt-4.1-mini",
        "customer": "gpt-4.1-mini",
        "router": "gpt-4.1-mini",
    },
    # Flash-Lite: có hạn mức miễn phí, ~2 giây mỗi lời gọi. Muốn dựng cây / chấm điểm bằng
    # model mạnh hơn thì đặt SCENARIO_BUILD_MODEL / SCENARIO_GRADER_MODEL = gemini-3.5-flash.
    "gemini": {
        "extract": "gemini-3.5-flash-lite",
        "build": "gemini-3.5-flash-lite",
        "grader": "gemini-3.5-flash-lite",
        "customer": "gemini-3.5-flash-lite",
        "router": "gemini-3.5-flash-lite",
    },
}
ROLE_ENV: dict[str, str] = {
    "extract": "SCENARIO_EXTRACT_MODEL",
    "build": "SCENARIO_BUILD_MODEL",
    "grader": "SCENARIO_GRADER_MODEL",
    "customer": "SCENARIO_CUSTOMER_MODEL",
    "router": "SCENARIO_ROUTER_MODEL",
}


class LLMNotConfiguredError(RuntimeError):
    """Thiếu key của nhà cung cấp đang chọn — lỗi cấu hình, không phải lỗi của model."""


def provider() -> str:
    return get_settings().llm_provider


_warned: set[str] = set()


def _family(model: str) -> str:
    return "gemini" if model.startswith("gemini") else "openai"


def model_for(role: Role) -> str:
    """Biến môi trường của tiến trình → dòng SCENARIO_*_MODEL trong .env → mặc định của nhà cung cấp.

    Model thuộc nhà cung cấp khác bị bỏ qua: đổi LLM_PROVIDER mà quên sửa SCENARIO_*_MODEL
    thì vẫn chạy được, không gửi tên model OpenAI sang Gemini.
    """
    env = ROLE_ENV[role]
    override = os.getenv(env) or getattr(get_settings(), env.lower(), "")
    if override and _family(override) == provider():
        return override
    if override and env not in _warned:
        _warned.add(env)
        logger.warning("%s=%s không thuộc nhà cung cấp %s — dùng model mặc định", env, override, provider())
    return DEFAULT_MODELS[provider()][role]


def is_reasoning_model(model: str) -> bool:
    """GPT-5.x (trừ bản *-chat), GPT-6 Luna và dòng o: suy nghĩ trước khi trả lời."""
    return (model.startswith(("gpt-5", "gpt-6-luna")) and "chat" not in model) or model[:2] in ("o1", "o3", "o4")


def reasoning_effort_for(role: Role, model: str) -> str:
    effort = get_settings().openai_reasoning_effort or DEFAULT_EFFORT[role]
    gpt5_0 = model == "gpt-5" or model.startswith("gpt-5-")  # gpt-5, gpt-5-mini, gpt-5-nano
    if gpt5_0 and effort == "none":
        return "minimal"
    if not gpt5_0 and effort == "minimal":
        return "low" if model.startswith("o") else "none"
    if model.startswith("o") and effort == "none":
        return "low"
    return effort


def completion_kwargs(
    role: Role, *, max_tokens: int, deterministic: bool, temperature: float | None = None
) -> dict[str, Any]:
    """Tham số khác nhau giữa nhà cung cấp và dòng model. Gọi: create(**completion_kwargs(...), messages=...)."""
    model = model_for(role)
    kw: dict[str, Any] = {"model": model, "max_completion_tokens": max_tokens}
    if provider() == "openai":
        if deterministic:
            kw["seed"] = SEED
        if not is_reasoning_model(model):
            if temperature is not None:
                kw["temperature"] = temperature
            return kw
        effort = reasoning_effort_for(role, model)
        kw["reasoning_effort"] = effort
        if effort == "none":
            if temperature is not None:
                kw["temperature"] = temperature
        elif effort != "minimal":
            kw["max_completion_tokens"] = max_tokens + OPENAI_REASONING_HEADROOM
        return kw
    if temperature is not None:
        kw["temperature"] = temperature
    kw["max_completion_tokens"] = max_tokens + GEMINI_THINKING_HEADROOM
    effort = get_settings().gemini_reasoning_effort
    if effort:
        kw["reasoning_effort"] = effort
    return kw


def usage_of(res: Any) -> dict[str, int]:
    """Token của một lời gọi. `completion` đã gồm `reasoning`; `cached` và `cache_write` nằm trong `prompt`."""
    u = getattr(res, "usage", None)
    if not u:
        return {}
    out = {"prompt": u.prompt_tokens or 0, "completion": u.completion_tokens or 0}
    pd, cd = getattr(u, "prompt_tokens_details", None), getattr(u, "completion_tokens_details", None)
    for key, obj, attr in (("cached", pd, "cached_tokens"), ("cache_write", pd, "cache_write_tokens"),
                           ("reasoning", cd, "reasoning_tokens")):
        if value := getattr(obj, attr, None):
            out[key] = value
    return out


class _FallbackClient:
    """Model chính quá tải (503) hoặc bị gỡ (404) sau khi SDK đã tự thử lại → gọi model dự phòng.
    Bài tập không được đứng lại chỉ vì một model đang đông."""

    def __init__(self, inner: OpenAI, fallback_model: str):
        self._inner = inner
        self._fallback = fallback_model
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create, parse=self._parse))

    def with_options(self, **kwargs: Any) -> _FallbackClient:
        return _FallbackClient(self._inner.with_options(**kwargs), self._fallback)

    def _parse(self, **kw: Any) -> Any:
        from backend.services.platform_usage import completion
        return completion(self._inner, provider(), method="parse", **kw)

    def _create(self, **kw: Any) -> Any:
        from backend.services.platform_usage import completion
        try:
            return completion(self._inner, provider(), **kw)
        except (InternalServerError, NotFoundError) as e:
            if not self._fallback or kw.get("model") == self._fallback:
                raise
            logger.warning("Model %s lỗi (%s) — chuyển sang %s", kw.get("model"), type(e).__name__, self._fallback)
            # Mức suy nghĩ hợp lệ khác nhau giữa các model — để model dự phòng tự quyết
            retry = {k: v for k, v in kw.items() if k != "reasoning_effort"}
            return completion(self._inner, provider(), **{**retry, "model": self._fallback})


@lru_cache
def chat_client() -> Any:
    """Một client cho cả app: dùng lại kết nối, an toàn khi gọi từ nhiều thread."""
    s = get_settings()
    from backend.services.platform_usage import track_usage_request
    if s.llm_provider == "gemini":
        if not s.gemini_api_key:
            raise LLMNotConfiguredError("Chưa cấu hình GEMINI_API_KEY (hoặc GEMENI_API_KEY) trong .env")
        # Bound retries below the usage reservation lease.
        inner = OpenAI(api_key=s.gemini_api_key, base_url=s.gemini_base_url, max_retries=2, timeout=60,
                       http_client=DefaultHttpxClient(event_hooks={"request": [track_usage_request]}))
        return _FallbackClient(inner, s.gemini_fallback_model)
    if not s.openai_api_key:
        raise LLMNotConfiguredError("Chưa cấu hình OPENAI_API_KEY trong .env")
    return _FallbackClient(OpenAI(api_key=s.openai_api_key, timeout=60, max_retries=2,
        http_client=DefaultHttpxClient(event_hooks={"request": [track_usage_request]})), "")
