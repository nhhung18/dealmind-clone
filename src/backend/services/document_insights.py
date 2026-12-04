"""Gợi ý loại tài liệu, đánh giá độ liên quan và độ phủ bộ tài liệu của một dự án — quy tắc từ khóa, không gọi model.

Không gọi LLM nên chạy ngay lúc xem trước, không tốn token, không phụ thuộc khóa API. Kết quả chỉ là GỢI Ý để lead
xác nhận: không tự đổi loại tài liệu đã lưu, không chặn việc lưu.

Một công ty có thể bán nhiều loại sản phẩm (dự án căn hộ, đợt bán xe…), nên từ khóa, loại bắt buộc và câu cảnh báo
đi theo LOẠI SẢN PHẨM của từng dự án (`PRODUCTS`): lead chọn, hoặc tự nhận từ tên dự án và tài liệu (`detect_product`).

So khớp trên chữ CÓ DẤU (NFC, chữ thường): bỏ dấu thì «vậy» thành «vay», «gia đình» thành «giá»… làm sai loại.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date
from typing import Any

KINDS = ("price_list", "sales_policy", "legal", "loan_policy", "specs", "warranty", "reference", "process", "other")
PRODUCTS = ("real_estate", "vehicle", "general")

# Cụm từ đặc trưng từng loại → trọng số. Cụm dài, đặc trưng có trọng số cao; từ chung chỉ cộng ít.
# COMMON_TERMS dùng cho mọi loại sản phẩm; PRODUCT_TERMS bổ sung cụm riêng của từng loại sản phẩm.
COMMON_TERMS: dict[str, dict[str, int]] = {
    "price_list": {"bảng giá": 3, "giá niêm yết": 3, "đơn giá": 2, "giá bán": 2, "đã gồm vat": 1},
    "sales_policy": {
        "chính sách bán hàng": 3, "chiết khấu": 2, "ưu đãi": 2, "quà tặng": 2, "khuyến mãi": 2, "thanh toán sớm": 2,
        "phương thức thanh toán": 1, "voucher": 1,
    },
    "legal": {"pháp lý": 3, "giấy chứng nhận": 2, "phê duyệt": 1},
    "loan_policy": {
        "hỗ trợ vay": 3, "gói vay": 2, "khoản vay": 2, "lãi suất": 2, "ân hạn": 2, "tỷ lệ cho vay": 2, "thời hạn vay": 2,
        "giải ngân": 2, "nợ gốc": 2, "ngân hàng liên kết": 2, "hỗ trợ lãi suất": 2, "trả góp": 2, "vay": 1,
    },
    "specs": {"thông số kỹ thuật": 3, "thông số": 2, "kích thước": 1, "tính năng": 1},
    "warranty": {"chính sách bảo hành": 3, "bảo hành": 3, "hậu mãi": 2, "đổi trả": 2},
    "process": {"quy trình": 3, "các bước": 2, "bước 1": 2, "thủ tục": 2, "hồ sơ cần chuẩn bị": 2, "ký hợp đồng": 1,
                "đặt cọc": 1},
    "reference": {"brochure": 2},
}
PRODUCT_TERMS: dict[str, dict[str, dict[str, int]]] = {
    "real_estate": {
        "price_list": {
            "bảng hàng": 3, "mã căn": 2, "tổng giá": 2, "diện tích thông thủy": 2, "diện tích tim tường": 2,
            "triệu/m²": 2, "triệu/m2": 2, "giá dự kiến": 2, "kinh phí bảo trì": 1, "giỏ hàng": 1,
        },
        "sales_policy": {"tiến độ thanh toán": 1, "đợt thanh toán": 1, "miễn phí quản lý": 1},
        "legal": {
            "sổ hồng": 2, "giấy phép xây dựng": 2, "quyền sử dụng đất": 2, "1/500": 2, "bảo lãnh": 2,
            "luật kinh doanh bất động sản": 2, "đủ điều kiện": 1, "quy hoạch": 1, "nghiệm thu": 1, "sở hữu lâu dài": 1,
        },
        "specs": {"tiêu chuẩn bàn giao": 3, "vật liệu bàn giao": 3, "danh mục vật liệu": 2, "thiết kế căn hộ": 2},
        "warranty": {"quản lý vận hành": 2},
        "process": {"đặt chỗ": 1, "booking": 1, "nhận nhà": 1},
        "reference": {
            "tổng quan dự án": 3, "giới thiệu dự án": 3, "tiện ích": 2, "mật độ xây dựng": 2, "vị trí": 1, "quy mô": 1,
            "mặt bằng": 1, "kết nối": 1, "chủ đầu tư": 1,
        },
    },
    "vehicle": {
        "price_list": {"bảng giá xe": 3, "giá lăn bánh": 3, "giá xe": 2, "giá đề xuất": 2, "phí trước bạ": 1},
        "sales_policy": {"hỗ trợ trước bạ": 2, "tặng phụ kiện": 2},
        "legal": {"giấy tờ xe": 3, "đăng ký xe": 3, "đăng kiểm": 2, "biển số": 2, "phiếu xuất xưởng": 2,
                  "nguồn gốc xuất xứ": 2},
        "loan_policy": {"trả trước": 1},
        "specs": {
            "động cơ": 2, "công suất": 2, "mô-men xoắn": 2, "hộp số": 2, "mã lực": 2, "kích thước tổng thể": 2,
            "chiều dài cơ sở": 2, "khoảng sáng gầm": 2, "tiêu hao nhiên liệu": 2, "dung lượng pin": 2, "túi khí": 1,
            "dung tích": 1,
        },
        "warranty": {"bảo dưỡng định kỳ": 3, "bảo dưỡng": 2, "phụ tùng chính hãng": 2},
        "process": {"lái thử": 2, "đặt xe": 2, "giao xe": 2, "nhận xe": 1},
        "reference": {"giới thiệu mẫu xe": 3, "ngoại thất": 1, "màu xe": 1},
    },
    "general": {},
}
# Từ cho biết tài liệu nói về loại sản phẩm đó — vừa để tự nhận loại sản phẩm, vừa để đo độ liên quan
SUBJECT_TERMS: dict[str, tuple[str, ...]] = {
    "real_estate": (
        "căn hộ", "bất động sản", "chủ đầu tư", "m²", "m2", "sổ hồng", "bàn giao", "tòa", "block", "tầng", "biệt thự",
        "nhà phố", "shophouse", "đất nền", "khu đô thị", "mặt bằng", "thông thủy", "hợp đồng mua bán", "mở bán",
        "giỏ hàng", "căn góc", "phòng ngủ",
    ),
    "vehicle": (
        "ô tô", "xe máy", "xe điện", "xe hơi", "mẫu xe", "dòng xe", "giá xe", "lăn bánh", "lái thử", "động cơ", "hộp số",
        "mã lực", "đăng ký xe", "đăng kiểm", "biển số", "sedan", "suv", "hatchback", "bán tải", "số tự động", "số sàn",
        "nhiên liệu", "phân khối", "giao xe", "nhận xe",
    ),
    "general": (
        "sản phẩm", "khách hàng", "bảng giá", "giá bán", "chính sách", "ưu đãi", "bảo hành", "hợp đồng", "thanh toán",
        "dịch vụ", "đơn hàng", "chiết khấu", "khuyến mãi", "đại lý",
    ),
}
SHARED_SUBJECT = ("dự án",)  # mọi dự án đều gọi là «dự án»: tính độ liên quan, không dùng để nhận loại sản phẩm
PRODUCT_LABEL = {"real_estate": "bất động sản", "vehicle": "ô tô – xe máy", "general": "sản phẩm khác"}
# Danh từ dùng trong câu cảnh báo độ liên quan: (nói về…, ví dụ nội dung)
SUBJECT_WORDS = {
    "real_estate": ("dự án bất động sản", "dự án, căn hộ, giá bán, chính sách, pháp lý…"),
    "vehicle": ("xe đang bán", "mẫu xe, phiên bản, giá lăn bánh, thông số, bảo hành…"),
    "general": ("sản phẩm đang bán", "sản phẩm, giá bán, chính sách, bảo hành…"),
}
# Nền cho kiểm chứng giá, chính sách và thông tin dễ nói sai nhất của từng loại sản phẩm (docs/product/prd.md: F-08, F-18)
REQUIRED_KINDS = {
    "real_estate": ("price_list", "sales_policy", "legal"),
    "vehicle": ("price_list", "sales_policy", "specs"),
    "general": ("price_list", "sales_policy"),
}
RECOMMENDED_KINDS = {  # khách hỏi nhiều, thiếu thì sale dễ đoán mò
    "real_estate": ("loan_policy", "process"),
    "vehicle": ("warranty", "loan_policy"),
    "general": ("specs", "warranty"),
}
TITLE_WEIGHT = 4      # cụm từ xuất hiện trong tiêu đề mạnh hơn hẳn trong thân bài
BODY_CAP = 4          # một cụm lặp nhiều lần trong bài dài không được lấn át
MIN_SCORE = 4         # dưới mức này thì không đoán loại (trả «other», độ tin cậy thấp)
MIN_CHARS = 80        # ngắn hơn thì không đủ để đánh giá độ liên quan
DETECT_MIN = 3        # tối thiểu số lần gặp từ đặc trưng để nhận một loại sản phẩm
# Tiền tố chung của tên dự án — viết KHÔNG DẤU vì chỉ áp lên tên đã qua _fold
GENERIC_PREFIX = re.compile(r"^(?:du an|khu do thi|khu can ho|chung cu|toa nha)\s+")


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text or "").lower()).strip()


def _fold(text: str) -> str:
    """Bỏ dấu — CHỈ dùng so tên dự án (tên riêng, nhiều chữ), không dùng cho từ khóa."""
    text = unicodedata.normalize("NFD", normalize(text).replace("đ", "d"))
    return re.sub(r"[_\W]+", " ", "".join(c for c in text if not unicodedata.combining(c))).strip()


def _count(term: str, text: str) -> int:
    return len(re.findall(rf"(?<!\w){re.escape(term)}(?!\w)", text))


def _heading(text: str) -> str:
    """Tiêu đề của nội dung: dòng «# …» đầu tiên, không thì dòng đầu có chữ; bỏ qua khối metadata YAML «---»."""
    lines = (text or "").splitlines()
    if lines and lines[0].strip() == "---":
        end = next((i for i, line in enumerate(lines[1:40], 1) if line.strip() == "---"), 0)
        lines = lines[end + 1:]
    for line in lines[:40]:
        if line.lstrip().startswith("#"):
            return line.strip().lstrip("#").strip()
    for line in lines[:15]:
        line = line.strip()
        if len(line) >= 4 and not re.match(r"^[\w-]+:\s", line):
            return line
    return ""


