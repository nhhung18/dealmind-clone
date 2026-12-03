from datetime import date
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy.orm import Session

from backend.api.lead import require_lead
from backend.db.base import get_db
from backend.db.models import User
from backend.models.schemas import DocKind, ProductType
from backend.services import project_documents as svc
from backend.services.auth import AuthError

router = APIRouter(prefix="/lead/documents", tags=["lead-documents"])
Lead = Depends(require_lead)
DB = Depends(get_db)
Line = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200, pattern=r"^[^\r\n]+$")]


class DocumentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    project_id: Line
    title: Line
    version: Line
    kind: DocKind = "other"
    effective_from: date
    effective_to: date
    content: str = Field(min_length=1, max_length=svc.MAX_TEXT)
    upload_id: str | None = Field(default=None, pattern=svc.UPLOAD_ID.pattern)  # từ /preview: giữ file gốc

    @model_validator(mode="after")
    def valid(self):
        if self.effective_to < self.effective_from:
            raise ValueError("Ngày hết hiệu lực phải sau ngày bắt đầu")
        if not self.content.strip() or "\x00" in self.content:
            raise ValueError("Nội dung không phải văn bản hợp lệ")
        return self


class ProductInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product_type: ProductType | None  # null = tự nhận từ tên dự án và tài liệu


def run(action, *args):
    try:
        return action(*args)
    except AuthError as exc:
        raise HTTPException(exc.status, str(exc)) from exc


@router.get("")
def catalog(lead: User = Lead, db: Session = DB):
    return svc.catalog(db, lead)


@router.post("/preview")
async def preview(file: Annotated[UploadFile, File()], project_id: str | None = Query(default=None, max_length=200),
                  lead: User = Lead, db: Session = DB):
    """`project_id` (dự án đang chọn) để gợi ý thêm cảnh báo «tài liệu có vẻ thuộc dự án khác»."""
    data = await file.read(svc.MAX_BYTES + 1)
    return await run_in_threadpool(run, svc.preview, lead, file.filename or "", data, db, project_id)


@router.post("", status_code=202)
def save(body: DocumentInput, lead: User = Lead, db: Session = DB):
    return run(svc.save, db, lead, body)


@router.get("/source/{project_id}")
def source(project_id: str, ids: str = Query(default="", max_length=4000),
           on: date = Query(default_factory=date.today), lead: User = Lead, db: Session = DB):
    return run(svc.studio_source, db, lead, project_id, [i for i in ids.split(",") if i], on)


@router.get("/review/{project_id}")
def review(project_id: str, on: date = Query(default_factory=date.today), lead: User = Lead, db: Session = DB):
    """Loại tài liệu bắt buộc còn thiếu + soát loại/độ liên quan từng tài liệu đã lưu. Khai báo trước route
    `/{project_id}/{document_id}` để «review» không bị hiểu là mã dự án."""
    return run(svc.review, db, lead, project_id, on)


@router.post("/product/{project_id}")
def set_product(project_id: str, body: ProductInput, lead: User = Lead, db: Session = DB):
    """Lead sửa loại sản phẩm của dự án khi hệ thống tự nhận sai (bất động sản, xe, sản phẩm khác) hoặc trả về tự nhận."""
    return run(svc.set_product, db, lead, project_id, body.product_type)


@router.get("/{project_id}/{document_id}")
def detail(project_id: str, document_id: str, lead: User = Lead, db: Session = DB):
    return {"content": run(svc.content, db, lead, project_id, document_id)}


@router.get("/{project_id}/{document_id}/original")
def original(project_id: str, document_id: str, download: bool = False, lead: User = Lead, db: Session = DB):
    return original_response(*run(svc.original, db, lead, project_id, document_id), download=download)


def original_response(data: bytes, content_type: str, filename: str, *, download: bool = False) -> Response:
    """File gốc: mặc định mở ngay trên trình duyệt (`inline`), `?download=1` thì tải về."""
    ascii_name = filename.encode("ascii", "ignore").decode().replace('"', "") or "document"
    if not download and content_type.startswith("text/markdown"):
        # Nhiều trình duyệt không hiển thị text/markdown mà bắt tải về; xem trực tiếp thì trả văn bản thường.
        content_type = "text/plain; charset=utf-8"
    disposition = "attachment" if download else "inline"
    return Response(data, media_type=content_type, headers={
        "Content-Disposition": f"{disposition}; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(filename)}",
        "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@router.post("/{project_id}/{document_id}/retry", status_code=202)
def retry(project_id: str, document_id: str, lead: User = Lead, db: Session = DB):
    return run(svc.retry, db, lead, project_id, document_id)
