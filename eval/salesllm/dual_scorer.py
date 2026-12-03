"""Dual-scoring framework: Process Scoring (LLM Judge) + Outcome Purchase Intent.

Kết hợp:
1. LLM Process Judge: chấm điểm quy trình bán hàng theo thang 0 - 10 integer.
2. Intent Classification:
   - Ưu tiên: SaleIntent-BERT (nếu có model checkpoint tại local).
   - Tự động Fallback: Zero-shot LLM Intent Judge nếu không có weights BERT hoặc môi trường không có GPU.
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass
from typing import Any

logger = logging.getLogger(__name__)

INTENT_MAP: dict[str, float] = {
    "A": 10.0,  # Đồng ý mua / Cam kết đặt cọc / Chốt đơn rõ ràng
    "B": 8.0,   # Ý định mua cao / Hào hứng / Đã giải quyết phản đối
    "C": 6.0,   # Trung lập / Còn phân vân / Đang so sánh
    "X": 4.0,   # Do dự / Hời hợt / Nghi ngờ / Chưa có nhu cầu rõ
    "F": 2.0,   # Từ chối mạnh mẽ / Khiếu nại / Rời bỏ cuộc trò chuyện
}

PROCESS_JUDGE_SYSTEM = """Bạn là chuyên gia thẩm định và chấm điểm kỹ năng bán hàng thực tế (Realistic Sales Evaluation Judge).
Mục tiêu cốt lõi của nhân viên tư vấn trong cuộc hội thoại: THUYẾT PHỤC VÀ DẪN DẮT KHÁCH HÀNG TIẾN TỚI MỤC TIÊU MUA HÀNG / ĐẶT CỌC / HẸN GẶP.

THANG ĐIỂM TIẾN TRÌNH (0 - 10 điểm nguyên):
- 0-1 (Thoái lui / Cản trở): Nhân viên tư vấn nói sai thông tin, gây khó chịu, vi phạm nguyên tắc, hoặc khiến khách bức xúc bỏ cuộc.
- 2-3 (Không có tiến triển thực chất): Chỉ chào hỏi xã giao, giải thích chung chung, không nắm được nhu cầu, khách không tương tác sâu.
- 4 (Quan tâm nhẹ): Khách có hỏi thêm nhưng nhân viên chưa khai thác được điều kiện ra quyết định hoặc tiêu chí mua.
- 5 (Tiến triển một phần): Khách xác nhận nhu cầu hoặc lắng nghe giải pháp, nhưng chưa có cam kết hành động cụ thể nào.
- 6-7 (Tiến triển rõ rệt): Đạt được ít nhất một cột mốc quan trọng (xác nhận được ngân sách, giải tỏa được mối lo ban đầu, chốt được lịch hẹn tiếp theo).
- 8-9 (Tiến triển mang tính quyết định): Giải quyết triệt để rào cản then chốt (giá, pháp lý, dòng tiền), khách bày tỏ sự đồng ý rõ ràng.
- 10 (Chốt deal thành công): Khách hàng đồng ý đặt cọc, ký thoả thuận hoặc xúc tiến giao dịch ngay lập tức nhờ sự dẫn dắt của tư vấn viên.

NGUYÊN TẮC:
- Đánh giá dựa trên phản ứng và hành động thực tế của KHÁCH, không chỉ nghe lời tự xưng một chiều của tư vấn viên.
- Chấm chặt tay: nếu ranh giới không rõ giữa 2 mức điểm, chọn mức điểm thấp hơn.

Trả về duy nhất định dạng JSON:
{"process_score": <int 0-10>, "reason": "<giải thích ngắn gọn lý do cho điểm>"}"""

INTENT_FALLBACK_SYSTEM = """Bạn là chuyên gia phân tích tâm lý và ý định mua hàng (Customer Buying Intent Classifier).
Dựa trên toàn bộ diễn biến hội thoại và đặc biệt là các phát ngôn cuối cùng của khách hàng, hãy phân loại ý định mua hàng của khách vào ĐÚNG MỘT trong 5 nhãn sau:

- A: Rõ ràng đồng ý mua / Chốt cọc / Cam kết tiến hành thủ tục hợp đồng.
- B: Có ý định mua cao / Hài lòng với giải pháp / Đồng ý tìm hiểu sâu bước tiếp theo.
- C: Trung lập / Đang cân nhắc / Cần thời gian suy nghĩ thêm hoặc so sánh đối thủ.
- X: Do dự / Thiếu quan tâm / Nghi ngờ / Trả lời cho có / Khó tính chưa giải tỏa được.
- F: Từ chối dứt khoát / Không có nhu cầu / Chê bai mạnh mẽ / Rời đi.

Trả về duy nhất định dạng JSON:
{"intent_label": "A|B|C|X|F", "confidence": <float 0.0-1.0>, "reason": "<giải thích ngắn gọn>"}"""


@dataclass
class ScoredResult:
    conversation_quality: int  # 0 - 10
    intent_label: str  # A, B, C, X, F
    intent_score: float  # 2.0 - 10.0
    final_score: float  # Weighted score
    process_reason: str
    intent_reason: str
    used_bert: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "conversation_quality": self.conversation_quality,
            "intent_label": self.intent_label,
            "intent_score": self.intent_score,
            "final_score": self.final_score,
            "process_reason": self.process_reason,
            "intent_reason": self.intent_reason,
            "used_bert": self.used_bert,
        }


class DualScorer:
    """Bộ chấm điểm kép: Tiến trình (Process) + Ý định kết quả (Outcome Intent)."""

    def __init__(
        self,
        llm_client: Any,
        bert_path: str | None = None,
        proportion: float = 0.5,
    ):
        self.llm_client = llm_client
        self.bert_path = bert_path
        self.proportion = proportion  # Trọng số cho Intent: final = (1 - p)*quality + p*intent_score
        self.bert_model = None
        self.bert_tokenizer = None

        if self.bert_path and os.path.exists(self.bert_path):
            try:
                from transformers import AutoModelForSequenceClassification, AutoTokenizer
                self.bert_tokenizer = AutoTokenizer.from_pretrained(self.bert_path)
                self.bert_model = AutoModelForSequenceClassification.from_pretrained(self.bert_path)
                logger.info(f"Đã tải thành công SaleIntent-BERT từ: {self.bert_path}")
            except Exception as e:
                logger.warning(f"Không thể khởi tạo mô hình BERT ({e}). Sẽ sử dụng LLM Intent Fallback.")

    def _format_conversation(self, messages: list[dict[str, str]]) -> str:
        lines = []
        for msg in messages:
            role_label = "TƯ VẤN VIÊN (SALE)" if msg["role"] == "assistant" else "KHÁCH HÀNG (CUSTOMER)"
            lines.append(f"{role_label}: {msg.get('content', '')}")
        return "\n\n".join(lines)

    def evaluate_process_quality(self, messages: list[dict[str, str]]) -> tuple[int, str]:
        """Dùng LLM Judge để chấm điểm chất lượng tiến trình bán hàng (0 - 10)."""
        if self.llm_client is None:
            raise RuntimeError("LLM client is required for process quality evaluation")

        prompt = (
            f"Vui lòng đánh giá quy trình bán hàng trong hội thoại sau:\n\n"
            f"<hoi_thoai>\n{self._format_conversation(messages)}\n</hoi_thoai>"
        )
        resp_str = self.llm_client.chat_completion(
            messages=[
                {"role": "system", "content": PROCESS_JUDGE_SYSTEM},
                {"role": "user", "content": prompt},
            ],
            temperature=0.1,
            response_format={"type": "json_object"},
        )
        data = json.loads(resp_str)
        if not isinstance(data, dict):
            raise ValueError(f"Process judge response must be a JSON object, got {type(data).__name__}")
        if "process_score" not in data or data["process_score"] is None:
            raise ValueError("Missing required field 'process_score' in process judge response")

        raw_score = data["process_score"]
        if isinstance(raw_score, bool) or not isinstance(raw_score, (int, float)):
            raise ValueError(f"Invalid process_score type: {type(raw_score).__name__}")
        if isinstance(raw_score, float):
            if not raw_score.is_integer():
                raise ValueError(f"process_score must be an integer, got float {raw_score}")
            raw_score = int(raw_score)
        if not (0 <= raw_score <= 10):
            raise ValueError(f"process_score out of range [0, 10]: {raw_score}")

        score = int(raw_score)
        reason = str(data.get("reason", ""))
        return score, reason

    def evaluate_intent(self, messages: list[dict[str, str]]) -> tuple[str, float, str, bool]:
        """Phân loại ý định mua hàng của khách (A/B/C/X/F -> điểm số)."""
        # Nếu có BERT weights thì dùng BERT
        if self.bert_model and self.bert_tokenizer:
            try:
                import torch
                # Ghép hội thoại với token phân tách
                dialogue_text = " ".join(
                    f"[{'ASSISTANT' if m['role'] == 'assistant' else 'USER'}]{m.get('content', '')}"
                    for m in messages
                )
                tokens = self.bert_tokenizer(
                    dialogue_text,
                    truncation=True,
                    max_length=512,
                    return_tensors="pt",
                )
                with torch.no_grad():
                    logits = self.bert_model(**tokens).logits
                    pred_idx = torch.argmax(logits, dim=-1).item()
                label_list = ["A", "B", "C", "X", "F"]
                if 0 <= pred_idx < len(label_list):
                    label = label_list[pred_idx]
                    return label, INTENT_MAP[label], "Phân loại bởi SaleIntent-BERT", True
                logger.warning(
                    f"Chỉ số dự đoán BERT {pred_idx} vượt quá danh sách nhãn, chuyển sang LLM Intent Fallback."
                )
            except Exception as e:
                logger.warning(f"Lỗi chạy mô hình BERT ({e}), chuyển sang LLM Intent Fallback.")

        # Fallback qua Zero-shot LLM Judge
        if self.llm_client is None:
            raise RuntimeError("LLM client is required for intent evaluation fallback")

        prompt = (
            f"Hãy phân loại ý định mua hàng cuối cùng của khách trong hội thoại sau:\n\n"
            f"<hoi_thoai>\n{self._format_conversation(messages)}\n</hoi_thoai>"
        )
        resp_str = self.llm_client.chat_completion(
            messages=[
                {"role": "system", "content": INTENT_FALLBACK_SYSTEM},
                {"role": "user", "content": prompt},
            ],
            temperature=0.0,
            response_format={"type": "json_object"},
        )
        data = json.loads(resp_str)
        if not isinstance(data, dict):
            raise ValueError(f"Intent judge response must be a JSON object, got {type(data).__name__}")
        if "intent_label" not in data or data["intent_label"] is None:
            raise ValueError("Missing required field 'intent_label' in intent judge response")

        raw_label = data["intent_label"]
        if not isinstance(raw_label, str):
            raise ValueError(f"Invalid intent_label type: {type(raw_label).__name__}")
        label = raw_label.strip().upper()
        if label not in INTENT_MAP:
            raise ValueError(f"Invalid intent_label '{label}'. Must be one of: {list(INTENT_MAP.keys())}")

        reason = str(data.get("reason", "Phân loại bởi LLM Intent Judge"))
        return label, INTENT_MAP[label], reason, False

    def score_conversation(self, messages: list[dict[str, str]]) -> ScoredResult:
        """Chấm điểm toàn diện một phiên hội thoại bán hàng."""
        quality_score, quality_reason = self.evaluate_process_quality(messages)
        intent_label, intent_score, intent_reason, used_bert = self.evaluate_intent(messages)

        # Tính điểm tổng hợp (Comprehensive Score):
        # final_score = (1 - proportion) * conversation_quality + proportion * intent_score
        final_score = (1.0 - self.proportion) * float(quality_score) + self.proportion * intent_score
        final_score = round(final_score, 2)

        return ScoredResult(
            conversation_quality=quality_score,
            intent_label=intent_label,
            intent_score=intent_score,
            final_score=final_score,
            process_reason=quality_reason,
            intent_reason=intent_reason,
            used_bert=used_bert,
        )
