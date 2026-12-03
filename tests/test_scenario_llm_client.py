"""Chọn nhà cung cấp LLM: tham số khác nhau giữa Gemini và OpenAI, model dự phòng khi quá tải."""

import httpx
import pytest
from openai import InternalServerError

from src.config import get_settings
from src.scenario import llm_client
from src.scenario.llm_client import _FallbackClient, completion_kwargs, model_for


@pytest.fixture
def use_provider(monkeypatch):
    def set_provider(name: str):
        monkeypatch.setattr(get_settings(), "llm_provider", name)
    return set_provider


def test_gemini_khong_gui_seed_va_co_khoang_du_cho_suy_nghi(use_provider):
    use_provider("gemini")
    kw = completion_kwargs("grader", max_tokens=500, deterministic=True)
    assert "seed" not in kw  # endpoint Gemini trả 400 khi có seed
    assert kw["max_completion_tokens"] == 500 + llm_client.GEMINI_THINKING_HEADROOM
    assert kw["model"].startswith("gemini-")


@pytest.mark.parametrize("provider", ["openai", "gemini"])
def test_shared_client_tracks_connection_attempts_without_disabling_retries(use_provider, monkeypatch, provider):
    from backend.services.platform_usage import track_usage_request

    use_provider(provider)
    monkeypatch.setattr(get_settings(), f"{provider}_api_key", "test-key")
    llm_client.chat_client.cache_clear()
    client = llm_client.chat_client()
    try:
        assert client._inner.max_retries == 2
        assert track_usage_request in client._inner._client.event_hooks["request"]
    finally:
        client._inner.close()
        llm_client.chat_client.cache_clear()


@pytest.mark.parametrize("role", list(llm_client.ROLE_ENV))
def test_openai_giu_seed_khi_can_tai_lap(use_provider, role_models, role):
    use_provider("openai")
    assert completion_kwargs("grader", max_tokens=500, deterministic=True)["seed"] == llm_client.SEED
    assert "seed" not in completion_kwargs("customer", max_tokens=400, deterministic=False)
    assert model_for(role) == "gpt-4.1-mini"
    assert completion_kwargs(role, max_tokens=400, deterministic=False, temperature=0.7) == {
        "model": "gpt-4.1-mini", "max_completion_tokens": 400, "temperature": 0.7,
    }


def test_bien_moi_truong_ghi_de_model_tung_vai(use_provider, role_models, monkeypatch):
    use_provider("gemini")
    monkeypatch.setenv("SCENARIO_BUILD_MODEL", "gemini-3.5-flash")
    assert model_for("build") == "gemini-3.5-flash"


@pytest.fixture
def role_models(monkeypatch):
    """Model từng vai như đọc từ .env — không để .env thật của máy chạy test lọt vào."""
    s = get_settings()
    for role, env in llm_client.ROLE_ENV.items():
        monkeypatch.delenv(env, raising=False)
        monkeypatch.setattr(s, env.lower(), "")
    monkeypatch.setattr(s, "openai_reasoning_effort", "")

    def set_model(role: str, model: str):
        monkeypatch.setattr(s, llm_client.ROLE_ENV[role].lower(), model)
    return set_model


def test_dong_env_ghi_de_model_nhung_bo_qua_model_cua_nha_cung_cap_khac(use_provider, role_models):
    use_provider("openai")
    role_models("build", "gpt-5.6-terra")
    assert model_for("build") == "gpt-5.6-terra"
    use_provider("gemini")  # quên sửa SCENARIO_BUILD_MODEL khi đổi nhà cung cấp
    assert model_for("build").startswith("gemini-")


def test_gpt5_dung_cu_phap_model_suy_nghi(use_provider, role_models):
    use_provider("openai")
    role_models("build", "gpt-5.6-sol")
    role_models("customer", "gpt-5.6-luna")
    build = completion_kwargs("build", max_tokens=16000, deterministic=True, temperature=0)
    # dựng cây: suy nghĩ "low", không gửi temperature (400), cộng khoảng dư cho token suy nghĩ
    assert build["reasoning_effort"] == "low" and "temperature" not in build
    assert build["max_completion_tokens"] == 16000 + llm_client.OPENAI_REASONING_HEADROOM
    assert build["seed"] == llm_client.SEED
    # khách nói trong phiên: không suy nghĩ, khi đó model nhận lại temperature
    cus = completion_kwargs("customer", max_tokens=400, deterministic=False, temperature=0.7)
    assert cus["reasoning_effort"] == "none" and cus["temperature"] == 0.7 and cus["max_completion_tokens"] == 400


