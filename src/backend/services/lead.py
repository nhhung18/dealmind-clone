"""Dữ liệu cho màn trưởng nhóm. Lead chỉ thấy sale thuộc các nhóm mình làm trưởng nhóm.

Điểm «hiện tại» của một sale = trung bình các phiên đã chấm gần nhất, ưu tiên điểm đã
chốt (`final`) và rơi về điểm máy khi phiên còn tạm. Không lưu số tính được — tính khi đọc.
"""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.db.models import (
    Assignment,
    AuditEntry,
    Certification,
    Document,
    DocumentRead,
    FactCheck,
    Feedback,
    PracticeSession,
    Project,
    ReviewItem,
    RubricAxis,
    RubricVersion,
    Scenario,
    ScenarioVersion,
    ScoreEvidence,
    ScoreOverride,
    SessionAxisScore,
    SessionScore,
    SessionTurn,
    Team,
    TeamProject,
    TenantSettings,
    User,
)
from backend.services.auth import AuthError
from backend.services.notifications import NotificationDispatcher
from backend.services.scoring import (
    AxisGrade,
    Grade,
    calculate_total,
    native_total,
    normalized_average,
    normalized_score,
    normalized_total,
)
from backend.services.tenancy import accessible_project_ids, require_project, resolve_briefing

RECENT_SESSIONS = 5  # số phiên gần nhất dùng tính điểm hiện tại
IDLE_AFTER_DAYS = 7
RISK_BELOW = 10  # dưới ngưỡng đạt quá mức này thì «cần kèm gấp»
RISK_INFO_ERRORS = 3  # hoặc nói sai thông tin từng này lần trong 30 ngày


class NotFoundError(AuthError):
    status = 404


def pass_mark(db: Session, tenant: str) -> float:
    rubric = active_rubric(db, tenant)
    return normalized_total(rubric.pass_mark, rubric.total_scale) if rubric else 65


def active_rubric(db: Session, tenant: str) -> RubricVersion | None:
    return db.scalar(select(RubricVersion).where(RubricVersion.tenant_id == tenant, RubricVersion.is_active))


def rubric_summary(db: Session, tenant: str) -> dict:
    rubric = active_rubric(db, tenant)
    axes = list(db.scalars(select(RubricAxis).where(
        RubricAxis.tenant_id == tenant, RubricAxis.rubric_id == rubric.id).order_by(
            RubricAxis.position, RubricAxis.axis_key))) if rubric else []
    return {"rubric_id": rubric.id if rubric else None, "rubric_version": rubric.version if rubric else None,
            "axis_labels": {a.axis_key: a.label for a in axes}}


def review_margin(db: Session, tenant: str) -> int:
    settings = db.get(TenantSettings, tenant)
    return settings.review_margin if settings else 7


def team_members(db: Session, lead: User) -> list[tuple[User, str]]:
    """(sale, tên nhóm) thuộc các nhóm lead phụ trách."""
    rows = db.execute(
        select(User, Team.name)
        .join(Team, (Team.tenant_id == User.tenant_id) & (Team.id == User.team_id))
        .where(User.tenant_id == lead.tenant_id, Team.lead_id == lead.id, User.role == "trainee")
        .order_by(User.full_name)
    ).all()
    return [(u, team) for u, team in rows]


def member_ids(db: Session, lead: User) -> set[UUID]:
    return {u.id for u, _ in team_members(db, lead)}


def require_member(db: Session, lead: User, user_id: UUID) -> User:
    for user, _ in team_members(db, lead):
        if user.id == user_id:
            return user
    raise NotFoundError("Người này không thuộc nhóm bạn phụ trách")


