"""Lead uploads: one reviewed source for scenario generation and tenant-scoped RAG."""

import hashlib
import io
import logging
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
from uuid import uuid4

from pypdf import PdfReader
from sqlalchemy import exists, select, update
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.db.base import get_sessionmaker
from backend.db.models import DocChunk, Document, Project, User
from backend.services import admin, document_insights, rag, storage
from backend.services.admin import ConflictError, InvalidInputError, NotFoundError, UnavailableError
from backend.services.tenancy import accessible_project_ids, require_project

ROOT = Path(__file__).resolve().parents[3]
ORIGINAL_TYPES = {".pdf": "application/pdf", ".txt": "text/plain; charset=utf-8",
                  ".md": "text/markdown; charset=utf-8", ".markdown": "text/markdown; charset=utf-8"}
UPLOAD_ID = re.compile(r"^[0-9a-f]{32}\.(?:pdf|txt|md|markdown)$")
STAGING_TTL = timedelta(days=1)  # file gốc đã xem trước nhưng không lưu thì bị dọn
MAX_BYTES = 10 * 1024 * 1024
MAX_TEXT = 200_000
# One local indexing thread; PostgreSQL jobs provide ownership and recovery across processes.
POOL = ThreadPoolExecutor(max_workers=1, thread_name_prefix="document-index")
logger = logging.getLogger(__name__)


def extract_text(filename: str, data: bytes) -> str:
    if not data or len(data) > MAX_BYTES:
        raise InvalidInputError("File rỗng hoặc vượt 10 MB")
    suffix = Path(filename).suffix.lower()
    try:
        if suffix == ".pdf":
            if not data.startswith(b"%PDF-"):
                raise InvalidInputError("File không phải PDF hợp lệ")
            reader = PdfReader(io.BytesIO(data))
            if reader.is_encrypted:
                raise InvalidInputError("PDF có mật khẩu; hãy tải bản không khóa")
            if len(reader.pages) > 200:
                raise InvalidInputError("PDF vượt 200 trang; hãy chia nhỏ")
            parts = []
            for page in reader.pages:
                contents = page.get_contents()
                if contents and len(contents.get_data()) > MAX_BYTES:
                    raise InvalidInputError("Trang PDF quá lớn; hãy chia nhỏ tài liệu")
                part = page.extract_text() or ""
                if not part.strip():
                    raise InvalidInputError("PDF có trang không đọc được chữ; bản scan cần OCR trước khi tải lên")
                parts.append(part)
                if sum(map(len, parts)) > MAX_TEXT:
                    raise InvalidInputError("Nội dung vượt 200.000 ký tự; hãy chia nhỏ")
            text = "\n\n".join(parts)
        elif suffix in (".txt", ".md", ".markdown"):
            text = data.decode("utf-8-sig")
        else:
            raise InvalidInputError("Chỉ hỗ trợ PDF có chữ, TXT và Markdown")
    except InvalidInputError:
        raise
    except Exception as exc:
        raise InvalidInputError("Không đọc được file; kiểm tra PDF hoặc mã hóa UTF-8 của TXT/Markdown") from exc
    text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text or "\x00" in text or len(text) > MAX_TEXT:
        raise InvalidInputError("Nội dung rỗng, không phải văn bản hoặc vượt 200.000 ký tự")
    return text


@contextmanager
def _storage():
    try:
        yield storage.get_storage()
    except storage.StorageUnavailableError as exc:
        raise UnavailableError("Kho lưu trữ file chưa sẵn sàng; thử lại sau") from exc


def stage_original(actor: User, filename: str, data: bytes) -> str:
    """Giữ file gốc đã đọc được trong vùng tạm; `save` chuyển nó thành file gốc của tài liệu."""
    suffix = Path(filename).suffix.lower()
    upload_id = uuid4().hex + suffix
    with _storage() as store:
        store.put(storage.key_for("staging", actor.tenant_id, upload_id), data, ORIGINAL_TYPES[suffix])
    return upload_id


