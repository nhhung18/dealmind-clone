"""API cho trưởng nhóm — chỉ vai trò lead, chỉ dữ liệu của nhóm mình phụ trách."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from backend.api.auth import current_user
from backend.db.base import get_db
from backend.db.models import User
from backend.models.schemas import (
    ApproveResult,
    AssignmentCreate,
    CandidateApprove,
    CertificationGrant,
    CreatedCount,
    FeedbackCreate,
    LeadAssignments,
    LeadCandidates,
    LeadCertifications,
    LeadFeedback,
    LeadProject,
    LeadProjectCreate,
    LeadQueue,
    LeadScenarios,
    LeadTeam,
    ProjectBriefingUpdate,
    ProjectDeleteResult,
    ProjectUpdate,
    QueueApprove,
    ScenarioUpdate,
    SessionDetail,
    SessionReview,
    SessionRow,
)
from backend.services import lead as svc
from backend.services import session_audio
from backend.services.auth import AuthError


def require_lead(user: User = Depends(current_user)) -> User:
    if user.role != "lead":
        raise HTTPException(status_code=403, detail="Chỉ trưởng nhóm được thực hiện thao tác này")
    return user


router = APIRouter(prefix="/lead", tags=["lead"])
Lead = Depends(require_lead)
DB = Depends(get_db)


def _run(action, *args, **kwargs):
    try:
        return action(*args, **kwargs)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc


@router.get("/team", response_model=LeadTeam)
def team(lead: User = Lead, db: Session = DB) -> dict:
    return svc.team_overview(db, lead)


@router.get("/queue", response_model=LeadQueue)
def queue(lead: User = Lead, db: Session = DB) -> dict:
    return svc.review_queue(db, lead)


@router.post("/queue/approve", response_model=ApproveResult)
def approve(body: QueueApprove, lead: User = Lead, db: Session = DB) -> ApproveResult:
    """Giữ nguyên điểm máy: chốt điểm và đóng các mục hàng đợi."""
    return ApproveResult(approved=_run(svc.approve, db, lead, body.ids))


@router.get("/sessions", response_model=list[SessionRow])
def sessions(lead: User = Lead, db: Session = DB) -> list[dict]:
    """Phiên gần đây của nhóm (mới nhất trước)."""
    return svc.recent_sessions(db, lead)


@router.get("/sessions/{session_id}", response_model=SessionDetail)
def session_detail(session_id: int, lead: User = Lead, db: Session = DB) -> dict:
    return _run(svc.session_detail, db, lead, session_id)


@router.get("/sessions/{session_id}/turns/{turn_no}/audio")
def turn_audio(session_id: int, turn_no: int, lead: User = Lead, db: Session = DB) -> Response:
    """Nghe lại ghi âm một lượt sale của phiên trong nhóm."""
    data, content_type = _run(session_audio.lead_turn_audio, db, lead, session_id, turn_no)
    return Response(data, media_type=content_type, headers={"Cache-Control": "private, no-store",
                                                             "X-Content-Type-Options": "nosniff"})


@router.get("/sessions/{session_id}/recording")
def recording(session_id: int, lead: User = Lead, db: Session = DB) -> Response:
    """MP3 cả cuộc gọi (sale + khách AI) của phiên gọi đã kết thúc trong nhóm."""
    data, missing = _run(session_audio.lead_recording, db, lead, session_id)
    return Response(data, media_type="audio/mpeg", headers={
        "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
        "Content-Disposition": f'inline; filename="phien-{session_id}.mp3"', "X-Recording-Missing-Turns": str(missing)})


@router.post("/sessions/{session_id}/review", status_code=204)
def review(session_id: int, body: SessionReview, lead: User = Lead, db: Session = DB) -> Response:
    """Chốt điểm phiên, có thể kèm chỉnh điểm từng trục (bắt buộc lý do) và góp ý cho sale."""
    _run(svc.review_session, db, lead, session_id, scores=body.scores, reason=body.reason, feedback=body.feedback)
    return Response(status_code=204)


@router.get("/feedback", response_model=LeadFeedback)
def feedback(lead: User = Lead, db: Session = DB) -> dict:
    """Góp ý bạn đã gửi (mới nhất trước) và thống kê chỉnh điểm 30 ngày."""
    return svc.feedback_overview(db, lead)


@router.post("/feedback", status_code=201)
def send_feedback(body: FeedbackCreate, lead: User = Lead, db: Session = DB) -> dict:
    created = _run(svc.send_feedback, db, lead, to_user=body.to_user, session_id=body.session_id, body=body.body)
    return {"id": created.id}


@router.get("/assignments", response_model=LeadAssignments)
def assignments(lead: User = Lead, db: Session = DB) -> dict:
    """Kịch bản giao được và bài đang giao (kèm bài đã đóng trong 7 ngày)."""
    return svc.assignments_overview(db, lead)


@router.post("/assignments", response_model=CreatedCount, status_code=201)
def create_assignments(body: AssignmentCreate, lead: User = Lead, db: Session = DB) -> CreatedCount:
    """Giao một kịch bản cho một hoặc nhiều sale trong nhóm (mỗi người một bài)."""
    created = _run(svc.create_assignments, db, lead, trainee_ids=body.trainee_ids, scenario_id=body.scenario_id,
                   reason=body.reason, target_sessions=body.target_sessions, due_on=body.due_on)
    return CreatedCount(created=created)


@router.post("/assignments/{assignment_id}/close", status_code=204)
def close_assignment(assignment_id: UUID, lead: User = Lead, db: Session = DB) -> Response:
    _run(svc.close_assignment, db, lead, assignment_id)
    return Response(status_code=204)


@router.post("/assignments/{assignment_id}/remind", status_code=204)
def remind_assignment(assignment_id: UUID, lead: User = Lead, db: Session = DB) -> Response:
    """Gửi lời nhắc thành một góp ý cho sale."""
    _run(svc.remind_assignment, db, lead, assignment_id)
    return Response(status_code=204)


@router.get("/scenarios", response_model=LeadScenarios)
def scenarios(lead: User = Lead, db: Session = DB) -> dict:
    """Kịch bản dùng chung và của nhóm mình, kể cả đã lưu trữ."""
    return svc.scenarios_overview(db, lead)


@router.patch("/scenarios/{scenario_id}", status_code=204)
def update_scenario(scenario_id: UUID, body: ScenarioUpdate, lead: User = Lead, db: Session = DB) -> Response:
    """Đổi tên hoặc phạm vi (`team_id` = null là dùng chung)."""
    _run(svc.update_scenario, db, lead, scenario_id, **body.model_dump(exclude_unset=True))
    return Response(status_code=204)


@router.patch("/project-briefing", status_code=204)
def project_briefing(body: ProjectBriefingUpdate, lead: User = Lead, db: Session = DB) -> Response:
    """Bật/tắt tài liệu hỗ trợ mặc định của một dự án cho riêng nhóm mình (kịch bản có thể ghi đè)."""
    _run(svc.set_project_briefing, db, lead, **body.model_dump())
    return Response(status_code=204)


@router.post("/scenarios/{scenario_id}/archive", status_code=204)
def archive_scenario(scenario_id: UUID, lead: User = Lead, db: Session = DB) -> Response:
    _run(svc.archive_scenario, db, lead, scenario_id, archived=True)
    return Response(status_code=204)


@router.post("/scenarios/{scenario_id}/restore", status_code=204)
def restore_scenario(scenario_id: UUID, lead: User = Lead, db: Session = DB) -> Response:
    _run(svc.archive_scenario, db, lead, scenario_id, archived=False)
    return Response(status_code=204)


@router.get("/candidates", response_model=LeadCandidates)
def candidates(lead: User = Lead, db: Session = DB) -> dict:
    """Sale chưa thuộc nhóm nào, chờ trưởng nhóm nhận."""
    return svc.candidates_overview(db, lead)


@router.post("/candidates/{user_id}/approve", status_code=204)
def approve_candidate(user_id: UUID, body: CandidateApprove, lead: User = Lead, db: Session = DB) -> Response:
    _run(svc.approve_candidate, db, lead, user_id, team_id=body.team_id, hired_on=body.hired_on)
    return Response(status_code=204)


@router.get("/certifications", response_model=LeadCertifications)
def certifications(lead: User = Lead, db: Session = DB) -> dict:
    """Tiêu chí và trạng thái chứng nhận từng dự án đang mở bán của sale trong nhóm."""
    return svc.certification_overview(db, lead)


@router.post("/certifications", status_code=204)
def grant_certification(body: CertificationGrant, lead: User = Lead, db: Session = DB) -> Response:
    """Cấp chứng nhận — chỉ khi đủ cả bốn điều kiện."""
    _run(svc.grant_certification, db, lead, body.user_id, body.project_id)
    return Response(status_code=204)


@router.delete("/certifications/{user_id}/{project_id}", status_code=204)
def revoke_certification(user_id: UUID, project_id: str, lead: User = Lead, db: Session = DB) -> Response:
    _run(svc.revoke_certification, db, lead, user_id, project_id)
    return Response(status_code=204)


# ---- Dự án của nhóm ----

@router.post("/projects", response_model=LeadProject, status_code=201)
def create_project(body: LeadProjectCreate, lead: User = Lead, db: Session = DB) -> dict:
    """Tạo dự án mới gán cho nhóm mình phụ trách (1 nhóm thì tự gán; nhiều nhóm phải chọn `team_id`)."""
    return _run(svc.lead_create_project, db, lead, id=body.id, name=body.name, status=body.status,
                team_id=body.team_id)


@router.patch("/projects/{project_id}", response_model=LeadProject)
def update_project(project_id: str, body: ProjectUpdate, lead: User = Lead, db: Session = DB) -> dict:
    return _run(svc.lead_update_project, db, lead, project_id, **body.model_dump(exclude_unset=True))


@router.delete("/projects/{project_id}", response_model=ProjectDeleteResult)
def delete_project(project_id: str, lead: User = Lead, db: Session = DB) -> dict:
    """Smart Hybrid Delete: xoá hẳn nếu chưa có dữ liệu, tự chuyển Đã đóng nếu còn."""
    return {"mode": _run(svc.lead_delete_project, db, lead, project_id)}