def _months(hired_on, now: datetime) -> int:
    return 0 if hired_on is None else max(0, (now.date() - hired_on).days // 30)


def team_overview(db: Session, lead: User) -> dict:
    tenant, now = lead.tenant_id, datetime.now(UTC)
    members = team_members(db, lead)
    ids = [u.id for u, _ in members]
    mark = pass_mark(db, tenant)
    summary = rubric_summary(db, tenant)

    sessions: dict[UUID, list[tuple[int, datetime, int, UUID]]] = {i: [] for i in ids}
    for trainee_id, session_id, started, total, rubric_id in db.execute(
        select(PracticeSession.trainee_id, PracticeSession.id, PracticeSession.started_at,
               func.coalesce(SessionScore.total_final, SessionScore.total_machine), SessionScore.rubric_id)
        .join(SessionScore, SessionScore.session_id == PracticeSession.id)
        .join(ScenarioVersion, ScenarioVersion.id == PracticeSession.scenario_version_id)
        .join(Scenario, Scenario.id == ScenarioVersion.scenario_id)
        .where(PracticeSession.tenant_id == tenant, PracticeSession.trainee_id.in_(ids), Scenario.project_id.in_(accessible_project_ids(db, lead)))
        .order_by(PracticeSession.started_at.desc())
    ):
        sessions[trainee_id].append((session_id, started, total, rubric_id))

    recent_ids = [sid for rows in sessions.values()
                  for sid, *_ in [r for r in rows if r[3] == summary["rubric_id"]][:RECENT_SESSIONS]]
    axis_rows: dict[int, dict[str, int | None]] = {}
    for session_id, axis, value, definition in db.execute(
        select(SessionAxisScore.session_id, SessionAxisScore.axis_key,
               func.coalesce(SessionAxisScore.final_score, SessionAxisScore.machine_score), RubricAxis)
        .join(RubricAxis, (RubricAxis.rubric_id == SessionAxisScore.rubric_id) &
              (RubricAxis.axis_key == SessionAxisScore.axis_key))
        .where(SessionAxisScore.session_id.in_(recent_ids))
    ):
        axis_rows.setdefault(session_id, {})[axis] = round(normalized_score(value, definition)) if value is not None else None

    month_ago = now - timedelta(days=30)
    errors = dict(db.execute(
        select(PracticeSession.trainee_id, func.sum(SessionScore.info_errors))
        .join(SessionScore, SessionScore.session_id == PracticeSession.id)
        .join(ScenarioVersion, ScenarioVersion.id == PracticeSession.scenario_version_id)
        .join(Scenario, Scenario.id == ScenarioVersion.scenario_id)
        .where(PracticeSession.tenant_id == tenant, PracticeSession.trainee_id.in_(ids),
               Scenario.project_id.in_(accessible_project_ids(db, lead)), PracticeSession.started_at >= month_ago)
        .group_by(PracticeSession.trainee_id)
    ).all())
    certified: dict[UUID, list[str]] = {}
    for user_id, project_id in db.execute(
        select(Certification.user_id, Certification.project_id)
        .where(Certification.tenant_id == tenant, Certification.user_id.in_(ids), Certification.project_id.in_(accessible_project_ids(db, lead)), Certification.revoked_at.is_(None))
    ):
        certified.setdefault(user_id, []).append(project_id)

    out = []
    for user, team in members:
        rows = sessions[user.id]
        recent = [(sid, started, total) for sid, started, total, rid in rows
                  if rid == summary["rubric_id"]][:RECENT_SESSIONS]
        axes = None
        if recent:
            scored = [axis_rows.get(sid, {}) for sid, _, _ in recent]
            axes = {}
            for k in summary["axis_labels"]:
                values = [s[k] for s in scored if s.get(k) is not None]
                axes[k] = round(sum(values) / len(values)) if values else None
        score = round(sum(t for _, _, t in recent) / len(recent), 10) if recent else None
        last = rows[0][1] if rows else None
        info_errors = int(errors.get(user.id) or 0)
        if last is None or now - last > timedelta(days=IDLE_AFTER_DAYS):
            status = "idle"
        elif (score is not None and score < mark - RISK_BELOW) or info_errors >= RISK_INFO_ERRORS:
            status = "risk"
        else:
            status = "active"
        out.append({
            "id": user.id, "full_name": user.full_name, "email": user.email, "team_name": team,
            "months": _months(user.hired_on, now), "is_active": user.is_active,
            "total_sessions": len(rows), "sessions_week": sum(1 for _, s, *_ in rows if now - s <= timedelta(days=7)),
            "score": score, "axes": axes, "info_errors": info_errors, "last_session_at": last,
            "status": status, "certified": sorted(certified.get(user.id, [])),
        })
    selling = db.execute(select(Project.id, Project.name).where(Project.tenant_id == tenant,
                                                                 Project.status == "selling", Project.id.in_(accessible_project_ids(db, lead))).order_by(Project.name))
    return {
        "pass_mark": mark, **summary,
        "team_names": list(db.scalars(select(Team.name).where(Team.tenant_id == tenant, Team.lead_id == lead.id)
                                     .order_by(Team.name))),
        "selling_projects": [{"id": pid, "name": name} for pid, name in selling], "members": out,
    }


# ---- Hàng đợi duyệt ----

def _open_items(db: Session, lead: User):
    ids = member_ids(db, lead)
    return (
        select(ReviewItem, PracticeSession, User, SessionScore, Scenario.name, Project.name)
        .join(PracticeSession, PracticeSession.id == ReviewItem.session_id)
        .join(User, User.id == PracticeSession.trainee_id)
        .join(SessionScore, SessionScore.session_id == PracticeSession.id)
        .join(ScenarioVersion, ScenarioVersion.id == PracticeSession.scenario_version_id)
        .join(Scenario, Scenario.id == ScenarioVersion.scenario_id)
        .join(Project, (Project.tenant_id == Scenario.tenant_id) & (Project.id == Scenario.project_id))
        .where(ReviewItem.tenant_id == lead.tenant_id, ReviewItem.resolved_at.is_(None),
               PracticeSession.trainee_id.in_(ids), Scenario.project_id.in_(accessible_project_ids(db, lead)))
    )


def review_queue(db: Session, lead: User) -> dict:
    tenant, now = lead.tenant_id, datetime.now(UTC)
    rows = db.execute(_open_items(db, lead).order_by(ReviewItem.due_at)).all()
    axes = _machine_axes(db, [s.id for _, s, *_ in rows])
    rubrics = {r.id: r for r in db.scalars(select(RubricVersion).where(
        RubricVersion.tenant_id == tenant, RubricVersion.id.in_({score.rubric_id for _, _, _, score, *_ in rows})))}
    week_ago = now - timedelta(days=7)
    ids = member_ids(db, lead)
    sessions_week = db.scalar(select(func.count()).select_from(PracticeSession).where(
        PracticeSession.tenant_id == tenant, PracticeSession.trainee_id.in_(ids), PracticeSession.started_at >= week_ago))
    reviewed_week = db.scalar(select(func.count()).select_from(ReviewItem).where(
        ReviewItem.tenant_id == tenant, ReviewItem.resolved_by == lead.id, ReviewItem.resolved_at >= week_ago))
    return {
        "pass_mark": pass_mark(db, tenant), "margin": review_margin(db, tenant),
        "sessions_week": sessions_week or 0, "reviewed_week": reviewed_week or 0,
        "items": [
            {"id": item.id, "session_id": session.id, "trainee_id": user.id, "trainee_name": user.full_name,
             "scenario_name": scenario, "project_name": project, "channel": session.channel,
             "axes": axes.get(session.id, {}), "total": score.total_machine, "info_errors": score.info_errors,
             "rubric_version": rubrics[score.rubric_id].version,
             "pass_mark": normalized_total(rubrics[score.rubric_id].pass_mark, rubrics[score.rubric_id].total_scale),
             "reason": item.reason, "note": item.note, "enqueued_at": item.enqueued_at, "due_at": item.due_at,
             "overdue": item.due_at < now}
            for item, session, user, score, scenario, project in rows
        ],
    }


def _machine_axes(db: Session, session_ids: list[int]) -> dict[int, dict[str, int | None]]:
    out: dict[int, dict[str, int | None]] = {}
    for session_id, axis, value in db.execute(
        select(SessionAxisScore.session_id, SessionAxisScore.axis_key, SessionAxisScore.machine_score)
        .where(SessionAxisScore.session_id.in_(session_ids))
    ):
        out.setdefault(session_id, {})[axis] = value
    return out


def finalize(db: Session, lead: User | None, session_id: int, now: datetime) -> SessionScore:
    """Chốt điểm phiên: trục chưa có điểm người thì lấy điểm máy; đóng mục hàng đợi đang mở.
    lead = None: hệ thống tự chốt khi quá hạn (finalized_by/resolved_by để NULL)."""
    actor = lead.id if lead else None
    score = db.get(SessionScore, session_id)
    for row in db.scalars(select(SessionAxisScore).where(SessionAxisScore.session_id == session_id)):
        if row.final_score is None:
            row.final_score = row.machine_score
    if score.total_final is None:
        score.total_final = score.total_machine
    score.status, score.finalized_at, score.finalized_by = "final", now, actor
    db.execute(update(ReviewItem).where(ReviewItem.session_id == session_id, ReviewItem.resolved_at.is_(None))
               .values(resolved_by=actor, resolved_at=now))
    return score


def auto_finalize_overdue(db: Session, now: datetime | None = None) -> int:
    """Mục hàng đợi quá hạn duyệt: giữ điểm máy làm điểm chốt, ghi audit của hệ thống.
    Khiếu nại không tự chốt — luôn cần trưởng nhóm trả lời. Trả số phiên đã chốt."""
    now = now or datetime.now(UTC)
    rows = db.execute(
        select(ReviewItem, SessionScore)
        .join(SessionScore, SessionScore.session_id == ReviewItem.session_id)
        .where(ReviewItem.resolved_at.is_(None), ReviewItem.due_at < now, ReviewItem.reason != "appeal",
               SessionScore.status == "provisional")
        .with_for_update(of=ReviewItem, skip_locked=True)
    ).all()
    for item, score in rows:
        finalize(db, None, item.session_id, now)
        db.add(AuditEntry(
            tenant_id=item.tenant_id, actor_id=None, kind="score", target_type="session",
            target_id=str(item.session_id),
            detail=f"Phiên #{item.session_id}: tự chốt điểm máy {score.total_machine} do quá hạn duyệt",
            data={"review_item": item.id, "reason": item.reason, "total": score.total_machine,
                  "due_at": item.due_at.isoformat(), "auto": True},
        ))
    db.commit()
    return len(rows)


def approve(db: Session, lead: User, item_ids: list[int]) -> int:
    """Giữ nguyên điểm máy cho các mục hàng đợi; trả số mục đã duyệt."""
    now = datetime.now(UTC)
    rows = db.execute(_open_items(db, lead).where(ReviewItem.id.in_(item_ids))).all()
    if len(rows) != len(set(item_ids)):
        raise NotFoundError("Có mục không còn trong hàng đợi của bạn — tải lại trang")
    for item, session, user, score, *_ in rows:
        finalize(db, lead, session.id, now)
        db.add(AuditEntry(
            tenant_id=lead.tenant_id, actor_id=lead.id, kind="appeal" if item.reason == "appeal" else "score",
            target_type="session", target_id=str(session.id),
            detail=f"Phiên #{session.id} của {user.full_name}: giữ điểm máy {score.total_machine}"
                   + (" — không chấp nhận khiếu nại" if item.reason == "appeal" else ""),
            data={"review_item": item.id, "reason": item.reason, "total": score.total_machine},
        ))
    db.commit()
    return len(rows)


# ---- Thẩm định phiên ----

class InvalidInputError(AuthError):
    status = 422


class PermissionDeniedError(AuthError):
    status = 403


class ConflictError(AuthError):
    status = 409


def _team_session(db: Session, lead: User, session_id: int) -> PracticeSession:
    session = db.scalar(select(PracticeSession).where(PracticeSession.id == session_id,
                                                      PracticeSession.tenant_id == lead.tenant_id))
    if session is None or session.trainee_id not in member_ids(db, lead):
        raise NotFoundError("Không tìm thấy phiên này trong nhóm của bạn")
    require_project(db, lead, _scenario_of(db, session)[1])
    return session


def _scenario_of(db: Session, session: PracticeSession) -> tuple[str, str, str]:
    """(tên kịch bản, mã dự án, tên dự án)."""
    return db.execute(
        select(Scenario.name, Project.id, Project.name)
        .join(ScenarioVersion, ScenarioVersion.scenario_id == Scenario.id)
        .join(Project, (Project.tenant_id == Scenario.tenant_id) & (Project.id == Scenario.project_id))
        .where(ScenarioVersion.id == session.scenario_version_id)
    ).one()


def _effective(score: SessionScore | None) -> float | None:
    if score is None:
        return None
    return score.total_final if score.total_final is not None else score.total_machine


def recent_sessions(db: Session, lead: User, limit: int = 40) -> list[dict]:
    ids = member_ids(db, lead)
    rows = db.execute(
        select(PracticeSession, User.full_name, Scenario.name, SessionScore)
        .join(User, User.id == PracticeSession.trainee_id)
        .join(ScenarioVersion, ScenarioVersion.id == PracticeSession.scenario_version_id)
        .join(Scenario, Scenario.id == ScenarioVersion.scenario_id)
        .outerjoin(SessionScore, SessionScore.session_id == PracticeSession.id)
        .where(PracticeSession.tenant_id == lead.tenant_id, PracticeSession.trainee_id.in_(ids), Scenario.project_id.in_(accessible_project_ids(db, lead)))
        .order_by(PracticeSession.started_at.desc()).limit(limit)
    ).all()
    return [
        {"id": s.id, "trainee_id": s.trainee_id, "trainee_name": name, "scenario_name": scenario,
         "started_at": s.started_at, "channel": s.channel, "total": _effective(score),
         "score_status": None if score is None else score.status}
        for s, name, scenario, score in rows
    ]


def session_detail(db: Session, lead: User, session_id: int) -> dict:
    return session_payload(db, _team_session(db, lead, session_id))


def session_payload(db: Session, session: PracticeSession) -> dict:
    """Toàn bộ dữ liệu một phiên (hội thoại, điểm, bằng chứng, fact-check, duyệt) — dùng cho cả màn lead
    và báo cáo của sale. Gọi sau khi đã kiểm quyền xem phiên. `rewrite` chỉ màn sale hiển thị."""
    now = datetime.now(UTC)
    trainee = db.get(User, session.trainee_id)
    scenario, project_id, project = _scenario_of(db, session)
    score = db.get(SessionScore, session.id)
    rubric_id = score.rubric_id if score else session.rubric_id
    rubric = db.get(RubricVersion, rubric_id) if rubric_id else None
    rubric_axes = {}
    if rubric:
        rubric_axes = {a.axis_key: a for a in db.scalars(select(RubricAxis).where(RubricAxis.rubric_id == rubric.id))}
    axis_rows = {a.axis_key: a for a in db.scalars(select(SessionAxisScore).where(
        SessionAxisScore.session_id == session.id))}
    evidence = list(db.scalars(select(ScoreEvidence).where(ScoreEvidence.session_id == session.id)))
    checks = list(db.scalars(select(FactCheck).where(FactCheck.session_id == session.id)))
    turns = db.scalars(select(SessionTurn).where(SessionTurn.session_id == session.id).order_by(SessionTurn.turn_no))
    item = db.scalar(select(ReviewItem).where(ReviewItem.session_id == session.id, ReviewItem.resolved_at.is_(None)))
    overrides = db.execute(
        select(ScoreOverride, User.full_name).join(User, User.id == ScoreOverride.overridden_by)
        .where(ScoreOverride.session_id == session.id).order_by(ScoreOverride.created_at)
    ).all()
    finalizer = db.get(User, score.finalized_by) if score and score.finalized_by else None
    return {
        "id": session.id, "trainee_id": trainee.id, "trainee_name": trainee.full_name,
        "trainee_months": _months(trainee.hired_on, now),
        "scenario_name": scenario, "project_id": project_id, "project_name": project,
        "channel": session.channel, "mode": session.mode, "status": session.status,
        "customer_hangup_reason": (session.settings or {}).get("customer_hangup", {}).get("reason"),
        "scoring_status": session.scoring_status, "scoring_error": session.scoring_error,
        "persona_name": (session.persona or {}).get("name"),
        "started_at": session.started_at, "ended_at": session.ended_at,
        "pass_mark": rubric.pass_mark if rubric else pass_mark(db, session.tenant_id),
        "rubric_version": rubric.version if rubric else None,
        "rubric_id": rubric_id, "total_scale": rubric.total_scale if rubric else 100,
        "margin": round(int((session.settings or {}).get("review_margin", review_margin(db, session.tenant_id)))
                        * (rubric.total_scale if rubric else 100) / 100, 2),
        "score": None if score is None else {
            "total_machine": native_total(score.total_machine, rubric.total_scale if rubric else 100),
            "total_final": native_total(score.total_final, rubric.total_scale if rubric else 100), "status": score.status,
            "confidence": score.confidence, "info_errors": score.info_errors, "finalized_at": score.finalized_at,
            "finalized_by_name": finalizer.full_name if finalizer else None,
        },
        "axes": [
            {"axis_key": k, "label": rubric_axes[k].label if k in rubric_axes else k,
             "scale_min": rubric_axes[k].scale_min, "scale_max": rubric_axes[k].scale_max,
             "scale_kind": rubric_axes[k].scale_kind,
             "weight": rubric_axes[k].weight if k in rubric_axes else 0,
             "machine_score": axis_rows[k].machine_score, "final_score": axis_rows[k].final_score,
             "not_assessed_reason": axis_rows[k].not_assessed_reason,
             "good": sum(1 for e in evidence if e.axis_key == k and e.verdict == "good"),
             "bad": sum(1 for e in evidence if e.axis_key == k and e.verdict == "bad")}
            for k in sorted(axis_rows, key=lambda k: (rubric_axes[k].position,
                            ("need", "objection", "close", "attitude").index(k)
                            if k in ("need", "objection", "close", "attitude") else 99, k))
        ],
        "turns": [
            {"turn_no": t.turn_no, "speaker": t.speaker, "text": t.text, "score": t.score,
             "has_audio": t.audio_path is not None,
             "vision": {k: v for k, v in t.vision.items() if k != "frames_key"} if t.vision else None,
             "evidence": [{"axis_key": e.axis_key, "verdict": e.verdict, "note": e.note, "rewrite": e.rewrite}
                          for e in evidence if e.turn_no == t.turn_no],
             "fact_checks": [{"verdict": c.verdict, "claim": c.claim, "evidence_quote": c.evidence_quote,
                              "source_path": c.source_path, "source_line": c.source_line, "explanation": c.explanation}
                             for c in checks if c.turn_no == t.turn_no]}
            for t in turns
        ],
        "vision_review": (session.settings or {}).get("vision_review"),
        "review": None if item is None else {"id": item.id, "reason": item.reason, "note": item.note,
                                             "due_at": item.due_at, "overdue": item.due_at < now},
        "overrides": [{"axis_key": o.axis_key, "old_score": o.old_score, "new_score": o.new_score, "reason": o.reason,
                       "by_name": by, "created_at": o.created_at} for o, by in overrides],
    }


def review_session(db: Session, lead: User, session_id: int, *, scores: dict[str, int], reason: str | None,
                   feedback: str | None) -> None:
    """Chốt điểm phiên; trục nào đổi điểm thì ghi score_overrides kèm lý do (dữ liệu tính độ khớp máy–người)."""
    session = _team_session(db, lead, session_id)
    score = db.get(SessionScore, session.id)
    if score is None:
        raise InvalidInputError("Phiên này chưa được chấm điểm")
    rows = {a.axis_key: a for a in db.scalars(select(SessionAxisScore).where(SessionAxisScore.session_id == session.id))}
    if set(scores) - set(rows):
        raise InvalidInputError("Trục điểm không thuộc khung đánh giá của phiên")
    if any(rows[k].machine_score is None for k in scores):
        raise InvalidInputError("Không sửa điểm trục chưa đủ cơ sở đánh giá")
    definitions = list(db.scalars(select(RubricAxis).where(RubricAxis.rubric_id == score.rubric_id)))
    scales = {a.axis_key: a for a in definitions}
    if any(not scales[k].scale_min <= value <= scales[k].scale_max for k, value in scores.items()):
        raise InvalidInputError("Điểm sửa nằm ngoài thang tiêu chí của phiên")
    current = {k: (r.final_score if r.final_score is not None else r.machine_score) for k, r in rows.items()}
    changes = {k: v for k, v in scores.items() if v != current[k]}
    reason = (reason or "").strip()
    if changes and not reason:
        raise InvalidInputError("Sửa điểm thì phải ghi lý do")

    trainee = db.get(User, session.trainee_id)
    item = db.scalar(select(ReviewItem).where(ReviewItem.session_id == session.id, ReviewItem.resolved_at.is_(None)))
    first_override = None
    for axis, new in changes.items():
        override = ScoreOverride(tenant_id=lead.tenant_id, session_id=session.id, axis_key=axis,
                                 old_score=current[axis], new_score=new, reason=reason, overridden_by=lead.id)
        db.add(override)
        db.flush()
        first_override = first_override or override
        rows[axis].final_score = new
    if changes:
        rubric = db.get(RubricVersion, score.rubric_id)
        final_grade = Grade(confidence=score.confidence, axes=[
            AxisGrade(axis_key=k, score=r.final_score if r.final_score is not None else r.machine_score,
                      evidence=[], not_assessed_reason=r.not_assessed_reason) for k, r in rows.items()])
        score.total_final = calculate_total(final_grade, {a.axis_key: a.weight for a in definitions},
                                            rubric.penalties, score.info_errors, definitions, rubric.total_scale)
        # Older scores can contain a historical deduction that was not stored as a rubric rule.
        if not any(p.get("rule", "").casefold().strip() == "nói sai thông tin dự án" for p in rubric.penalties):
            machine_grade = final_grade.model_copy(deep=True)
            for axis in machine_grade.axes:
                axis.score = rows[axis.axis_key].machine_score
            weights = {a.axis_key: a.weight for a in definitions}
            deduction = max(0, round(normalized_average(machine_grade, weights, definitions), 10) - score.total_machine)
            score.total_final = max(0, min(100, round(normalized_average(final_grade, weights, definitions) - deduction, 10)))
    finalize(db, lead, session.id, datetime.now(UTC))
    if feedback and feedback.strip():
        db.add(Feedback(tenant_id=lead.tenant_id, from_user=lead.id, to_user=trainee.id, session_id=session.id,
                        override_id=first_override.id if first_override else None, body=feedback.strip()))
    changed = ", ".join(f"{k} {current[k]} → {v}" for k, v in changes.items())
    detail = f"Phiên #{session.id} của {trainee.full_name}: " + (
        f"{changed}. Lý do: {reason}" if changes else f"giữ điểm {_effective(score)}")
    db.add(AuditEntry(
        tenant_id=lead.tenant_id, actor_id=lead.id, kind="appeal" if item and item.reason == "appeal" else "score",
        target_type="session", target_id=str(session.id), detail=detail,
        data={"changes": {k: [current[k], v] for k, v in changes.items()}, "total_final": score.total_final},
    ))
    notice_args = (lead.tenant_id, trainee.id)
    sender_id, reference_id = lead.id, str(session.id)
    action_url = f"/trainee/bao-cao?session={session.id}"
    db.commit()
    if changes:
        NotificationDispatcher.create_notification(db, *notice_args, "review", "Trưởng nhóm đã điều chỉnh điểm",
            f"Phiên #{reference_id}: {changed}. Lý do: {reason}", action_url, sender_id,
            "practice_session", reference_id)
    if feedback and feedback.strip():
        NotificationDispatcher.create_notification(db, *notice_args, "feedback", "Góp ý mới từ trưởng nhóm",
            feedback.strip(), "/trainee/gop-y", sender_id, "practice_session", reference_id)


# ---- Góp ý & chỉnh điểm ----

def feedback_overview(db: Session, lead: User, limit: int = 100) -> dict:
    tenant, since = lead.tenant_id, datetime.now(UTC) - timedelta(days=30)
    rows = db.execute(
        select(Feedback, User.full_name, ScoreOverride)
        .join(User, User.id == Feedback.to_user)
        .outerjoin(ScoreOverride, ScoreOverride.id == Feedback.override_id)
        .where(Feedback.tenant_id == tenant, Feedback.from_user == lead.id)
        .order_by(Feedback.created_at.desc(), Feedback.id.desc()).limit(limit)
    ).all()
    labels = override_labels(db, [o.id for _, _, o in rows if o])
    sent_30d = db.scalar(select(func.count()).select_from(Feedback).where(
        Feedback.tenant_id == tenant, Feedback.from_user == lead.id, Feedback.created_at >= since)) or 0
    unread = db.scalar(select(func.count()).select_from(Feedback).where(
        Feedback.tenant_id == tenant, Feedback.from_user == lead.id, Feedback.read_at.is_(None))) or 0
    overridden = db.scalar(select(func.count(func.distinct(ScoreOverride.session_id))).where(
        ScoreOverride.tenant_id == tenant, ScoreOverride.overridden_by == lead.id, ScoreOverride.created_at >= since)) or 0
    overrides = db.scalar(select(func.count()).select_from(ScoreOverride).where(
        ScoreOverride.tenant_id == tenant, ScoreOverride.overridden_by == lead.id, ScoreOverride.created_at >= since)) or 0
    reviewed = db.scalar(select(func.count()).select_from(SessionScore).where(
        SessionScore.tenant_id == tenant, SessionScore.finalized_by == lead.id, SessionScore.finalized_at >= since)) or 0
    return {
        "feedback_30d": sent_30d, "overrides_30d": overrides, "unread": unread, "reviewed_30d": reviewed,
        # Tỷ lệ phiên bạn chốt mà có sửa điểm — quá cao: máy chấm lệch; quá thấp: duyệt cho xong.
        "override_rate": round(100 * overridden / reviewed) if reviewed else None,
        "entries": [
            {"id": f.id, "to_id": f.to_user, "to_name": name, "session_id": f.session_id, "body": f.body,
             "created_at": f.created_at, "read_at": f.read_at,
             "override": None if o is None else {"axis_key": o.axis_key, "axis_label": labels.get(o.id, o.axis_key), "old_score": o.old_score,
                                                  "new_score": o.new_score, "reason": o.reason}}
            for f, name, o in rows
        ],
    }


def override_labels(db: Session, ids: list[int]) -> dict[int, str]:
    return dict(db.execute(select(ScoreOverride.id, RubricAxis.label)
        .join(SessionAxisScore, (SessionAxisScore.session_id == ScoreOverride.session_id) &
              (SessionAxisScore.axis_key == ScoreOverride.axis_key))
        .join(RubricAxis, (RubricAxis.rubric_id == SessionAxisScore.rubric_id) &
              (RubricAxis.axis_key == SessionAxisScore.axis_key))
        .where(ScoreOverride.id.in_(ids))).all())


def send_feedback(db: Session, lead: User, *, to_user: UUID, session_id: int | None, body: str) -> Feedback:
    trainee = require_member(db, lead, to_user)
    if session_id is not None and _team_session(db, lead, session_id).trainee_id != trainee.id:
        raise InvalidInputError("Phiên này không phải của người nhận góp ý")
    feedback = Feedback(tenant_id=lead.tenant_id, from_user=lead.id, to_user=trainee.id, session_id=session_id,
                        body=body.strip())
    db.add(feedback)
    db.flush()
    notice_args = (lead.tenant_id, trainee.id, "feedback", "Góp ý mới từ trưởng nhóm", feedback.body,
                   "/trainee/gop-y", lead.id, "feedback", str(feedback.id))
    db.commit()
    NotificationDispatcher.create_notification(db, *notice_args)
    return feedback


# ---- Giao bài luyện ----

def _lead_team_ids(db: Session, lead: User) -> list[UUID]:
    return list(db.scalars(select(Team.id).where(Team.tenant_id == lead.tenant_id, Team.lead_id == lead.id)))


# ---- Dự án của nhóm (CRUD) ----

def lead_project_summary(db: Session, lead: User, project_id: str) -> dict:
    project = require_project(db, lead, project_id)
    return {"id": project.id, "name": project.name, "status": project.status, "created_at": project.created_at}


def _resolve_team(db: Session, lead: User, team_id: UUID | None) -> UUID:
    """Nhóm sẽ được gán dự án mới: `team_id` do lead chỉ rõ, hoặc tự chọn khi chỉ có đúng 1 nhóm."""
    teams = _lead_team_ids(db, lead)
    if team_id is not None:
        if team_id not in teams:
            raise InvalidInputError("Nhóm này không do bạn phụ trách")
        return team_id
    if not teams:
        raise InvalidInputError("Bạn chưa phụ trách nhóm nào — liên hệ quản trị công ty để được gán nhóm")
    if len(teams) > 1:
        raise InvalidInputError("Bạn đang phụ trách nhiều nhóm — chọn nhóm sẽ dùng dự án này")
    return teams[0]


def lead_create_project(db: Session, lead: User, *, id: str, name: str, status: str,
                         team_id: UUID | None) -> dict:
    team = _resolve_team(db, lead, team_id)
    if db.get(Project, (lead.tenant_id, id)) is not None:
        raise ConflictError("Mã dự án đã tồn tại")
    project = Project(tenant_id=lead.tenant_id, id=id, name=name, status=status)
    db.add(project)
    db.add(TeamProject(tenant_id=lead.tenant_id, team_id=team, project_id=id))
    db.add(AuditEntry(tenant_id=lead.tenant_id, actor_id=lead.id, kind="doc", target_type="project",
                       target_id=id, detail=f"Lead tạo dự án {name} ({id})", data={"status": status, "team_id": str(team)}))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Mã dự án đã tồn tại") from exc
    return lead_project_summary(db, lead, id)


def lead_update_project(db: Session, lead: User, project_id: str, **changes: Any) -> dict:
    project = require_project(db, lead, project_id)
    diff: dict[str, list] = {}
    for field, value in changes.items():
        if value is None:
            continue
        old = getattr(project, field)
        if old != value:
            diff[field] = [old, value]
            setattr(project, field, value)
    if diff:
        db.add(AuditEntry(tenant_id=lead.tenant_id, actor_id=lead.id, kind="doc", target_type="project",
                           target_id=project.id, detail=f"Lead sửa dự án {project.name}: {', '.join(diff)}", data=diff))
        db.commit()
    return lead_project_summary(db, lead, project_id)


def lead_delete_project(db: Session, lead: User, project_id: str) -> str:
    """Smart Hybrid Delete: xoá hẳn nếu dự án chưa có dữ liệu tham chiếu (tài liệu, kịch bản,
    chân dung khách — ràng buộc khoá ngoại tự phát hiện); còn dữ liệu thì chuyển trạng thái
    Đã đóng thay vì chặn thao tác, để không mất bài luyện/điểm số/tài liệu đã có."""
    project = require_project(db, lead, project_id)
    name, pid = project.name, project.id
    try:
        with db.begin_nested():
            db.delete(project)
            db.flush()
    except IntegrityError:
        project = db.get(Project, (lead.tenant_id, pid))
        project.status = "closed"
        db.add(AuditEntry(tenant_id=lead.tenant_id, actor_id=lead.id, kind="doc", target_type="project",
                           target_id=pid, detail=f"Dự án {name} ({pid}) còn dữ liệu — chuyển sang Đã đóng thay vì xoá"))
        db.commit()
        return "closed"
    db.add(AuditEntry(tenant_id=lead.tenant_id, actor_id=lead.id, kind="doc", target_type="project",
                       target_id=pid, detail=f"Lead xoá hẳn dự án {name} ({pid}) — chưa có dữ liệu liên quan"))
    db.commit()
    return "deleted"


def live_scenarios(db: Session, lead: User) -> list[dict]:
    """Kịch bản sale luyện được: có bản đã duyệt, chưa lưu trữ, dùng chung hoặc của nhóm mình."""
    teams = _lead_team_ids(db, lead)
    rows = db.execute(
        select(Scenario, Project.name)
        .join(Project, (Project.tenant_id == Scenario.tenant_id) & (Project.id == Scenario.project_id))
        .join(ScenarioVersion, (ScenarioVersion.id == Scenario.live_version_id)
              & (ScenarioVersion.tenant_id == Scenario.tenant_id))
        .where(Scenario.tenant_id == lead.tenant_id, Scenario.live_version_id.is_not(None),
               ScenarioVersion.status == "approved",
               Scenario.archived_at.is_(None), Project.status != "closed",
               Scenario.project_id.in_(accessible_project_ids(db, lead)),
               Scenario.team_id.is_(None) | Scenario.team_id.in_(teams))
        .order_by(Project.name, Scenario.name)
    ).all()
    return [{"id": s.id, "name": s.name, "version_id": s.live_version_id, "project_id": s.project_id, "project_name": p} for s, p in rows]


def _assignment_rows(db: Session, lead: User, *, ids: list[UUID] | None = None) -> list[dict]:
    members = member_ids(db, lead)
    today = datetime.now(UTC).date()
    since = datetime.now(UTC) - timedelta(days=7)
    done = (select(PracticeSession.assignment_id, func.count().label("n"))
            .where(PracticeSession.tenant_id == lead.tenant_id, PracticeSession.assignment_id.is_not(None),
                   PracticeSession.status == "completed")
            .group_by(PracticeSession.assignment_id).subquery())
    query = (
        select(Assignment, User.full_name, Scenario.name, Project.name, func.coalesce(done.c.n, 0))
        .join(User, User.id == Assignment.trainee_id)
        .join(Scenario, Scenario.id == Assignment.scenario_id)
        .join(Project, (Project.tenant_id == Scenario.tenant_id) & (Project.id == Scenario.project_id))
        .outerjoin(done, done.c.assignment_id == Assignment.id)
        .where(Assignment.tenant_id == lead.tenant_id, Assignment.trainee_id.in_(members),
               Assignment.closed_at.is_(None) | (Assignment.closed_at >= since),
               Scenario.project_id.in_(accessible_project_ids(db, lead)))
        .order_by(Assignment.closed_at.is_not(None), Assignment.due_on, User.full_name)
    )
    if ids is not None:
        query = query.where(Assignment.id.in_(ids))
    return [
        {"id": a.id, "trainee_id": a.trainee_id, "trainee_name": name, "scenario_id": a.scenario_id,
         "scenario_version_id": a.scenario_version_id, "scenario_name": scenario, "project_name": project, "reason": a.reason, "target_sessions": a.target_sessions,
         "done_sessions": n, "due_on": a.due_on, "created_at": a.created_at, "closed_at": a.closed_at,
         "overdue": a.closed_at is None and n < a.target_sessions and a.due_on < today}
        for a, name, scenario, project, n in db.execute(query).all()
    ]


def assignments_overview(db: Session, lead: User) -> dict:
    return {"scenarios": live_scenarios(db, lead), "assignments": _assignment_rows(db, lead)}


def create_assignments(db: Session, lead: User, *, trainee_ids: list[UUID], scenario_id: UUID, reason: str,
                       target_sessions: int, due_on) -> int:
    if due_on < datetime.now(UTC).date():
        raise InvalidInputError("Hạn hoàn thành phải từ hôm nay trở đi")
    if scenario_id not in {s["id"] for s in live_scenarios(db, lead)}:
        raise InvalidInputError("Kịch bản này chưa được duyệt hoặc không dùng cho nhóm của bạn")
    trainees = [require_member(db, lead, uid) for uid in dict.fromkeys(trainee_ids)]
    if any(not t.is_active for t in trainees):
        raise InvalidInputError("Không giao bài cho tài khoản đã bị khoá")
    scenario = db.get(Scenario, scenario_id)
    version = db.get(ScenarioVersion, scenario.live_version_id)
    if not version or version.status != "approved":
        raise InvalidInputError("Phiên bản kịch bản chưa được duyệt")
    for trainee in trainees:
        require_project(db, trainee, scenario.project_id)
        if scenario.team_id and scenario.team_id != trainee.team_id:
            raise InvalidInputError("Kịch bản không dành cho nhóm của sale này")
    assignments = [Assignment(tenant_id=lead.tenant_id, trainee_id=t.id, scenario_id=scenario_id,
                             scenario_version_id=version.id, assigned_by=lead.id, reason=reason.strip(),
                             target_sessions=target_sessions, due_on=due_on) for t in trainees]
    db.add_all(assignments)
    db.flush()
    notices = [(lead.tenant_id, a.trainee_id, "assignment", "Bài luyện mới từ trưởng nhóm",
                f"{scenario.name}: {target_sessions} phiên, hạn {due_on:%d/%m/%Y}. {reason.strip()}",
                "/trainee/kich-ban", lead.id, "assignment", str(a.id)) for a in assignments]
    db.commit()
    for notice in notices:
        NotificationDispatcher.create_notification(db, *notice)
    return len(trainees)


def _team_assignment(db: Session, lead: User, assignment_id: UUID) -> dict:
    rows = _assignment_rows(db, lead, ids=[assignment_id])
    if not rows:
        raise NotFoundError("Không tìm thấy bài luyện này trong nhóm của bạn")
    return rows[0]


def close_assignment(db: Session, lead: User, assignment_id: UUID) -> None:
    _team_assignment(db, lead, assignment_id)
    assignment = db.get(Assignment, assignment_id)
    if assignment.closed_at is None:
        assignment.closed_at = datetime.now(UTC)
        db.commit()


def remind_assignment(db: Session, lead: User, assignment_id: UUID) -> None:
    """Keep the existing feedback record and deliver a personal assignment reminder."""
    row = _team_assignment(db, lead, assignment_id)
    if row["closed_at"] is not None:
        raise InvalidInputError("Bài luyện này đã đóng")
    left = max(0, row["target_sessions"] - row["done_sessions"])
    body = (f"Nhắc bài luyện «{row['scenario_name']}» ({row['project_name']}): còn {left}/{row['target_sessions']} "
            f"phiên, hạn {row['due_on']:%d/%m/%Y}. Lý do giao: {row['reason']}")
    db.add(Feedback(tenant_id=lead.tenant_id, from_user=lead.id, to_user=row["trainee_id"], body=body))
    notice_args = (lead.tenant_id, row["trainee_id"], "assignment", "Nhắc hoàn thành bài luyện", body,
                   "/trainee/kich-ban", lead.id, "assignment", str(assignment_id))
    db.commit()
    NotificationDispatcher.create_notification(db, *notice_args)


# ---- Chứng nhận dự án ----

CERT_SESSIONS = 3  # số phiên gần nhất của dự án được xét


def _criteria(db: Session, lead: User, user_ids: list[UUID], project_ids: list[str]) -> dict[tuple[UUID, str], dict]:
    """Tiêu chí chứng nhận cho từng (sale, dự án) — tính từ phiên, điểm và tài liệu đã đọc."""
    tenant, mark = lead.tenant_id, pass_mark(db, lead.tenant_id)
    rubric = active_rubric(db, tenant)
    sessions: dict[tuple[UUID, str], list[tuple[int, int, bool]]] = {}
    for trainee_id, project_id, total, info_errors, reviewer in db.execute(
        select(PracticeSession.trainee_id, Scenario.project_id,
               func.coalesce(SessionScore.total_final, SessionScore.total_machine),
               SessionScore.info_errors, SessionScore.finalized_by)
        .join(SessionScore, SessionScore.session_id == PracticeSession.id)
        .join(ScenarioVersion, ScenarioVersion.id == PracticeSession.scenario_version_id)
        .join(Scenario, Scenario.id == ScenarioVersion.scenario_id)
        .where(PracticeSession.tenant_id == tenant, PracticeSession.trainee_id.in_(user_ids),
               SessionScore.rubric_id == (rubric.id if rubric else None),
               Scenario.project_id.in_(project_ids))
        .order_by(PracticeSession.started_at.desc())
    ):
        rows = sessions.setdefault((trainee_id, project_id), [])
        if len(rows) < CERT_SESSIONS:
            rows.append((total, info_errors, reviewer is not None))
    required: dict[str, set[str]] = {}
    for project_id, doc_id in db.execute(select(Document.project_id, Document.id).where(
            Document.tenant_id == tenant, Document.project_id.in_(project_ids), Document.must_read,
            # Chỉ tài liệu còn hiệu lực — bản hết hạn sale không còn thấy để đọc.
            Document.index_status == "ready", Document.effective_from <= datetime.now(UTC).date(), Document.effective_to >= datetime.now(UTC).date())):
        required.setdefault(project_id, set()).add(doc_id)
    read: dict[tuple[UUID, str], set[str]] = {}
    for user_id, project_id, doc_id in db.execute(select(DocumentRead.user_id, DocumentRead.project_id,
                                                         DocumentRead.document_id).join(Document,
            (Document.tenant_id == DocumentRead.tenant_id) & (Document.project_id == DocumentRead.project_id)
            & (Document.id == DocumentRead.document_id) & (Document.version == DocumentRead.read_version)).where(
            DocumentRead.tenant_id == tenant, DocumentRead.user_id.in_(user_ids))):
        read.setdefault((user_id, project_id), set()).add(doc_id)

    out = {}
    for uid in user_ids:
        for pid in project_ids:
            rows = sessions.get((uid, pid), [])
            avg = round(sum(t for t, _, _ in rows) / len(rows), 10) if rows else None
            need, done = required.get(pid, set()), read.get((uid, pid), set()) & required.get(pid, set())
            c = {
                "sessions_counted": len(rows), "avg_score": avg,
                "score_ok": len(rows) == CERT_SESSIONS and avg is not None and avg >= mark,
                "no_info_errors": bool(rows) and all(e == 0 for _, e, _ in rows),
                "reviewed": any(r for _, _, r in rows),
                "docs_read": len(done), "docs_required": len(need), "docs_ok": done == need,
            }
            c["eligible"] = c["score_ok"] and c["no_info_errors"] and c["reviewed"] and c["docs_ok"]
            out[(uid, pid)] = c
    return out


def _selling_projects(db: Session, tenant: str, actor: User | None = None) -> list[tuple[str, str]]:
    return [tuple(r) for r in db.execute(select(Project.id, Project.name).where(
        Project.tenant_id == tenant, Project.status == "selling",
        True if actor is None else Project.id.in_(accessible_project_ids(db, actor))).order_by(Project.name))]


def certification_overview(db: Session, lead: User) -> dict:
    tenant = lead.tenant_id
    members = team_members(db, lead)
    projects = _selling_projects(db, tenant, lead)
    ids, pids = [u.id for u, _ in members], [p for p, _ in projects]
    criteria = _criteria(db, lead, ids, pids)
    certs = {(c.user_id, c.project_id): c for c in db.scalars(select(Certification).where(
        Certification.tenant_id == tenant, Certification.user_id.in_(ids), Certification.project_id.in_(accessible_project_ids(db, lead)), Certification.revoked_at.is_(None)))}
    granters = _user_names(db, tenant, {c.certified_by for c in certs.values()})
    now = datetime.now(UTC)
    return {
        "pass_mark": pass_mark(db, tenant), "sessions_required": CERT_SESSIONS,
        "projects": [{"id": p, "name": n} for p, n in projects],
        "members": [
            {"id": u.id, "full_name": u.full_name, "months": _months(u.hired_on, now), "is_active": u.is_active,
             "projects": [
                 {"project_id": pid, "certified": (u.id, pid) in certs,
                  "certified_at": certs[(u.id, pid)].certified_at if (u.id, pid) in certs else None,
                  "certified_by_name": granters.get(certs[(u.id, pid)].certified_by) if (u.id, pid) in certs else None,
                  **criteria[(u.id, pid)]}
                 for pid in pids
             ]}
            for u, _ in members
        ],
    }


def _user_names(db: Session, tenant: str, ids: set[UUID | None]) -> dict[UUID, str]:
    ids.discard(None)
    if not ids:
        return {}
    return dict(db.execute(select(User.id, User.full_name).where(User.tenant_id == tenant, User.id.in_(ids))).all())


CRITERIA_TEXT = {
    "score_ok": f"chưa đủ {CERT_SESSIONS} phiên đạt ngưỡng", "no_info_errors": "còn lỗi thông tin",
    "reviewed": "chưa có phiên qua tay người duyệt", "docs_ok": "chưa đọc đủ tài liệu bắt buộc",
}


def grant_certification(db: Session, lead: User, user_id: UUID, project_id: str) -> None:
    trainee = require_member(db, lead, user_id)
    if project_id not in {p for p, _ in _selling_projects(db, lead.tenant_id, lead)}:
        raise InvalidInputError("Chỉ cấp chứng nhận cho dự án đang mở bán")
    require_project(db, trainee, project_id)
    c = _criteria(db, lead, [trainee.id], [project_id])[(trainee.id, project_id)]
    missing = [text for key, text in CRITERIA_TEXT.items() if not c[key]]
    if missing:
        raise InvalidInputError("Chưa đủ điều kiện: " + ", ".join(missing))
    cert = db.get(Certification, (trainee.id, project_id))
    now = datetime.now(UTC)
    if cert is None:
        db.add(Certification(tenant_id=lead.tenant_id, user_id=trainee.id, project_id=project_id,
                             certified_at=now, certified_by=lead.id))
    elif cert.revoked_at is not None:
        cert.revoked_at, cert.certified_at, cert.certified_by = None, now, lead.id
    else:
        return
    db.add(AuditEntry(tenant_id=lead.tenant_id, actor_id=lead.id, kind="user", target_type="certification",
                      target_id=f"{trainee.id}/{project_id}",
                      detail=f"Cấp chứng nhận dự án {project_id} cho {trainee.full_name}", data=c))
    db.commit()


def revoke_certification(db: Session, lead: User, user_id: UUID, project_id: str) -> None:
    trainee = require_member(db, lead, user_id)
    require_project(db, lead, project_id)
    cert = db.get(Certification, (trainee.id, project_id))
    if cert is None or cert.revoked_at is not None:
        raise NotFoundError("Người này chưa có chứng nhận dự án đó")
    cert.revoked_at = datetime.now(UTC)
    db.add(AuditEntry(tenant_id=lead.tenant_id, actor_id=lead.id, kind="user", target_type="certification",
                      target_id=f"{trainee.id}/{project_id}",
                      detail=f"Thu hồi chứng nhận dự án {project_id} của {trainee.full_name}"))
    db.commit()


# ---- Quản lý kịch bản của nhóm ----

def _team_names(db: Session, lead: User) -> dict[UUID, str]:
    return dict(db.execute(select(Team.id, Team.name).where(Team.tenant_id == lead.tenant_id, Team.lead_id == lead.id)
                           .order_by(Team.name)).all())


def _can_edit(scenario: Scenario, lead: User, teams: dict[UUID, str]) -> bool:
    """Kịch bản của nhóm mình sửa được; kịch bản dùng chung chỉ người tạo mới sửa."""
    return scenario.team_id in teams if scenario.team_id else scenario.created_by == lead.id


def scenarios_overview(db: Session, lead: User) -> dict:
    """Kịch bản dùng chung và của nhóm mình (kể cả đã lưu trữ), kèm phiên bản và số phiên của nhóm."""
    teams = _team_names(db, lead)
    members = member_ids(db, lead)
    rows = db.execute(
        select(Scenario, Project.name, User.full_name)
        .join(Project, (Project.tenant_id == Scenario.tenant_id) & (Project.id == Scenario.project_id))
        .join(User, User.id == Scenario.created_by)
        .where(Scenario.tenant_id == lead.tenant_id, Scenario.team_id.is_(None) | Scenario.team_id.in_(teams))
        .order_by(Scenario.archived_at.is_not(None), Project.name, Scenario.name)
    ).all()
    ids = [s.id for s, *_ in rows]
    versions: dict[UUID, list[ScenarioVersion]] = {}
    for v in db.scalars(select(ScenarioVersion).where(ScenarioVersion.scenario_id.in_(ids))
                        .order_by(ScenarioVersion.version)):
        versions.setdefault(v.scenario_id, []).append(v)
    sessions = dict(db.execute(
        select(ScenarioVersion.scenario_id, func.count())
        .join(PracticeSession, PracticeSession.scenario_version_id == ScenarioVersion.id)
        .where(ScenarioVersion.scenario_id.in_(ids), PracticeSession.trainee_id.in_(members))
        .group_by(ScenarioVersion.scenario_id)
    ).all())
    open_assignments = dict(db.execute(
        select(Assignment.scenario_id, func.count())
        .where(Assignment.scenario_id.in_(ids), Assignment.closed_at.is_(None))  # mọi nhóm: chặn lưu trữ
        .group_by(Assignment.scenario_id)
    ).all())
    briefing = project_briefing(db, lead, teams)
    out = []
    for s, project, creator in rows:
        vs = versions.get(s.id, [])
        live = next((v for v in vs if v.id == s.live_version_id), None)
        latest = vs[-1] if vs else None
        # Kịch bản nhóm chỉ xét nhóm đó; kịch bản dùng chung xét mọi nhóm bạn phụ trách cùng dự án
        on = {resolve_briefing(s.briefing_mode, b["enabled"])[0] for b in briefing
              if b["project_id"] == s.project_id and (s.team_id is None or b["team_id"] == s.team_id)}
        on = on or {resolve_briefing(s.briefing_mode, None)[0]}
        out.append({
            "id": s.id, "name": s.name, "project_id": s.project_id, "project_name": project,
            "team_id": s.team_id, "team_name": teams.get(s.team_id) if s.team_id else None,
            "live_version": live.version if live else None,
            "latest_version": latest.version if latest else None,
            "latest_status": latest.status if latest else None,
            "versions": len(vs), "team_sessions": sessions.get(s.id, 0),
            "open_assignments": open_assignments.get(s.id, 0),
            "created_by_name": creator, "created_at": s.created_at, "archived_at": s.archived_at,
            "editable": _can_edit(s, lead, teams),
            "briefing_mode": s.briefing_mode, "briefing_on": on.pop() if len(on) == 1 else None,
            "has_claims": bool(live and live.artifact and live.artifact.get("claims")),
        })
    return {"teams": [{"id": k, "name": v} for k, v in teams.items()], "scenarios": out,
            "project_briefing": briefing}


def project_briefing(db: Session, lead: User, teams: dict[UUID, str] | None = None) -> list[dict]:
    """Công tắc tài liệu hỗ trợ theo dự án của từng nhóm bạn phụ trách (dự án chưa đóng)."""
    teams = teams if teams is not None else _team_names(db, lead)
    rows = db.execute(
        select(TeamProject.team_id, TeamProject.project_id, TeamProject.briefing_enabled, Project.name)
        .join(Project, (Project.tenant_id == TeamProject.tenant_id) & (Project.id == TeamProject.project_id))
        .where(TeamProject.tenant_id == lead.tenant_id, TeamProject.team_id.in_(teams), Project.status != "closed")
        .order_by(Project.name)
    ).all()
    return [{"team_id": t, "team_name": teams[t], "project_id": p, "project_name": name, "enabled": enabled}
            for t, p, enabled, name in rows]


BRIEFING_LABEL = {"inherit": "theo dự án", "on": "bật", "off": "tắt"}


def set_project_briefing(db: Session, lead: User, *, team_id: UUID, project_id: str, enabled: bool) -> None:
    """Bật/tắt tài liệu hỗ trợ mặc định của dự án cho riêng nhóm của lead — nhóm khác cùng dự án không đổi."""
    teams = _team_names(db, lead)
    row = db.get(TeamProject, (lead.tenant_id, team_id, project_id)) if team_id in teams else None
    if row is None:
        raise NotFoundError("Không tìm thấy dự án này trong nhóm bạn phụ trách")
    if row.briefing_enabled == enabled:
        return
    row.briefing_enabled = enabled
    db.add(AuditEntry(tenant_id=lead.tenant_id, actor_id=lead.id, kind="scenario", target_type="team_project",
                      target_id=f"{team_id}:{project_id}",
                      detail=f"Tài liệu hỗ trợ dự án {project_id} ({teams[team_id]}): {'bật' if enabled else 'tắt'}"))
    db.commit()


def _editable_scenario(db: Session, lead: User, scenario_id: UUID) -> tuple[Scenario, dict[UUID, str]]:
    teams = _team_names(db, lead)
    scenario = db.scalar(select(Scenario).where(Scenario.tenant_id == lead.tenant_id, Scenario.id == scenario_id))
    if scenario is None or (scenario.team_id is not None and scenario.team_id not in teams):
        raise NotFoundError("Không tìm thấy kịch bản này trong nhóm của bạn")
    if not _can_edit(scenario, lead, teams):
        raise PermissionDeniedError("Kịch bản dùng chung chỉ người tạo hoặc quản trị viên được sửa")
    return scenario, teams


_UNSET = object()


def update_scenario(db: Session, lead: User, scenario_id: UUID, *, name: str | None = None,
                    team_id: UUID | None | object = _UNSET, briefing_mode: str | None = None) -> None:
    scenario, teams = _editable_scenario(db, lead, scenario_id)
    changes = []
    if briefing_mode is not None and briefing_mode != scenario.briefing_mode:
        if briefing_mode not in BRIEFING_LABEL:
            raise InvalidInputError("Tài liệu hỗ trợ chỉ nhận theo dự án, bật hoặc tắt")
        changes.append(f"tài liệu hỗ trợ {BRIEFING_LABEL[scenario.briefing_mode]} → {BRIEFING_LABEL[briefing_mode]}")
        scenario.briefing_mode = briefing_mode
    if name is not None and name.strip() != scenario.name:
        if not name.strip():
            raise InvalidInputError("Tên kịch bản không được để trống")
        changes.append(f"đổi tên «{scenario.name}» → «{name.strip()}»")
        scenario.name = name.strip()
    if team_id is not _UNSET and team_id != scenario.team_id:
        if team_id is not None and team_id not in teams:
            raise InvalidInputError("Chỉ chuyển kịch bản về nhóm bạn phụ trách")
        changes.append(f"phạm vi → {teams[team_id] if team_id else 'dùng chung'}")
        scenario.team_id = team_id
    if changes:
        db.add(AuditEntry(tenant_id=lead.tenant_id, actor_id=lead.id, kind="scenario", target_type="scenario",
                          target_id=str(scenario.id), detail=f"Kịch bản {scenario.name}: " + ", ".join(changes)))
        db.commit()


def archive_scenario(db: Session, lead: User, scenario_id: UUID, *, archived: bool) -> None:
    """Lưu trữ để sale không luyện/được giao nữa; còn bài đang mở thì phải đóng trước."""
    scenario, _ = _editable_scenario(db, lead, scenario_id)
    if (scenario.archived_at is not None) == archived:
        return
    if archived and db.scalar(select(func.count()).select_from(Assignment).where(
            Assignment.tenant_id == lead.tenant_id, Assignment.scenario_id == scenario.id,
            Assignment.closed_at.is_(None))):
        raise InvalidInputError("Còn bài luyện đang mở dùng kịch bản này — đóng bài trước khi lưu trữ")
    scenario.archived_at = datetime.now(UTC) if archived else None
    db.add(AuditEntry(tenant_id=lead.tenant_id, actor_id=lead.id, kind="scenario", target_type="scenario",
                      target_id=str(scenario.id),
                      detail=f"{'Lưu trữ' if archived else 'Khôi phục'} kịch bản {scenario.name}"))
    db.commit()


# ---- Duyệt nhân sự sale chưa có nhóm ----

def candidates_overview(db: Session, lead: User) -> dict:
    """Sale đang hoạt động chưa thuộc nhóm nào (admin cấp tài khoản chưa gán nhóm) — lead nhận về nhóm mình."""
    rows = db.scalars(
        select(User).where(User.tenant_id == lead.tenant_id, User.role == "trainee", User.team_id.is_(None),
                           User.is_active).order_by(User.created_at.desc())
    ).all()
    return {
        "teams": [{"id": k, "name": v} for k, v in _team_names(db, lead).items()],
        "candidates": [{"id": u.id, "full_name": u.full_name, "email": u.email, "created_at": u.created_at,
                        "last_login_at": u.last_login_at, "hired_on": u.hired_on} for u in rows],
    }


def approve_candidate(db: Session, lead: User, user_id: UUID, *, team_id: UUID, hired_on=None) -> None:
    teams = _team_names(db, lead)
    if team_id not in teams:
        raise InvalidInputError("Chỉ nhận sale vào nhóm bạn phụ trách")
    user = db.scalar(select(User).where(User.tenant_id == lead.tenant_id, User.id == user_id, User.role == "trainee",
                                        User.team_id.is_(None), User.is_active).with_for_update())
    if user is None:
        raise NotFoundError("Người này không còn trong danh sách chờ duyệt")
    if hired_on is not None and hired_on > datetime.now(UTC).date():
        raise InvalidInputError("Ngày vào làm không được ở tương lai")
    user.team_id = team_id
    if hired_on is not None:
        user.hired_on = hired_on
    db.add(AuditEntry(tenant_id=lead.tenant_id, actor_id=lead.id, kind="user", target_type="user",
                      target_id=str(user.id), detail=f"Nhận {user.full_name} vào {teams[team_id]}"))
    db.commit()