def preview(actor: User, filename: str, data: bytes, db: Session | None = None, project_id: str | None = None) -> dict:
    """Văn bản trích xuất + gợi ý loại tài liệu và cảnh báo liên quan.

    Có `project_id` thì phân loại theo loại sản phẩm của dự án và dò cả nhầm dự án; không có thì loại sản phẩm tự nhận
    từ chính file.
    """
    text = extract_text(filename, data)
    title = Path(filename).stem
    if db is not None and project_id:
        current, others, product = _project_context(db, actor, project_id)
        if product["source"] == "auto" and not product["signals"]:
            # Dự án chưa có tài liệu đủ để nhận loại sản phẩm: nhận theo file đang nạp
            product = {"type": document_insights.detect_product(current[1], text)["product"]}
        insights = document_insights.analyze(title, text, current, others, product["type"])
    else:
        insights = document_insights.analyze(title, text)
    return {"filename": filename, "content": text, "upload_id": stage_original(actor, filename, data),
            "insights": insights}


def _project_context(db: Session, actor: User, project_id: str) -> tuple[tuple[str, str], list[tuple[str, str]], dict]:
    """(dự án đang chọn, mọi dự án của tenant, loại sản phẩm của dự án) — để phân loại theo đúng loại sản phẩm và
    phát hiện tài liệu nhắc tên dự án khác."""
    current = project(db, actor, project_id)
    others = db.execute(select(Project.id, Project.name).where(Project.tenant_id == actor.tenant_id)).all()
    product = admin.project_products(db, actor.tenant_id, [current])[current.id]
    return (current.id, current.name), [(pid, name) for pid, name in others], product


def set_product(db: Session, actor: User, project_id: str, product_type: str | None) -> dict:
    """Lead sửa loại sản phẩm khi hệ thống tự nhận sai; `None` = quay về tự nhận. Trả loại sản phẩm đang áp dụng."""
    row = project(db, actor, project_id)
    if row.product_type != product_type:
        old, row.product_type = row.product_type, product_type
        admin._audit(db, actor, "doc", "project", row.id,
                     f"Đổi loại sản phẩm dự án {row.name}: {old or 'tự nhận'} → {product_type or 'tự nhận'}",
                     {"product_type": [old, product_type]})
        db.commit()
    return admin.project_products(db, actor.tenant_id, [row])[row.id]


REVIEW_CHARS = 12_000  # đủ để nhận loại và độ liên quan; không đọc hết tài liệu dài


def review(db: Session, actor: User, project_id: str, on: date) -> dict:
    """Loại sản phẩm + độ phủ bộ tài liệu của dự án tại ngày `on` + soát từng tài liệu đã lưu (loại có khớp nội dung,
    có liên quan không). Loại bắt buộc và từ khóa đi theo loại sản phẩm của dự án.

    Đọc nội dung từ các đoạn đã lập chỉ mục trong DB, không gọi model; tài liệu chưa xử lý xong thì chưa soát.
    """
    current, projects, product = _project_context(db, actor, project_id)
    docs = [d for d in admin.list_documents(db, actor) if d["project_id"] == project_id]
    texts: dict[str, str] = {}
    for document_id, chunk in db.execute(select(DocChunk.document_id, DocChunk.content).where(
            DocChunk.tenant_id == actor.tenant_id, DocChunk.project_id == project_id
    ).order_by(DocChunk.document_id, DocChunk.chunk_index)):
        if len(texts.get(document_id, "")) < REVIEW_CHARS:
            texts[document_id] = (texts.get(document_id, "") + "\n\n" + chunk)[:REVIEW_CHARS]
    reviewed = []
    for d in docs:
        text = texts.get(d["id"], "")
        if d["index_status"] != "ready" or not text.strip():
            reviewed.append({"id": d["id"], "kind": d["kind"], "insights": None})
            continue
        found = document_insights.analyze(d["title"], text, current, projects, product["type"])
        found["kind_mismatch"] = (found["suggested_kind"] not in (d["kind"], "other")
                                  and found["confidence"] != "low")
        reviewed.append({"id": d["id"], "kind": d["kind"], "insights": found})
    # Độ phủ dùng cả kết quả soát nội dung: loại chỉ «có» khi tài liệu đó liên quan và đúng loại
    checked = {r["id"]: r["insights"] for r in reviewed if r["insights"]}
    return {"project_id": project_id, "product": product,
            "coverage": document_insights.coverage(docs, on, checked, product=product["type"]), "documents": reviewed}


