"""Tài liệu hỗ trợ (tờ phao) trước cuộc gọi của phòng luyện.

Đọc đúng phiên bản kịch bản và chân dung khách mà phiên sắp mở sẽ ghim (cùng bộ chọn với
`trainee.start_session`), xét công tắc của lead (kịch bản ghi đè → dự án của nhóm sale → mặc định
bật), rồi giao cho `scenario.briefing` dựng — không đọc lại tài liệu, không mở phiên, không tính
vào số phiên trong ngày. Tắt thì không dựng gì, không gọi LLM.
"""

from typing import Literal

from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session

from backend.db.models import Scenario, User
from backend.models.schemas import PracticeBriefingRequest
from backend.services import trainee
from backend.services.tenancy import briefing_switch
from backend.services.trainee import InvalidInputError
from src.scenario.briefing import PersonaBrief, PreCallBattlecard, build_battlecard
from src.scenario.schema import ScenarioTree

VISIBLE_TRAITS = ("behavior_style", "buying_intent", "primary_objection", "background", "xung_ho")
OFF_MESSAGE = {
    "scenario": "Trưởng nhóm đã tắt tài liệu hỗ trợ cho kịch bản này. Hãy luyện bằng kiến thức dự án của bạn.",
    "project": "Trưởng nhóm đã tắt tài liệu hỗ trợ cho dự án này. Hãy luyện bằng kiến thức dự án của bạn.",
}
NO_DATA = ("Kịch bản này chưa kèm dữ kiện trích từ tài liệu nên chưa có tài liệu hỗ trợ. "
           "Nhờ trưởng nhóm xuất bản lại kịch bản từ xưởng.")


class PracticeBriefingResponse(BaseModel):
    """Phiên sắp gọi có tài liệu hỗ trợ không — luôn trả lý do để giao diện báo rõ cho sale."""

    status: Literal["available", "disabled", "no_data"]
    decided_by: Literal["scenario", "project", "default"]
    message: str
    card: PreCallBattlecard | None = None


def has_claims(artifact: dict | None) -> bool:
    """Bản kịch bản cũ chỉ có bảng nút/nhánh, không kèm claim: không có số nào đối chiếu được."""
    return bool(artifact and artifact.get("claims") and artifact.get("nodes"))


def pre_call_briefing(db: Session, me: User, req: PracticeBriefingRequest) -> PracticeBriefingResponse:
    project = trainee.require_project(db, me, req.project_id)
    if project.status == "closed":
        raise InvalidInputError("Dự án này đã đóng")
    if req.assignment_id and req.scenario_id:
        raise InvalidInputError("Chọn một bài được giao hoặc một kịch bản luyện tự do")
    _, version = trainee.practice_version(db, me, req.project_id, req.assignment_id, req.scenario_id)
    persona = trainee.practice_persona(db, me, req.persona_id, req.project_id)
    enabled, decided_by = briefing_switch(db, me.tenant_id, me.team_id, db.get(Scenario, version.scenario_id))
    if not enabled:
        return PracticeBriefingResponse(status="disabled", decided_by=decided_by, message=OFF_MESSAGE[decided_by])
    if not has_claims(version.artifact):
        return PracticeBriefingResponse(status="no_data", decided_by=decided_by, message=NO_DATA)
    try:
        tree = ScenarioTree.model_validate(version.artifact)
    except ValidationError as exc:
        raise InvalidInputError("Không đọc được kịch bản đã duyệt để dựng tài liệu hỗ trợ") from exc
    # Đúng những gì danh mục đã cho sale xem (trainee.catalog) — không gửi hidden_goal hay đặc điểm ẩn
    traits = persona.traits or {}
    brief = PersonaBrief(id=str(persona.id), name=persona.name, description=persona.description or "",
                         traits={k: str(traits[k]) for k in VISIBLE_TRAITS if traits.get(k)})
    card = build_battlecard(tree, brief, on=req.session_date, cache_scope=(me.tenant_id, str(version.id)))
    return PracticeBriefingResponse(status="available", decided_by=decided_by,
                                    message="Có tài liệu hỗ trợ cho cuộc gọi này.", card=card)
