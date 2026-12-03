"""Quản trị danh mục của tenant: nhóm, dự án, tài liệu, chân dung khách, khung đánh giá, cấu hình, nhật ký.

Như `users.py`: mọi hàm nhận `actor` (admin đang thao tác), chỉ đọc/ghi dữ liệu có
`tenant_id` của actor, và mỗi thao tác ghi để lại một dòng `audit_log`.
"""

import re
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import delete, func, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.db.models import (
    AuditEntry,
    CompanyProfile,
    CustomerPersona,
    DocChunk,
    Document,
    PracticeSession,
    Project,
    RubricAxis,
    RubricVersion,
    Scenario,
    StageLesson,
    Team,
    TeamProject,
    TenantSettings,
    TrainingStage,
    User,
)
from backend.db.models.org import AXIS_KEYS
from backend.services import document_insights, storage
from backend.services.auth import AuthError
from backend.services.tenancy import audit_data


class NotFoundError(AuthError):
    status = 404


class ConflictError(AuthError):
    status = 409


class InvalidInputError(AuthError):
    status = 422


class UnavailableError(AuthError):
    """Dịch vụ phụ thuộc (kho lưu trữ file...) tạm không dùng được; thử lại sau."""

    status = 503


def _audit(db: Session, actor: User, kind: str, target_type: str, target_id: str, detail: str,
           data: dict | None = None) -> None:
    db.add(AuditEntry(
        tenant_id=actor.tenant_id, actor_id=actor.id, kind=kind,
        target_type=target_type, target_id=target_id, detail=detail, data=audit_data(actor, data),
    ))


def _jsonable(value: Any) -> Any:
    return str(value) if isinstance(value, UUID | date | datetime) else value


def _apply(obj: Any, changes: dict[str, Any]) -> dict[str, list]:
    """Gán các field khác giá trị hiện tại; trả về {field: [cũ, mới]} để ghi nhật ký."""
    diff = {}
    for field, value in changes.items():
        old = getattr(obj, field)
        if old != value:
            diff[field] = [_jsonable(old), _jsonable(value)]
            setattr(obj, field, value)
    return diff


def _commit(db: Session, conflict: str) -> None:
    """Commit; vi phạm ràng buộc (trùng tên, còn dữ liệu tham chiếu) thành lỗi 409 đọc được."""
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(conflict) from exc


def _names(db: Session, actor: User, ids: set[UUID | None]) -> dict[UUID, str]:
    ids.discard(None)
    if not ids:
        return {}
    rows = db.execute(select(User.id, User.full_name).where(User.tenant_id == actor.tenant_id, User.id.in_(ids)))
    return dict(rows.all())


# ---- Nhóm ----

def list_teams(db: Session, actor: User) -> list[tuple[Team, str | None, int]]:
    """(nhóm, tên trưởng nhóm, số thành viên), xếp theo tên."""
    teams = db.scalars(select(Team).where(Team.tenant_id == actor.tenant_id).order_by(Team.name)).all()
    counts = dict(db.execute(
        select(User.team_id, func.count()).where(User.tenant_id == actor.tenant_id, User.team_id.is_not(None))
        .group_by(User.team_id)
    ).all())
    leads = _names(db, actor, {t.lead_id for t in teams})
    return [(t, leads.get(t.lead_id), counts.get(t.id, 0)) for t in teams]


def _team(db: Session, actor: User, team_id: UUID) -> Team:
    team = db.scalar(select(Team).where(Team.id == team_id, Team.tenant_id == actor.tenant_id))
    if team is None:
        raise NotFoundError("Không tìm thấy nhóm")
    return team


def team_project_ids(db: Session, actor: User, team_id: UUID) -> list[str]:
    return list(db.scalars(select(TeamProject.project_id).where(
        TeamProject.tenant_id == actor.tenant_id, TeamProject.team_id == team_id
    ).order_by(TeamProject.project_id)))


def assign_team_projects(db: Session, actor: User, team_id: UUID, project_ids: list[str]) -> Team:
    team = _team(db, actor, team_id)
    ids = sorted(set(project_ids))
    found = set(db.scalars(select(Project.id).where(Project.tenant_id == actor.tenant_id, Project.id.in_(ids))))
    if found != set(ids):
        raise InvalidInputError("Có dự án không thuộc công ty này")
    db.execute(delete(TeamProject).where(TeamProject.tenant_id == actor.tenant_id, TeamProject.team_id == team_id))
    db.add_all(TeamProject(tenant_id=actor.tenant_id, team_id=team_id, project_id=pid) for pid in ids)
    _audit(db, actor, "user", "team", str(team_id), f"Phân dự án cho nhóm {team.name}", {"project_ids": ids})
    db.commit()
    return team


def _check_lead(db: Session, actor: User, lead_id: UUID | None) -> None:
    if lead_id is None:
        return
    lead = db.scalar(select(User).where(User.id == lead_id, User.tenant_id == actor.tenant_id))
    if lead is None or lead.role != "lead" or not lead.is_active:
        raise InvalidInputError("Trưởng nhóm phải là tài khoản vai trò trưởng nhóm đang hoạt động")


def team_summary(db: Session, actor: User, team: Team) -> tuple[Team, str | None, int]:
    count = db.scalar(select(func.count()).where(User.tenant_id == actor.tenant_id, User.team_id == team.id))
    return team, _names(db, actor, {team.lead_id}).get(team.lead_id), count or 0


