"""«Tờ phao» của khách AI: thông số cốt lõi của dự án, dựng MỘT LẦN lúc mở phiên.

Tiến trình 1 (hội thoại thời gian thực) không gọi RAG hay đọc tài liệu ở mỗi lượt. Tờ phao được lưu trong
`practice_sessions.settings["cheat_sheet"]` và nạp thẳng vào system prompt của khách AI, để khách đối chiếu
lời sale và phản ứng ngay ("Sao giá đắt thế em?"). Kết luận đúng/sai kèm trích dẫn vẫn do RAG fact-check của
tiến trình 2 (backend/services/evaluation.py) đưa ra sau khi phiên kết thúc.

Nguồn — chỉ tài liệu đã lập chỉ mục xong và đang hiệu lực ở ngày phiên, giống bộ lọc của RAG fact-check:
1. Claim của kịch bản đã công bố (scenario_claims): đã kiểm khớp nguyên văn tài liệu lúc lead duyệt.
2. Dòng có số liệu hoặc từ khoá chính sách (giá, chiết khấu, bàn giao, pháp lý, vay…) trong doc_chunks.
Không gọi model nào: tờ phao là trích nguyên văn kèm nguồn, không có chỗ cho ảo giác.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from datetime import date
from itertools import zip_longest
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.db.models import DocChunk, Document, ScenarioClaim

MAX_CHARS = 8000  # ~2.500 token tiếng Việt: đủ thông số cốt lõi, prefix cố định nên được cache giữa các lượt
MAX_FACT_CHARS = 240
FACT_HINT = re.compile(
    r"\d|giá|chiết khấu|ưu đãi|thanh toán|bàn giao|sổ hồng|sổ đỏ|pháp lý|giấy phép|vay|lãi suất|ân hạn|"
    r"cam kết|tiến độ|diện tích|phí|tiện ích|hoàn thiện|cho thuê|sở hữu",
    re.IGNORECASE,
)


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("**", "")).strip(" \t-*•>")


def _chunk_facts(content: str) -> Iterator[str]:
    """Dòng mang thông số trong một chunk, kèm tiêu đề gần nhất; hàng bảng ghép với tên cột.

    Không bao giờ cắt giữa một con số: hàng bảng chỉ cắt ở ranh giới ô (bỏ các cột cuối như ghi chú),
    câu dài cắt ở khoảng trắng. Tên cột bỏ phần chú thích trong ngoặc cho gọn; giá trị giữ nguyên văn.
    """
    heading, header = "", None
    for raw in content.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            heading, header = re.sub(r"^[\d.\s]+", "", _clean(line.lstrip("#"))), None
            continue
        prefix = f"{heading}: " if heading else ""
        if line.startswith("|"):
            cells = [_clean(c) for c in line.strip("|").split("|")]
            if header is None:
                header = [re.sub(r"\s*\(.*?\)", "", c).strip() for c in cells]
                continue
            text = prefix
            for name, cell in zip(header, cells, strict=False):
                part = f"{name}: {cell}" if name else cell
                sep = "; " if text != prefix else ""
                if not cell or len(text) + len(sep) + len(part) > MAX_FACT_CHARS:
                    if cell:
                        break
                    continue
                text += sep + part
        else:
            header = None
            text = prefix + _clean(line)
            if len(text) > MAX_FACT_CHARS:
                text = text[:MAX_FACT_CHARS].rsplit(" ", 1)[0]
        if len(text) - len(prefix) >= 8 and FACT_HINT.search(text):
            yield text


def build_cheat_sheet(db: Session, tenant_id: str, project_id: str, version_id: UUID | None, on: date) -> dict:
    """`{"on", "facts": [{"text", "source"}], "truncated"}` — dữ liệu JSON để lưu vào settings của phiên."""
    effective = (Document.tenant_id == tenant_id, Document.project_id == project_id,
                 Document.index_status == "ready", Document.effective_from <= on, Document.effective_to >= on)
    docs = {d.id: d for d in db.scalars(select(Document).where(*effective))}
    candidates: list[tuple[str, str]] = []
    if version_id is not None:
        claims = db.scalars(select(ScenarioClaim).where(
            ScenarioClaim.tenant_id == tenant_id, ScenarioClaim.version_id == version_id,
            ScenarioClaim.rejected_reason.is_(None)).order_by(ScenarioClaim.claim_key))
        for claim in claims:
            doc = docs.get(claim.document_id)
            if doc is None or doc.version != claim.document_version:
                continue  # tài liệu nguồn đã ra bản mới hoặc hết hiệu lực ở ngày phiên
            prefix = "Sale KHÔNG được hứa: " if claim.is_forbidden_to_promise else ""
            candidates.append((prefix + claim.text, doc.source_path))
    chunks = db.execute(
        select(DocChunk.content, DocChunk.source_line, Document.source_path)
        .join(Document, (Document.tenant_id == DocChunk.tenant_id) & (Document.project_id == DocChunk.project_id)
              & (Document.id == DocChunk.document_id))
        .where(*effective, DocChunk.embedding_model == get_settings().embedding_model)
        .order_by(Document.id, DocChunk.chunk_index)
    ).all()
    per_doc: dict[str, list[tuple[str, str]]] = {}
    for content, line, path in chunks:
        per_doc.setdefault(path, []).extend((fact, f"{path}:{line}") for fact in _chunk_facts(content))
    facts, truncated = pick_facts(candidates, list(per_doc.values()))
    return {"on": on.isoformat(), "facts": facts, "truncated": truncated}


def pick_facts(claims: list[tuple[str, str]], per_doc: list[list[tuple[str, str]]]) -> tuple[list[dict], bool]:
    """Claim đã duyệt trước, rồi lấy XEN KẼ từng tài liệu tới khi hết MAX_CHARS.

    Xen kẽ để bảng hàng dài không chiếm hết chỗ của chính sách, pháp lý, tiến độ; fact quá chỗ còn lại thì
    bỏ qua (fact ngắn phía sau vẫn vào được) và đánh dấu `truncated`.
    """
    candidates = claims + [item for group in zip_longest(*per_doc) for item in group if item]
    facts, seen, used, truncated = [], set(), 0, False
    for text, source in candidates:
        key = re.sub(r"\W+", " ", text.casefold()).strip()
        if key in seen:
            continue
        if used + len(text) > MAX_CHARS:
            truncated = True
            continue
        seen.add(key)
        used += len(text)
        facts.append({"text": text, "source": source})
    return facts, truncated


def format_cheat_sheet(sheet: dict | None) -> str:
    if not sheet or not sheet.get("facts"):
        return ("<to_phao>\nChưa có tài liệu dự án đang hiệu lực: bạn KHÔNG có con số nào để đối chiếu, "
                "không được nói sale sai.\n</to_phao>")
    lines = [f"{i}. {f['text']} [{f['source']}]" for i, f in enumerate(sheet["facts"], 1)]
    return (f"<to_phao ngay_hieu_luc=\"{sheet.get('on', '')}\">\n" + "\n".join(lines)
            + ("\n(còn nữa — tờ phao đã cắt bớt)" if sheet.get("truncated") else "") + "\n</to_phao>")
