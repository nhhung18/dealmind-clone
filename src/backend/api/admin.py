"""API quản trị danh mục — chỉ quản trị công ty, chỉ trong công ty của chính họ.

Nhóm, dự án, tài liệu, chân dung khách, khung đánh giá, cấu hình chung và nhật ký.
Tài khoản người dùng ở `admin_users.py`.
"""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from backend.api.admin_users import require_admin
from backend.api.project_documents import DocumentInput, original_response
from backend.db.base import get_db
from backend.db.models import User
from backend.models.platform_schemas import PlatformTenant, TeamProjectsInput
from backend.models.schemas import (
    AdminAuditEntry,
    AdminDocument,
    AdminPath,
    AdminPersona,
    AdminProject,
    AdminRubric,
    AdminRubricState,
    AdminSettings,
    AdminTeam,
    DocumentUpdate,
    PathLessonIn,
    PathLessonUpdate,
    PathMove,
    PathStageIn,
    PathStageUpdate,
    PersonaCreate,
    PersonaUpdate,
    ProjectCreate,
    ProjectUpdate,
    RubricCreate,
    SettingsUpdate,
    TeamCreate,
    TeamMemberAdd,
    TeamUpdate,
)
from backend.services import admin as svc
from backend.services import platform as platform_svc
from backend.services import project_documents as documents_svc
from backend.services import rubrics
from backend.services.auth import AuthError
from backend.services.rubric_excel import inspect_excel

router = APIRouter(prefix="/admin", tags=["admin"])
Admin = Depends(require_admin)
DB = Depends(get_db)


@router.get("/analytics")
def analytics(admin: User = Admin, db: Session = DB) -> dict:
    return platform_svc.analytics(db, admin.tenant_id)


@router.get("/company", response_model=PlatformTenant)
def company(admin: User = Admin, db: Session = DB):
    """Thông tin và quy mô của công ty mà quản trị công ty đang đăng nhập thuộc về."""
    return _run(platform_svc.get_tenant, db, admin.tenant_id)


def _fail(exc: AuthError) -> HTTPException:
    return HTTPException(status_code=exc.status, detail=str(exc))


def _run(action, *args, **kwargs):
    try:
        return action(*args, **kwargs)
    except AuthError as exc:
        raise _fail(exc) from exc


def _team_out(row, db: Session, admin) -> AdminTeam:
    team, lead_name, count = row
    return AdminTeam(id=team.id, name=team.name, lead_id=team.lead_id, lead_name=lead_name,
                     member_count=count, created_at=team.created_at,
                     project_ids=svc.team_project_ids(db, admin, team.id))


# ---- Nhóm ----

@router.get("/teams", response_model=list[AdminTeam])
def list_teams(admin: User = Admin, db: Session = DB) -> list[AdminTeam]:
    return [_team_out(row, db, admin) for row in svc.list_teams(db, admin)]


@router.post("/teams", response_model=AdminTeam, status_code=201)
def create_team(body: TeamCreate, admin: User = Admin, db: Session = DB) -> AdminTeam:
    team = _run(svc.create_team, db, admin, name=body.name, lead_id=body.lead_id)
    return _team_out(svc.team_summary(db, admin, team), db, admin)


@router.patch("/teams/{team_id}", response_model=AdminTeam)
def update_team(team_id: UUID, body: TeamUpdate, admin: User = Admin, db: Session = DB) -> AdminTeam:
    team = _run(svc.update_team, db, admin, team_id, **body.model_dump(exclude_unset=True))
    return _team_out(svc.team_summary(db, admin, team), db, admin)


@router.put("/teams/{team_id}/projects", response_model=AdminTeam)
def assign_projects(team_id: UUID, body: TeamProjectsInput, admin: User = Admin, db: Session = DB) -> AdminTeam:
    team = _run(svc.assign_team_projects, db, admin, team_id, body.project_ids)
    return _team_out(svc.team_summary(db, admin, team), db, admin)


@router.delete("/teams/{team_id}", status_code=204)
def delete_team(team_id: UUID, admin: User = Admin, db: Session = DB) -> Response:
    _run(svc.delete_team, db, admin, team_id)
    return Response(status_code=204)


@router.post("/teams/{team_id}/members", status_code=204)
def add_member(team_id: UUID, body: TeamMemberAdd, admin: User = Admin, db: Session = DB) -> Response:
    _run(svc.add_member, db, admin, team_id, body.user_id)
    return Response(status_code=204)


@router.delete("/teams/{team_id}/members/{user_id}", status_code=204)
def remove_member(team_id: UUID, user_id: UUID, admin: User = Admin, db: Session = DB) -> Response:
    _run(svc.remove_member, db, admin, team_id, user_id)
    return Response(status_code=204)


# ---- Dự án ----

@router.get("/projects", response_model=list[AdminProject])
def list_projects(admin: User = Admin, db: Session = DB) -> list[dict]:
    return svc.list_projects(db, admin)


@router.post("/projects", response_model=AdminProject, status_code=201)
def create_project(body: ProjectCreate, admin: User = Admin, db: Session = DB) -> dict:
    project = _run(svc.create_project, db, admin, **body.model_dump())
    return svc.project_summary(db, admin, project.id)