def create_team(db: Session, actor: User, *, name: str, lead_id: UUID | None) -> Team:
    _check_lead(db, actor, lead_id)
    team = Team(tenant_id=actor.tenant_id, name=name, lead_id=lead_id)
    db.add(team)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Tên nhóm đã tồn tại") from exc
    _audit(db, actor, "user", "team", str(team.id), f"Tạo nhóm {name}", {"lead_id": _jsonable(lead_id)})
    _commit(db, "Tên nhóm đã tồn tại")
    return team


def update_team(db: Session, actor: User, team_id: UUID, **changes: Any) -> Team:
    team = _team(db, actor, team_id)
    if "lead_id" in changes:
        _check_lead(db, actor, changes["lead_id"])
    if changes.get("name") is None:
        changes.pop("name", None)
    diff = _apply(team, changes)
    if diff:
        _audit(db, actor, "user", "team", str(team.id), f"Sửa nhóm {team.name}: {', '.join(diff)}", diff)
        _commit(db, "Tên nhóm đã tồn tại")
    return team


def delete_team(db: Session, actor: User, team_id: UUID) -> None:
    team = _team(db, actor, team_id)
    # Thành viên tự về «chưa gán nhóm» nhờ khoá ngoại ON DELETE SET NULL (team_id).
    db.delete(team)
    _audit(db, actor, "user", "team", str(team.id), f"Xoá nhóm {team.name}")
    _commit(db, "Nhóm đang có kịch bản riêng — chuyển hoặc lưu trữ kịch bản trước khi xoá nhóm")


def _member(db: Session, actor: User, user_id: UUID) -> User:
    user = db.scalar(select(User).where(User.id == user_id, User.tenant_id == actor.tenant_id))
    if user is None:
        raise NotFoundError("Không tìm thấy người dùng")
    return user


def add_member(db: Session, actor: User, team_id: UUID, user_id: UUID) -> User:
    team = _team(db, actor, team_id)
    user = _member(db, actor, user_id)
    if user.role in ("admin", "company_admin"):
        raise InvalidInputError("Tài khoản quản trị không thuộc nhóm nào")
    if user.team_id != team.id:
        user.team_id = team.id
        _audit(db, actor, "user", "user", str(user.id), f"Gán {user.email} vào nhóm {team.name}",
               {"team_id": str(team.id)})
        db.commit()
    return user


def remove_member(db: Session, actor: User, team_id: UUID, user_id: UUID) -> None:
    team = _team(db, actor, team_id)
    user = _member(db, actor, user_id)
    if user.team_id != team.id:
        raise NotFoundError("Người này không thuộc nhóm")
    user.team_id = None
    _audit(db, actor, "user", "user", str(user.id), f"Đưa {user.email} ra khỏi nhóm {team.name}",
           {"team_id": str(team.id)})
    db.commit()


# ---- Dự án ----

def list_projects(db: Session, actor: User) -> list[dict]:
    tenant = actor.tenant_id
    projects = db.scalars(select(Project).where(Project.tenant_id == tenant).order_by(Project.created_at.desc())).all()
    kinds: dict[str, set[str]] = {}
    docs: dict[str, int] = {}
    for project_id, kind, status, count in db.execute(
        select(Document.project_id, Document.kind, Document.index_status, func.count())
        .where(Document.tenant_id == tenant)
        .group_by(Document.project_id, Document.kind, Document.index_status)
    ):
        # Độ phủ chỉ tính tài liệu đã lập chỉ mục: file lỗi/đang xử lý chưa giúp fact-check được gì.
        if status == "ready":
            kinds.setdefault(project_id, set()).add(kind)
        docs[project_id] = docs.get(project_id, 0) + count
    personas = dict(db.execute(
        select(CustomerPersona.project_id, func.count()).where(CustomerPersona.tenant_id == tenant)
        .group_by(CustomerPersona.project_id)
    ).all())
    scenarios = dict(db.execute(
        select(Scenario.project_id, func.count()).where(Scenario.tenant_id == tenant, Scenario.archived_at.is_(None))
        .group_by(Scenario.project_id)
    ).all())
    products = project_products(db, tenant, projects)
    return [
        {
            "id": p.id, "name": p.name, "status": p.status, "created_at": p.created_at,
            "doc_kinds": sorted(kinds.get(p.id, [])), "doc_count": docs.get(p.id, 0),
            "product_type": products[p.id]["type"], "product_source": products[p.id]["source"],
            "required_kinds": list(document_insights.REQUIRED_KINDS[products[p.id]["type"]]),
            "persona_count": personas.get(p.id, 0), "scenario_count": scenarios.get(p.id, 0),
        }
        for p in projects
    ]


DETECT_CHUNKS = 3  # vài đoạn đầu mỗi tài liệu đủ để nhận loại sản phẩm, không đọc hết tài liệu dài