def kind_terms(product: str) -> dict[str, dict[str, int]]:
    extra = PRODUCT_TERMS[product]
    return {kind: {**COMMON_TERMS.get(kind, {}), **extra.get(kind, {})} for kind in KINDS if kind != "other"}


def detect_product(*texts: str) -> dict[str, Any]:
    """Nhận loại sản phẩm từ tên dự án/nội dung tài liệu → {product, signals}.

    Chỉ nhận bất động sản hoặc xe khi từ đặc trưng đủ nhiều và gấp đôi loại kia; còn lại là «general» (sản phẩm khác).
    """
    body = normalize("\n".join(texts))
    scores: dict[str, int] = {}
    hits: dict[str, list[tuple[int, str]]] = {}
    for product in ("real_estate", "vehicle"):
        found = [(min(_count(t, body), BODY_CAP), t) for t in SUBJECT_TERMS[product]]
        hits[product] = sorted((n, t) for n, t in found if n)
        scores[product] = sum(n for n, _ in found)
    best, other = sorted(scores, key=scores.get, reverse=True)
    if scores[best] >= DETECT_MIN and scores[best] >= 2 * scores[other]:
        return {"product": best, "signals": [t for _, t in sorted(hits[best], reverse=True)[:4]]}
    mixed = [t for p in scores for _, t in sorted(hits[p], reverse=True)[:2]]
    return {"product": "general", "signals": mixed}


