"""Run the existing benchmark CLI with bounded real calls and record token usage."""

import json
from pathlib import Path
from types import SimpleNamespace

from eval.salesllm import run_benchmark
from eval.salesllm.client_adapter import SalesLLMClientAdapter
from src.scenario.llm_client import usage_of

calls = []


def adapter(**kwargs):
    configured = SalesLLMClientAdapter(**kwargs)
    real = configured.client.with_options(timeout=45, max_retries=0)

    def create(**request):
        response = real.chat.completions.create(**request)
        calls.append({"model": response.model, "usage": usage_of(response), "finish_reason": response.choices[0].finish_reason})
        return response

    configured.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    return configured


if __name__ == "__main__":
    run_benchmark.SalesLLMClientAdapter = adapter
    try:
        run_benchmark.main()
    finally:
        Path(__file__).with_name("benchmark_calls.json").write_text(json.dumps(calls, indent=2), encoding="utf-8")