def project_products(db: Session, tenant_id: str, projects: list[Project]) -> dict[str, dict[str, Any]]:
    """Loại sản phẩm của từng dự án → {type, source, signals}: lead đã chọn thì theo lead (source «lead»), không thì
    tự nhận từ tên dự án + các đoạn đầu của tài liệu đã lập chỉ mục (source «auto»). Quy tắc từ khóa, không gọi model."""
    auto = [p.id for p in projects if p.product_type is None]
    texts: dict[str, list[str]] = {pid: [] for pid in auto}
    if auto:
        for project_id, content in db.execute(select(DocChunk.project_id, DocChunk.content).where(
                DocChunk.tenant_id == tenant_id, DocChunk.project_id.in_(auto), DocChunk.chunk_index < DETECT_CHUNKS
        ).order_by(DocChunk.project_id, DocChunk.document_id, DocChunk.chunk_index)):
            texts[project_id].append(content)
    out = {}
    for p in projects:
        if p.product_type is not None:
            out[p.id] = {"type": p.product_type, "source": "lead", "signals": []}
        else:
            found = document_insights.detect_product(p.name, *texts[p.id])
            out[p.id] = {"type": found["product"], "source": "auto", "signals": found["signals"]}
    return out


def _project(db: Session, actor: User, project_id: str) -> Project:
    project = db.get(Project, (actor.tenant_id, project_id))
    if project is None:
        raise NotFoundError("Không tìm thấy dự án")
    return project


def project_summary(db: Session, actor: User, project_id: str) -> dict:
    return next(p for p in list_projects(db, actor) if p["id"] == project_id)


def create_project(db: Session, actor: User, *, id: str, name: str, status: str) -> Project:
    if db.get(Project, (actor.tenant_id, id)) is not None:
        raise ConflictError("Mã dự án đã tồn tại")
    project = Project(tenant_id=actor.tenant_id, id=id, name=name, status=status)
    db.add(project)
    _audit(db, actor, "doc", "project", id, f"Tạo dự án {name} ({id})", {"status": status})
    _commit(db, "Mã dự án đã tồn tại")
    return project


def update_project(db: Session, actor: User, project_id: str, **changes: Any) -> Project:
    project = _project(db, actor, project_id)
    diff = _apply(project, {k: v for k, v in changes.items() if v is not None})
    if diff:
        _audit(db, actor, "doc", "project", project.id, f"Sửa dự án {project.name}: {', '.join(diff)}", diff)
        db.commit()
    return project


def delete_project(db: Session, actor: User, project_id: str) -> None:
    project = _project(db, actor, project_id)
    db.delete(project)
    _audit(db, actor, "doc", "project", project.id, f"Xoá dự án {project.name} ({project.id})")
    _commit(db, "Dự án còn tài liệu, kịch bản hoặc chân dung khách — xoá chúng trước, hoặc chuyển dự án sang Đã đóng")


# ---- Tài liệu ----

def list_documents(db: Session, actor: User) -> list[dict]:
    tenant = actor.tenant_id
    chunks = (
        select(DocChunk.project_id, DocChunk.document_id, func.count().label("n"))
        .where(DocChunk.tenant_id == tenant).group_by(DocChunk.project_id, DocChunk.document_id).subquery()
    )
    rows = db.execute(
        select(Document, Project.name, func.coalesce(chunks.c.n, 0))
        .join(Project, (Project.tenant_id == Document.tenant_id) & (Project.id == Document.project_id))
        .outerjoin(chunks, (chunks.c.project_id == Document.project_id) & (chunks.c.document_id == Document.id))
        .where(Document.tenant_id == tenant)
        .order_by(Document.updated_at.desc(), Document.project_id, Document.id)
    ).all()
    return [_document_out(doc, project_name, count) for doc, project_name, count in rows]


def _document_out(doc: Document, project_name: str, chunk_count: int) -> dict:
    fields = ("project_id", "id", "title", "version", "kind", "effective_from", "effective_to", "source_path",
              "index_status", "index_error", "must_read", "read_minutes", "summary", "updated_at")
    return {**{f: getattr(doc, f) for f in fields}, "project_name": project_name, "chunk_count": chunk_count,
            "has_original": doc.original_path is not None}


def _document(db: Session, actor: User, project_id: str, document_id: str) -> Document:
    doc = db.get(Document, (actor.tenant_id, project_id, document_id))
    if doc is None:
        raise NotFoundError("Không tìm thấy tài liệu")
    return doc


def document_summary(db: Session, actor: User, project_id: str, document_id: str) -> dict:
    doc = _document(db, actor, project_id, document_id)
    count = db.scalar(select(func.count()).where(
        DocChunk.tenant_id == actor.tenant_id, DocChunk.project_id == project_id, DocChunk.document_id == document_id
    ))
    return _document_out(doc, _project(db, actor, project_id).name, count or 0)


def update_document(db: Session, actor: User, project_id: str, document_id: str, **changes: Any) -> Document:
    doc = _document(db, actor, project_id, document_id)
    diff = _apply(doc, changes)
    if diff:
        doc.updated_at = func.now()
        _audit(db, actor, "doc", "document", f"{project_id}/{document_id}",
               f"Sửa thông tin tài liệu {doc.title}: {', '.join(diff)}", diff)
        db.commit()
    return doc


def delete_document(db: Session, actor: User, project_id: str, document_id: str) -> None:
    doc = _document(db, actor, project_id, document_id)
    keys = (storage.managed_key(doc.source_path), storage.managed_key(doc.original_path))
    db.delete(doc)  # doc_chunks xoá theo (ON DELETE CASCADE)
    _audit(db, actor, "doc", "document", f"{project_id}/{document_id}", f"Xoá tài liệu {doc.title} khỏi kho",
           {"source_path": doc.source_path})
    _commit(db, "Tài liệu đang được kịch bản hoặc lượt đọc tham chiếu nên chưa xoá được")
    storage.delete_quietly(*keys)  # chỉ dọn file sau khi DB đã xoá được bản ghi