def _product(product: str | None, *texts: str) -> str:
    return product if product in PRODUCTS else detect_product(*texts)["product"]


def classify(title: str, text: str, product: str | None = None) -> dict[str, Any]:
    """Đoán loại tài liệu từ tiêu đề + nội dung → {suggested_kind, confidence, signals, scores}.

    `product` là loại sản phẩm của dự án; bỏ trống thì tự nhận từ chính tài liệu.
    """
    product = _product(product, title, text)
    head, body = normalize(f"{title} \n {_heading(text)}"), normalize(text)
    scores: dict[str, int] = {}
    hits: dict[str, list[str]] = {}
    strong_title: set[str] = set()  # loại có cụm đặc trưng (trọng số 3) nằm ngay trong tiêu đề
    for kind, terms in kind_terms(product).items():
        score, found = 0, []
        for term, weight in terms.items():
            in_title, in_body = _count(term, head), min(_count(term, body), BODY_CAP)
            if in_title or in_body:
                score += weight * (TITLE_WEIGHT * min(in_title, 1) + in_body)
                found.append((weight * (TITLE_WEIGHT * min(in_title, 1) + in_body), term))
            if in_title and weight >= 3:
                strong_title.add(kind)
        scores[kind] = score
        hits[kind] = [t for _, t in sorted(found, reverse=True)[:4]]
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    (best, top), (_, second) = ranked[0], ranked[1]
    if top < MIN_SCORE:
        return {"suggested_kind": "other", "confidence": "low", "signals": [], "scores": scores}
    if strong_title == {best}:
        # «CHÍNH SÁCH BÁN HÀNG…» quyết định loại dù thân bài có mục vay; tiêu đề lẫn hai loại thì không áp quy tắc này
        confidence = "high"
    else:
        confidence = ("high" if top >= 2 * MIN_SCORE and top >= 1.6 * second
                      else "medium" if top >= 1.2 * second else "low")
    return {"suggested_kind": best, "confidence": confidence, "signals": hits[best], "scores": scores}


