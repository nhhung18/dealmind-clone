"""Client Adapter kết nối DealMind Settings với kiến trúc benchmark của SalesLLM."""

from __future__ import annotations

import os
import threading
from typing import Any

from openai import OpenAI

from src.config import Settings, get_settings
from src.scenario.llm_client import GEMINI_THINKING_HEADROOM


class SalesLLMClientAdapter:
    """Wrapper đồng nhất cho việc gọi LLM trong benchmark SalesLLM.
    Hỗ trợ cả Gemini API Key (qua OpenAI-compatible endpoint) và OpenAI.
    """

    def __init__(
        self,
        model_name: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
        provider: str | None = None,
        settings: Settings | None = None,
    ):
        self.settings = settings or get_settings()
        self.provider = provider or self.settings.llm_provider

        # Tự động nhận diện provider nếu có key Gemini nhưng không có key OpenAI
        if not self.settings.openai_api_key and self.settings.gemini_api_key:
            self.provider = "gemini"

        if self.provider == "gemini":
            self.model_name = model_name or "gemini-3.5-flash-lite"
            self.api_key = (
                api_key
                or self.settings.gemini_api_key
                or os.getenv("GEMINI_API_KEY")
                or os.getenv("GOOGLE_API_KEY")
                or ""
            )
            self.base_url = base_url or self.settings.gemini_base_url
        else:
            self.model_name = model_name or self.settings.model_name or "gpt-4o-mini"
            self.api_key = api_key or self.settings.openai_api_key or os.getenv("OPENAI_API_KEY", "")
            self.base_url = base_url

        if not self.api_key:
            self.client = None
        else:
            client_kwargs: dict[str, Any] = {"api_key": self.api_key, "max_retries": 5}
            if self.base_url:
                client_kwargs["base_url"] = self.base_url
            self.client = OpenAI(**client_kwargs)
        # Cộng dồn token theo lời gọi để báo chi phí thật của một lượt chạy benchmark
        self.usage = {"calls": 0, "prompt_tokens": 0, "cached_tokens": 0, "completion_tokens": 0}
        self._usage_lock = threading.Lock()

    def _record_usage(self, res: Any) -> None:
        usage, tally = getattr(res, "usage", None), getattr(self, "usage", None)
        if usage is None or tally is None:
            return
        details = getattr(usage, "prompt_tokens_details", None)
        with self._usage_lock:
            tally["calls"] += 1
            tally["prompt_tokens"] += getattr(usage, "prompt_tokens", 0) or 0
            tally["cached_tokens"] += getattr(details, "cached_tokens", 0) or 0
            tally["completion_tokens"] += getattr(usage, "completion_tokens", 0) or 0

    def chat_completion(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 1024,
        response_format: dict[str, str] | None = None,
        seed: int | None = None,
    ) -> str:
        """Gửi request chat completion tới client đã cấu hình."""
        if self.client is None:
            raise RuntimeError(
                f"Client chưa được khởi tạo cho provider '{self.provider}'. "
                f"Hãy cấu hình {'GEMINI_API_KEY' if self.provider == 'gemini' else 'OPENAI_API_KEY'} trong .env."
            )

        kwargs: dict[str, Any] = {
            "model": self.model_name,
            "messages": messages,
            "max_tokens": max_tokens,
        }
        if self.provider == "gemini":
            kwargs.pop("max_tokens")
            kwargs["max_completion_tokens"] = max_tokens + GEMINI_THINKING_HEADROOM
            if self.settings.gemini_reasoning_effort:
                kwargs["reasoning_effort"] = self.settings.gemini_reasoning_effort
        # Gemini nhận temperature, không nhận seed
        if temperature is not None:
            kwargs["temperature"] = temperature
        if response_format:
            kwargs["response_format"] = response_format
        if seed is not None and self.provider != "gemini":
            kwargs["seed"] = seed

        res = self.client.chat.completions.create(**kwargs)
        self._record_usage(res)
        choice = res.choices[0]
        if choice.finish_reason != "stop" or not (choice.message.content or "").strip():
            raise ValueError(f"LLM response is incomplete or empty (finish_reason={choice.finish_reason})")
        return choice.message.content