# ---- Chân dung khách ----

def list_personas(db: Session, actor: User) -> list[dict]:
    tenant = actor.tenant_id
    sessions = dict(db.execute(
        select(PracticeSession.persona_id, func.count())
        .where(PracticeSession.tenant_id == tenant, PracticeSession.persona_id.is_not(None))
        .group_by(PracticeSession.persona_id)
    ).all())
    rows = db.execute(
        select(CustomerPersona, Project.name)
        .outerjoin(Project, (Project.tenant_id == CustomerPersona.tenant_id) & (Project.id == CustomerPersona.project_id))
        .where(CustomerPersona.tenant_id == tenant)
        .order_by(CustomerPersona.created_at.desc())
    ).all()
    return [_persona_out(p, project_name, sessions.get(p.id, 0)) for p, project_name in rows]


def _persona_out(p: CustomerPersona, project_name: str | None, session_count: int) -> dict:
    fields = ("id", "project_id", "name", "description", "difficulty", "traits", "hidden_goal", "is_active", "created_at")
    return {**{f: getattr(p, f) for f in fields}, "project_name": project_name, "session_count": session_count}


def _persona(db: Session, actor: User, persona_id: UUID) -> CustomerPersona:
    persona = db.scalar(select(CustomerPersona).where(
        CustomerPersona.id == persona_id, CustomerPersona.tenant_id == actor.tenant_id
    ))
    if persona is None:
        raise NotFoundError("Không tìm thấy chân dung khách")
    return persona


def persona_summary(db: Session, actor: User, persona_id: UUID) -> dict:
    return next(p for p in list_personas(db, actor) if p["id"] == persona_id)


def _check_project(db: Session, actor: User, project_id: str | None) -> None:
    if project_id is not None and db.get(Project, (actor.tenant_id, project_id)) is None:
        raise InvalidInputError("Không tìm thấy dự án")


def _clean_traits(traits: dict) -> dict:
    return {k: v for k, v in traits.items() if v}


def create_persona(db: Session, actor: User, **fields: Any) -> CustomerPersona:
    _check_project(db, actor, fields["project_id"])
    persona = CustomerPersona(
        tenant_id=actor.tenant_id, created_by=actor.id, **{**fields, "traits": _clean_traits(fields["traits"])}
    )
    db.add(persona)
    db.flush()
    _audit(db, actor, "scenario", "persona", str(persona.id), f"Tạo chân dung khách {persona.name}",
           {"difficulty": persona.difficulty, "project_id": persona.project_id})
    db.commit()
    return persona


def update_persona(db: Session, actor: User, persona_id: UUID, **changes: Any) -> CustomerPersona:
    persona = _persona(db, actor, persona_id)
    if "project_id" in changes:
        _check_project(db, actor, changes["project_id"])
    if changes.get("traits") is not None:
        changes["traits"] = _clean_traits(changes["traits"])
    # Chỉ project_id và hidden_goal được đặt về null; field khác null nghĩa là không đổi.
    changes = {k: v for k, v in changes.items() if v is not None or k in ("project_id", "hidden_goal")}
    diff = _apply(persona, changes)
    if diff:
        _audit(db, actor, "scenario", "persona", str(persona.id),
               f"Sửa chân dung khách {persona.name}: {', '.join(diff)}", diff)
        db.commit()
    return persona


def delete_persona(db: Session, actor: User, persona_id: UUID) -> None:
    persona = _persona(db, actor, persona_id)
    db.delete(persona)
    _audit(db, actor, "scenario", "persona", str(persona.id), f"Xoá chân dung khách {persona.name}")
    _commit(db, "Chân dung này đã có phiên luyện — tắt nó thay vì xoá để giữ lịch sử chấm")


# ---- Khung đánh giá ----

def rubric_name(name: str | None, source: dict | None) -> str:
    filename = (source or {}).get("filename", "")
    return (name or filename.rsplit(".", 1)[0].replace("_", " ").strip() or "Khung đánh giá bán hàng")[:160]


def _rubric_out(rubric: RubricVersion, creator: str | None, axes: list[RubricAxis] | None = None) -> dict:
    out = {
        "id": rubric.id, "version": rubric.version, "is_active": rubric.is_active,
        "name": rubric_name(rubric.name, rubric.source),
        "published_at": rubric.published_at,
        "created_at": rubric.created_at, "created_by_name": creator,
    }
    if axes is not None:
        order = {key: i for i, key in enumerate(AXIS_KEYS)}
        out |= {
            "pass_mark": rubric.pass_mark, "total_scale": rubric.total_scale,
            "penalties": rubric.penalties, "source": rubric.source or None,
            "axes": [
                {"axis_key": a.axis_key, "label": a.label, "weight": a.weight,
                 "description": a.description, "bands": a.bands, "criteria": a.criteria,
                 "scale_min": a.scale_min, "scale_max": a.scale_max, "scale_kind": a.scale_kind}
                for a in sorted(axes, key=lambda a: (a.position, order.get(a.axis_key, 99), a.axis_key))
            ],
        }
    return out


