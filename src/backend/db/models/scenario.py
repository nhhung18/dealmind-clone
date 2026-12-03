"""Chân dung khách và xưởng kịch bản của lead: tài liệu → claim → cây → cổng đo → duyệt.

Mỗi lần "Sinh cây" tạo một ScenarioVersion. Claim, nút, nhánh chụp lại theo
phiên bản; phiên bản đã duyệt thì bất biến (trigger trong migration 0002), nên
phiên luyện cũ luôn chấm theo đúng cây lúc đó.
"""

from datetime import datetime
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
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Text

from backend.db.base import Base, uuid_pk

NODE_KINDS = ("root", "probe", "answer", "acknowledge", "reframe", "close", "handoff", "refuse")


class CustomerPersona(Base):
    __tablename__ = "customer_personas"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        ForeignKeyConstraint(["tenant_id", "project_id"], ["projects.tenant_id", "projects.id"]),
        ForeignKeyConstraint(["tenant_id", "created_by"], ["users.tenant_id", "users.id"]),
        CheckConstraint("difficulty BETWEEN 1 AND 3", name="difficulty"),
    )

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"))
    id: Mapped[UUID] = uuid_pk()
    project_id: Mapped[str | None]  # NULL = dùng cho mọi dự án
    name: Mapped[str]
    description: Mapped[str]
    difficulty: Mapped[int] = mapped_column(SmallInteger)
    # behavior_style, buying_intent, primary_objection, background, xung_ho
    traits: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'"))
    hidden_goal: Mapped[str | None]  # sale không thấy
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))
    created_by: Mapped[UUID | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Scenario(Base):
    """Một dòng trong danh sách "Kịch bản của nhóm"."""

    __tablename__ = "scenarios"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        ForeignKeyConstraint(["tenant_id", "project_id"], ["projects.tenant_id", "projects.id"]),
        ForeignKeyConstraint(["tenant_id", "team_id"], ["teams.tenant_id", "teams.id"]),
        ForeignKeyConstraint(["tenant_id", "created_by"], ["users.tenant_id", "users.id"]),
        # live_version_id phải là phiên bản của chính kịch bản này.
        ForeignKeyConstraint(
            ["tenant_id", "id", "live_version_id"],
            ["scenario_versions.tenant_id", "scenario_versions.scenario_id", "scenario_versions.id"],
            use_alter=True,
        ),
        Index("scenarios_project_idx", "tenant_id", "project_id", postgresql_where=text("archived_at IS NULL")),
        CheckConstraint("briefing_mode IN ('inherit', 'on', 'off')", name="briefing_mode"),
    )

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"))
    id: Mapped[UUID] = uuid_pk()
    project_id: Mapped[str]
    team_id: Mapped[UUID | None]  # NULL = dùng chung toàn công ty
    name: Mapped[str]
    live_version_id: Mapped[UUID | None]  # phiên bản sale đang luyện
    # Tài liệu hỗ trợ (tờ phao): inherit = theo dự án của nhóm sale; on/off = kịch bản này ghi đè
    briefing_mode: Mapped[str] = mapped_column(server_default="inherit")
    created_by: Mapped[UUID]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    archived_at: Mapped[datetime | None]


class ScenarioVersion(Base):
    __tablename__ = "scenario_versions"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        UniqueConstraint("scenario_id", "version"),
        UniqueConstraint("tenant_id", "scenario_id", "id"),
        ForeignKeyConstraint(
            ["tenant_id", "scenario_id"], ["scenarios.tenant_id", "scenarios.id"], ondelete="CASCADE"
        ),
        ForeignKeyConstraint(["tenant_id", "built_by"], ["users.tenant_id", "users.id"]),
        ForeignKeyConstraint(["tenant_id", "approved_by"], ["users.tenant_id", "users.id"]),
        ForeignKeyConstraint(
            ["id", "root_node_key"], ["tree_nodes.version_id", "tree_nodes.node_key"],
            use_alter=True, deferrable=True, initially="DEFERRED",
        ),
        CheckConstraint("version > 0", name="version"),
        CheckConstraint("status IN ('draft', 'approved', 'retired')", name="status"),
        # Duyệt dù cổng đo chưa đạt thì bắt buộc có lý do — đúng quy tắc trên màn duyệt.
        CheckConstraint(
            "status = 'draft' OR (approved_by IS NOT NULL AND approved_at IS NOT NULL AND gate_passed IS NOT NULL"
            " AND (gate_passed OR length(btrim(coalesce(approval_note, ''))) > 0))",
            name="approval",
        ),
    )

    tenant_id: Mapped[str]
    id: Mapped[UUID] = uuid_pk()
    scenario_id: Mapped[UUID]
    version: Mapped[int]
    status: Mapped[str] = mapped_column(server_default="draft")
    # [{document_id, version}] đã dùng khi trích claim — so với documents để biết cây đã cũ.
    source_documents: Mapped[list] = mapped_column(JSONB, server_default=text("'[]'"))
    artifact: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'"))
    root_node_key: Mapped[str | None]
    built_by: Mapped[UUID]
    built_at: Mapped[datetime] = mapped_column(server_default=func.now())
    gate_passed: Mapped[bool | None]  # kết quả cổng đo gần nhất; NULL = chưa chấm
    approved_by: Mapped[UUID | None]
    approved_at: Mapped[datetime | None]
    approval_note: Mapped[str | None]