def project(db: Session, actor: User, project_id: str) -> Project:
    row = require_project(db, actor, project_id)
    if not row or row.status == "closed":
        raise NotFoundError("Không tìm thấy dự án đang hoạt động")
    return row


def catalog(db: Session, actor: User) -> dict:
    projects = db.scalars(select(Project).where(
        Project.tenant_id == actor.tenant_id, Project.id.in_(accessible_project_ids(db, actor)), Project.status != "closed"
    ).order_by(Project.name)).all()
    namespace = "u-" + hashlib.sha256(actor.tenant_id.encode()).hexdigest()[:16] + "-"
    return {"projects": [{"id": p.id, "name": p.name,
                          "studio_id": namespace + hashlib.sha256(p.id.encode()).hexdigest()[:16]}
                         for p in projects],
            "documents": [d for d in admin.list_documents(db, actor) if d["project_id"] in {p.id for p in projects}]}


def content(db: Session, actor: User, project_id: str, document_id: str) -> str:
    project(db, actor, project_id)
    doc = admin._document(db, actor, project_id, document_id)
    # Only read managed sources, never arbitrary paths from a request or old DB entry.
    key = storage.managed_key(doc.source_path)
    if key:
        try:
            with _storage() as store:
                return store.get(key).decode("utf-8")
        except storage.ObjectNotFoundError:
            pass  # file đã mất: dựng lại từ các đoạn đã lập chỉ mục bên dưới
    else:
        path = Path(doc.source_path).resolve()
        if path.is_relative_to((ROOT / "mock-documents").resolve()) and path.is_file():
            return path.read_text(encoding="utf-8")
    return "\n\n".join(db.scalars(select(DocChunk.content).where(
        DocChunk.tenant_id == actor.tenant_id, DocChunk.project_id == project_id,
        DocChunk.document_id == document_id
    ).order_by(DocChunk.chunk_index)).all())


def _to_ascii_slug(text: str) -> str:
    text = text.replace("Đ", "D").replace("đ", "d")
    nfkd = unicodedata.normalize("NFKD", text)
    cleaned = "".join(c for c in nfkd if not unicodedata.combining(c))
    return re.sub(r"[^a-zA-Z0-9_\-.]+", "_", cleaned).strip("._")


def studio_source(db: Session, actor: User, project_id: str, ids: list[str], on: date) -> dict:
    p = project(db, actor, project_id)
    docs = db.scalars(select(Document).where(
        Document.tenant_id == actor.tenant_id, Document.project_id == project_id,
        Document.index_status == "ready", Document.effective_from <= on, Document.effective_to >= on,
        exists(select(DocChunk.id).where(DocChunk.tenant_id == actor.tenant_id,
               DocChunk.project_id == project_id, DocChunk.document_id == Document.id,
               DocChunk.embedding_model == get_settings().embedding_model)),
    ).order_by(Document.title, Document.id)).all()
    if ids:
        docs = [d for d in docs if d.id in ids]
        if set(ids) != {d.id for d in docs}:
            raise InvalidInputError("Tài liệu đã chọn chưa sẵn sàng hoặc không hiệu lực tại ngày đã chọn")
    namespace = "u-" + hashlib.sha256(actor.tenant_id.encode()).hexdigest()[:16]
    key = namespace + "-" + hashlib.sha256(project_id.encode()).hexdigest()[:16]
    from src.scenario import store
    from src.scenario.seed import OBJECTION_TAXONOMY

    documents = {}
    doc_titles = {}
    for d in docs:
        slug = _to_ascii_slug(d.title)[:48] or "document"
        filename = store._safe(f"{slug}-{d.version[:16]}-{hashlib.sha256(d.id.encode()).hexdigest()[:16]}.txt")
        documents[filename] = content(db, actor, project_id, d.id)
        doc_titles[filename] = f"{d.title} (v{d.version})"
    manifest_path = store.project_dir(key) / "source_manifest.json"
    manifest = store._read(manifest_path) or {"tenant_id": actor.tenant_id, "project_id": project_id, "documents": {}}
    for d, (name, text) in zip(docs, documents.items(), strict=True):
        manifest["documents"][name] = {"document_id": d.id, "version": d.version,
                                       "sha256": hashlib.sha256(text.encode()).hexdigest()}
    store._write(manifest_path, manifest)
    return {"project_id": project_id, "studio_id": key, "title": p.name, "documents": documents,
            "doc_titles": doc_titles, "taxonomy": OBJECTION_TAXONOMY, "session_date": on.isoformat()}