def rubric_state(db: Session, actor: User) -> dict:
    versions = db.scalars(
        select(RubricVersion).where(RubricVersion.tenant_id == actor.tenant_id,
                                   RubricVersion.deleted_at.is_(None)).order_by(RubricVersion.version.desc())
    ).all()
    names = _names(db, actor, {v.created_by for v in versions})
    active = next((v for v in versions if v.is_active), None)
    axes = db.scalars(select(RubricAxis).where(RubricAxis.rubric_id == active.id)).all() if active else []
    return {
        "active": _rubric_out(active, names.get(active.created_by), list(axes)) if active else None,
        "versions": [_rubric_out(v, names.get(v.created_by)) for v in versions],
    }


def rubric_detail(db: Session, actor: User, rubric_id: UUID) -> dict:
    rubric = db.scalar(select(RubricVersion).where(
        RubricVersion.tenant_id == actor.tenant_id, RubricVersion.id == rubric_id,
        RubricVersion.deleted_at.is_(None)))
    if rubric is None:
        raise NotFoundError("Không tìm thấy phiên bản khung đánh giá")
    axes = list(db.scalars(select(RubricAxis).where(
        RubricAxis.tenant_id == actor.tenant_id, RubricAxis.rubric_id == rubric_id)))
    names = _names(db, actor, {rubric.created_by})
    return _rubric_out(rubric, names.get(rubric.created_by), axes)


def validate_rubric(axes: list[dict], penalties: list[dict], source: dict | None = None, *,
                    strict: bool = False, total_scale: int = 100, pass_mark: int | None = None) -> None:
    if not 1 <= total_scale <= 1000 or (pass_mark is not None and not 0 <= pass_mark <= total_scale):
        raise InvalidInputError("Ngưỡng đạt phải nằm trong thang điểm tổng (1–1000)")
    if strict and (len(penalties) > 1 or any(p["rule"] != "Nói sai thông tin dự án" for p in penalties)):
        raise InvalidInputError("Chỉ hỗ trợ một luật trừ điểm tổng khi nói sai thông tin đã kiểm chứng")
    keys = [a["axis_key"] for a in axes]
    if not 1 <= len(keys) <= 30 or len(set(keys)) != len(keys) or any(
        not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", k) for k in keys
    ):
        raise InvalidInputError("Khung đánh giá cần 1–30 tiêu chí có mã riêng, không trùng nhau")
    total = sum(a["weight"] for a in axes)
    if total != 100:
        raise InvalidInputError(f"Tổng trọng số phải bằng 100% (đang là {total}%)")
    for axis in axes:
        low_scale, high_scale = axis.get("scale_min", 0), axis.get("scale_max", 100)
        if not 0 <= low_scale < high_scale <= 1000 or axis.get("scale_kind", "numeric") not in {"numeric", "binary"}:
            raise InvalidInputError("Thang điểm tiêu chí cần hai số nguyên từ 0 đến 1000, nhỏ nhất < lớn nhất")
        if axis.get("scale_kind") == "binary" and (low_scale, high_scale) != (0, 1):
            raise InvalidInputError("Tiêu chí Đạt / Không đạt dùng thang 0–1")
        if strict:
            covered = set()
            for band in axis.get("bands", []):
                match = re.fullmatch(r"(\d{1,4})(?:\s*[–−-]\s*(\d{1,4}))?", band["range"].strip())
                if not match:
                    raise InvalidInputError("Mức điểm phải là số nguyên hoặc khoảng, ví dụ 1 hoặc 2–5")
                low, high = int(match[1]), int(match[2] or match[1])
                points = set(range(low, high + 1))
                if low > high or low < low_scale or high > high_scale or covered & points:
                    raise InvalidInputError("Các mức điểm phải nằm trong thang tiêu chí và không chồng lấn")
                covered |= points
            if covered != set(range(low_scale, high_scale + 1)):
                raise InvalidInputError(f"Mức điểm của {axis['label']} phải phủ đủ {low_scale}–{high_scale}")
        names = [c["name"].casefold().strip() for c in axis.get("criteria", [])]
        if len(set(names)) != len(names):
            raise InvalidInputError("Tiêu chí trong cùng nhóm không được trùng tên")
        for criterion in axis.get("criteria", []):
            quote = criterion.get("source_quote", "")
            if quote and (not source or quote not in source["content"]):
                raise InvalidInputError("Trích dẫn tiêu chí không khớp tài liệu nguồn")
    from backend.services.scoring import incorrect_penalty
    try:
        points = incorrect_penalty(penalties, 1)
        if strict and points > total_scale:
            raise ValueError("Mức trừ mỗi lỗi không được vượt thang điểm tổng")
    except ValueError as exc:
        raise InvalidInputError(str(exc)) from exc


def _lock_rubric(db: Session, tenant: str) -> None:
    db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"), {"key": "rubric:" + tenant})


