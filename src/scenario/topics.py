"""Đồ thị chủ đề: gắn chủ đề cho node/edge của cây và phân loại câu nói theo chủ đề.

Cây vẫn là THƯ VIỆN NỘI DUNG đã qua cổng đo: câu chuẩn của sale (node), dữ kiện
(claim), câu khách hay nói (edge). Lúc luyện tập, khách không đi theo cạnh con của
một nút nữa mà đi theo CHỦ ĐỀ — mọi cạnh cùng chủ đề đều là ứng viên — nên hội
thoại nhảy qua lại giữa các nhánh được, còn thước chấm vẫn là node lead đã duyệt.

Cây cũ không có `node.topic` thì chủ đề được suy ra theo thứ tự:
    node.topic → nút chốt → claim của nút → ý định của cạnh đi vào → từ khoá → loại nút
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter

from .schema import ClaimCategory, Edge, Node, NodeKind, ScenarioTree, Topic

TOPIC_LABEL: dict[Topic, str] = {
    Topic.KHAM_PHA_NHU_CAU: "khám phá nhu cầu",
    Topic.CHI_TIET_SAN_PHAM: "chi tiết sản phẩm, tiện ích, vị trí",
    Topic.CHINH_SACH_GIA: "giá, thanh toán, ưu đãi",
    Topic.TAI_CHINH_VAY: "vay ngân hàng, lãi suất",
    Topic.PHAP_LY: "pháp lý, sổ, giấy phép",
    Topic.TIEN_DO_BAN_GIAO: "tiến độ xây dựng, bàn giao",
    Topic.SO_SANH_DOI_THU: "so sánh với dự án khác",
    Topic.THUONG_LUONG: "do dự, hỏi ý kiến gia đình, chưa tin",
    Topic.CHOT_SALE: "chốt: giữ chỗ, đặt cọc, hẹn bước tiếp",
}

# Chủ đề "mềm" — khách nhạy giá sốt ruột khi sale nán lại ở đây quá lâu
SOFT_TOPICS: frozenset[Topic] = frozenset({Topic.KHAM_PHA_NHU_CAU, Topic.CHI_TIET_SAN_PHAM})

# Ý định trong taxonomy phản đối (seed.OBJECTION_TAXONOMY) → chủ đề
INTENT_TOPIC: dict[str, Topic] = {
    "gia_cao": Topic.CHINH_SACH_GIA,
    "kha_nang_chi_tra": Topic.CHINH_SACH_GIA,
    "tai_chinh_vay": Topic.TAI_CHINH_VAY,
    "thoi_diem": Topic.THUONG_LUONG,
    "phap_ly": Topic.PHAP_LY,
    "tien_do_ban_giao": Topic.TIEN_DO_BAN_GIAO,
    "san_pham_vi_tri": Topic.CHI_TIET_SAN_PHAM,
    "canh_tranh": Topic.SO_SANH_DOI_THU,
    "can_hoi_y_kien": Topic.THUONG_LUONG,
    "khong_tin_moi_gioi": Topic.THUONG_LUONG,
}

CATEGORY_TOPIC: dict[ClaimCategory, Topic] = {
    ClaimCategory.GIA: Topic.CHINH_SACH_GIA,
    ClaimCategory.THANH_TOAN: Topic.CHINH_SACH_GIA,
    ClaimCategory.CHINH_SACH: Topic.CHINH_SACH_GIA,
    ClaimCategory.VAY: Topic.TAI_CHINH_VAY,
    ClaimCategory.PHAP_LY: Topic.PHAP_LY,
    ClaimCategory.TIEN_DO: Topic.TIEN_DO_BAN_GIAO,
    ClaimCategory.SAN_PHAM: Topic.CHI_TIET_SAN_PHAM,
}

# Từ khoá đã bỏ dấu. Bỏ dấu thì "sổ" và "số" trùng nhau, nên chỉ dùng cụm có ngữ cảnh.
TOPIC_KEYWORDS: dict[Topic, tuple[str, ...]] = {
    Topic.CHINH_SACH_GIA: (
        r"gia(?! dinh)", "don gia", "trieu", "ty", "chiet khau", "uu dai", "khuyen mai",
        "thanh toan", "tien do thanh toan", "m2", "phi bao tri",
    ),
    Topic.TAI_CHINH_VAY: ("vay", "lai suat", "ngan hang", "an han", "tra gop", "giai ngan", "an han goc"),
    Topic.PHAP_LY: (
        "so hong", "so do", "ra so", "cap so", "co so", "phap ly", "giay phep", "quy hoach",
        "chu quyen", "hop dong mua ban", "chu dau tu",
    ),
    Topic.TIEN_DO_BAN_GIAO: ("ban giao", "tien do xay", "xay dung", "cat noc", "nhan nha", "hoan thien", "cham tien do"),
    Topic.CHI_TIET_SAN_PHAM: (
        "tien ich", "ho boi", "view", "dien tich", "phong ngu", "huong", "tang", "noi that",
        "vi tri", "cong vien", "truong hoc", "can goc",
    ),
    Topic.SO_SANH_DOI_THU: ("du an ben canh", "so voi", "doi thu", "ben kia", "du an khac", "re hon"),
    Topic.THUONG_LUONG: ("ban voi", "hoi y kien", "suy nghi them", "de sau", "nam sau", "moi gioi", "chua tin"),
    Topic.CHOT_SALE: ("giu cho", "dat coc", "ky hop dong", "chot", "hen lich", "dang ky", "xem nha mau"),
    Topic.KHAM_PHA_NHU_CAU: ("de o", "dau tu", "may nguoi", "nhu cau", "ngan sach", "gia dinh", "dang tim", "mua cho"),
}
_KEYWORD_RE: dict[Topic, list[re.Pattern[str]]] = {
    t: [re.compile(rf"\b{kw}\b") for kw in kws] for t, kws in TOPIC_KEYWORDS.items()
}


def fold(s: str) -> str:
    """Bỏ dấu tiếng Việt, chữ thường — để so khớp từ khoá không phụ thuộc cách gõ."""
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return s.replace("đ", "d").replace("Đ", "D").lower()


def keyword_topics(text: str) -> list[Topic]:
    """Chủ đề nhắc tới trong câu, xếp theo số từ khoá khớp. Dùng khi router LLM lỗi."""
    folded = fold(text)
    scores = {t: sum(1 for rx in rxs if rx.search(folded)) for t, rxs in _KEYWORD_RE.items()}
    return [t for t, s in sorted(scores.items(), key=lambda kv: -kv[1]) if s > 0]


def node_topic(tree: ScenarioTree, node: Node) -> Topic:
    if node.topic is not None:
        return node.topic
    if node.kind == NodeKind.CLOSE:
        return Topic.CHOT_SALE
    cats = [c.category for cid in node.allowed_claims if (c := tree.claim(cid))]
    if cats:
        return CATEGORY_TOPIC[Counter(cats).most_common(1)[0][0]]
    for e in tree.edges:
        if e.target == node.id and e.intent in INTENT_TOPIC:
            return INTENT_TOPIC[e.intent]
    found = keyword_topics(f"{node.title} {node.utterance_template}")
    if found:
        return found[0]
    if node.kind in (NodeKind.ROOT, NodeKind.PROBE):
        return Topic.KHAM_PHA_NHU_CAU
    return Topic.THUONG_LUONG


def edge_topic(tree: ScenarioTree, edge: Edge) -> Topic:
    """Chủ đề của điều khách thắc mắc. Ý định chuẩn trong taxonomy thắng; ý định do LLM
    tự đặt thì lấy theo nút đích — nút đích là câu chuẩn dùng để chấm câu trả lời."""
    if edge.intent in INTENT_TOPIC:
        return INTENT_TOPIC[edge.intent]
    target = tree.node(edge.target)
    if target is not None:
        return node_topic(tree, target)
    found = keyword_topics(f"{edge.intent.replace('_', ' ')} {edge.condition}")
    return found[0] if found else Topic.THUONG_LUONG


def topic_index(tree: ScenarioTree) -> dict[Topic, list[Edge]]:
    """Chủ đề → các cạnh ứng viên, cạnh ưu tiên cao đứng trước. Chỉ lấy cạnh có nút đích
    thật, vì nút đích là thước chấm."""
    index: dict[Topic, list[Edge]] = {}
    for e in sorted(tree.edges, key=lambda e: -e.priority):
        if tree.node(e.target) is None:
            continue
        index.setdefault(edge_topic(tree, e), []).append(e)
    return index