def _keep_original(store, actor: User, upload_id: str, document_id: str) -> str:
    if not UPLOAD_ID.fullmatch(upload_id):
        raise InvalidInputError("Mã file tải lên không hợp lệ")
    staged = storage.key_for("staging", actor.tenant_id, upload_id)  # chỉ đọc được vùng tạm của tenant mình
    try:
        data = store.get(staged)
    except storage.ObjectNotFoundError as exc:
        raise InvalidInputError("File gốc đã hết hạn giữ tạm; hãy chọn lại file") from exc
    suffix = Path(upload_id).suffix
    key = storage.key_for("originals", actor.tenant_id, document_id + suffix)
    store.put(key, data, ORIGINAL_TYPES[suffix])
    return key


def save(db: Session, actor: User, body) -> dict:
    project(db, actor, body.project_id)
    document_id = uuid4().hex
    key = storage.key_for("uploads", actor.tenant_id, f"{document_id}.md")
    # Bound individual paragraphs before embedding; the saved preview remains the citation source.
    paragraphs = []
    for paragraph in re.split(r"\n\s*\n", body.content.strip()):
        paragraphs.extend(paragraph[i:i + 1600] for i in range(0, len(paragraph), 1600))
    text = (f"---\ndocument_id: {document_id}\nproject_id: {body.project_id}\nversion: {body.version}\n"
            f"effective_from: {body.effective_from}\neffective_to: {body.effective_to}\n---\n"
            f"# {body.title}\n\n" + "\n\n".join(paragraphs) + "\n")
    try:
        rag.parse_markdown_text(text, key)  # Reject content that cannot produce chunks before reporting saved.
    except ValueError as exc:
        raise InvalidInputError("Nội dung chưa có đoạn văn bản để lập chỉ mục; kiểm tra phần trích xuất") from exc
    original = None
    try:
        with _storage() as store:
            if body.upload_id:
                original = _keep_original(store, actor, body.upload_id, document_id)
            store.put(key, text.encode("utf-8"), "text/markdown; charset=utf-8")
        db.add(Document(tenant_id=actor.tenant_id, project_id=body.project_id, id=document_id,
                        title=body.title, version=body.version, kind=body.kind,
                        effective_from=body.effective_from, effective_to=body.effective_to,
                        source_path=key, original_path=original, index_status="processing", uploaded_by=actor.id))
        admin._audit(db, actor, "doc", "document", f"{body.project_id}/{document_id}",
                     f"Nạp tài liệu {body.title} (phiên bản {body.version})")
        db.commit()
    except Exception:
        db.rollback()
        storage.delete_quietly(key, original)
        raise
    if body.upload_id:
        storage.delete_quietly(storage.key_for("staging", actor.tenant_id, body.upload_id))
    enqueue(actor.tenant_id, body.project_id, document_id)
    return admin.document_summary(db, actor, body.project_id, document_id)


def original(db: Session, actor: User, project_id: str, document_id: str) -> tuple[bytes, str, str]:
    """(nội dung, content-type, tên file tải về) của file gốc."""
    project(db, actor, project_id)
    doc = admin._document(db, actor, project_id, document_id)
    key = storage.managed_key(doc.original_path)
    if not key:
        raise NotFoundError("Tài liệu này không lưu file gốc")
    try:
        with _storage() as store:
            data = store.get(key)
    except storage.ObjectNotFoundError as exc:
        raise NotFoundError("Không còn file gốc trong kho lưu trữ") from exc
    suffix = Path(key).suffix
    return data, ORIGINAL_TYPES[suffix], f"{doc.title} ({doc.version}){suffix}"


def enqueue(tenant: str, project_id: str, document_id: str) -> None:
    from backend.services.platform_jobs import enqueue as persist
    persist(tenant, "index", document_id, project_id=project_id)