def create_rubric(db: Session, actor: User, *, pass_mark: int, axes: list[dict], penalties: list[dict],
                  source: dict | None = None, activate: bool = True, total_scale: int = 100,
                  name: str | None = None) -> None:
    validate_rubric(axes, penalties, source, strict=not activate, total_scale=total_scale, pass_mark=pass_mark)

    tenant = actor.tenant_id
    _lock_rubric(db, tenant)
    version = (db.scalar(select(func.max(RubricVersion.version)).where(RubricVersion.tenant_id == tenant)) or 0) + 1
    # Tắt bản đang dùng trước: unique index chỉ cho một bản is_active mỗi tenant.
    if activate:
        db.execute(update(RubricVersion).where(RubricVersion.tenant_id == tenant, RubricVersion.is_active)
                   .values(is_active=False))
    rubric = RubricVersion(
        tenant_id=tenant, version=version, name=rubric_name(name, source),
        pass_mark=pass_mark, total_scale=total_scale, penalties=penalties,
        is_active=activate, created_by=actor.id, source=source or {},
        published_at=datetime.now(UTC) if activate else None,
    )
    db.add(rubric)
    db.flush()
    db.add_all(RubricAxis(tenant_id=tenant, rubric_id=rubric.id, position=i, **a) for i, a in enumerate(axes))
    _audit(db, actor, "config", "rubric", str(rubric.id),
           f"Lưu {'khung' if activate else 'nháp'} đánh giá phiên bản {version}: ngưỡng đạt {pass_mark}, "
           + ", ".join(f"{a['label']} {a['weight']}%" for a in axes),
           {"version": version, "pass_mark": pass_mark, "weights": {a["axis_key"]: a["weight"] for a in axes}})
    db.commit()


def activate_rubric(db: Session, actor: User, rubric_id: UUID) -> None:
    _lock_rubric(db, actor.tenant_id)
    rubric = db.scalar(select(RubricVersion).where(
        RubricVersion.id == rubric_id, RubricVersion.tenant_id == actor.tenant_id, RubricVersion.deleted_at.is_(None)
    ))
    if rubric is None:
        raise NotFoundError("Không tìm thấy phiên bản khung đánh giá")
    if rubric.is_active:
        return
    detail = rubric_detail(db, actor, rubric_id)
    validate_rubric(detail["axes"], rubric.penalties, rubric.source or None, strict=rubric.published_at is None,
                    total_scale=rubric.total_scale, pass_mark=rubric.pass_mark)
    db.execute(update(RubricVersion).where(RubricVersion.tenant_id == actor.tenant_id, RubricVersion.is_active)
               .values(is_active=False))
    db.flush()
    rubric.is_active = True
    rubric.published_at = rubric.published_at or datetime.now(UTC)
    _audit(db, actor, "config", "rubric", str(rubric.id), f"Dùng lại khung đánh giá phiên bản {rubric.version}")
    db.commit()


def delete_rubric(db: Session, actor: User, rubric_id: UUID) -> None:
    _lock_rubric(db, actor.tenant_id)
    rubric = db.scalar(select(RubricVersion).where(
        RubricVersion.id == rubric_id, RubricVersion.tenant_id == actor.tenant_id,
        RubricVersion.deleted_at.is_(None)))
    if rubric is None:
        raise NotFoundError("Không tìm thấy phiên bản khung đánh giá")
    if rubric.is_active:
        raise ConflictError("Không thể xoá phiên bản đang dùng; hãy áp dụng phiên bản khác trước")
    # Giữ bản ghi và các trục cho phiên đã ghim; không tái sử dụng số phiên bản đã xoá.
    rubric.deleted_at = datetime.now(UTC)
    _audit(db, actor, "config", "rubric", str(rubric.id),
           f"Xoá phiên bản {rubric.version}: {rubric_name(rubric.name, rubric.source)}")
    db.commit()


# ---- Cấu hình chung ----

SETTING_FIELDS = (
    "max_session_minutes", "max_sessions_per_day", "max_turns_per_session", "review_margin", "review_sample_pct",
    "review_due_days", "factcheck_sensitivity", "block_without_required_docs", "min_citations_per_comment",
    "hide_rubric_from_trainee",
)


def read_settings(db: Session, actor: User) -> dict | None:
    """None khi tenant chưa lưu cấu hình lần nào (API trả giá trị mặc định)."""
    row = db.get(TenantSettings, actor.tenant_id)
    if row is None:
        return None
    return {
        **{f: getattr(row, f) for f in SETTING_FIELDS},
        "updated_at": row.updated_at, "updated_by_name": _names(db, actor, {row.updated_by}).get(row.updated_by),
    }


def retention(db: Session, actor: User) -> dict:
    """Thời hạn lưu do quản trị nền tảng đặt cho công ty; admin công ty chỉ xem."""
    profile = db.get(CompanyProfile, actor.tenant_id)
    return {"audio_retention_days": profile.audio_retention_days if profile else None,
            "data_retention_days": profile.data_retention_days if profile else None}


def update_settings(db: Session, actor: User, **changes: Any) -> None:
    row = db.get(TenantSettings, actor.tenant_id)
    if row is None:
        row = TenantSettings(tenant_id=actor.tenant_id)
        db.add(row)
        db.flush()
        db.refresh(row)  # nạp giá trị server_default để so sánh cũ/mới
    diff = _apply(row, {k: v for k, v in changes.items() if v is not None})
    if not diff:
        db.rollback()  # bỏ dòng mặc định vừa tạo nếu không có gì thay đổi
        return
    row.updated_by = actor.id
    row.updated_at = func.now()
    _audit(db, actor, "config", "settings", actor.tenant_id, f"Sửa cấu hình chung: {', '.join(diff)}", diff)
    db.commit()


