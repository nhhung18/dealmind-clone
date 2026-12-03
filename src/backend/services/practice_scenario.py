"""Run the pinned, approved sale-node/customer-edge tree in persisted practice sessions."""

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db.models import ScenarioVersion, TreeEdge, TreeNode
from backend.services.trainee import InvalidInputError


def load_runtime(db: Session, version: ScenarioVersion) -> dict:
    artifact = version.artifact or {}
    if artifact.get("nodes"):
        nodes = artifact["nodes"]
        edges = artifact.get("edges", [])
        root = artifact.get("root") or version.root_node_key
    else:
        nodes = [{"id": n.node_key, "kind": n.kind, "title": n.title,
                  "utterance_template": n.template, "guardrails": n.guardrails,
                  "is_terminal": n.is_terminal} for n in db.scalars(select(TreeNode).where(
                      TreeNode.tenant_id == version.tenant_id, TreeNode.version_id == version.id))]
        edges = [{"id": e.edge_key, "source": e.source_key, "target": e.target_key,
                  "intent": e.intent, "examples": e.examples} for e in db.scalars(select(TreeEdge).where(
                      TreeEdge.tenant_id == version.tenant_id, TreeEdge.version_id == version.id
                  ).order_by(TreeEdge.position))]
        root = version.root_node_key
    keys = [n.get("id") for n in nodes]
    edge_keys = [e.get("id") for e in edges]
    if (not root or root not in keys or len(set(keys)) != len(keys)
            or any(not key for key in keys + edge_keys) or len(set(edge_keys)) != len(edge_keys)
            or any(e.get("source") not in keys or e.get("target") not in keys for e in edges)):
        raise InvalidInputError("Kịch bản đã duyệt chưa có cây hợp lệ. Nhờ Lead tạo và duyệt lại kịch bản.")
    # Keep the full snapshot: never truncate a graph or consult a newer live version mid-session.
    return {"version_id": str(version.id), "root": root, "nodes": nodes, "edges": edges,
            "current_node": root, "completed_turn_no": None}


def current_step(runtime: dict) -> dict:
    node = next((n for n in runtime["nodes"] if n["id"] == runtime["current_node"]), None)
    if node is None:
        raise InvalidInputError("Không tìm thấy nút hiện tại trong kịch bản của phiên luyện.")
    branches = [] if node.get("is_terminal") else [
        e for e in runtime["edges"] if e["source"] == node["id"]]
    return {"node": node, "branches": branches, "terminal": not branches}


def advance(runtime: dict, step: dict, edge_id: str | None, customer_turn_no: int) -> dict:
    edge = next((e for e in step["branches"] if e["id"] == edge_id), None)
    if edge_id is not None and edge is None:
        raise ValueError("Customer chose an edge outside the current node")
    return {**runtime, "current_node": edge["target"] if edge else runtime["current_node"],
            "completed_turn_no": customer_turn_no if step["terminal"] else None}


def coach_hint(runtime: dict | None, mode: str, turn_no: int, node_key: str | None = None) -> dict | None:
    """Sale-only guidance from the session snapshot; never another customer/model call."""
    if mode != "guided" or not runtime:
        return None
    node = current_step({**runtime, "current_node": node_key or runtime["current_node"]})["node"]
    text = (node.get("utterance_template") or "").strip()
    level = 3
    # Claim placeholders require effective document verification; do not invent their values.
    if not text or re.search(r"\{\{.*?\}\}", text):
        level = 1
        text = "Bám theo mục tiêu của bước này; đối chiếu tài liệu hiện hành trước khi đưa thông số hoặc cam kết."
    return {"version_id": runtime["version_id"], "node_key": node["id"], "for_turn_no": turn_no,
            "title": node.get("title") or "Tiếp tục cuộc tư vấn", "text": text, "level": level}
