"""One project context across system admin, lead and sale, with viewer-scoped results."""

from datetime import UTC, datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from backend.db.models import (
    Assignment,
    Document,
    PracticeSession,
    Project,
    ReviewItem,
    Scenario,
    ScenarioVersion,
    SessionScore,
    Team,
    TeamProject,
    User,
)
from backend.services.tenancy import accessible_project_ids, require_project


def _company_manager(viewer) -> bool:
    return viewer.role == "company_admin"


def list_projects(db: Session, viewer) -> list[dict]:
    projects = db.scalars(select(Project).where(
        Project.tenant_id == viewer.tenant_id, Project.id.in_(accessible_project_ids(db, viewer))
    ).order_by(Project.name, Project.id))
    return [{"id": p.id, "name": p.name, "status": p.status} for p in projects]


def overview(db: Session, viewer, project_id: str) -> dict:
    project = require_project(db, viewer, project_id)
    tenant = viewer.tenant_id
    manager = _company_manager(viewer)
    teams = select(Team.id, Team.name).join(
        TeamProject, (TeamProject.team_id == Team.id) & (TeamProject.tenant_id == Team.tenant_id)
    ).where(Team.tenant_id == tenant, TeamProject.project_id == project_id)
    if not manager:
        teams = teams.where(Team.lead_id == viewer.id) if viewer.role == "lead" else teams.where(Team.id == viewer.team_id)
    team_rows = list(db.execute(teams.order_by(Team.name, Team.id)))
    team_ids = [t.id for t in team_rows]

    trainees = select(User.id).where(User.tenant_id == tenant)
    if not manager:
        trainees = trainees.where(User.role == "trainee")
        trainees = trainees.where(User.team_id.in_(team_ids)) if viewer.role == "lead" else trainees.where(User.id == viewer.id)

    sessions = select(PracticeSession.id).join(
        ScenarioVersion,
        (ScenarioVersion.id == PracticeSession.scenario_version_id) & (ScenarioVersion.tenant_id == PracticeSession.tenant_id),
    ).join(Scenario, (Scenario.id == ScenarioVersion.scenario_id) & (Scenario.tenant_id == ScenarioVersion.tenant_id))
    sessions = sessions.where(PracticeSession.tenant_id == tenant, Scenario.project_id == project_id,
                              PracticeSession.trainee_id.in_(trainees))

    def count(model, *conditions):
        return db.scalar(select(func.count()).select_from(model).where(model.tenant_id == tenant, *conditions)) or 0

    docs = select(Document).where(Document.tenant_id == tenant, Document.project_id == project_id)
    if viewer.role == "trainee":
        today = datetime.now(UTC).date()
        docs = docs.where(Document.index_status == "ready", Document.effective_from <= today, Document.effective_to >= today)
    doc_rows = db.scalars(docs.order_by(Document.title, Document.id))

    scenarios = select(Scenario).join(
        ScenarioVersion, (ScenarioVersion.id == Scenario.live_version_id) & (ScenarioVersion.tenant_id == Scenario.tenant_id),
    ).where(Scenario.tenant_id == tenant, Scenario.project_id == project_id, Scenario.archived_at.is_(None),
            ScenarioVersion.status == "approved")
    if not manager:
        scenarios = scenarios.where(or_(Scenario.team_id.is_(None), Scenario.team_id.in_(team_ids)))

    assignments = select(Assignment.id).join(
        Scenario, (Scenario.id == Assignment.scenario_id) & (Scenario.tenant_id == Assignment.tenant_id),
    ).where(Assignment.tenant_id == tenant, Scenario.project_id == project_id, Assignment.trainee_id.in_(trainees))
    return {
        "id": project.id, "name": project.name, "status": project.status,
        "documents": [{"id": d.id, "title": d.title, "version": d.version, "index_status": d.index_status,
                       "must_read": d.must_read} for d in doc_rows],
        "scenarios": [{"id": s.id, "name": s.name, "version_id": s.live_version_id}
                      for s in db.scalars(scenarios.order_by(Scenario.name, Scenario.id))],
        "teams": [{"id": t.id, "name": t.name} for t in team_rows],
        "session_count": db.scalar(select(func.count()).select_from(sessions.subquery())) or 0,
        "scored_count": count(SessionScore, SessionScore.session_id.in_(sessions)),
        "review_pending_count": count(ReviewItem, ReviewItem.session_id.in_(sessions), ReviewItem.resolved_at.is_(None)),
        "assignment_count": db.scalar(select(func.count()).select_from(assignments.subquery())) or 0,
    }