@router.patch("/projects/{project_id}", response_model=AdminProject)
def update_project(project_id: str, body: ProjectUpdate, admin: User = Admin, db: Session = DB) -> dict:
    _run(svc.update_project, db, admin, project_id, **body.model_dump(exclude_unset=True))
    return svc.project_summary(db, admin, project_id)


@router.delete("/projects/{project_id}", status_code=204)
def delete_project(project_id: str, admin: User = Admin, db: Session = DB) -> Response:
    _run(svc.delete_project, db, admin, project_id)
    return Response(status_code=204)


# ---- Tài liệu ----

@router.get("/documents", response_model=list[AdminDocument])
def list_documents(admin: User = Admin, db: Session = DB) -> list[dict]:
    return svc.list_documents(db, admin)


@router.patch("/documents/{project_id}/{document_id}", response_model=AdminDocument)
def update_document(
    project_id: str, document_id: str, body: DocumentUpdate, admin: User = Admin, db: Session = DB
) -> dict:
    _run(svc.update_document, db, admin, project_id, document_id, **body.model_dump(exclude_unset=True))
    return svc.document_summary(db, admin, project_id, document_id)


@router.delete("/documents/{project_id}/{document_id}", status_code=204)
def delete_document(project_id: str, document_id: str, admin: User = Admin, db: Session = DB) -> Response:
    _run(svc.delete_document, db, admin, project_id, document_id)
    return Response(status_code=204)


# Nạp tài liệu: cùng luồng xem trước → lưu → lập chỉ mục nền với lead, trong công ty đang chọn.
@router.post("/documents/preview")
async def preview_document(file: Annotated[UploadFile, File()], admin: User = Admin) -> dict:
    data = await file.read(documents_svc.MAX_BYTES + 1)
    return await run_in_threadpool(_run, documents_svc.preview, admin, file.filename or "", data)


@router.post("/documents", response_model=AdminDocument, status_code=202)
def create_document(body: DocumentInput, admin: User = Admin, db: Session = DB) -> dict:
    return _run(documents_svc.save, db, admin, body)


@router.get("/documents/{project_id}/{document_id}/original")
def document_original(project_id: str, document_id: str, download: bool = False,
                      admin: User = Admin, db: Session = DB) -> Response:
    return original_response(*_run(documents_svc.original, db, admin, project_id, document_id), download=download)


# ---- Chân dung khách ----

@router.get("/personas", response_model=list[AdminPersona])
def list_personas(admin: User = Admin, db: Session = DB) -> list[dict]:
    return svc.list_personas(db, admin)


@router.post("/personas", response_model=AdminPersona, status_code=201)
def create_persona(body: PersonaCreate, admin: User = Admin, db: Session = DB) -> dict:
    persona = _run(svc.create_persona, db, admin, **body.model_dump())
    return svc.persona_summary(db, admin, persona.id)


@router.patch("/personas/{persona_id}", response_model=AdminPersona)
def update_persona(persona_id: UUID, body: PersonaUpdate, admin: User = Admin, db: Session = DB) -> dict:
    _run(svc.update_persona, db, admin, persona_id, **body.model_dump(exclude_unset=True))
    return svc.persona_summary(db, admin, persona_id)


@router.delete("/personas/{persona_id}", status_code=204)
def delete_persona(persona_id: UUID, admin: User = Admin, db: Session = DB) -> Response:
    _run(svc.delete_persona, db, admin, persona_id)
    return Response(status_code=204)


# ---- Khung đánh giá ----

@router.get("/rubric", response_model=AdminRubricState)
def rubric_state(admin: User = Admin, db: Session = DB) -> dict:
    return svc.rubric_state(db, admin)


@router.post("/rubric", response_model=AdminRubricState, status_code=201)
def create_rubric(body: RubricCreate, admin: User = Admin, db: Session = DB) -> dict:
    data = body.model_dump()
    _run(svc.create_rubric, db, admin, **data, activate=False)
    return svc.rubric_state(db, admin)


@router.post("/rubric/import", response_model=RubricCreate)
async def import_rubric(file: Annotated[UploadFile, File()], admin: User = Admin,
                        sheet_names: Annotated[list[str] | None, Form()] = None) -> dict:
    data = await file.read(documents_svc.MAX_BYTES + 1)
    return await run_in_threadpool(_run, rubrics.import_file, admin, file.filename or "", data, sheet_names)


@router.post("/rubric/import/sheets", response_model=list[dict])
async def rubric_import_sheets(file: Annotated[UploadFile, File()], admin: User = Admin) -> list[dict]:
    if not (file.filename or "").lower().endswith(".xlsx"):
        raise HTTPException(status_code=422, detail="Chỉ chọn tab khi tải file Excel .xlsx")
    data = await file.read(documents_svc.MAX_BYTES + 1)
    return await run_in_threadpool(_run, inspect_excel, data)