def _project_names(project: tuple[str, str]) -> set[str]:
    """Các cách viết tên dự án đủ đặc trưng để dò: tên hiển thị, mã dự án; bỏ tiền tố chung «Dự án…»."""
    pid, name = project
    names = set()
    for raw in (name, pid.replace("_", " ")):
        folded = GENERIC_PREFIX.sub("", _fold(raw))
        if len(folded.replace(" ", "")) >= 5 and (" " in folded or len(folded) >= 6):
            names.add(folded)
    return names


def _mentions(names: set[str], folded_text: str) -> bool:
    return any(re.search(rf"(?<!\w){re.escape(n)}(?!\w)", folded_text) for n in names)


def relevance(title: str, text: str, project: tuple[str, str] | None = None,
              other_projects: list[tuple[str, str]] | None = None, product: str | None = None) -> dict[str, Any]:
    """Tài liệu có nói về sản phẩm của dự án (theo `product`), và đúng dự án đang chọn không → {status, reasons}.

    status: related (bình thường) · check (nên xem lại) · unrelated (có vẻ không liên quan).
    """
    body = normalize(f"{title}\n{text}")
    if len(normalize(text)) < MIN_CHARS:
        return {"status": "check", "reasons": ["Nội dung quá ngắn để đánh giá — kiểm tra lại phần trích xuất."]}
    product = _product(product, title, text)
    subject, examples = SUBJECT_WORDS[product]
    subject_hits = sum(min(_count(t, body), BODY_CAP) for t in SUBJECT_TERMS[product] + SHARED_SUBJECT)
    kind_score = max(classify(title, text, product)["scores"].values())
    if subject_hits == 0 and kind_score < MIN_SCORE:
        return {"status": "unrelated", "reasons": [
            f"Không thấy nội dung về {subject} ({examples}). "
            "Tài liệu có thể không liên quan — kiểm tra lại trước khi lưu."]}
    reasons = []
    status = "related"
    if subject_hits < 3 and kind_score < 2 * MIN_SCORE:
        status = "check"
        reasons.append(f"Rất ít nội dung về {subject} — xem lại tài liệu có đúng là tài liệu bán hàng của dự án.")
    own = detect_product(title, text)["product"]
    if product != "general" and own not in (product, "general"):
        # Bảng giá xe nạp vào dự án căn hộ vẫn có «bảng giá», «ưu đãi»… nên phải so cả loại sản phẩm
        status = "check"
        reasons.append(f"Nội dung có vẻ về {PRODUCT_LABEL[own]} nhưng dự án đang là {PRODUCT_LABEL[product]} — "
                       "kiểm tra lại dự án đã chọn, hoặc sửa loại sản phẩm của dự án.")
    folded = _fold(f"{title}\n{text}")
    if project:
        others = [(pid, name) for pid, name in other_projects or [] if pid != project[0]]
        mentioned = [name for pid, name in others if _mentions(_project_names((pid, name)), folded)]
        if mentioned and not _mentions(_project_names(project), folded):
            status = "check"
            reasons.append(f"Tài liệu nhắc tới dự án «{', '.join(mentioned[:3])}» nhưng không nhắc «{project[1]}» — "
                           "có thể đang chọn nhầm dự án.")
    return {"status": status, "reasons": reasons}


