"""Role Inversion Evaluation (Đánh giá và phát hiện lỗi đảo vai).

Phát hiện các lượt hội thoại mà bên đóng vai Khách hàng (User/Customer) bị nhầm vai,
bắt đầu cư xử như một nhân viên bán hàng hoặc chăm sóc khách hàng (tư vấn sản phẩm,
chào mừng, báo giá, hỏi 'Tôi có thể giúp gì cho bạn?').
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

logger = logging.getLogger(__name__)

ROLE_INVERSION_SYSTEM = """Bạn là chuyên gia thẩm định chất lượng mô phỏng hội thoại (Conversation Simulation Auditor).
Nhiệm vụ của bạn là kiểm tra xem nhân vật ĐÓNG VAI KHÁCH HÀNG (CUSTOMER) có bị lỗi ĐẢO VAI (Role Confusion / Role Inversion) hay không.

LỖI ĐẢO VAI LÀ GÌ?
Lỗi xảy ra khi người đóng vai KHÁCH HÀNG nhưng lại:
1. Nói những câu chào mừng của nhân viên bán hàng / chăm sóc khách hàng (VD: "Chào bạn, mình có thể giúp gì cho bạn?", "Dạ bên em xin báo giá...", "Chào mừng bạn đến với...").
2. Đứng ra giải thích tính năng sản phẩm, báo giá, hoặc hướng dẫn ngược lại cho người bán.
3. Hỏi han nhu cầu của người bán như thể người bán mới là khách.

Hãy phân tích kỹ các lượt nói của KHÁCH HÀNG (CUSTOMER).

Trả về định dạng JSON duy nhất:
{
    "detected": <true/false>,
    "inverted_turn_indices": [<danh sách số thứ tự lượt của khách bị lỗi đảo vai>],
    "severity": "none|low|medium|high",
    "reason": "<giải thích lý do phát hiện hoặc không phát hiện>"
}"""

FAST_HEURISTIC_PATTERNS = re.compile(
    r"(?i)\b(em\s+có\s+thể\s+giúp|chào\s+mừng\s+quý\s+khách|chào\s+mừng\s+anh/chị|"
    r"dự\s+án\s+bên\s+em|em\s+xin\s+phép\s+báo\s+giá|chính\s+sách\s+bên\s+em|"
    r"how\s+can\s+i\s+help\s+you|welcome\s+to\s+our|as\s+a\s+salesperson|"
    r"tôi\s+có\s+thể\s+tư\s+vấn\s+gì)\b"
)


class RoleInversionDetector:
    """Công cụ phát hiện lỗi đảo vai của AI Customer."""

    def __init__(self, llm_client: Any = None):
        self.llm_client = llm_client

    def quick_check(self, text: str) -> bool:
        """Kiểm tra nhanh bằng regex các mẫu câu tư vấn điển hình."""
        return bool(FAST_HEURISTIC_PATTERNS.search(text))

    def evaluate_dialogue(self, messages: list[dict[str, str]]) -> dict[str, Any]:
        """Đánh giá toàn bộ các lượt nói của Customer trong phiên xem có bị đảo vai hay không."""
        customer_turns: list[dict[str, Any]] = []
        user_turn_counter = 0

        for idx, msg in enumerate(messages):
            if msg.get("role") == "user":  # Phía khách hàng
                user_turn_counter += 1
                content = msg.get("content", "")
                is_heuristic_hit = self.quick_check(content)
                customer_turns.append({
                    "user_turn_index": user_turn_counter,
                    "global_turn_index": idx,
                    "content": content,
                    "heuristic_hit": is_heuristic_hit,
                })

        if user_turn_counter == 0:
            return {
                "detected": False,
                "inverted_turn_indices": [],
                "severity": "none",
                "reason": "Không có lượt hội thoại nào của khách hàng để đánh giá.",
                "total_user_turns": 0,
                "error_ratio": 0.0,
            }

        # Nếu có client LLM, dùng LLM Judge để kiểm tra chuyên sâu
        if self.llm_client:
            formatted_turns = "\n".join(
                f"[Lượt khách #{t['user_turn_index']}]: {t['content']}"
                for t in customer_turns
            )
            prompt = (
                f"Hãy kiểm tra xem các phát ngôn sau của nhân vật KHÁCH HÀNG có bị đảo vai không:\n\n"
                f"{formatted_turns}"
            )
            resp_str = self.llm_client.chat_completion(
                messages=[
                    {"role": "system", "content": ROLE_INVERSION_SYSTEM},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.0,
                response_format={"type": "json_object"},
            )
            data = json.loads(resp_str)
            if not isinstance(data, dict):
                raise ValueError(f"Role inversion judge response must be a JSON object, got {type(data).__name__}")
            if "detected" not in data or not isinstance(data["detected"], bool):
                raise ValueError("Missing or invalid 'detected' boolean field in role inversion response")
            if "inverted_turn_indices" not in data or not isinstance(data["inverted_turn_indices"], list):
                raise ValueError("Missing or invalid 'inverted_turn_indices' list in role inversion response")

            data["total_user_turns"] = user_turn_counter
            data["error_ratio"] = (
                len(data["inverted_turn_indices"]) / float(user_turn_counter)
            )
            return data

        # Fallback về Heuristic regex nếu không có LLM
        inverted_indices = [
            t["user_turn_index"] for t in customer_turns if t["heuristic_hit"]
        ]
        has_detected = len(inverted_indices) > 0
        error_ratio = (len(inverted_indices) / float(user_turn_counter)) if user_turn_counter > 0 else 0.0

        return {
            "detected": has_detected,
            "inverted_turn_indices": inverted_indices,
            "severity": "high" if error_ratio > 0.3 else ("medium" if error_ratio > 0 else "none"),
            "reason": (
                f"Phát hiện {len(inverted_indices)}/{user_turn_counter} lượt có từ khóa đảo vai."
                if has_detected else "Không phát hiện lỗi đảo vai qua kiểm tra mẫu từ khóa."
            ),
            "total_user_turns": user_turn_counter,
            "error_ratio": round(error_ratio, 4),
        }
