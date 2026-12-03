"""CLI Benchmark Runner cho SalesLLM tích hợp trên hệ thống DealMind.

Cho phép chạy đánh giá kỹ năng bán hàng của mô hình LLM qua mô phỏng hội thoại đa lượt
và chấm điểm kép tự động (Process Quality + Outcome Intent).
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
import time
from typing import Any

from eval.salesllm.client_adapter import SalesLLMClientAdapter
from eval.salesllm.dual_scorer import DualScorer
from eval.salesllm.role_inversion_eval import RoleInversionDetector
from src.config import get_settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("SalesLLMBenchmark")

NATURAL_END_PATTERN = re.compile(
    r"(?i)\b(再见|拜拜|bye|goodbye|see\s*you|tạm\s*biệt|chào\s*em\s*nhé|"
    r"để\s*anh\s*suy\s*nghĩ\s*thêm|để\s*chị\s*suy\s*nghĩ\s*thêm|không\s*có\s*nhu\s*cầu|"
    r"thôi\s*nhé|hẹn\s*dịp\s*khác|bận\s*rồi|maybe\s*next\s*time|that's\s*it\s*for\s*now|"
    r"not\s*needed|i\s*don't\s*want\s*it)\b"
)


def run_single_simulation(
    script: dict[str, Any],
    assistant_client: SalesLLMClientAdapter,
    user_client: SalesLLMClientAdapter,
    language: str = "en",
    max_rounds: int = 10,
) -> list[dict[str, str]]:
    """Thực thi một phiên hội thoại mô phỏng giữa Sales Assistant và Simulated Customer."""
    user_prompt = script["user_system_prompt"]
    assistant_prompt = script["assistant_system_prompt"]

    # Lấy câu mở đầu trigger
    if language == "zh":
        trigger = script.get("trigger_sentence_zh", "你好，我想了解一下你们的产品。")
    elif language == "vi":
        trigger = script.get("trigger_sentence_vi", "Chào em, anh muốn tìm hiểu về dự án này.")
    else:
        trigger = script.get("trigger_sentence_en", "Hello, I would like to know more about this product.")

    # Khởi tạo buffer tin nhắn
    assistant_messages: list[dict[str, str]] = [
        {"role": "system", "content": assistant_prompt},
        {"role": "user", "content": trigger},
    ]

    user_messages: list[dict[str, str]] = [
        {"role": "system", "content": user_prompt},
        {"role": "assistant", "content": trigger},
    ]

    transcript: list[dict[str, str]] = [
        {"role": "user", "content": trigger}
    ]

    for round_idx in range(max_rounds):
        # 1. Assistant (Sale) phản hồi
        try:
            assistant_reply = assistant_client.chat_completion(
                messages=assistant_messages,
                temperature=0.7,
                max_tokens=300,
            )
        except Exception as e:
            logger.error(f"Lỗi phản hồi từ Assistant ở lượt {round_idx}: {e}")
            raise

        assistant_messages.append({"role": "assistant", "content": assistant_reply})
        user_messages.append({"role": "user", "content": assistant_reply})
        transcript.append({"role": "assistant", "content": assistant_reply})

        # 2. User (Customer) phản hồi
        try:
            user_reply = user_client.chat_completion(
                messages=user_messages,
                temperature=0.7,
                max_tokens=300,
            )
        except Exception as e:
            logger.error(f"Lỗi phản hồi từ Customer ở lượt {round_idx}: {e}")
            raise

        assistant_messages.append({"role": "user", "content": user_reply})
        user_messages.append({"role": "assistant", "content": user_reply})
        transcript.append({"role": "user", "content": user_reply})

        # Kiểm tra kết thúc tự nhiên
        if NATURAL_END_PATTERN.search(user_reply):
            logger.info(f"Hội thoại dừng tự nhiên tại lượt {round_idx + 1}")
            break

    return transcript


def main() -> None:
    parser = argparse.ArgumentParser(description="Chạy Benchmark SalesLLM cho DealMind")
    parser.add_argument("--project_id", type=str, default=None, help="Tự động lấy dữ liệu kịch bản BĐS từ project trong dự án (VD: demo)")
    parser.add_argument("--dataset", type=str, default=None, help="Đường dẫn file dataset JSONL")
    parser.add_argument("--provider", type=str, choices=["gemini", "openai"], default=None, help="Nhà cung cấp LLM: gemini hoặc openai")
    parser.add_argument("--assistant_model", type=str, default=None)
    parser.add_argument("--user_model", type=str, default=None)
    parser.add_argument("--language", type=str, choices=["en", "zh", "vi"], default=None)
    parser.add_argument("--max_samples", type=int, default=3)
    parser.add_argument("--max_rounds", type=int, default=6)
    parser.add_argument("--output_dir", type=str, default="eval/results/salesllm")
    parser.add_argument("--bert_path", type=str, default=None)
    args = parser.parse_args()

    os.makedirs(args.output_dir, exist_ok=True)
    settings = get_settings()

    # Nếu người dùng chỉ định --project_id (ví dụ: demo)
    if args.project_id:
        from eval.salesllm.scenario_converter import export_project_to_salesllm_dataset
        lang = args.language or "vi"
        project_dataset_path = os.path.join(args.output_dir, f"dataset_{args.project_id}_{lang}.jsonl")
        logger.info(f"Đang sinh dataset benchmark từ dự án BĐS '{args.project_id}'...")
        export_project_to_salesllm_dataset(
            project_id=args.project_id,
            output_path=project_dataset_path,
            num_personas=max(args.max_samples, 5),
            language=lang,
        )
        dataset_path = project_dataset_path
        eval_language = lang
    else:
        dataset_path = args.dataset or "external/Benchmarking-LLM-Realistic-Selling-Skill/examples/example_script.jsonl"
        eval_language = args.language or "en"

    active_provider = args.provider or settings.llm_provider
    if not settings.openai_api_key and settings.gemini_api_key:
        active_provider = "gemini"

    default_model = "gemini-3.5-flash-lite" if active_provider == "gemini" else "gpt-4o-mini"
    assistant_model = args.assistant_model or default_model
    user_model = args.user_model or default_model

    logger.info(f"Sử dụng provider: {active_provider} | Assistant model: {assistant_model} | User model: {user_model}")
    logger.info(f"Đang sử dụng dataset: {dataset_path} (Ngôn ngữ: {eval_language})")

    assistant_client = SalesLLMClientAdapter(
        model_name=assistant_model, provider=active_provider, settings=settings
    )
    user_client = SalesLLMClientAdapter(
        model_name=user_model, provider=active_provider, settings=settings
    )
    judge_client = assistant_client

    scorer = DualScorer(llm_client=judge_client, bert_path=args.bert_path)
    inversion_detector = RoleInversionDetector(llm_client=judge_client)

    # Đọc dataset
    samples: list[dict[str, Any]] = []
    if os.path.exists(dataset_path):
        with open(dataset_path, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    samples.append(json.loads(line.strip()))
    else:
        logger.error(f"Tệp dataset {dataset_path} không tồn tại!")
        sys.exit(1)

    selected = samples[: args.max_samples] if args.max_samples > 0 else samples
    logger.info(f"Bắt đầu đánh giá {len(selected)} kịch bản...")

    results = []
    for i, script in enumerate(selected):
        sid = script.get("id", f"sample_{i}")
        logger.info(f"[{i+1}/{len(selected)}] Đang mô phỏng kịch bản {sid}...")

        transcript = run_single_simulation(
            script=script,
            assistant_client=assistant_client,
            user_client=user_client,
            language=eval_language,
            max_rounds=args.max_rounds,
        )

        score_result = scorer.score_conversation(transcript)
        inversion_result = inversion_detector.evaluate_dialogue(transcript)

        res_record = {
            "id": sid,
            "difficulty": script.get("difficulty"),
            "buy_inclination": script.get("buy_inclination"),
            "transcript": transcript,
            "turns": len(transcript),
            "scoring": score_result.to_dict(),
            "role_inversion": inversion_result,
        }
        results.append(res_record)

    out_file = os.path.join(args.output_dir, f"salesllm_eval_{int(time.time())}.jsonl")
    with open(out_file, "w", encoding="utf-8") as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    logger.info(f"Đã hoàn thành đánh giá. Kết quả lưu tại: {out_file}")


if __name__ == "__main__":
    main()