def test_gpt41_giu_temperature_khong_gui_muc_suy_nghi(use_provider, role_models):
    use_provider("openai")
    role_models("grader", "gpt-4.1")
    kw = completion_kwargs("grader", max_tokens=500, deterministic=True, temperature=0)
    assert kw["temperature"] == 0 and "reasoning_effort" not in kw


@pytest.mark.parametrize("role", list(llm_client.ROLE_ENV))
def test_gpt6_luna_gui_muc_suy_nghi_theo_vai(use_provider, role_models, role):
    use_provider("openai")
    role_models(role, "gpt-6-luna")
    kw = completion_kwargs(role, max_tokens=400, deterministic=False, temperature=0.7)
    effort = llm_client.DEFAULT_EFFORT[role]
    assert kw["model"] == "gpt-6-luna"
    assert kw["reasoning_effort"] == effort
    if effort == "none":
        assert kw["temperature"] == 0.7 and kw["max_completion_tokens"] == 400
    else:
        assert "temperature" not in kw
        assert kw["max_completion_tokens"] == 400 + llm_client.OPENAI_REASONING_HEADROOM


@pytest.mark.parametrize("role", ["customer", "router"])
def test_gpt6_luna_bo_temperature_khi_ghi_de_muc_suy_nghi(use_provider, role_models, monkeypatch, role):
    use_provider("openai")
    role_models(role, "gpt-6-luna")
    monkeypatch.setattr(get_settings(), "openai_reasoning_effort", "low")
    kw = completion_kwargs(role, max_tokens=400, deterministic=True, temperature=0.7)
    assert kw["reasoning_effort"] == "low" and "temperature" not in kw
    assert kw["max_completion_tokens"] == 400 + llm_client.OPENAI_REASONING_HEADROOM
    assert kw["seed"] == llm_client.SEED


def test_muc_suy_nghi_doi_theo_dong_model(role_models, monkeypatch):
    assert llm_client.reasoning_effort_for("router", "gpt-5-mini") == "minimal"  # gpt-5 bản 5.0 chưa có "none"
    assert llm_client.reasoning_effort_for("router", "gpt-5.6-luna") == "none"
    assert llm_client.reasoning_effort_for("router", "o4-mini") == "low"
    monkeypatch.setattr(get_settings(), "openai_reasoning_effort", "minimal")
    assert llm_client.reasoning_effort_for("build", "gpt-5.6-terra") == "none"  # 5.6 không nhận "minimal"


def test_usage_tach_token_cache_va_suy_nghi():
    from types import SimpleNamespace
    usage = SimpleNamespace(
        prompt_tokens=1200,
        completion_tokens=300,
        prompt_tokens_details=SimpleNamespace(cached_tokens=1024, cache_write_tokens=None),
        completion_tokens_details=SimpleNamespace(reasoning_tokens=120),
    )
    res = SimpleNamespace(usage=usage)
    assert llm_client.usage_of(res) == {"prompt": 1200, "completion": 300, "cached": 1024, "reasoning": 120}
    assert llm_client.usage_of(SimpleNamespace(usage=None)) == {}


def test_model_qua_tai_thi_goi_model_du_phong():
    calls = []

    def create(**kw):
        calls.append(kw)
        if kw["model"] == "chinh":
            raise InternalServerError("high demand", response=httpx.Response(503, request=httpx.Request("POST", "http://x")), body=None)
        return "ok"

    inner = type("I", (), {})()
    inner.chat = type("C", (), {"completions": type("P", (), {"create": staticmethod(create)})()})()
    client = _FallbackClient(inner, "du_phong")
    assert client.chat.completions.create(model="chinh", reasoning_effort="minimal", messages=[]) == "ok"
    assert [c["model"] for c in calls] == ["chinh", "du_phong"]
    assert "reasoning_effort" not in calls[1]


def test_scoped_options_keep_fallback_and_shared_client_defaults(use_provider, monkeypatch):
    use_provider("openai")
    monkeypatch.setattr(get_settings(), "openai_api_key", "test-key")
    llm_client.chat_client.cache_clear()
    shared = llm_client.chat_client()
    try:
        scoped = shared.with_options(timeout=90, max_retries=0)
        assert scoped._inner.timeout == 90 and scoped._inner.max_retries == 0
        assert shared._inner.timeout == 60 and shared._inner.max_retries == 2
        assert scoped._fallback == shared._fallback
        assert scoped._inner._client is shared._inner._client
    finally:
        shared._inner.close()
        llm_client.chat_client.cache_clear()
