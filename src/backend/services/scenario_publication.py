"""Publish a reviewed, source-verified studio artifact into the shared catalog."""
import hashlib
from datetime import UTC, datetime
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.db.models import (
    Document,
    GateReport,
    NodeClaim,
    Project,
    Scenario,
    ScenarioClaim,
    ScenarioVersion,
    TreeEdge,
    TreeNode,
    User,
)
from backend.services import admin
from backend.services.admin import InvalidInputError, NotFoundError
from backend.services.project_documents import content
from backend.services.tenancy import accessible_project_ids, require_project
from src.scenario import store
from src.scenario.schema import ScenarioTree


def studio_project_id(db: Session, actor: User, studio_id: str) -> str:
    namespace = "u-" + hashlib.sha256(actor.tenant_id.encode()).hexdigest()[:16] + "-"
    for pid in accessible_project_ids(db, actor):
        if namespace + hashlib.sha256(pid.encode()).hexdigest()[:16] == studio_id:
            return pid
    raise NotFoundError("Không tìm thấy dự án trong phạm vi được phân công")


def publish(db: Session, actor: User, studio_id: str, version: str, note: str) -> dict:
    studio_id, version = store._safe(studio_id), store._safe(version)
    project_id = studio_project_id(db, actor, studio_id)
    project = require_project(db, actor, project_id)
    if project.status == "closed":
        raise InvalidInputError("Không công bố kịch bản cho dự án đã đóng")
    # Serialise versions and duplicate approval in the project transaction.
    db.scalar(select(Project).where(Project.tenant_id == actor.tenant_id, Project.id == project_id).with_for_update())
    payload = store.load_tree(studio_id, version)
    if not payload:
        raise NotFoundError("Không có phiên bản cây này")
    tree = ScenarioTree.model_validate(payload)
    report = store.load_report(studio_id, version) or {}
    if not report.get("passed") and not note.strip():
        raise InvalidInputError("Cổng đo chưa đạt; cần ghi lý do khi duyệt")
    sid = uuid5(NAMESPACE_URL, f"dealmind:studio:{actor.tenant_id}:{studio_id}")
    vid = uuid5(sid, version)
    existing = db.get(ScenarioVersion, vid)
    if existing:
        if existing.tenant_id != actor.tenant_id:
            raise NotFoundError("Không có phiên bản cây này")
        return {"scenario_id": sid, "scenario_version_id": vid, "project_id": project_id}
    manifest = store._read(store.project_dir(studio_id) / "source_manifest.json") or {}
    if manifest.get("tenant_id") != actor.tenant_id or manifest.get("project_id") != project_id:
        raise InvalidInputError("Nguồn chưa được liên kết với tài liệu dự án; hãy lấy nguồn từ kho tài liệu")
    sources = {}
    for claim in tree.claims:
        entry = manifest.get("documents", {}).get(claim.source_doc)
        if not entry:
            raise InvalidInputError("Claim không có tài liệu nguồn trong dự án")
        doc = db.get(Document, (actor.tenant_id, project_id, entry["document_id"]))
        text = content(db, actor, project_id, entry["document_id"]) if doc else ""
        if not doc or doc.version != entry["version"] or doc.index_status != "ready" or claim.source_span not in text:
            raise InvalidInputError("Claim không trích đúng phiên bản tài liệu đã sẵn sàng")
        if hashlib.sha256(text.encode()).hexdigest() != entry["sha256"]:
            raise InvalidInputError("Tài liệu nguồn đã thay đổi; hãy tạo lại kịch bản")
        sources[claim.source_doc] = entry
    if tree.root not in {n.id for n in tree.nodes}:
        raise InvalidInputError("Cây không có nút gốc hợp lệ")
    scenario = db.get(Scenario, sid)
    if scenario is None:
        scenario = Scenario(id=sid, tenant_id=actor.tenant_id, project_id=project_id,
                            name=tree.title, created_by=actor.id)
        db.add(scenario)
        db.flush()
    next_version = (db.scalar(select(func.max(ScenarioVersion.version)).where(ScenarioVersion.scenario_id == sid)) or 0) + 1
    artifact = tree.model_dump(mode="json")
    artifact["status"] = "approved"
    for claim in artifact["claims"]:
        claim["approved_by"] = str(actor.id)
        claim["approved_at"] = datetime.now(UTC).isoformat()
    artifact["approval"] = {"by": str(actor.id), "at": datetime.now(UTC).isoformat(), "note": note}
    row = ScenarioVersion(id=vid, tenant_id=actor.tenant_id, scenario_id=sid, version=next_version,
        status="draft", built_by=actor.id, source_documents=list(sources.values()), artifact=artifact)
    db.add(row)
    db.flush()
    for claim in tree.claims:
        entry = sources[claim.source_doc]
        db.add(ScenarioClaim(tenant_id=actor.tenant_id, version_id=vid, claim_key=claim.id,
            category=claim.category.value, text=claim.text, source_span=claim.source_span,
            project_id=project_id, document_id=entry["document_id"], document_version=entry["version"],
            is_forbidden_to_promise=claim.is_forbidden_to_promise))
    for node in tree.nodes:
        db.add(TreeNode(tenant_id=actor.tenant_id, version_id=vid, node_key=node.id,
            kind=node.kind.value, title=node.title, template=node.utterance_template,
            tone_label=node.tone.label.value, tone_level=node.tone.intensity,
            topic=node.topic.value if node.topic else None, guardrails=node.guardrails, is_terminal=node.is_terminal))
    db.flush()
    for node in tree.nodes:
        for key in set(node.allowed_claims):
            if not tree.claim(key):
                raise InvalidInputError("Nút tham chiếu claim không tồn tại")
            db.add(NodeClaim(tenant_id=actor.tenant_id, version_id=vid, node_key=node.id, claim_key=key))
    for i, edge in enumerate(tree.edges):
        if not tree.node(edge.source) or not tree.node(edge.target):
            raise InvalidInputError("Nhánh tham chiếu nút không tồn tại")
        db.add(TreeEdge(tenant_id=actor.tenant_id, version_id=vid, edge_key=edge.id,
            source_key=edge.source, target_key=edge.target, position=i, intent=edge.intent, examples=edge.examples))
    db.add(GateReport(tenant_id=actor.tenant_id, version_id=vid, passed=bool(report.get("passed")),
        verdict=report.get("verdict", "Chưa chạy cổng đo"), counts=report.get("counts", {}),
        metrics=report.get("metrics", []), findings=[f for m in report.get("metrics", []) for f in m.get("findings", [])]))
    db.flush()
    row.root_node_key, row.status = tree.root, "approved"
    row.approved_by, row.approved_at = actor.id, datetime.now(UTC)
    row.gate_passed, row.approval_note = bool(report.get("passed")), note.strip()
    scenario.live_version_id = vid
    admin._audit(db, actor, "scenario", "scenario", str(sid), f"Công bố kịch bản {tree.title}", {"version_id": str(vid)})
    db.commit()
    return {"scenario_id": sid, "scenario_version_id": vid, "project_id": project_id}
