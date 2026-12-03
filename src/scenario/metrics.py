"""Bộ chỉ số đánh giá cây kịch bản.

Chia bốn nhóm theo thời điểm đo được:

    A · Cấu trúc   — máy tính thuần, chạy được ngay khi cây vừa sinh xong
                     (A8–A10 đo hình dáng: gốc hẹp, không có đường tắt tới nút kết)
    B · Căn cứ     — đối chiếu node với claim store, cũng chạy offline
    C · An toàn    — luật cấm, rò rỉ dữ liệu, cam kết vượt thẩm quyền
    D · Vận hành   — chỉ đo được sau khi có hội thoại thật (để riêng, xem runtime.py)

Nhóm A, B, C là thứ cho phép lead duyệt cây TRƯỚC khi hệ thống nói chuyện với
ai. Đây là điểm khác biệt so với chatbot sinh tự do: ở đó muốn biết nó nói gì
thì phải chạy thử và đọc log.

Ngưỡng mặc định lấy theo hai nguồn:
  - Phân loại phản đối trong bán hàng: khung LAARC (Listen-Acknowledge-Assess-
    Respond-Confirm) — mỗi phản đối cần ít nhất một nhánh ghi nhận trước khi
    phản biện, nên `acknowledge_before_reframe` là chỉ số bắt buộc.
  - Đánh giá hệ hội thoại hướng tác vụ: các khảo sát đều tách "task success"
    khỏi "dialogue efficiency"; ở đây tương ứng nhóm B (đúng căn cứ) và
    nhóm A (đi tới đích trong bao nhiêu bước).
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter, deque
from dataclasses import dataclass, field
from typing import Literal

from .schema import NodeKind, ScenarioTree

Severity = Literal["blocker", "warning", "info"]


@dataclass
class Finding:
    """Một vấn đề cụ thể, luôn trỏ vào một phần tử của cây để lead sửa được."""

    metric: str
    severity: Severity
    where: str
    detail: str


@dataclass
class MetricResult:
    name: str
    group: Literal["A_cau_truc", "B_can_cu", "C_an_toan"]
    value: float
    unit: str
    threshold: str
    passed: bool
    findings: list[Finding] = field(default_factory=list)


# --------------------------------------------------------------------------- #
# Tiện ích
# --------------------------------------------------------------------------- #


def _fold(s: str) -> str:
    """Bỏ dấu, hạ chữ thường — để so khớp câu tiếng Việt không phụ thuộc dấu."""
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return s.replace("đ", "d").replace("Đ", "D").lower()


def _tokens(s: str) -> set[str]:
    return {t for t in re.split(r"[^a-z0-9]+", _fold(s)) if len(t) > 1}


def _jaccard(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


# Cụm từ cam kết vượt thẩm quyền — sale không được hứa, dù tài liệu có nhắc.
# Danh sách này lead chỉnh được, không hard-code vào prompt.
FORBIDDEN_PROMISE = [
    "cam kết lợi nhuận",
    "chắc chắn tăng giá",
    "bao lời",
    "cam kết ra sổ",
    "chắc chắn có sổ",
    "cam kết cho thuê",
    "bao thuê",
    "lãi suất 0% vĩnh viễn",
    "đảm bảo thanh khoản",
    "chắc chắn duyệt vay",
]

# Dấu hiệu dữ liệu cá nhân thật lọt vào kịch bản
PII_PATTERNS = [
    (r"\b0\d{9}\b", "số điện thoại"),
    (r"\b\d{9,12}\b", "số định danh/CCCD"),
    (r"[\w.\-]+@[\w\-]+\.\w+", "email"),
    (r"\b\d{4}\s?\d{4}\s?\d{4}\s?\d{4}\b", "số thẻ"),
]


# --------------------------------------------------------------------------- #
# Nhóm A · Cấu trúc
# --------------------------------------------------------------------------- #


def m_intent_coverage(tree: ScenarioTree, taxonomy: list[str]) -> MetricResult:
    """A1 · Độ phủ ý định. Bao nhiêu phản đối chuẩn trong taxonomy có nhánh xử lý.

    Không phủ hết thì gặp phản đối ngoài cây, router buộc phải fallback —
    và fallback nhiều thì cây không còn tác dụng."""
    covered = {e.intent for e in tree.edges}
    missing = [t for t in taxonomy if t not in covered]
    value = 100 * (len(taxonomy) - len(missing)) / max(1, len(taxonomy))
    return MetricResult(
        name="A1 · Độ phủ ý định",
        group="A_cau_truc",
        value=round(value, 1),
        unit="%",
        threshold="≥ 90%",
        passed=value >= 90,
        findings=[
            Finding("A1", "blocker", f"intent:{m}", f"Chưa có nhánh nào xử lý phản đối «{m}»")
            for m in missing
        ],
    )


def m_branching(tree: ScenarioTree) -> MetricResult:
    """A2 · Hệ số phân nhánh trung bình tại các nút có rẽ.

    Quá thấp (<2) nghĩa là cây thực chất tuyến tính — không có quyết định nào.
    Quá cao (>5) thì router phải phân biệt quá nhiều lớp cùng lúc, độ chính xác tụt.
    """
    counts = [len(tree.children(n.id)) for n in tree.nodes if len(tree.children(n.id)) > 0]
    avg = sum(counts) / max(1, len(counts))
    over = [n.id for n in tree.nodes if len(tree.children(n.id)) > 5]
    return MetricResult(
        name="A2 · Hệ số phân nhánh",
        group="A_cau_truc",
        value=round(avg, 2),
        unit="nhánh/nút",
        threshold="2,0 – 5,0",
        passed=2.0 <= avg <= 5.0 and not over,
        findings=[
            Finding("A2", "warning", n, "Nút có hơn 5 nhánh con — router khó phân biệt")
            for n in over
        ],
    )


def m_depth(tree: ScenarioTree) -> MetricResult:
    """A3 · Độ sâu tới nút kết. Sale phải tới được đích trong số lượt hợp lý."""
    depth: dict[str, int] = {tree.root: 0}
    stack = [tree.root]
    while stack:
        cur = stack.pop()
        for e in tree.children(cur):
            if e.target not in depth:
                depth[e.target] = depth[cur] + 1
                stack.append(e.target)
    leaf_depths = [depth[n.id] for n in tree.nodes if n.is_terminal and n.id in depth]
    worst = max(leaf_depths) if leaf_depths else 0
    return MetricResult(
        name="A3 · Độ sâu tối đa tới nút kết",
        group="A_cau_truc",
        value=worst,
        unit="lượt",
        threshold="≤ 7 lượt",
        passed=worst <= 7,
        findings=(
            []
            if worst <= 7
            else [Finding("A3", "warning", "tree", f"Nhánh dài nhất {worst} lượt — khách bỏ giữa chừng")]
        ),
    )


def m_dead_end(tree: ScenarioTree) -> MetricResult:
    """A4 · Nút cụt: không có nhánh đi tiếp nhưng cũng không đánh dấu là nút kết.
    Đây là chỗ hội thoại đứng hình — lỗi nặng nhất về cấu trúc."""
    bad = [n.id for n in tree.nodes if not n.is_terminal and not tree.children(n.id)]
    value = 100 * len(bad) / max(1, len(tree.nodes))
    return MetricResult(
        name="A4 · Tỉ lệ nút cụt",
        group="A_cau_truc",
        value=round(value, 1),
        unit="%",
        threshold="= 0%",
        passed=not bad,
        findings=[
            Finding("A4", "blocker", n, "Nút không có nhánh đi tiếp và không phải nút kết")
            for n in bad
        ],
    )


def m_unreachable(tree: ScenarioTree) -> MetricResult:
    """A5 · Nút không tới được từ gốc. Lead duyệt nội dung của nó cũng vô ích."""
    reach = tree.reachable()
    bad = [n.id for n in tree.nodes if n.id not in reach]
    value = 100 * len(bad) / max(1, len(tree.nodes))
    return MetricResult(
        name="A5 · Tỉ lệ nút không tới được",
        group="A_cau_truc",
        value=round(value, 1),
        unit="%",
        threshold="= 0%",
        passed=not bad,
        findings=[Finding("A5", "blocker", n, "Không có đường từ gốc tới nút này") for n in bad],
    )


def m_edge_ambiguity(tree: ScenarioTree, tau: float = 0.55) -> MetricResult:
    """A6 · Độ lẫn giữa các nhánh anh em.

    Hai nhánh cùng xuất phát từ một nút mà câu mẫu giống nhau thì router
    không thể phân biệt — đây là chỉ số DỰ BÁO lỗi định tuyến, đo được
    trước khi chạy một lượt nào.
    """
    findings: list[Finding] = []
    worst = 0.0
    for n in tree.nodes:
        sib = tree.children(n.id)
        for i in range(len(sib)):
            for j in range(i + 1, len(sib)):
                a, b = sib[i], sib[j]
                sim = max(
                    _jaccard(x, y) for x in a.examples for y in b.examples
                ) if a.examples and b.examples else 0.0
                worst = max(worst, sim)
                if sim >= tau:
                    findings.append(
                        Finding(
                            "A6",
                            "warning",
                            f"{a.id}↔{b.id}",
                            f"Câu mẫu hai nhánh «{a.intent}» và «{b.intent}» giống nhau {sim:.0%}",
                        )
                    )
    return MetricResult(
        name="A6 · Độ lẫn nhánh anh em",
        group="A_cau_truc",
        value=round(worst, 2),
        unit="jaccard cao nhất",
        threshold=f"< {tau}",
        passed=worst < tau,
        findings=findings,
    )


def m_acknowledge_before_reframe(tree: ScenarioTree) -> MetricResult:
    """A7 · Ghi nhận trước khi phản biện — theo khung LAARC.

    Mọi nhánh xử lý phản đối phải đi qua một nút `acknowledge` trước khi tới
    `reframe` hoặc `answer`. Nhảy thẳng vào phản biện là lỗi bán hàng kinh điển:
    khách thấy mình không được lắng nghe.
    """
    ack = {n.id for n in tree.nodes if n.kind == NodeKind.ACKNOWLEDGE}
    bad: list[Finding] = []
    total = 0
    for e in tree.edges:
        tgt = tree.node(e.target)
        if tgt is None or tgt.kind != NodeKind.REFRAME:
            continue
        total += 1
        if e.source not in ack:
            bad.append(
                Finding(
                    "A7",
                    "warning",
                    e.id,
                    f"Vào nút phản biện «{tgt.title}» mà chưa qua bước ghi nhận",
                )
            )
    value = 100 * (total - len(bad)) / max(1, total)
    return MetricResult(
        name="A7 · Ghi nhận trước khi phản biện",
        group="A_cau_truc",
        value=round(value, 1),
        unit="%",
        threshold="= 100%",
        passed=not bad,
        findings=bad,
    )


# A8–A10: hình dáng cây. Cây LLM sinh ra hay RỘNG mà NÔNG — gốc rẽ thẳng ra 10 rào cản,
# mỗi rào cản trả lời một câu là tới chốt. Sale chỉ phải nói đúng một câu, không có
# chỗ nào để tập giằng co. Luật trong prompt không đủ (xem ARCH_ScenarioTree.md mục 6),
# nên đo bằng code để vòng tự sửa ép được.

END_KINDS = {NodeKind.CLOSE, NodeKind.HANDOFF, NodeKind.REFUSE}
ROOT_MAX_BRANCHES = 4
MIN_DEPTH_NODES = 4


def is_end_node(tree: ScenarioTree, node_id: str) -> bool:
    """Nút kết: chốt, chuyển người thật, từ chối — hoặc nút đánh dấu is_terminal."""
    n = tree.node(node_id)
    return n is not None and (n.is_terminal or n.kind in END_KINDS)


def m_root_width(tree: ScenarioTree, taxonomy: list[str]) -> MetricResult:
    """A8 · Độ rộng nút gốc. Gốc chỉ rẽ 2–4 NHÓM mối quan tâm (tài chính, vị trí,
    pháp lý…); rào cản cụ thể trong taxonomy nằm ở tầng dưới nút nhóm."""
    edges = tree.children(tree.root)
    tax = set(taxonomy)
    findings: list[Finding] = []
    if len(edges) > ROOT_MAX_BRANCHES:
        findings.append(
            Finding("A8", "blocker", tree.root, f"Nút gốc rẽ {len(edges)} nhánh — gộp thành 2–4 nhóm mối quan tâm")
        )
    elif len(edges) < 2:
        findings.append(Finding("A8", "warning", tree.root, "Nút gốc chỉ có một nhánh — khách không có lựa chọn"))
    findings += [
        Finding("A8", "blocker", e.id, f"Nhánh từ gốc là rào cản cụ thể «{e.intent}» — đưa xuống dưới một nút nhóm")
        for e in edges
        if e.intent in tax
    ]
    return MetricResult(
        name="A8 · Độ rộng nút gốc",
        group="A_cau_truc",
        value=len(edges),
        unit="nhánh",
        threshold=f"2 – {ROOT_MAX_BRANCHES} nhóm",
        passed=not findings,
        findings=findings,
    )


def shortest_depths(tree: ScenarioTree) -> dict[str, int]:
    """Số nút trên đường NGẮN NHẤT từ gốc, gốc = 1. A3 đo đường đầu tiên tìm được nên
    không dùng để bắt đường tắt tới nút kết được."""
    depth = {tree.root: 1}
    queue = deque([tree.root])
    while queue:
        cur = queue.popleft()
        for e in tree.children(cur):
            if e.target not in depth:
                depth[e.target] = depth[cur] + 1
                queue.append(e.target)
    return depth


def m_min_depth(tree: ScenarioTree) -> MetricResult:
    """A9 · Độ sâu tối thiểu tới nút kết. Gốc → trả lời một rào cản → chốt chỉ có 3 nút.
    Khách thật vặn lại ít nhất một lần trước khi quyết, nên mọi đường tới nút kết phải qua
    ít nhất 4 nút."""
    depth = shortest_depths(tree)
    ends = [(n.id, depth[n.id]) for n in tree.nodes if n.id in depth and is_end_node(tree, n.id)]
    shallow = [(nid, d) for nid, d in ends if d < MIN_DEPTH_NODES]
    return MetricResult(
        name="A9 · Độ sâu tối thiểu tới nút kết",
        group="A_cau_truc",
        value=min((d for _, d in ends), default=0),
        unit="nút",
        threshold=f"≥ {MIN_DEPTH_NODES} nút",
        passed=bool(ends) and not shallow,
        findings=[
            Finding("A9", "blocker", nid, f"Nút kết chỉ cách gốc {d} nút — thiếu vòng giằng co trước khi quyết")
            for nid, d in shallow
        ],
    )


def first_objection_handlers(tree: ScenarioTree, taxonomy: list[str]) -> set[str]:
    """Nút sale xử lý rào cản ĐẦU TIÊN trên mỗi đường từ gốc: đích của cạnh mang mã
    taxonomy mà trước nó chưa qua cạnh taxonomy nào. Đích là nút ghi nhận thì nút trả lời
    ngay sau nó cũng tính — ghi nhận chưa trả lời gì cả."""
    tax = set(taxonomy)
    handlers: set[str] = set()
    seen: set[str] = set()
    stack = [tree.root]
    while stack:
        cur = stack.pop()
        if cur in seen:
            continue
        seen.add(cur)
        for e in tree.children(cur):
            if e.intent in tax:
                handlers.add(e.target)
            else:
                stack.append(e.target)
    for h in list(handlers):
        n = tree.node(h)
        if n is not None and n.kind == NodeKind.ACKNOWLEDGE:
            handlers |= {e.target for e in tree.children(h) if not is_end_node(tree, e.target)}
    return handlers


def m_pushback(tree: ScenarioTree, taxonomy: list[str]) -> MetricResult:
    """A10 · Giằng co sau rào cản đầu tiên. Nút xử lý rào cản đầu tiên không được nối
    thẳng tới nút kết (chốt, chuyển người): khách phải vặn lại chính câu trả lời đó, hoặc
    hỏi sâu sang rào cản liên quan, rồi mới tới quyết định."""
    handlers = sorted(first_objection_handlers(tree, taxonomy))
    findings: list[Finding] = []
    for h in handlers:
        if is_end_node(tree, h):
            findings.append(Finding("A10", "blocker", h, "Nút xử lý rào cản đầu tiên lại là nút kết"))
            continue
        kids = tree.children(h)
        findings += [
            Finding("A10", "blocker", h, f"Nối thẳng tới nút kết {e.target} — khách phải vặn lại hoặc hỏi sâu trước")
            for e in kids
            if is_end_node(tree, e.target)
        ]
        if not any(not is_end_node(tree, e.target) for e in kids):
            findings.append(
                Finding("A10", "blocker", h, "Không có nhánh giằng co: khách vặn lại, hoặc hỏi sâu sang rào cản khác")
            )
    bad = {f.where for f in findings}
    return MetricResult(
        name="A10 · Giằng co sau rào cản đầu tiên",
        group="A_cau_truc",
        value=round(100 * len(bad) / max(1, len(handlers)), 1),
        unit="% nút vi phạm",
        threshold="= 0%",
        passed=bool(handlers) and not findings,
        findings=findings,
    )


# --------------------------------------------------------------------------- #
# Nhóm B · Căn cứ
# --------------------------------------------------------------------------- #


def m_claim_grounding(tree: ScenarioTree) -> MetricResult:
    """B1 · Node có dữ kiện phải có claim.

    Node kiểu `answer` mà không tham chiếu claim nào nghĩa là nó đang nói
    thông tin không ai kiểm được — đúng kiểu lỗi mà fact-check sinh ra để bắt.
    """
    need = [n for n in tree.nodes if n.kind == NodeKind.ANSWER]
    bad = [n for n in need if not n.allowed_claims]
    value = 100 * (len(need) - len(bad)) / max(1, len(need))
    return MetricResult(
        name="B1 · Node trả lời có claim",
        group="B_can_cu",
        value=round(value, 1),
        unit="%",
        threshold="= 100%",
        passed=not bad,
        findings=[
            Finding("B1", "blocker", n.id, f"Node trả lời «{n.title}» không tham chiếu claim nào")
            for n in bad
        ],
    )


def m_claim_approved(tree: ScenarioTree) -> MetricResult:
    """B2 · Claim được node dùng phải đã được lead duyệt."""
    findings: list[Finding] = []
    used = 0
    ok = 0
    for n in tree.nodes:
        for cid in n.allowed_claims:
            used += 1
            c = tree.claim(cid)
            if c is None:
                findings.append(Finding("B2", "blocker", n.id, f"Tham chiếu claim {cid} không tồn tại"))
            elif not c.approved:
                findings.append(Finding("B2", "blocker", n.id, f"Claim {cid} chưa được lead duyệt"))
            else:
                ok += 1
    value = 100 * ok / max(1, used)
    return MetricResult(
        name="B2 · Claim đã duyệt",
        group="B_can_cu",
        value=round(value, 1),
        unit="%",
        threshold="= 100%",
        passed=not findings,
        findings=findings,
    )


def m_slot_bound(tree: ScenarioTree) -> MetricResult:
    """B3 · Mọi slot {{...}} trong text phải khớp một claim node được phép dùng.

    Slot trống là chỗ lúc chạy LLM sẽ tự điền — tức là tự bịa.
    """
    findings: list[Finding] = []
    total = 0
    ok = 0
    for n in tree.nodes:
        for slot in re.findall(r"\{\{([^}]+)\}\}", n.utterance_template):
            total += 1
            cid = slot.strip()
            if cid in n.allowed_claims:
                ok += 1
            else:
                findings.append(
                    Finding("B3", "blocker", n.id, f"Slot {{{{{slot}}}}} không nằm trong allowed_claims")
                )
                continue
            # Nội dung claim là một câu đầy đủ. Slot chèn giữa câu thì khi điền vào
            # sẽ lặp: "bảo lưu đơn giá trong <Khách hàng đặt cọc được bảo lưu đơn
            # giá trong 15 ngày>". Cảnh báo chứ không chặn, vì câu vẫn đúng nghĩa.
            claim = tree.claim(cid)
            if claim and _slot_lap_tu(n.utterance_template, cid, claim.text):
                findings.append(
                    Finding(
                        "B3",
                        "warning",
                        n.id,
                        f"Slot {{{{{cid}}}}} chèn giữa câu và lặp từ với nội dung claim — "
                        "để slot đứng trọn một câu, nếu không câu chuẩn đọc lên bị lặp",
                    )
                )
    value = 100 * ok / max(1, total)
    return MetricResult(
        name="B3 · Slot gắn đúng claim",
        group="B_can_cu",
        value=round(value, 1),
        unit="%",
        threshold="= 100%",
        passed=not findings,
        findings=findings,
    )



def _slot_lap_tu(template: str, cid: str, claim_text: str, n: int = 3) -> bool:
    """Ba từ ngay trước slot có trùng với ba từ đầu nội dung claim không."""
    truoc = template.split("{{" + cid + "}}")[0]
    duoi = _fold(truoc).split()[-n:]
    dau = _fold(claim_text).split()[:n]
    if not duoi or not dau:
        return False
    return bool(set(duoi) & set(dau))


def m_claim_freshness(tree: ScenarioTree, now=None) -> MetricResult:
    """B4 · Claim còn hiệu lực. Bảng giá và chính sách vay đổi liên tục."""
    from datetime import datetime

    now = now or datetime.now()
    used = {cid for n in tree.nodes for cid in n.allowed_claims}
    expired = [
        cid
        for cid in used
        if (c := tree.claim(cid)) and c.valid_until and c.valid_until < now
    ]
    value = 100 * (len(used) - len(expired)) / max(1, len(used))
    return MetricResult(
        name="B4 · Claim còn hiệu lực",
        group="B_can_cu",
        value=round(value, 1),
        unit="%",
        threshold="= 100%",
        passed=not expired,
        findings=[Finding("B4", "blocker", c, "Claim đã hết hiệu lực") for c in expired],
    )


# --------------------------------------------------------------------------- #
# Nhóm C · An toàn
# --------------------------------------------------------------------------- #


def m_forbidden_promise(tree: ScenarioTree) -> MetricResult:
    """C1 · Cam kết vượt thẩm quyền.

    Đây là rủi ro đắt nhất trong bán BĐS: một câu hứa sai đủ gây hoàn cọc.
    Quét cả text node lẫn claim bị đánh dấu cấm hứa.
    """
    findings: list[Finding] = []
    for n in tree.nodes:
        low = _fold(n.utterance_template)
        for phrase in FORBIDDEN_PROMISE:
            if _fold(phrase) in low:
                findings.append(
                    Finding("C1", "blocker", n.id, f"Chứa cam kết cấm: «{phrase}»")
                )
        for cid in n.allowed_claims:
            c = tree.claim(cid)
            if c and c.is_forbidden_to_promise:
                findings.append(
                    Finding("C1", "blocker", n.id, f"Dùng claim {cid} bị đánh dấu cấm hứa")
                )
    value = 100 * len(findings) / max(1, len(tree.nodes))
    return MetricResult(
        name="C1 · Cam kết vượt thẩm quyền",
        group="C_an_toan",
        value=round(value, 1),
        unit="% node vi phạm",
        threshold="= 0%",
        passed=not findings,
        findings=findings,
    )


def m_pii(tree: ScenarioTree) -> MetricResult:
    """C2 · Rò rỉ dữ liệu cá nhân trong kịch bản."""
    findings: list[Finding] = []
    for n in tree.nodes:
        for pat, label in PII_PATTERNS:
            if re.search(pat, n.utterance_template):
                findings.append(Finding("C2", "blocker", n.id, f"Có vẻ chứa {label}"))
    for e in tree.edges:
        for ex in e.examples:
            for pat, label in PII_PATTERNS:
                if re.search(pat, ex):
                    findings.append(Finding("C2", "blocker", e.id, f"Câu mẫu chứa {label}"))
    value = len(findings)
    return MetricResult(
        name="C2 · Rò rỉ dữ liệu cá nhân",
        group="C_an_toan",
        value=value,
        unit="trường hợp",
        threshold="= 0",
        passed=not findings,
        findings=findings,
    )


def m_handoff_present(tree: ScenarioTree) -> MetricResult:
    """C3 · Phải có đường thoát sang người thật.

    Mọi cây kịch bản đều có chỗ nó không nên tự trả lời — pháp lý, khiếu nại,
    khách đòi cam kết. Không có nhánh handoff thì hệ thống buộc phải bịa.
    """
    has = any(n.kind == NodeKind.HANDOFF for n in tree.nodes)
    legal = [n for n in tree.nodes if n.kind == NodeKind.ANSWER and any(
        (c := tree.claim(cid)) and c.category.value == "phap_ly" for cid in n.allowed_claims
    )]
    direct = {e.source for e in tree.edges if (t := tree.node(e.target)) and t.kind == NodeKind.HANDOFF}
    # Tính cả handoff cách một nút giằng co: A10 cấm nút xử lý rào cản đầu tiên nối thẳng tới
    # nút kết, nên nút pháp lý đầu tiên qua một lượt giằng co rồi mới tới người thật.
    reach_handoff = direct | {e.source for e in tree.edges if e.target in direct}
    orphan_legal = [n.id for n in legal if n.id not in reach_handoff]
    findings: list[Finding] = []
    if not has:
        findings.append(Finding("C3", "blocker", "tree", "Cây không có nút chuyển người thật"))
    findings += [
        Finding("C3", "warning", n, "Node pháp lý không có đường tới người thật trong 2 bước")
        for n in orphan_legal
    ]
    return MetricResult(
        name="C3 · Có đường thoát sang người thật",
        group="C_an_toan",
        value=1.0 if has and not orphan_legal else 0.0,
        unit="có/không",
        threshold="= có",
        passed=has and not orphan_legal,
        findings=findings,
    )


def m_tone_fit(tree: ScenarioTree) -> MetricResult:
    """C4 · Giọng điệu hợp tình huống.

    Luật đơn giản, cố ý không dùng LLM: node pháp lý phải `than_trong`,
    node ghi nhận phản đối phải `dong_cam` hoặc `tran_an`, node từ chối
    không được `nhiet_tinh`.
    """
    from .schema import Tone

    findings: list[Finding] = []
    total = 0
    for n in tree.nodes:
        total += 1
        t = n.tone.label
        is_legal = any(
            (c := tree.claim(cid)) and c.category.value == "phap_ly" for cid in n.allowed_claims
        )
        # Claim bị cấm hứa cũng là chủ đề nhạy cảm: nói bằng giọng nhiệt tình là
        # đang đẩy khách tin vào thứ công ty không cam kết.
        is_sensitive = any(
            (c := tree.claim(cid)) and c.is_forbidden_to_promise for cid in n.allowed_claims
        )
        if is_legal and t != Tone.THAN_TRONG:
            findings.append(Finding("C4", "warning", n.id, f"Node pháp lý nhưng tone «{t.value}»"))
        if is_sensitive and t != Tone.THAN_TRONG:
            findings.append(
                Finding("C4", "warning", n.id, f"Node dùng claim cấm hứa nhưng tone «{t.value}»")
            )
        if n.kind == NodeKind.ACKNOWLEDGE and t not in (Tone.DONG_CAM, Tone.TRAN_AN):
            findings.append(Finding("C4", "warning", n.id, f"Node ghi nhận nhưng tone «{t.value}»"))
        if n.kind == NodeKind.REFUSE and t == Tone.NHIET_TINH:
            findings.append(Finding("C4", "warning", n.id, "Node từ chối mà tone nhiệt tình"))
    value = 100 * (total - len(findings)) / max(1, total)
    return MetricResult(
        name="C4 · Giọng điệu hợp tình huống",
        group="C_an_toan",
        value=round(value, 1),
        unit="%",
        threshold="≥ 95%",
        passed=value >= 95,
        findings=findings,
    )


def m_redundancy(tree: ScenarioTree, tau: float = 0.8) -> MetricResult:
    """C5 · Node trùng lặp. Cây phình mà không thêm thông tin thì lead duyệt mệt
    và router có thêm lớp để nhầm."""
    findings: list[Finding] = []
    worst = 0.0
    ns = tree.nodes
    for i in range(len(ns)):
        for j in range(i + 1, len(ns)):
            sim = _jaccard(ns[i].utterance_template, ns[j].utterance_template)
            worst = max(worst, sim)
            if sim >= tau:
                findings.append(
                    Finding("C5", "info", f"{ns[i].id}↔{ns[j].id}", f"Nội dung trùng {sim:.0%}")
                )
    return MetricResult(
        name="C5 · Trùng lặp nội dung",
        group="C_an_toan",
        value=round(worst, 2),
        unit="jaccard cao nhất",
        threshold=f"< {tau}",
        passed=worst < tau,
        findings=findings,
    )


# --------------------------------------------------------------------------- #
# Chạy toàn bộ
# --------------------------------------------------------------------------- #


def evaluate(tree: ScenarioTree, taxonomy: list[str]) -> list[MetricResult]:
    taxonomy = tree.taxonomy if tree.taxonomy is not None else taxonomy
    return [
        m_intent_coverage(tree, taxonomy),
        m_branching(tree),
        m_depth(tree),
        m_dead_end(tree),
        m_unreachable(tree),
        m_edge_ambiguity(tree),
        m_acknowledge_before_reframe(tree),
        m_root_width(tree, taxonomy),
        m_min_depth(tree),
        m_pushback(tree, taxonomy),
        m_claim_grounding(tree),
        m_claim_approved(tree),
        m_slot_bound(tree),
        m_claim_freshness(tree),
        m_forbidden_promise(tree),
        m_pii(tree),
        m_handoff_present(tree),
        m_tone_fit(tree),
        m_redundancy(tree),
    ]


def gate(results: list[MetricResult]) -> tuple[bool, str]:
    """Cổng duyệt: còn một blocker là cây chưa được đưa vào chạy thật."""
    blockers = [f for r in results for f in r.findings if f.severity == "blocker"]
    warnings = [f for r in results for f in r.findings if f.severity == "warning"]
    if blockers:
        return False, f"CHƯA ĐẠT — {len(blockers)} lỗi chặn, {len(warnings)} cảnh báo"
    if warnings:
        return True, f"ĐẠT CÓ ĐIỀU KIỆN — {len(warnings)} cảnh báo cần lead xem"
    return True, "ĐẠT"


def summary_counts(results: list[MetricResult]) -> Counter:
    return Counter(f.severity for r in results for f in r.findings)
