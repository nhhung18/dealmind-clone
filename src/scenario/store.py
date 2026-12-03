"""Kho dữ liệu riêng cho cây kịch bản — lưu trên đĩa, không cần database.

Cấu trúc:

    data/scenario/
      projects/<project_id>/
        project.json              thông tin dự án
        docs/<ten_file>.txt       tài liệu lead cung cấp
        claims.json               claim đã trích và duyệt
        trees/<version>.json      từng phiên bản cây, không ghi đè
        reports/<version>.json    kết quả cổng đo của phiên bản đó
        sessions/<session_id>.json  hội thoại thử vai sale

Vì sao lưu theo phiên bản chứ không ghi đè: lead duyệt phiên bản nào thì phải
truy lại được đúng phiên bản đó, kể cả khi cây đã sinh lại nhiều lần sau đó.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

# SCENARIO_DATA_DIR: trỏ kho sang thư mục khác — để demo hoặc kiểm giao diện mà không đụng kho thật
ROOT = Path(os.getenv("SCENARIO_DATA_DIR") or Path(__file__).resolve().parents[2] / "data" / "scenario")
PROJECTS = ROOT / "projects"

SAFE = re.compile(r"[^a-zA-Z0-9_\-.]")


def _safe(name: str) -> str:
    """Chặn path traversal — tên do người dùng đặt không được thoát ra ngoài thư mục."""
    cleaned = SAFE.sub("_", name).strip("._")
    return cleaned or "unnamed"


def _write(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False, indent=2)
    path.write_text(text, encoding="utf-8")


def _read(path: Path) -> Any:
    if not path.exists():
        return None
    text = path.read_text(encoding="utf-8")
    return json.loads(text) if path.suffix == ".json" else text


# --------------------------------------------------------------------------- #
# Dự án
# --------------------------------------------------------------------------- #


def project_dir(project_id: str) -> Path:
    return PROJECTS / _safe(project_id)


def list_projects() -> list[dict[str, Any]]:
    if not PROJECTS.exists():
        return []
    out = []
    for d in sorted(PROJECTS.iterdir()):
        if not d.is_dir():
            continue
        meta = _read(d / "project.json") or {"id": d.name, "title": d.name}
        meta["docs"] = len(list((d / "docs").glob("*.txt"))) if (d / "docs").exists() else 0
        meta["claims"] = len((_read(d / "claims.json") or {}).get("claims", []))
        meta["trees"] = sorted(
            (p.stem for p in (d / "trees").glob("*.json")), reverse=True
        ) if (d / "trees").exists() else []
        meta["sessions"] = len(list((d / "sessions").glob("*.json"))) if (d / "sessions").exists() else 0
        out.append(meta)
    return out


def save_project(project_id: str, title: str, docs: dict[str, str] | None = None) -> dict[str, Any]:
    """`docs=None` nghĩa là không đụng tới tài liệu đang có; `docs={...}` thì
    ghi lại toàn bộ thư mục để tài liệu bị xoá trên UI cũng biến mất ở đây."""
    d = project_dir(project_id)
    meta = {
        "id": _safe(project_id),
        "title": title,
        "updated_at": datetime.now().isoformat(timespec="seconds"),
    }
    _write(d / "project.json", meta)
    if docs:
        if (d / "docs").exists():
            shutil.rmtree(d / "docs")
        for name, text in docs.items():
            fname = _safe(name)
            if not fname.endswith(".txt"):
                fname += ".txt"
            _write(d / "docs" / fname, text)
    meta["docs"] = len(list((d / "docs").glob("*.txt"))) if (d / "docs").exists() else 0
    return meta


def load_project(project_id: str) -> dict[str, Any] | None:
    d = project_dir(project_id)
    meta = _read(d / "project.json")
    if meta is None:
        return None
    docs = {}
    if (d / "docs").exists():
        for p in sorted((d / "docs").glob("*.txt")):
            docs[p.name] = p.read_text(encoding="utf-8")
    claims = (_read(d / "claims.json") or {}).get("claims", [])
    trees = sorted((p.stem for p in (d / "trees").glob("*.json")), reverse=True) if (d / "trees").exists() else []
    return {**meta, "documents": docs, "claims": claims, "trees": trees}


# --------------------------------------------------------------------------- #
# Claim · cây · báo cáo
# --------------------------------------------------------------------------- #


def save_claims(project_id: str, claims: list[dict]) -> int:
    _write(
        project_dir(project_id) / "claims.json",
        {"saved_at": datetime.now().isoformat(timespec="seconds"), "claims": claims},
    )
    return len(claims)


def save_tree(project_id: str, tree: dict, report: dict | None = None) -> str:
    # Hậu tố ngẫu nhiên như mã phiên: hai lần sinh trong cùng một giây không ghi đè nhau.
    # Vẫn bắt đầu bằng thời điểm nên sắp theo tên vẫn là sắp theo thời gian.
    version = f"{datetime.now():%Y%m%d-%H%M%S%f}-{uuid.uuid4().hex[:4]}"
    tree = {**tree, "version": version}
    _write(project_dir(project_id) / "trees" / f"{version}.json", tree)
    if report is not None:
        _write(project_dir(project_id) / "reports" / f"{version}.json", report)
    return version


def save_report(project_id: str, version: str, report: dict) -> None:
    """Chấm điểm xong mới lưu báo cáo, gắn vào đúng phiên bản cây đã chấm."""
    _write(project_dir(project_id) / "reports" / f"{_safe(version)}.json", report)


def load_tree(project_id: str, version: str) -> dict | None:
    return _read(project_dir(project_id) / "trees" / f"{_safe(version)}.json")


def load_report(project_id: str, version: str) -> dict | None:
    return _read(project_dir(project_id) / "reports" / f"{_safe(version)}.json")


def approve_tree(project_id: str, version: str, approved_by: str, note: str = "") -> dict | None:
    """Lead duyệt một phiên bản cây. Ghi thẳng vào file cây — duyệt gắn với đúng phiên bản đó.
    Duyệt khi cổng đo chưa đạt thì lưu lại kết luận của cổng đo tại thời điểm duyệt để truy trách nhiệm."""
    tree = load_tree(project_id, version)
    if tree is None:
        return None
    report = load_report(project_id, version) or {}
    tree["status"] = "approved"
    tree["approval"] = {
        "by": approved_by,
        "at": datetime.now().isoformat(timespec="seconds"),
        "note": note,
        "gate_passed": bool(report.get("passed")),
        "gate_verdict": report.get("verdict", "chưa chạy cổng đo"),
    }
    _write(project_dir(project_id) / "trees" / f"{_safe(version)}.json", tree)
    return tree["approval"]


def tree_runnable(project_id: str, version: str) -> tuple[bool, str]:
    """Cây chỉ được đưa vào luyện tập khi qua cổng đo HOẶC được lead duyệt."""
    tree = load_tree(project_id, version)
    if tree is None:
        return False, f"không có phiên bản cây {version}"
    if tree.get("status") == "approved":
        return True, f"lead đã duyệt ({tree.get('approval', {}).get('by', '?')})"
    report = load_report(project_id, version)
    if report is None:
        return False, "chưa chạy cổng đo"
    if report.get("passed"):
        return True, "qua cổng đo"
    return False, report.get("verdict", "chưa qua cổng đo")


def latest_runnable_version(project_id: str) -> tuple[str | None, str]:
    """Phiên bản mới nhất được phép chạy — không lấy mặc định bản mới nhất nếu bản đó còn lỗi chặn."""
    d = project_dir(project_id) / "trees"
    versions = sorted((p.stem for p in d.glob("*.json")), reverse=True) if d.exists() else []
    for v in versions:
        ok, why = tree_runnable(project_id, v)
        if ok:
            return v, why
    return None, "chưa có phiên bản cây nào qua cổng đo hoặc được lead duyệt" if versions else "kho chưa có cây nào"


# --------------------------------------------------------------------------- #
# Phiên thử vai sale
# --------------------------------------------------------------------------- #


def new_session_id() -> str:
    """Hậu tố ngẫu nhiên 8 ký tự hex (~4,3 tỉ giá trị): hai người mở phiên trong cùng một giây
    không ghi đè phiên của nhau. 6 ký tự chỉ ~16,7 triệu — 2.000 mã trong một giây đã có ~12% trùng."""
    return f"{datetime.now():S%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:8]}"


def save_session(project_id: str, session: dict) -> str:
    sid = session.get("id") or new_session_id()
    session["id"] = sid
    session["updated_at"] = datetime.now().isoformat(timespec="seconds")
    _write(project_dir(project_id) / "sessions" / f"{_safe(sid)}.json", session)
    return sid


def list_sessions(project_id: str) -> list[dict[str, Any]]:
    d = project_dir(project_id) / "sessions"
    if not d.exists():
        return []
    out = []
    for p in sorted(d.glob("*.json"), reverse=True):
        s = _read(p) or {}
        out.append(
            {
                "id": s.get("id", p.stem),
                "updated_at": s.get("updated_at"),
                "turns": len(s.get("turns", [])),
                "tree_version": s.get("tree_version"),
            }
        )
    return out


def load_session(project_id: str, session_id: str) -> dict | None:
    return _read(project_dir(project_id) / "sessions" / f"{_safe(session_id)}.json")
