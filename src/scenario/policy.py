"""Quyết định khách nói gì tiếp theo — code thuần, không gọi model.

Vào : kết quả chấm câu sale, kết quả router (sale đang nói / dẫn sang chủ đề nào),
      hàng đợi thắc mắc của khách, và BranchPolicy của hồ sơ khách.
Ra  : chủ đề kế tiếp + chế độ nói của khách, hoặc kết thúc phiên.

Thứ tự luật — luật trên thắng luật dưới:
  1. Đang ở chủ đề chốt   → chốt / do dự / từ chối
  2. Hết số lượt tối đa   → kết thúc
  3. Khoá chủ đề          → khách "đã tìm hiểu kỹ" chưa nghe số liệu thì hỏi lại, không đi đâu
  4. Ngắt lời             → khách nhạy giá/cần gấp, sale nán ở chủ đề mềm quá N lượt
  5. Sale lảng tránh      → câu trả lời lệch hướng thì khách hỏi lại, không theo sale
  6. Sale dẫn chủ đề      → sang chủ đề khách quan tâm; thắc mắc đang dở quay lại sau
  7. Chưa thoả đáng       → hỏi lại, tới giới hạn `persistence` thì bỏ qua
  8. Thắc mắc kế tiếp     → theo hàng đợi tầng 3
  9. Hết thắc mắc         → chốt, trừ khi còn thắc mắc số liệu chưa được trả lời

Để model quyết những việc này thì mỗi lần một kiểu, không kiểm được persona có
thật sự ảnh hưởng tới luồng hay không. Ở đây mỗi luật có test.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .personas import BranchPolicy
from .schema import Topic
from .topics import INTENT_TOPIC, SOFT_TOPICS, TOPIC_LABEL

CHOT = Topic.CHOT_SALE.value
SOFT = {t.value for t in SOFT_TOPICS}
LOCK_MAX_PRESSES = 4  # khoá chủ đề vẫn phải có đáy, không hỏi lại vô hạn

OUTCOME_LABEL = {
    "chot": "Khách đồng ý giữ chỗ",
    "khong_chot": "Khách không chốt",
    "het_luot": "Hết số lượt tối đa của phiên",
    "het_thac_mac": "Khách hết thắc mắc, cây chưa có nội dung chốt",
    "het_noi_dung": "Cây không còn câu nào cho chủ đề khách cần",
    "tu_choi_som": "Khách chủ động từ chối hoặc chào tạm biệt (Natural Termination)",
}

# Tín hiệu kết thúc hội thoại tự nhiên từ benchmark SalesLLM
NATURAL_TERMINATION_REGEX = re.compile(
    r"(?i)\b(再见|拜拜|bye|goodbye|see\s*you|tạm\s*biệt|chào\s*em\s*nhé|"
    r"để\s*anh\s*suy\s*nghĩ\s*thêm|để\s*chị\s*suy\s*nghĩ\s*thêm|không\s*có\s*nhu\s*cầu|"
    r"thôi\s*nhé|hẹn\s*dịp\s*khác|bận\s*rồi|maybe\s*next\s*time|that's\s*it\s*for\s*now|"
    r"not\s*needed|i\s*don't\s*want\s*it)\b"
)


@dataclass
class Decision:
    next_topic: str | None
    mode: str  # open · new · press · follow_sale · interrupt · close · end
    reason: str
    objection: str | None = None
    interrupt: bool = False
    locked: bool = False
    done: bool = False
    outcome: str | None = None


@dataclass
class PolicyResult:
    decision: Decision
    agenda: list[dict]
    soft_streak: int
    closing_attempts: int


def new_agenda(objections: tuple[str, ...] | list[str]) -> list[dict]:
    return [
        {"intent": o, "topic": INTENT_TOPIC[o].value, "status": "pending", "followups": 0}
        for o in objections
    ]


def _active(agenda: list[dict]) -> dict | None:
    return next((o for o in agenda if o["status"] == "active"), None)


def _activate_topic(agenda: list[dict], topic: str) -> dict | None:
    o = next((o for o in agenda if o["status"] == "pending" and o["topic"] == topic), None)
    if o is not None:
        o["status"] = "active"
    return o


def _reopen_topic(agenda: list[dict], topic: str) -> dict | None:
    """Khách kéo về một chủ đề đã bỏ dở thì thắc mắc cũ quay lại — thêm đúng một lần hỏi lại."""
    o = next((o for o in agenda if o["status"] == "unresolved" and o["topic"] == topic), None)
    if o is not None:
        o["status"] = "active"
    return o


def _unresolved_locked(agenda: list[dict], policy: BranchPolicy) -> list[str]:
    return [
        TOPIC_LABEL[Topic(o["topic"])]
        for o in agenda
        if o["status"] == "unresolved" and o["topic"] in policy.lock_topics
    ]


def plan_opening(
    agenda: list[dict], policy: BranchPolicy, opening_topic: str, available: set[str]
) -> PolicyResult:
    """Chủ đề mở đầu theo hồ sơ khách — không dùng chung một nút gốc cho mọi khách."""
    agenda = [dict(o) for o in agenda]
    candidates = [opening_topic] + [o["topic"] for o in agenda]
    candidates += sorted(policy.topic_bias, key=lambda t: -policy.topic_bias[t])
    topic = next((t for t in candidates if t in available), None) or next(iter(sorted(available)), None)
    if topic is None:
        return PolicyResult(Decision(None, "end", "cây không có cạnh nào", done=True, outcome="het_noi_dung"),
                            agenda, 0, 0)
    obj = _activate_topic(agenda, topic)
    return PolicyResult(
        Decision(topic, "open", "khách mở lời theo hồ sơ", objection=obj["intent"] if obj else None), agenda, 0, 0
    )


def decide(
    *,
    agenda: list[dict],
    topic: str | None,
    grade: dict,
    routing: dict,
    soft_streak: int,
    closing_attempts: int,
    turn_no: int,
    policy: BranchPolicy,
    available: set[str],
    max_turns: int,
) -> PolicyResult:
    agenda = [dict(o) for o in agenda]
    # Khách cả tin chấp nhận câu đúng hướng dù thiếu căn cứ — điểm của sale vẫn bị trừ như thường
    good = grade.get("result") == "dat" or (policy.lenient and grade.get("result") == "thieu_can_cu")
    cur = _active(agenda)
    sale_main = (routing.get("topics") or [topic])[0]
    soft_streak = soft_streak + 1 if sale_main in SOFT else 0

    def result(d: Decision) -> PolicyResult:
        return PolicyResult(d, agenda, soft_streak, closing_attempts)

    def end(outcome: str, reason: str) -> PolicyResult:
        return result(Decision(None, "end", reason, done=True, outcome=outcome))

    def press(o: dict, reason: str, *, locked: bool = False) -> PolicyResult:
        return result(Decision(o["topic"], "press", reason, objection=o["intent"], locked=locked))

    # 1. Chốt
    if topic == CHOT:
        closing_attempts += 1
        blocked = _unresolved_locked(agenda, policy)
        if blocked:
            return end("khong_chot", f"khách chưa chốt vì còn thiếu số liệu về: {', '.join(blocked)}")
        if good and closing_attempts >= policy.closing_attempts:
            return end("chot", "sale chốt thuyết phục")
        if closing_attempts > policy.closing_attempts:
            return end("khong_chot", "sale chốt chưa thuyết phục")
        return result(Decision(CHOT, "press", "khách còn do dự, chưa chịu chốt"))

    if cur is not None:
        if good:
            cur["status"] = "resolved"
        else:
            cur["followups"] += 1
            limit = LOCK_MAX_PRESSES if cur["topic"] in policy.lock_topics else policy.persistence
            if cur["followups"] >= limit:
                cur["status"] = "unresolved"
    still = cur if cur is not None and cur["status"] == "active" else None

    # 2. Hết lượt
    if turn_no >= max_turns:
        return end("het_luot", f"đã đủ {max_turns} lượt")

    # 3. Khoá chủ đề
    if still is not None and still["topic"] in policy.lock_topics:
        return press(still, "khách đòi con số cụ thể trước khi nói chuyện khác", locked=True)

    # 4. Ngắt lời
    if policy.interrupt_after and soft_streak >= policy.interrupt_after:
        target = next((t for t in policy.interrupt_to if t in available), None)
        if target is not None:
            soft_streak = 0
            if still is not None and still["topic"] != target:
                still["status"] = "pending"
                still = None
            obj = still or _activate_topic(agenda, target) or _reopen_topic(agenda, target)
            return result(Decision(target, "interrupt", "sale nán lâu ở chủ đề khách không cần — khách ngắt lời",
                                   objection=obj["intent"] if obj else None, interrupt=True))

    # 5. Lảng tránh
    if still is not None and grade.get("result") == "lech_huong":
        return press(still, "sale trả lời sang chuyện khác — khách hỏi lại")

    # 6. Theo sale
    steer = routing.get("steer_to")
    if steer and steer != topic and steer in available:
        interested = policy.topic_bias.get(steer, 0) > 0 or any(
            o["status"] == "pending" and o["topic"] == steer for o in agenda
        )
        pending_left = any(o["status"] == "pending" for o in agenda) or still is not None
        closing_blocked = steer == CHOT and (pending_left or _unresolved_locked(agenda, policy))
        if interested and not closing_blocked:
            if still is not None:
                still["status"] = "pending"
            obj = _activate_topic(agenda, steer)
            return result(Decision(steer, "close" if steer == CHOT else "follow_sale",
                                   "sale dẫn sang chủ đề khách quan tâm", objection=obj["intent"] if obj else None))

    # 7. Hỏi lại
    if still is not None:
        return press(still, "câu trả lời chưa thoả đáng")

    # 8. Thắc mắc kế tiếp
    for o in agenda:
        if o["status"] != "pending":
            continue
        if o["topic"] in available:
            o["status"] = "active"
            return result(Decision(o["topic"], "new", "thắc mắc tiếp theo của khách", objection=o["intent"]))
        o["status"] = "skipped"  # cây chưa có nội dung cho chủ đề này

    # 9. Chốt
    blocked = _unresolved_locked(agenda, policy)
    if blocked:
        return end("khong_chot", f"khách không chốt vì còn thiếu số liệu về: {', '.join(blocked)}")
    if CHOT in available:
        return result(Decision(CHOT, "close", "hết thắc mắc — khách hỏi bước tiếp theo"))
    return end("het_thac_mac", "khách hết thắc mắc, cây không có nội dung chốt")
