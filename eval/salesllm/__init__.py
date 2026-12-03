"""SalesLLM Benchmark & Evaluation Suite cho DealMind.

Cung cấp các công cụ:
- Adapter gọi LLM (OpenAI, Gemini, Ollama) dựa trên cấu hình Settings của P-048
- Dual-scorer: Process Scoring (LLM Judge 0-10) + Purchase Intent (SaleIntent-BERT hoặc LLM Fallback)
- Role Inversion Detector: Phát hiện lỗi khách đảo vai thành nhân viên tư vấn
- User Likeness Evaluator: Đánh giá độ tương đồng của AI Simulator với khách hàng thật (BLEU, ROUGE)
- Scenario Converter: Chuyển đổi qua lại giữa ScenarioTree P-048 và script format của SalesLLM
"""

from .client_adapter import SalesLLMClientAdapter
from .dual_scorer import DualScorer, ScoredResult
from .role_inversion_eval import RoleInversionDetector
from .scenario_converter import (
    dealmind_tree_to_salesllm_script,
    salesllm_script_to_dealmind_specs,
)

__all__ = [
    "SalesLLMClientAdapter",
    "DualScorer",
    "ScoredResult",
    "RoleInversionDetector",
    "dealmind_tree_to_salesllm_script",
    "salesllm_script_to_dealmind_specs",
]
