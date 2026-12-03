"""Company context and project permissions shared by all role workflows."""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db.models import Project, Team, TeamProject, User
from backend.services.auth import AuthError


class ScopeError(AuthError):
    status = 404


@dataclass(frozen=True)
class ScopedActor:
    """Keep actual operator identity separate from tenant-bound foreign keys."""

    tenant_id: str
    user: User

    @property
    def id(self) -> UUID | None:
        return self.user.id if self.user.tenant_id == self.tenant_id else None

    @property
    def real_actor_id(self) -> UUID:
        return self.user.id

    @property
    def role(self) -> str:
        return self.user.role


def audit_data(actor, data: dict | None = None) -> dict:
    real = getattr(actor, "user", actor)
    return {**(data or {}), "operator": {
        "id": str(real.id), "name": real.full_name, "role": real.role,
        "home_tenant_id": real.tenant_id,
    }}


def accessible_project_ids(db: Session, user: User) -> set[str]:
    if user.role == "company_admin":
        return set(db.scalars(select(Project.id).where(Project.tenant_id == user.tenant_id)))
    query = select(TeamProject.project_id).where(TeamProject.tenant_id == user.tenant_id)
    if user.role == "lead":
        query = query.join(Team, (Team.id == TeamProject.team_id) & (Team.tenant_id == TeamProject.tenant_id))
        query = query.where(Team.lead_id == user.id)
    else:
        query = query.where(TeamProject.team_id == user.team_id)
    return set(db.scalars(query))


def require_project(db: Session, user: User, project_id: str) -> Project:
    if project_id not in accessible_project_ids(db, user):
        raise ScopeError("Không tìm thấy dự án trong phạm vi được phân công")
    project = db.get(Project, (user.tenant_id, project_id))
    if project is None:
        raise ScopeError("Không tìm thấy dự án")
    return project


def briefing_switch(db: Session, tenant_id: str, team_id: UUID | None, scenario) -> tuple[bool, str]:
    """Tài liệu hỗ trợ (tờ phao) có bật cho sale của nhóm `team_id` ở kịch bản này không, và cấp nào quyết.

    Kịch bản ghi đè (on/off) thắng; còn lại theo dự án của chính nhóm sale (`team_projects`), để
    lead nhóm này bật/tắt không ảnh hưởng nhóm khác cùng dự án. Không có nhóm hay dòng phân công
    dự án thì mặc định bật — giữ hành vi trước khi có công tắc."""
    enabled = None
    if scenario.briefing_mode == "inherit" and team_id is not None:
        enabled = db.scalar(select(TeamProject.briefing_enabled).where(
            TeamProject.tenant_id == tenant_id, TeamProject.team_id == team_id,
            TeamProject.project_id == scenario.project_id))
    return resolve_briefing(scenario.briefing_mode, enabled)


def resolve_briefing(mode: str, project_enabled: bool | None) -> tuple[bool, str]:
    """Quy tắc thuần của `briefing_switch` — danh mục dùng lại cho nhiều dòng mà không truy vấn từng dòng."""
    if mode in ("on", "off"):
        return mode == "on", "scenario"
    if project_enabled is not None:
        return project_enabled, "project"
    return True, "default"