class ScenarioClaim(Base):
    """Claim trích từ tài liệu, kể cả claim bị loại (để lead thấy lý do)."""

    __tablename__ = "scenario_claims"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "version_id"], ["scenario_versions.tenant_id", "scenario_versions.id"], ondelete="CASCADE"
        ),
        ForeignKeyConstraint(
            ["tenant_id", "project_id", "document_id"],
            ["documents.tenant_id", "documents.project_id", "documents.id"],
        ),
        # Ingest lại xoá chunk cũ → chỉ bỏ chunk_id, source_span vẫn giữ trích dẫn.
        ForeignKeyConstraint(
            ["tenant_id", "chunk_id"], ["doc_chunks.tenant_id", "doc_chunks.id"], ondelete="SET NULL (chunk_id)"
        ),
        CheckConstraint("claim_key ~ '^C[0-9]{3,}$'", name="claim_key"),
    )

    tenant_id: Mapped[str]
    version_id: Mapped[UUID] = mapped_column(primary_key=True)
    claim_key: Mapped[str] = mapped_column(primary_key=True)
    category: Mapped[str]
    text: Mapped[str]
    source_span: Mapped[str]  # câu nguyên văn trong tài liệu
    project_id: Mapped[str]
    document_id: Mapped[str]
    document_version: Mapped[str]
    chunk_id: Mapped[int | None] = mapped_column(BigInteger)
    is_forbidden_to_promise: Mapped[bool] = mapped_column(server_default=text("false"))
    rejected_reason: Mapped[str | None]  # NULL = giữ


class TreeNode(Base):
    """Ô trên cây = câu SALE nên nói."""

    __tablename__ = "tree_nodes"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "version_id"], ["scenario_versions.tenant_id", "scenario_versions.id"], ondelete="CASCADE"
        ),
        CheckConstraint(f"kind IN {NODE_KINDS}", name="kind"),
        CheckConstraint("tone_level BETWEEN 1 AND 3", name="tone_level"),
    )

    tenant_id: Mapped[str]
    version_id: Mapped[UUID] = mapped_column(primary_key=True)
    node_key: Mapped[str] = mapped_column(primary_key=True)
    kind: Mapped[str]
    title: Mapped[str]
    template: Mapped[str]  # câu chuẩn, chèn claim bằng {{Cxxx}}
    tone_label: Mapped[str]
    tone_level: Mapped[int] = mapped_column(SmallInteger)
    topic: Mapped[str | None]
    guardrails: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default=text("'{}'"))
    is_terminal: Mapped[bool] = mapped_column(server_default=text("false"))


class NodeClaim(Base):
    __tablename__ = "node_claims"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "version_id"], ["scenario_versions.tenant_id", "scenario_versions.id"], ondelete="CASCADE"
        ),
        ForeignKeyConstraint(
            ["version_id", "node_key"], ["tree_nodes.version_id", "tree_nodes.node_key"], ondelete="CASCADE"
        ),
        ForeignKeyConstraint(
            ["version_id", "claim_key"], ["scenario_claims.version_id", "scenario_claims.claim_key"],
            ondelete="CASCADE",
        ),
    )

    tenant_id: Mapped[str]
    version_id: Mapped[UUID] = mapped_column(primary_key=True)
    node_key: Mapped[str] = mapped_column(primary_key=True)
    claim_key: Mapped[str] = mapped_column(primary_key=True)


class TreeEdge(Base):
    """Nhánh = câu KHÁCH (AI) nói, dẫn từ nút này sang nút kia."""

    __tablename__ = "tree_edges"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "version_id"], ["scenario_versions.tenant_id", "scenario_versions.id"], ondelete="CASCADE"
        ),
        ForeignKeyConstraint(
            ["version_id", "source_key"], ["tree_nodes.version_id", "tree_nodes.node_key"], ondelete="CASCADE"
        ),
        ForeignKeyConstraint(
            ["version_id", "target_key"], ["tree_nodes.version_id", "tree_nodes.node_key"], ondelete="CASCADE"
        ),
    )

    tenant_id: Mapped[str]
    version_id: Mapped[UUID] = mapped_column(primary_key=True)
    edge_key: Mapped[str] = mapped_column(primary_key=True)
    source_key: Mapped[str]
    target_key: Mapped[str]
    position: Mapped[int] = mapped_column(SmallInteger, server_default="0")  # bố cục cây phụ thuộc thứ tự
    intent: Mapped[str]
    examples: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default=text("'{}'"))


class GateReport(Base):
    """Kết quả cổng đo — đọc/ghi nguyên khối nên để jsonb."""

    __tablename__ = "gate_reports"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "version_id"], ["scenario_versions.tenant_id", "scenario_versions.id"], ondelete="CASCADE"
        ),
        Index("gate_reports_version_idx", "version_id", text("evaluated_at DESC")),
    )

    tenant_id: Mapped[str]
    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    version_id: Mapped[UUID]
    passed: Mapped[bool]
    verdict: Mapped[str]
    counts: Mapped[dict] = mapped_column(JSONB)  # {blocker, warning, info}
    metrics: Mapped[list] = mapped_column(JSONB)  # [{group, name, value, threshold, passed}]
    findings: Mapped[list] = mapped_column(JSONB)  # [{severity, where, node, detail}]
    evaluated_at: Mapped[datetime] = mapped_column(server_default=func.now())