# ---- Nhật ký ----

def list_audit(db: Session, actor: User, *, kind: str | None, limit: int) -> list[dict]:
    query = (
        select(AuditEntry, User.full_name)
        .outerjoin(User, (User.tenant_id == AuditEntry.tenant_id) & (User.id == AuditEntry.actor_id))
        .where(AuditEntry.tenant_id == actor.tenant_id)
        .order_by(AuditEntry.created_at.desc(), AuditEntry.id.desc())
        .limit(limit)
    )
    if kind:
        query = query.where(AuditEntry.kind == kind)
    return [
        {"id": e.id, "created_at": e.created_at,
         "actor_name": name or e.data.get("operator", {}).get("name"), "kind": e.kind,
         "target_type": e.target_type, "target_id": e.target_id, "detail": e.detail}
        for e, name in db.execute(query).all()
    ]


# ---- Lộ trình huấn luyện ----
# Chặng/bài học dùng chung toàn công ty. Trạng thái học của sale tính lúc đọc (services/trainee._path),
# nên sửa lộ trình không cần cập nhật gì thêm; xoá bài học xoá luôn dấu hoàn thành của bài đó (CASCADE).

def _stage(db: Session, actor: User, stage_id: UUID) -> TrainingStage:
    stage = db.scalar(select(TrainingStage).where(TrainingStage.id == stage_id,
                                                  TrainingStage.tenant_id == actor.tenant_id))
    if stage is None:
        raise NotFoundError("Không tìm thấy chặng")
    return stage


def _lesson(db: Session, actor: User, lesson_id: UUID) -> StageLesson:
    lesson = db.scalar(select(StageLesson).where(StageLesson.id == lesson_id,
                                                 StageLesson.tenant_id == actor.tenant_id))
    if lesson is None:
        raise NotFoundError("Không tìm thấy bài học")
    return lesson


def _check_scenario(db: Session, actor: User, scenario_id: UUID | None) -> None:
    if scenario_id is not None and db.scalar(select(Scenario.id).where(
            Scenario.id == scenario_id, Scenario.tenant_id == actor.tenant_id)) is None:
        raise InvalidInputError("Kịch bản luyện không thuộc công ty")


def _check_document(db: Session, actor: User, project_id: str | None, document_id: str | None) -> None:
    if (project_id is None) != (document_id is None):
        raise InvalidInputError("Bài gắn tài liệu cần cả dự án và tài liệu")
    if document_id is not None and db.scalar(select(Document.id).where(
            Document.tenant_id == actor.tenant_id, Document.project_id == project_id,
            Document.id == document_id)) is None:
        raise InvalidInputError("Tài liệu không thuộc công ty")


def training_path(db: Session, actor: User) -> dict:
    """Toàn bộ lộ trình kèm lựa chọn kịch bản/tài liệu cho form."""
    tenant = actor.tenant_id
    stages = db.scalars(select(TrainingStage).where(TrainingStage.tenant_id == tenant)
                        .order_by(TrainingStage.position)).all()
    lessons = db.scalars(select(StageLesson).where(StageLesson.tenant_id == tenant)
                         .order_by(StageLesson.stage_id, StageLesson.position)).all()
    scenarios = db.execute(
        select(Scenario.id, Scenario.name, Project.name)
        .join(Project, (Project.tenant_id == Scenario.tenant_id) & (Project.id == Scenario.project_id))
        .where(Scenario.tenant_id == tenant, Scenario.archived_at.is_(None))
        .order_by(Project.name, Scenario.name)).all()
    documents = db.execute(
        select(Document.project_id, Document.id, Document.title, Project.name)
        .join(Project, (Project.tenant_id == Document.tenant_id) & (Project.id == Document.project_id))
        .where(Document.tenant_id == tenant).order_by(Project.name, Document.title)).all()
    scenario_names = {sid: name for sid, name, _ in scenarios}
    doc_titles = {(pid, did): title for pid, did, title, _ in documents}
    return {
        "stages": [{
            "id": st.id, "position": st.position, "code": st.code, "name": st.name, "goal": st.goal,
            "practice_scenario_id": st.practice_scenario_id,
            "practice_scenario_name": scenario_names.get(st.practice_scenario_id),
            "required_sessions": st.required_sessions, "min_score": st.min_score,
            "lessons": [{"id": le.id, "position": le.position, "title": le.title, "project_id": le.project_id,
                         "document_id": le.document_id,
                         "document_title": doc_titles.get((le.project_id, le.document_id))}
                        for le in lessons if le.stage_id == st.id],
        } for st in stages],
        "scenarios": [{"id": sid, "name": name, "project_name": pname} for sid, name, pname in scenarios],
        "documents": [{"project_id": pid, "id": did, "title": title, "project_name": pname}
                      for pid, did, title, pname in documents],
    }


def create_stage(db: Session, actor: User, **fields: Any) -> TrainingStage:
    _check_scenario(db, actor, fields.get("practice_scenario_id"))
    last = db.scalar(select(func.max(TrainingStage.position)).where(TrainingStage.tenant_id == actor.tenant_id))
    stage = TrainingStage(tenant_id=actor.tenant_id, position=(last or 0) + 1, **fields)
    db.add(stage)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Mã chặng đã tồn tại") from exc
    _audit(db, actor, "config", "training_stage", str(stage.id), f"Thêm chặng {stage.code} · {stage.name}",
           {k: _jsonable(v) for k, v in fields.items()})
    _commit(db, "Mã chặng đã tồn tại")
    return stage