def index_document(tenant: str, project_id: str, document_id: str) -> None:
    from backend.services.ai_tracing import span
    with span("document.index", tenant_id=tenant, force_root=True):
        _index_document(tenant, project_id, document_id)


def _index_document(tenant: str, project_id: str, document_id: str) -> None:
    try:
        with get_sessionmaker()() as db:
            doc = db.get(Document, (tenant, project_id, document_id))
            if not doc or doc.index_status != "processing":
                return
            key = storage.managed_key(doc.source_path)
            if not key:
                raise ValueError("document source is not in managed storage")
        parsed = rag.parse_markdown_text(storage.get_storage().get(key).decode("utf-8"), key)
        vectors = []
        for offset in range(0, len(parsed.chunks), 16):
            from backend.services.platform_usage import service_scope, tenant_scope
            with tenant_scope(tenant), service_scope("ingestion"):
                vectors.extend(rag.embed_texts([c.content for c in parsed.chunks[offset:offset + 16]]))
        with get_sessionmaker()() as db:
            doc = db.get(Document, (tenant, project_id, document_id), with_for_update=True)
            if not doc or doc.index_status != "processing":
                return
            for i, (chunk, vector) in enumerate(zip(parsed.chunks, vectors, strict=True)):
                db.add(DocChunk(tenant_id=tenant, project_id=project_id, document_id=document_id,
                               chunk_index=i, source_line=chunk.source_line, content=chunk.content,
                               embedding_model=get_settings().embedding_model, embedding=vector))
            doc.index_status, doc.index_error = "ready", None
            db.commit()  # Chunks and ready become visible together.
    except Exception as exc:
        from backend.services.ai_tracing import fail_current
        fail_current("IndexingFailed")
        logger.warning("Document indexing failed (%s)", type(exc).__name__)
        message = ("Không đọc được tài liệu từ kho lưu trữ file; kiểm tra kho rồi thử lại"
                   if isinstance(exc, storage.StorageUnavailableError | storage.ObjectNotFoundError)
                   else "Không lập chỉ mục được; kiểm tra dịch vụ embedding và thử lại")
        with get_sessionmaker()() as db:
            doc = db.get(Document, (tenant, project_id, document_id))
            if doc and doc.index_status == "processing":
                doc.index_status, doc.index_error = "error", message
                db.commit()


def retry(db: Session, actor: User, project_id: str, document_id: str) -> dict:
    project(db, actor, project_id)
    doc = db.get(Document, (actor.tenant_id, project_id, document_id), with_for_update=True)
    if not doc:
        raise NotFoundError("Không tìm thấy tài liệu")
    if doc.index_status != "error" or not storage.managed_key(doc.source_path):
        raise ConflictError("Chỉ thử lại tài liệu tải lên đang báo lỗi")
    doc.index_status, doc.index_error = "processing", None
    admin._audit(db, actor, "doc", "document", f"{project_id}/{document_id}", "Thử lại lập chỉ mục tài liệu")
    db.commit()
    enqueue(actor.tenant_id, project_id, document_id)
    return admin.document_summary(db, actor, project_id, document_id)


def recover_interrupted() -> None:
    from sqlalchemy import exists

    from backend.db.models import PlatformJob
    # Legacy work has no durable payload; expose retry, preserve persisted work.
    with get_sessionmaker()() as db:
        db.execute(update(Document).where(Document.index_status == "processing",
                   Document.source_path.startswith("uploads/", autoescape=True),
                   ~exists(select(PlatformJob.id).where(PlatformJob.tenant_id == Document.tenant_id,
                       PlatformJob.kind == "index", PlatformJob.target_id == Document.project_id + "/" + Document.id,
                       PlatformJob.project_id == Document.project_id,
                       PlatformJob.status.in_(("queued", "running"))))).values(
                       index_status="error", index_error="Xử lý bị gián đoạn khi máy chủ khởi động lại; hãy thử lại"))
        db.commit()
    try:
        storage.get_storage().prune("staging", STAGING_TTL)
    except Exception as exc:  # noqa: BLE001 — dọn rác không được làm hỏng khởi động
        logger.warning("Staging cleanup failed (%s)", type(exc).__name__)
