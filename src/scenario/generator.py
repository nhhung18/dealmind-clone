"""Extract verified claims; build topology in code and write short dialogue batches."""

from __future__ import annotations

import json
import re
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any

from openai import OpenAI

from .llm_client import chat_client, completion_kwargs, usage_of
from .schema import (
    Claim,
    ClaimCategory,
)
from .tree_builder import build_tree_from_claims as build_tree_from_claims

CHUNK_CHARS = 3500  # ~1.200 token vào, đủ chỗ cho 3.000 token claim ra
MIN_SPLIT_CHARS = 600  # phần ngắn hơn mà vẫn bị cắt thì không chia nữa, chỉ cảnh báo
MAX_PARALLEL = 4


# --------------------------------------------------------------------------- #
# Kiểm source_span có thật không
# --------------------------------------------------------------------------- #


def _norm(s: str) -> str:
    """Chuẩn hoá nhẹ để so khớp: gộp khoảng trắng, bỏ dấu câu ở hai đầu.
    KHÔNG bỏ dấu tiếng Việt — trích dẫn phải đúng nguyên văn."""
    s = unicodedata.normalize("NFC", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s.strip(" .,;:\u2019\u201c\u201d\"'")


def span_is_verbatim(span: str, document: str) -> bool:
    """source_span phải xuất hiện trong tài liệu. Đây là chốt chặn ảo giác ở
    tầng dữ liệu — model không thể bịa ra một trích dẫn không tồn tại."""
    return _norm(span).lower() in _norm(document).lower()


def _json_of(res: Any) -> dict | None:
    try:
        return json.loads(res.choices[0].message.content or "{}")
    except (json.JSONDecodeError, AttributeError, IndexError, TypeError):
        return None


def _add_usage(total: dict[str, int], res: Any) -> None:
    for k, v in usage_of(res).items():
        total[k] = total.get(k, 0) + v


# --------------------------------------------------------------------------- #
# Chia tài liệu
# --------------------------------------------------------------------------- #

_NUMBERED_HEADING = re.compile(r"^\s*(#{1,6}\s+\S|(\d+(\.\d+)*|[IVXLC]+)[.)]\s+\S)")


def _is_heading(line: str) -> bool:
    s = line.strip()
    if not s:
        return False
    if _NUMBERED_HEADING.match(line):
        return True
    letters = [c for c in s if c.isalpha()]
    # Dòng viết hoa toàn bộ, ngắn: tiêu đề kiểu "CHÍNH SÁCH BÁN HÀNG QUÝ 3/2026"
    return len(s) <= 90 and len(letters) >= 4 and s == s.upper()


def split_sections(text: str) -> list[str]:
    sections: list[str] = []
    cur: list[str] = []
    for line in text.splitlines(keepends=True):
        if _is_heading(line) and any(x.strip() for x in cur):
            sections.append("".join(cur))
            cur = []
        cur.append(line)
    if cur:
        sections.append("".join(cur))
    return sections


def _split_long(text: str, max_chars: int, seps: tuple[str, ...] = ("\n\n", "\n", " ")) -> list[str]:
    """Cắt đoạn dài theo ranh giới tự nhiên: đoạn văn → dòng → từ → cắt cứng."""
    if len(text) <= max_chars:
        return [text]
    if not seps:
        return [text[i : i + max_chars] for i in range(0, len(text), max_chars)]
    sep, rest = seps[0], seps[1:]
    units = text.split(sep)
    out: list[str] = []
    buf = ""
    for i, unit in enumerate(units):
        piece = unit + (sep if i < len(units) - 1 else "")
        if len(piece) > max_chars:
            if buf:
                out.append(buf)
                buf = ""
            out.extend(_split_long(piece, max_chars, rest))
            continue
        if buf and len(buf) + len(piece) > max_chars:
            out.append(buf)
            buf = ""
        buf += piece
    if buf:
        out.append(buf)
    return out


def chunk_document(text: str, max_chars: int = CHUNK_CHARS) -> list[str]:
    """Cắt theo tiêu đề, gộp các mục ngắn liền nhau cho tới ngưỡng, mục dài thì cắt theo đoạn.
    Ghép các phần lại đúng bằng văn bản gốc — không mất ký tự nào."""
    pieces = [p for sec in split_sections(text) for p in _split_long(sec, max_chars)]
    chunks: list[str] = []
    buf = ""
    for p in pieces:
        if buf and len(buf) + len(p) > max_chars:
            chunks.append(buf)
            buf = ""
        buf += p
    if buf:
        chunks.append(buf)
    return [c for c in chunks if c.strip()]


# --------------------------------------------------------------------------- #
# Chặng 1 · Trích claim
# --------------------------------------------------------------------------- #

EXTRACT_SYSTEM = """Bạn trích các câu khẳng định kiểm chứng được từ tài liệu bán hàng, sản phẩm hoặc dự án của doanh nghiệp.

MỘT CLAIM LÀ GÌ
Một mệnh đề đơn, kiểm chứng được, mà sale có thể nói với khách. Ví dụ: giá, tiến độ
thanh toán, tình trạng pháp lý, chính sách vay, thông số sản phẩm.

KHÔNG phải claim: lời quảng cáo không đo được ("vị trí đắc địa", "không gian sang trọng"),
ý kiến, hay câu điều kiện mơ hồ.

LUẬT BẮT BUỘC
1. source_span phải là đoạn NGUYÊN VĂN cắt ra từ tài liệu, sao chép y hệt từng ký tự.
   Không viết lại, không tóm tắt, không sửa chính tả. Nếu không cắt được nguyên văn
   thì BỎ claim đó.
2. text là câu diễn đạt lại cho sale dùng, viết số bằng chữ thay vì ký hiệu
   (52 triệu đồng mỗi mét vuông, không phải 52tr/m2).
3. is_forbidden_to_promise = true khi nội dung là cam kết sinh lời, cam kết thời điểm
   ra sổ, cam kết cho thuê, hoặc bất cứ điều gì công ty không chịu trách nhiệm pháp lý.
   Tài liệu marketing hay có những câu này — vẫn trích, nhưng đánh dấu cấm hứa.
4. category chọn đúng một trong: gia, thanh_toan, phap_ly, tien_do, vay, san_pham, chinh_sach
5. Bạn có thể chỉ nhận MỘT PHẦN của tài liệu. Chỉ trích từ phần được đưa, không đoán phần khác.

Trả JSON: {"claims": [{"text": "...", "category": "...", "source_span": "...",
"is_forbidden_to_promise": false}]}"""


@dataclass
class ExtractResult:
    claims: list[Claim]
    rejected: list[dict[str, Any]] = field(default_factory=list)
    latency_ms: int = 0
    usage: dict[str, int] = field(default_factory=dict)
    chunks: int = 1
    duplicates: int = 0
    warnings: list[str] = field(default_factory=list)

    @property
    def verbatim_rate(self) -> float:
        total = len(self.claims) + len(self.rejected)
        return 100.0 * len(self.claims) / total if total else 0.0


@dataclass
class _ChunkOut:
    claims: list[dict] = field(default_factory=list)
    usage: dict[str, int] = field(default_factory=dict)
    calls: int = 0
    warnings: list[str] = field(default_factory=list)


def _extract_chunk(client: OpenAI, chunk: str, doc_name: str, label: str, depth: int = 0) -> _ChunkOut:
    out = _ChunkOut()
    res = client.chat.completions.create(
        **completion_kwargs("extract", max_tokens=3000, deterministic=True, temperature=0),
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": EXTRACT_SYSTEM},
            {"role": "user", "content": f'<tai_lieu ten="{doc_name}" phan="{label}">\n{chunk}\n</tai_lieu>'},
        ],
    )
    out.calls = 1
    _add_usage(out.usage, res)
    raw = _json_of(res)
    truncated = res.choices[0].finish_reason == "length" or raw is None

    if truncated and len(chunk) > MIN_SPLIT_CHARS and depth < 2:
        # Hết token ra giữa chừng: chia đôi phần này rồi trích lại từng nửa
        halves = _split_long(chunk, len(chunk) // 2 + 1)
        for j, half in enumerate(halves, start=1):
            sub = _extract_chunk(client, half, doc_name, f"{label}.{j}", depth + 1)
            out.claims += sub.claims
            out.calls += sub.calls
            out.warnings += sub.warnings
            for k, v in sub.usage.items():
                out.usage[k] = out.usage.get(k, 0) + v
        return out
    if truncated:
        out.warnings.append(f"phần {label}: model trả thiếu (hết token), claim của phần này có thể chưa đủ")
    out.claims = list((raw or {}).get("claims", []))
    return out


def extract_claims(
    document: str,
    *,
    doc_name: str,
    project_id: str,
    client: OpenAI | None = None,
    max_chars: int = CHUNK_CHARS,
) -> ExtractResult:
    client = client or chat_client()
    chunks = chunk_document(document, max_chars)
    t0 = time.time()
    labels = [f"{i}/{len(chunks)}" for i in range(1, len(chunks) + 1)]
    with ThreadPoolExecutor(max_workers=min(MAX_PARALLEL, max(1, len(chunks)))) as pool:
        outs = list(pool.map(lambda args: _extract_chunk(client, args[0], doc_name, args[1]), zip(chunks, labels)))
    latency = int((time.time() - t0) * 1000)

    usage: dict[str, int] = {}
    warnings: list[str] = []
    candidates: list[dict] = []
    for o in outs:
        candidates += o.claims
        warnings += o.warnings
        for k, v in o.usage.items():
            usage[k] = usage.get(k, 0) + v

    claims: list[Claim] = []
    rejected: list[dict[str, Any]] = []
    seen: set[str] = set()
    duplicates = 0
    for c in candidates:
        span = (c.get("source_span") or "").strip()
        # CHỐT CHẶN: trích dẫn không có thật trong tài liệu gốc thì loại, không thương lượng
        if not span or not span_is_verbatim(span, document):
            rejected.append({**c, "_ly_do": "source_span không khớp nguyên văn tài liệu"})
            continue
        key = _norm(span).lower()
        if key in seen:  # hai phần liền nhau có thể cùng trích một câu ở ranh giới
            duplicates += 1
            continue
        seen.add(key)
        try:
            claims.append(
                Claim(
                    id=f"C{len(claims) + 1:03d}",
                    text=c["text"],
                    category=ClaimCategory(c["category"]),
                    source_doc=doc_name,
                    source_span=span,
                    project_id=project_id,
                    is_forbidden_to_promise=bool(c.get("is_forbidden_to_promise")),
                )
            )
        except Exception as e:  # schema từ chối (text quá ngắn, category lạ…)
            rejected.append({**c, "_ly_do": f"không hợp lệ: {e}"})

    return ExtractResult(
        claims=claims,
        rejected=rejected,
        latency_ms=latency,
        usage=usage,
        chunks=len(chunks),
        duplicates=duplicates,
        warnings=warnings,
    )