def analyze(title: str, text: str, project: tuple[str, str] | None = None,
            other_projects: list[tuple[str, str]] | None = None, product: str | None = None) -> dict[str, Any]:
    product = _product(product, title, text)
    result = classify(title, text, product)
    result.pop("scores")
    if len(normalize(text)) < MIN_CHARS:
        result["confidence"] = "low"  # «Gửi anh bảng giá nhé.» không phải bảng hàng: quá ngắn thì không chọn sẵn loại
    return {**result, "product": product, "relevance": relevance(title, text, project, other_projects, product)}


def _as_date(value: Any) -> date:
    return value if isinstance(value, date) else date.fromisoformat(str(value))


def coverage(documents: list[dict[str, Any]], on: date, insights: dict[str, Any] | None = None, *,
             product: str) -> dict[str, Any]:
    """Loại tài liệu bắt buộc/nên có (theo loại sản phẩm `product`) mà dự án còn thiếu tại ngày `on`.

    Không tính là «có»: tài liệu lỗi xử lý; tài liệu mà soát nội dung (`insights[id]`, từ `analyze`) cho thấy không liên
    quan, nhắc dự án khác hoặc nội dung thuộc loại khác. Nếu không, gán «Pháp lý» cho một file công thức nấu ăn hay lưu
    bảng hàng dự án khác vào đây vẫn báo «đủ». Tài liệu chưa soát được (đang xử lý) vẫn tính theo loại đã chọn.
    """
    required, recommended = REQUIRED_KINDS[product], RECOMMENDED_KINDS[product]
    insights = insights or {}
    usable, expired, upcoming = set(), set(), set()
    unconfirmed: dict[str, list[str]] = {}   # loại đã gán nhưng nội dung đáng ngờ → chưa tính
    by_content: dict[str, list[str]] = {}    # nội dung giống loại này nhưng đang gán loại khác
    for d in documents:
        if d["index_status"] == "error":
            continue
        start, end = _as_date(d["effective_from"]), _as_date(d["effective_to"])
        if end < on:
            expired.add(d["kind"])
            continue
        if start > on:
            upcoming.add(d["kind"])
            continue
        found = insights.get(d["id"])
        if found is None or (found["relevance"]["status"] == "related" and not found.get("kind_mismatch")):
            usable.add(d["kind"])
            continue
        unconfirmed.setdefault(d["kind"], []).append(d["id"])
        if found.get("kind_mismatch") and found["relevance"]["status"] == "related":
            by_content.setdefault(found["suggested_kind"], []).append(d["id"])
    tracked = required + recommended
    return {
        "on": on.isoformat(), "product": product,
        "required": list(required), "recommended": list(recommended),
        "missing_required": [k for k in required if k not in usable],
        "missing_recommended": [k for k in recommended if k not in usable],
        "expired_only": [k for k in tracked if k in expired and k not in usable],
        "upcoming_only": [k for k in tracked if k in upcoming and k not in usable],
        "unconfirmed": {k: ids for k, ids in unconfirmed.items() if k in tracked and k not in usable},
        "possibly_mislabeled": {k: ids for k, ids in by_content.items() if k in tracked and k not in usable},
        "failed": [d["id"] for d in documents if d["index_status"] == "error"],
    }
