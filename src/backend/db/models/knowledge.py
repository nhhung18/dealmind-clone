"""Dự án và kho tri thức RAG.

Bốn bảng này có từ trước (src/backend/services/rag_schema.sql, migration 0001).
Model khai báo đúng cấu trúc cũ cộng các cột mới cho màn Dự án / Kho tài liệu.
"""

from datetime import date, datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Index,
    SmallInteger,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import UserDefinedType

from backend.db.base import Base

EMBEDDING_DIMENSIONS = 1024


class Vector(UserDefinedType):
    """Kiểu `vector(n)` của pgvector — đủ để tạo cột, không cần thêm thư viện pgvector."""

    cache_ok = True

    def __init__(self, dimensions: int):
        self.dimensions = dimensions

    def get_col_spec(self, **kw) -> str:
        return f"vector({self.dimensions})"


class Tenant(Base):
    __tablename__ = "tenants"

    id: Mapped[str] = mapped_column(primary_key=True)
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))
    name: Mapped[str]


class Project(Base):
    __tablename__ = "projects"
    __table_args__ = (
        CheckConstraint("status IN ('prep', 'selling', 'closed')", name="status"),
        CheckConstraint("product_type IN ('real_estate', 'vehicle', 'general')", name="product_type"),
    )

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), primary_key=True)
    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    status: Mapped[str] = mapped_column(server_default="prep")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # Loại sản phẩm lead chọn; NULL = tự nhận từ tên dự án và tài liệu (services/document_insights.py)
    product_type: Mapped[str | None]


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (
        ForeignKeyConstraint(["tenant_id", "project_id"], ["projects.tenant_id", "projects.id"]),
        ForeignKeyConstraint(["tenant_id", "uploaded_by"], ["users.tenant_id", "users.id"]),
        CheckConstraint("effective_from <= effective_to", name="effective_range"),
        CheckConstraint(
            "kind IN ('price_list', 'sales_policy', 'legal', 'loan_policy', 'specs', 'warranty', 'reference', "
            "'process', 'other')",
            name="kind",
        ),
        CheckConstraint("index_status IN ('processing', 'ready', 'error')", name="index_status"),
        CheckConstraint("read_minutes > 0", name="read_minutes"),
        Index("documents_effective_idx", "tenant_id", "project_id", "effective_from", "effective_to"),
    )

    tenant_id: Mapped[str] = mapped_column(primary_key=True)
    project_id: Mapped[str] = mapped_column(primary_key=True)
    id: Mapped[str] = mapped_column(primary_key=True)
    title: Mapped[str]
    version: Mapped[str]
    effective_from: Mapped[date]
    effective_to: Mapped[date]
    # Bản văn bản đã duyệt: khoá object storage (uploads/...) hoặc đường dẫn file mẫu khi ingest bằng CLI.
    source_path: Mapped[str]
    original_path: Mapped[str | None]  # khoá object của file gốc (PDF/TXT/MD) lead đã tải lên
    # Cột mới — có giá trị mặc định nên rag.ingest_directory không phải sửa.
    kind: Mapped[str] = mapped_column(server_default="other")
    index_status: Mapped[str] = mapped_column(server_default="ready")
    index_error: Mapped[str | None]
    must_read: Mapped[bool] = mapped_column(server_default=text("false"))
    read_minutes: Mapped[int | None] = mapped_column(SmallInteger)
    summary: Mapped[str | None]
    uploaded_by: Mapped[UUID | None]
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())


class DocChunk(Base):
    __tablename__ = "doc_chunks"
    __table_args__ = (
        UniqueConstraint("tenant_id", "project_id", "document_id", "chunk_index"),
        # Cho khoá ngoại (tenant_id, chunk_id) từ claim và fact-check.
        UniqueConstraint("tenant_id", "id"),
        ForeignKeyConstraint(
            ["tenant_id", "project_id", "document_id"],
            ["documents.tenant_id", "documents.project_id", "documents.id"],
            ondelete="CASCADE",
        ),
        Index("doc_chunks_scope_idx", "tenant_id", "project_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    tenant_id: Mapped[str]
    project_id: Mapped[str]
    document_id: Mapped[str]
    chunk_index: Mapped[int]
    source_line: Mapped[int]
    content: Mapped[str]
    embedding_model: Mapped[str]
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIMENSIONS))