@router.get("/rubric/sessions", response_model=list[rubrics.TrialSession])
def rubric_sessions(admin: User = Admin, db: Session = DB) -> list[dict]:
    return rubrics.trial_sessions(db, admin)


@router.post("/rubric/trial")
def trial_rubric(body: rubrics.TrialInput, admin: User = Admin, db: Session = DB) -> dict:
    return _run(rubrics.trial, db, admin, body)


@router.get("/rubric/{rubric_id}", response_model=AdminRubric)
def rubric_detail(rubric_id: UUID, admin: User = Admin, db: Session = DB) -> dict:
    return _run(svc.rubric_detail, db, admin, rubric_id)


@router.delete("/rubric/{rubric_id}", response_model=AdminRubricState)
def delete_rubric(rubric_id: UUID, admin: User = Admin, db: Session = DB) -> dict:
    _run(svc.delete_rubric, db, admin, rubric_id)
    return svc.rubric_state(db, admin)


@router.post("/rubric/{rubric_id}/activate", response_model=AdminRubricState)
def activate_rubric(rubric_id: UUID, admin: User = Admin, db: Session = DB) -> dict:
    _run(svc.activate_rubric, db, admin, rubric_id)
    return svc.rubric_state(db, admin)


# ---- Cấu hình chung ----

@router.get("/settings", response_model=AdminSettings)
def read_settings(admin: User = Admin, db: Session = DB) -> AdminSettings:
    return _settings_out(db, admin)


def _settings_out(db: Session, admin: User) -> AdminSettings:
    stored = svc.read_settings(db, admin) or {}
    return AdminSettings(**stored, **svc.retention(db, admin))


@router.patch("/settings", response_model=AdminSettings)
def update_settings(body: SettingsUpdate, admin: User = Admin, db: Session = DB) -> AdminSettings:
    _run(svc.update_settings, db, admin, **body.model_dump(exclude_unset=True))
    return _settings_out(db, admin)


# ---- Nhật ký (chỉ đọc) ----

@router.get("/audit", response_model=list[AdminAuditEntry])
def list_audit(
    kind: Literal["score", "doc", "user", "config", "appeal", "scenario"] | None = None,
    limit: int = Query(default=200, ge=1, le=500),
    admin: User = Admin,
    db: Session = DB,
) -> list[dict]:
    return svc.list_audit(db, admin, kind=kind, limit=limit)


# ---- Lộ trình huấn luyện ----
# Thao tác ghi trả lại toàn bộ lộ trình để màn hình vẽ lại đúng thứ tự sau khi đánh số lại.

@router.get("/path", response_model=AdminPath)
def training_path(admin: User = Admin, db: Session = DB) -> dict:
    return svc.training_path(db, admin)


@router.post("/path/stages", response_model=AdminPath, status_code=201)
def create_stage(body: PathStageIn, admin: User = Admin, db: Session = DB) -> dict:
    _run(svc.create_stage, db, admin, **body.model_dump())
    return svc.training_path(db, admin)


@router.patch("/path/stages/{stage_id}", response_model=AdminPath)
def update_stage(stage_id: UUID, body: PathStageUpdate, admin: User = Admin, db: Session = DB) -> dict:
    _run(svc.update_stage, db, admin, stage_id, **body.model_dump(exclude_unset=True))
    return svc.training_path(db, admin)


@router.delete("/path/stages/{stage_id}", status_code=204)
def delete_stage(stage_id: UUID, admin: User = Admin, db: Session = DB) -> Response:
    _run(svc.delete_stage, db, admin, stage_id)
    return Response(status_code=204)


@router.post("/path/stages/{stage_id}/move", response_model=AdminPath)
def move_stage(stage_id: UUID, body: PathMove, admin: User = Admin, db: Session = DB) -> dict:
    _run(svc.move_stage, db, admin, stage_id, body.direction)
    return svc.training_path(db, admin)


@router.post("/path/stages/{stage_id}/lessons", response_model=AdminPath, status_code=201)
def create_lesson(stage_id: UUID, body: PathLessonIn, admin: User = Admin, db: Session = DB) -> dict:
    _run(svc.create_lesson, db, admin, stage_id, **body.model_dump())
    return svc.training_path(db, admin)


@router.patch("/path/lessons/{lesson_id}", response_model=AdminPath)
def update_lesson(lesson_id: UUID, body: PathLessonUpdate, admin: User = Admin, db: Session = DB) -> dict:
    _run(svc.update_lesson, db, admin, lesson_id, **body.model_dump(exclude_unset=True))
    return svc.training_path(db, admin)


@router.delete("/path/lessons/{lesson_id}", status_code=204)
def delete_lesson(lesson_id: UUID, admin: User = Admin, db: Session = DB) -> Response:
    _run(svc.delete_lesson, db, admin, lesson_id)
    return Response(status_code=204)


@router.post("/path/lessons/{lesson_id}/move", response_model=AdminPath)
def move_lesson(lesson_id: UUID, body: PathMove, admin: User = Admin, db: Session = DB) -> dict:
    _run(svc.move_lesson, db, admin, lesson_id, body.direction)
    return svc.training_path(db, admin)