def update_stage(db: Session, actor: User, stage_id: UUID, **changes: Any) -> None:
    stage = _stage(db, actor, stage_id)
    if "practice_scenario_id" in changes:
        _check_scenario(db, actor, changes["practice_scenario_id"])
    diff = _apply(stage, {k: v for k, v in changes.items() if v is not None or k == "practice_scenario_id"})
    if diff:
        _audit(db, actor, "config", "training_stage", str(stage.id),
               f"Sửa chặng {stage.code}: {', '.join(diff)}", diff)
        _commit(db, "Mã chặng đã tồn tại")


def _renumber(db: Session, rows: list) -> None:
    """Đánh lại thứ tự 1..n; đi qua số âm để không vấp UNIQUE(position) giữa chừng."""
    for i, row in enumerate(rows, 1):
        row.position = -i
    db.flush()
    for i, row in enumerate(rows, 1):
        row.position = i
    db.flush()


def _tenant_stages(db: Session, actor: User) -> list[TrainingStage]:
    return list(db.scalars(select(TrainingStage).where(TrainingStage.tenant_id == actor.tenant_id)
                           .order_by(TrainingStage.position)))


def _stage_lessons(db: Session, stage: TrainingStage) -> list[StageLesson]:
    return list(db.scalars(select(StageLesson).where(StageLesson.tenant_id == stage.tenant_id,
                                                     StageLesson.stage_id == stage.id)
                           .order_by(StageLesson.position)))


def _swap(rows: list, item: Any, direction: str) -> bool:
    i = rows.index(item)
    j = i - 1 if direction == "up" else i + 1
    if not 0 <= j < len(rows):
        return False
    rows[i], rows[j] = rows[j], rows[i]
    return True


def delete_stage(db: Session, actor: User, stage_id: UUID) -> None:
    stage = _stage(db, actor, stage_id)
    db.delete(stage)
    db.flush()
    _renumber(db, _tenant_stages(db, actor))
    _audit(db, actor, "config", "training_stage", str(stage.id), f"Xoá chặng {stage.code} · {stage.name}")
    _commit(db, "Không xoá được chặng")


def move_stage(db: Session, actor: User, stage_id: UUID, direction: str) -> None:
    stage = _stage(db, actor, stage_id)
    rows = _tenant_stages(db, actor)
    if not _swap(rows, stage, direction):
        return
    _renumber(db, rows)
    _audit(db, actor, "config", "training_stage", str(stage.id),
           f"Đổi thứ tự chặng {stage.code}: {'lên' if direction == 'up' else 'xuống'}")
    _commit(db, "Không đổi được thứ tự")


def create_lesson(db: Session, actor: User, stage_id: UUID, *, title: str, project_id: str | None,
                  document_id: str | None) -> StageLesson:
    stage = _stage(db, actor, stage_id)
    _check_document(db, actor, project_id, document_id)
    last = db.scalar(select(func.max(StageLesson.position)).where(StageLesson.stage_id == stage.id))
    lesson = StageLesson(tenant_id=actor.tenant_id, stage_id=stage.id, position=(last or 0) + 1, title=title,
                         project_id=project_id, document_id=document_id)
    db.add(lesson)
    db.flush()
    _audit(db, actor, "config", "stage_lesson", str(lesson.id), f"Thêm bài «{title}» vào chặng {stage.code}",
           {"project_id": project_id, "document_id": document_id})
    _commit(db, "Không thêm được bài học")
    return lesson


def update_lesson(db: Session, actor: User, lesson_id: UUID, **changes: Any) -> None:
    lesson = _lesson(db, actor, lesson_id)
    if "document_id" in changes or "project_id" in changes:
        _check_document(db, actor, changes.get("project_id", lesson.project_id),
                        changes.get("document_id", lesson.document_id))
    if changes.get("title") is None:
        changes.pop("title", None)
    diff = _apply(lesson, changes)
    if diff:
        _audit(db, actor, "config", "stage_lesson", str(lesson.id),
               f"Sửa bài «{lesson.title}»: {', '.join(diff)}", diff)
        _commit(db, "Không lưu được bài học")


def delete_lesson(db: Session, actor: User, lesson_id: UUID) -> None:
    lesson = _lesson(db, actor, lesson_id)
    stage = _stage(db, actor, lesson.stage_id)
    db.delete(lesson)
    db.flush()
    _renumber(db, _stage_lessons(db, stage))
    _audit(db, actor, "config", "stage_lesson", str(lesson.id), f"Xoá bài «{lesson.title}» khỏi chặng {stage.code}")
    _commit(db, "Không xoá được bài học")


def move_lesson(db: Session, actor: User, lesson_id: UUID, direction: str) -> None:
    lesson = _lesson(db, actor, lesson_id)
    rows = _stage_lessons(db, _stage(db, actor, lesson.stage_id))
    if not _swap(rows, lesson, direction):
        return
    _renumber(db, rows)
    _audit(db, actor, "config", "stage_lesson", str(lesson.id),
           f"Đổi thứ tự bài «{lesson.title}»: {'lên' if direction == 'up' else 'xuống'}")
    _commit(db, "Không đổi được thứ tự")
