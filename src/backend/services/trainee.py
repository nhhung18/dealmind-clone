"""Dữ liệu cho màn sale tập sự (trainee). Mỗi hàm chỉ đọc/ghi dữ liệu của chính người đăng nhập."""

from datetime import UTC, date, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from backend.db.models import (
    Assignment,
    AuditEntry,
    Certification,
    CustomerPersona,
    DocChunk,
    Document,
    DocumentRead,
    Feedback,
    LessonCompletion,
    PracticeSession,
    Project,
    ReviewItem,
    RubricAxis,
    RubricVersion,
    Scenario,
    ScenarioVersion,
    ScoreOverride,
    SessionAxisScore,
    SessionScore,
    SessionTurn,
    StageLesson,
    Team,
    TeamProject,
    TenantSettings,
    TrainingStage,
    User,
)
from backend.services import admin, lead
from backend.services.auth import AuthError
from backend.services.notifications import NotificationDispatcher
from backend.services.tenancy import accessible_project_ids, require_project, resolve_briefing
from scenario.personas import BEHAVIOR_STYLES, BUYING_INTENTS, PRIMARY_OBJECTIONS


class NotFoundError(AuthError):
    status = 404


class InvalidInputError(AuthError):
    status = 422


class ConflictError(AuthError):
    status = 409


def mentor(db: Session, me: User) -> dict | None:
    """Trưởng nhóm đang kèm mình (None khi chưa gán nhóm hoặc nhóm chưa có trưởng nhóm)."""
    if me.team_id is None:
        return None
    team = db.scalar(select(Team).where(Team.id == me.team_id, Team.tenant_id == me.tenant_id))
    lead = db.get(User, team.lead_id) if team and team.lead_id else None
    return {"team_name": team.name if team else None, "lead_name": lead.full_name if lead else None}


# ---- Góp ý của trưởng nhóm ----

def feedback_inbox(db: Session, me: User, limit: int = 100) -> dict:
    rows = db.execute(
        select(Feedback, User.full_name, ScoreOverride)
        .join(User, User.id == Feedback.from_user)
        .outerjoin(ScoreOverride, ScoreOverride.id == Feedback.override_id)
        .where(Feedback.tenant_id == me.tenant_id, Feedback.to_user == me.id)
        .order_by(Feedback.created_at.desc(), Feedback.id.desc()).limit(limit)
    ).all()
    labels = lead.override_labels(db, [o.id for _, _, o in rows if o])
    unread = db.scalar(select(func.count()).select_from(Feedback).where(
        Feedback.tenant_id == me.tenant_id, Feedback.to_user == me.id, Feedback.read_at.is_(None))) or 0
    return {
        "mentor": mentor(db, me), "unread": unread,
        "entries": [
            {"id": f.id, "from_name": name, "session_id": f.session_id, "body": f.body,
             "created_at": f.created_at, "read_at": f.read_at,
             "override": None if o is None else {"axis_key": o.axis_key, "axis_label": labels.get(o.id, o.axis_key), "old_score": o.old_score,
                                                  "new_score": o.new_score, "reason": o.reason}}
            for f, name, o in rows
        ],
    }


def mark_feedback_read(db: Session, me: User, feedback_id: int | None = None) -> int:
    """Đánh dấu một góp ý (hoặc tất cả khi `feedback_id` None) là đã đọc; trả số dòng đổi."""
    query = update(Feedback).where(Feedback.tenant_id == me.tenant_id, Feedback.to_user == me.id,
                                   Feedback.read_at.is_(None))
    if feedback_id is not None:
        own = db.scalar(select(Feedback.id).where(Feedback.id == feedback_id, Feedback.to_user == me.id,
                                                  Feedback.tenant_id == me.tenant_id))
        if own is None:
            raise NotFoundError("Không tìm thấy góp ý này")
        query = query.where(Feedback.id == feedback_id)
    changed = db.execute(query.values(read_at=datetime.now(UTC))).rowcount
    db.commit()
    return changed


# ---- Tài liệu sản phẩm ----

def _current_documents(me: User, db: Session):
    """Tài liệu đã lập chỉ mục, còn hiệu lực, của dự án chưa đóng."""
    today = datetime.now(UTC).date()
    return (
        select(Document, Project.name)
        .join(Project, (Project.tenant_id == Document.tenant_id) & (Project.id == Document.project_id))
        .where(Document.tenant_id == me.tenant_id, Project.status != "closed", Document.index_status == "ready",
               Document.effective_from <= today, Document.effective_to >= today,
               Document.project_id.in_(accessible_project_ids(db, me)))
    )


def documents(db: Session, me: User) -> dict:
    reads = dict(db.execute(select(
        func.concat(DocumentRead.project_id, "/", DocumentRead.document_id, "/", DocumentRead.read_version), DocumentRead.read_at
    ).where(DocumentRead.tenant_id == me.tenant_id, DocumentRead.user_id == me.id)).all())
    rows = db.execute(_current_documents(me, db).order_by(Project.name, Document.must_read.desc(), Document.title)).all()
    products = _products(db, me, {d.project_id for d, _ in rows})
    since = datetime.now(UTC) - timedelta(days=30)
    errors = db.scalar(
        select(func.coalesce(func.sum(SessionScore.info_errors), 0))
        .join(PracticeSession, PracticeSession.id == SessionScore.session_id)
        .where(PracticeSession.tenant_id == me.tenant_id, PracticeSession.trainee_id == me.id,
               PracticeSession.started_at >= since)
    )
    return {
        "info_errors_30d": int(errors or 0),
        "documents": [
            {"project_id": d.project_id, "project_name": project, "id": d.id, "title": d.title, "version": d.version,
             "kind": d.kind, "must_read": d.must_read, "read_minutes": d.read_minutes, "summary": d.summary,
             "effective_from": d.effective_from, "effective_to": d.effective_to,
             "read_at": reads.get(f"{d.project_id}/{d.id}/{d.version}"), "product_type": products[d.project_id]}
            for d, project in rows
        ],
    }


def _products(db: Session, me: User, project_ids: set[str]) -> dict[str, str]:
    """Loại sản phẩm của các dự án (để tên loại tài liệu đúng: bảng hàng căn hộ hay bảng giá xe)."""
    projects = db.scalars(select(Project).where(Project.tenant_id == me.tenant_id, Project.id.in_(project_ids))).all()
    return {pid: p["type"] for pid, p in admin.project_products(db, me.tenant_id, list(projects)).items()}


def _readable(db: Session, me: User, project_id: str, document_id: str) -> tuple[Document, str]:
    row = db.execute(_current_documents(me, db).where(Document.project_id == project_id,
                                                  Document.id == document_id)).first()
    if row is None:
        raise NotFoundError("Không tìm thấy tài liệu này")
    return row[0], row[1]


def _rebuild_text(chunks: list[str]) -> str:
    """Ghép các đoạn đã lập chỉ mục thành văn bản đọc được: mỗi đoạn mang lại tiêu đề cha
    (và dòng tiêu đề bảng) nên bỏ các dòng đó khi đã in trước đó."""
    out: list[str] = []
    seen_headings: set[str] = set()
    last_table_header = None
    for chunk in chunks:
        lines = chunk.splitlines()
        while lines and lines[0].startswith("#"):
            heading = lines.pop(0)
            if heading not in seen_headings:
                seen_headings.add(heading)
                out.extend(["", heading])
                last_table_header = None
        if lines and lines[0].startswith("|") and len(lines) == 2 and lines[1].startswith("|"):
            header, row = lines
            if header != last_table_header:
                out.append(header)
                last_table_header = header
            out.append(row)
            continue
        last_table_header = None
        out.extend(lines)
    return "\n".join(out).strip()


def document_detail(db: Session, me: User, project_id: str, document_id: str) -> dict:
    doc, project = _readable(db, me, project_id, document_id)
    chunks = db.scalars(select(DocChunk.content).where(
        DocChunk.tenant_id == me.tenant_id, DocChunk.project_id == project_id, DocChunk.document_id == document_id
    ).order_by(DocChunk.chunk_index)).all()
    read = db.get(DocumentRead, (me.id, project_id, document_id))
    return {
        "project_id": doc.project_id, "project_name": project, "id": doc.id, "title": doc.title,
        "version": doc.version, "kind": doc.kind, "must_read": doc.must_read, "read_minutes": doc.read_minutes,
        "summary": doc.summary, "effective_from": doc.effective_from, "effective_to": doc.effective_to,
        "read_at": read.read_at if read and read.read_version == doc.version else None, "content": _rebuild_text(list(chunks)),
        "product_type": _products(db, me, {doc.project_id})[doc.project_id],
    }


def mark_document_read(db: Session, me: User, project_id: str, document_id: str) -> None:
    doc, _ = _readable(db, me, project_id, document_id)
    read = db.get(DocumentRead, (me.id, project_id, document_id))
    if read is None:
        db.add(DocumentRead(tenant_id=me.tenant_id, user_id=me.id, project_id=project_id, document_id=document_id, read_version=doc.version))
    else:
        read.read_version = doc.version
        read.read_at = datetime.now(UTC)  # đọc lại: cập nhật lần đọc gần nhất
    db.commit()


# ---- Báo cáo phiên & khiếu nại ----

APPEAL_WINDOW_DAYS = 14  # khiếu nại được trong chừng này ngày kể từ khi phiên được chấm


def my_sessions(db: Session, me: User, limit: int = 60) -> list[dict]:
    rows = db.execute(
        select(PracticeSession, Scenario.name, Project.name, SessionScore, RubricVersion)
        .join(ScenarioVersion, ScenarioVersion.id == PracticeSession.scenario_version_id)
        .join(Scenario, Scenario.id == ScenarioVersion.scenario_id)
        .join(Project, (Project.tenant_id == Scenario.tenant_id) & (Project.id == Scenario.project_id))
        .outerjoin(SessionScore, SessionScore.session_id == PracticeSession.id)
        .outerjoin(RubricVersion, (RubricVersion.id == PracticeSession.rubric_id) &
                   (RubricVersion.tenant_id == PracticeSession.tenant_id))
        .where(PracticeSession.tenant_id == me.tenant_id, PracticeSession.trainee_id == me.id,
               Scenario.project_id.in_(accessible_project_ids(db, me)))
        .order_by(PracticeSession.started_at.desc()).limit(limit)
    ).all()
    return [
        {"id": s.id, "scenario_name": scenario, "project_name": project, "started_at": s.started_at,
         "ended_at": s.ended_at, "scoring_status": s.scoring_status, "scoring_error": s.scoring_error,
         "channel": s.channel, "total": None if sc is None else (sc.total_final if sc.total_final is not None
                                                                   else sc.total_machine),
         "score_status": None if sc is None else sc.status, "info_errors": 0 if sc is None else sc.info_errors,
         "rubric_version": rubric.version if rubric else None,
         "pass_mark": lead.normalized_total(rubric.pass_mark, rubric.total_scale) if rubric else None,
         "persona_name": (s.persona or {}).get("name"),
         "persona_context": ((s.persona or {}).get("traits") or {}).get("background")}
        for s, scenario, project, sc, rubric in rows
    ]


def _own_session(db: Session, me: User, session_id: int) -> PracticeSession:
    session = db.scalar(select(PracticeSession).where(
        PracticeSession.id == session_id, PracticeSession.tenant_id == me.tenant_id,
        PracticeSession.trainee_id == me.id))
    if session is None:
        raise NotFoundError("Không tìm thấy phiên này")
    require_project(db, me, lead._scenario_of(db, session)[1])
    return session


def rubric_hidden(db: Session, tenant_id: str) -> bool:
    row = db.get(TenantSettings, tenant_id)
    return bool(row and row.hide_rubric_from_trainee)


def _rubric_for_trainee(db: Session, me: User) -> dict | None:
    rubric = db.scalar(select(RubricVersion).where(RubricVersion.tenant_id == me.tenant_id, RubricVersion.is_active))
    if rubric is None:
        return None
    hidden = rubric_hidden(db, me.tenant_id)
    axes = db.scalars(select(RubricAxis).where(RubricAxis.tenant_id == me.tenant_id, RubricAxis.rubric_id == rubric.id)
                      .order_by(RubricAxis.weight.desc(), RubricAxis.axis_key)).all()
    return {"pass_mark": rubric.pass_mark, "total_scale": rubric.total_scale, "hidden": hidden, "axes": [
        {"axis_key": a.axis_key, "label": a.label, "description": None if hidden else a.description,
         "weight": None if hidden else a.weight, "scale_min": a.scale_min,
         "scale_max": a.scale_max, "scale_kind": a.scale_kind} for a in axes]}


def session_report(db: Session, me: User, session_id: int) -> dict:
    payload = lead.session_payload(db, _own_session(db, me, session_id))
    if rubric_hidden(db, me.tenant_id):
        for axis in payload["axes"]:
            axis["weight"] = None
    score = db.get(SessionScore, session_id)
    open_item = payload["review"]
    payload["can_appeal"] = bool(
        score and (open_item is None or open_item["reason"] != "appeal")
        and datetime.now(UTC) - score.scored_at <= timedelta(days=APPEAL_WINDOW_DAYS))
    return payload


def appeal(db: Session, me: User, session_id: int, note: str) -> None:
    """Khiếu nại điểm: đưa phiên vào hàng đợi duyệt của trưởng nhóm với lý do «appeal»."""
    session = _own_session(db, me, session_id)
    score = db.get(SessionScore, session.id)
    if score is None:
        raise InvalidInputError("Phiên này chưa được chấm điểm")
    now = datetime.now(UTC)
    if now - score.scored_at > timedelta(days=APPEAL_WINDOW_DAYS):
        raise InvalidInputError(f"Chỉ khiếu nại được trong {APPEAL_WINDOW_DAYS} ngày sau khi phiên được chấm")
    item = db.scalar(select(ReviewItem).where(ReviewItem.session_id == session.id, ReviewItem.resolved_at.is_(None)))
    if item is not None and item.reason == "appeal":
        raise ConflictError("Phiên này đang chờ trưởng nhóm xem khiếu nại")
    settings = db.get(TenantSettings, me.tenant_id)
    due = now + timedelta(days=settings.review_due_days if settings else 7)
    if item is None:
        db.add(ReviewItem(tenant_id=me.tenant_id, session_id=session.id, reason="appeal", note=note.strip(),
                          enqueued_at=now, due_at=due))
    else:  # đang chờ duyệt vì lý do khác → nâng thành khiếu nại, giữ hạn sớm hơn
        item.reason, item.note, item.due_at = "appeal", note.strip(), min(item.due_at, due)
    db.add(AuditEntry(tenant_id=me.tenant_id, actor_id=me.id, kind="appeal", target_type="session",
                      target_id=str(session.id), detail=f"{me.full_name} khiếu nại điểm phiên #{session.id}: {note.strip()}",
                      data={"total": score.total_final if score.total_final is not None else score.total_machine}))
    notice_args = (me.tenant_id, me.id, me.team_id, session.id,
                   f"{me.full_name} yêu cầu xem lại điểm: {note.strip()}")
    db.commit()
    NotificationDispatcher.notify_appeal(db, *notice_args)


# ---- Lịch sử & tiến bộ ----

def progress(db: Session, me: User, limit: int = 12) -> dict:
    """Các phiên đã chấm gần nhất (cũ nhất trước) kèm điểm từng trục — điểm chốt nếu có, không thì điểm máy."""
    summary = lead.rubric_summary(db, me.tenant_id)
    rows = db.execute(
        select(PracticeSession.id, PracticeSession.started_at,
               func.coalesce(SessionScore.total_final, SessionScore.total_machine))
        .join(SessionScore, SessionScore.session_id == PracticeSession.id)
        .join(ScenarioVersion, ScenarioVersion.id == PracticeSession.scenario_version_id)
        .join(Scenario, Scenario.id == ScenarioVersion.scenario_id)
        .where(PracticeSession.tenant_id == me.tenant_id, PracticeSession.trainee_id == me.id,
               SessionScore.rubric_id == summary["rubric_id"],
               Scenario.project_id.in_(accessible_project_ids(db, me)))
        .order_by(PracticeSession.started_at.desc()).limit(limit)
    ).all()
    ids = [r[0] for r in rows]
    axes: dict[int, dict[str, int | None]] = {}
    for session_id, axis, value, definition in db.execute(
        select(SessionAxisScore.session_id, SessionAxisScore.axis_key,
               func.coalesce(SessionAxisScore.final_score, SessionAxisScore.machine_score), RubricAxis)
        .join(RubricAxis, (RubricAxis.rubric_id == SessionAxisScore.rubric_id) &
              (RubricAxis.axis_key == SessionAxisScore.axis_key))
        .where(SessionAxisScore.session_id.in_(ids))
    ):
        axes.setdefault(session_id, {})[axis] = round(lead.normalized_score(value, definition)) if value is not None else None
    return {
        "pass_mark": lead.pass_mark(db, me.tenant_id), **summary,
        "points": [{"session_id": sid, "started_at": started, "total": total, "axes": axes.get(sid, {})}
                   for sid, started, total in reversed(rows)],
    }


# ---- Chứng nhận dự án ----

def certifications(db: Session, me: User) -> dict:
    """Tiêu chí chứng nhận từng dự án đang mở bán — cùng cách tính với màn trưởng nhóm."""
    projects = lead._selling_projects(db, me.tenant_id, me)
    criteria = lead._criteria(db, me, [me.id], [p for p, _ in projects])
    certs = {c.project_id: c for c in db.scalars(select(Certification).where(
        Certification.tenant_id == me.tenant_id, Certification.user_id == me.id, Certification.revoked_at.is_(None)))}
    return {
        "pass_mark": lead.pass_mark(db, me.tenant_id), "sessions_required": lead.CERT_SESSIONS,
        "projects": [
            {"project_id": pid, "project_name": name, "certified": pid in certs,
             "certified_at": certs[pid].certified_at if pid in certs else None, **criteria[(me.id, pid)]}
            for pid, name in projects
        ],
    }


# ---- Lộ trình huấn luyện ----

def _path(db: Session, me: User) -> list[dict]:
    """Chặng theo thứ tự kèm bài học, tiến độ luyện và trạng thái (done / current / locked).
    Bài gắn tài liệu tính là xong khi đã đọc tài liệu đó; chặng xong khi đủ bài và đủ phiên đạt điểm."""
    tenant = me.tenant_id
    stages = db.scalars(select(TrainingStage).where(TrainingStage.tenant_id == tenant)
                        .order_by(TrainingStage.position)).all()
    lessons = db.scalars(select(StageLesson).where(StageLesson.tenant_id == tenant,
                         StageLesson.project_id.is_(None) | StageLesson.project_id.in_(accessible_project_ids(db, me)))
                         .order_by(StageLesson.stage_id, StageLesson.position)).all()
    completed = set(db.scalars(select(LessonCompletion.lesson_id).where(
        LessonCompletion.tenant_id == tenant, LessonCompletion.user_id == me.id)))
    read = set(db.execute(select(DocumentRead.project_id, DocumentRead.document_id).join(Document,
        (Document.tenant_id == DocumentRead.tenant_id) & (Document.project_id == DocumentRead.project_id)
        & (Document.id == DocumentRead.document_id) & (Document.version == DocumentRead.read_version)).where(
        DocumentRead.tenant_id == tenant, DocumentRead.user_id == me.id)).all())
    scenario_names = dict(db.execute(select(Scenario.id, Scenario.name).where(Scenario.tenant_id == tenant, Scenario.project_id.in_(accessible_project_ids(db, me)))).all())
    # Phiên đã chấm của mình theo kịch bản: [điểm hiệu lực].
    scores: dict = {}
    for scenario_id, total in db.execute(
        select(Scenario.id, func.coalesce(SessionScore.total_final, SessionScore.total_machine))
        .join(ScenarioVersion, ScenarioVersion.scenario_id == Scenario.id)
        .join(PracticeSession, PracticeSession.scenario_version_id == ScenarioVersion.id)
        .join(SessionScore, SessionScore.session_id == PracticeSession.id)
        .where(PracticeSession.tenant_id == tenant, PracticeSession.trainee_id == me.id,
               PracticeSession.status == "completed")
    ):
        scores.setdefault(scenario_id, []).append(total)

    out, blocked = [], False
    for stage in stages:
        if stage.practice_scenario_id and stage.practice_scenario_id not in scenario_names:
            continue
        items = [
            {"id": lesson.id, "title": lesson.title, "project_id": lesson.project_id, "document_id": lesson.document_id,
             "done": (lesson.id in completed if lesson.document_id is None else
                      (lesson.project_id, lesson.document_id) in read)}
            for lesson in lessons if lesson.stage_id == stage.id
        ]
        # Chặng không gắn kịch bản luyện chỉ cần xong bài học (không có phiên nào để đếm).
        required = stage.required_sessions if stage.practice_scenario_id else 0
        passed = sum(1 for t in scores.get(stage.practice_scenario_id, []) if t >= stage.min_score)
        complete = all(i["done"] for i in items) and passed >= required
        state = "locked" if blocked else ("done" if complete else "current")
        blocked = blocked or not complete
        out.append({
            "id": stage.id, "code": stage.code, "name": stage.name, "goal": stage.goal, "state": state,
            "lessons": items, "scenario_id": stage.practice_scenario_id,
            "scenario_name": scenario_names.get(stage.practice_scenario_id),
            "sessions_done": min(passed, required), "sessions_required": required,
            "min_score": stage.min_score,
        })
    return out


def training_path(db: Session, me: User) -> dict:
    return {"stages": _path(db, me)}


def complete_lesson(db: Session, me: User, lesson_id: UUID) -> None:
    stage = next((s for s in _path(db, me) if any(i["id"] == lesson_id for i in s["lessons"])), None)
    if stage is None:
        raise NotFoundError("Không tìm thấy bài học này")
    if stage["state"] == "locked":
        raise ConflictError("Chặng này chưa mở — hoàn thành chặng trước đã")
    lesson = db.get(StageLesson, lesson_id)
    if db.get(LessonCompletion, (me.id, lesson_id)) is None:
        db.add(LessonCompletion(tenant_id=me.tenant_id, user_id=me.id, lesson_id=lesson_id))
    if lesson.document_id is not None:
        doc, _ = _readable(db, me, lesson.project_id, lesson.document_id)
        read = db.get(DocumentRead, (me.id, lesson.project_id, lesson.document_id))
        if read is None:
            db.add(DocumentRead(tenant_id=me.tenant_id, user_id=me.id, project_id=lesson.project_id,
                                document_id=lesson.document_id, read_version=doc.version))
        else:
            read.read_version, read.read_at = doc.version, datetime.now(UTC)
    db.commit()


# ---- Bài được giao & kho kịch bản ----

def my_assignments(db: Session, me: User) -> list[dict]:
    """Bài trưởng nhóm đang giao cho mình (chưa đóng), kèm tiến độ."""
    today = datetime.now(UTC).date()
    done = (select(PracticeSession.assignment_id, func.count().label("n"))
            .where(PracticeSession.tenant_id == me.tenant_id, PracticeSession.trainee_id == me.id,
                   PracticeSession.assignment_id.is_not(None), PracticeSession.status == "completed")
            .group_by(PracticeSession.assignment_id).subquery())
    rows = db.execute(
        select(Assignment, Scenario.name, Scenario.project_id, Project.name, User.full_name, func.coalesce(done.c.n, 0))
        .join(Scenario, Scenario.id == Assignment.scenario_id)
        .join(Project, (Project.tenant_id == Scenario.tenant_id) & (Project.id == Scenario.project_id))
        .join(User, User.id == Assignment.assigned_by)
        .outerjoin(done, done.c.assignment_id == Assignment.id)
        .where(Assignment.tenant_id == me.tenant_id, Assignment.trainee_id == me.id, Assignment.closed_at.is_(None),
               Scenario.project_id.in_(accessible_project_ids(db, me)), Project.status != "closed")
        .order_by(Assignment.due_on)
    ).all()
    return [
        {"id": a.id, "scenario_id": a.scenario_id, "scenario_version_id": a.scenario_version_id, "scenario_name": scenario, "project_id": project_id, "project_name": project,
         "assigned_by_name": by, "reason": a.reason, "target_sessions": a.target_sessions, "done_sessions": n,
         "due_on": a.due_on, "overdue": n < a.target_sessions and a.due_on < today}
        for a, scenario, project_id, project, by, n in rows
    ]


def catalog(db: Session, me: User) -> dict:
    """Chân dung khách đang dùng của dự án chưa đóng, kèm số lần thử và điểm cao nhất của mình."""
    tenant = me.tenant_id
    personas = db.execute(
        select(CustomerPersona, Project.name)
        .outerjoin(Project, (Project.tenant_id == CustomerPersona.tenant_id) & (Project.id == CustomerPersona.project_id))
        .where(CustomerPersona.tenant_id == tenant, CustomerPersona.is_active,
               CustomerPersona.project_id.is_(None) | ((Project.status != "closed")
               & CustomerPersona.project_id.in_(accessible_project_ids(db, me))))
        .order_by(CustomerPersona.difficulty.desc(), CustomerPersona.name)
    ).all()
    stats: dict = {}
    for persona_id, total in db.execute(
        select(PracticeSession.persona_id, func.coalesce(SessionScore.total_final, SessionScore.total_machine))
        .outerjoin(SessionScore, SessionScore.session_id == PracticeSession.id)
        .where(PracticeSession.tenant_id == tenant, PracticeSession.trainee_id == me.id,
               PracticeSession.persona_id.is_not(None))
    ):
        attempts, best = stats.get(persona_id, (0, None))
        if total is not None and (best is None or total > best):
            best = total
        stats[persona_id] = (attempts + 1, best)
    assignments = my_assignments(db, me)
    assigned = {}
    for assignment in assignments:
        assigned.setdefault(assignment["project_id"], []).append(assignment)
    out = []
    for p, project_name in personas:
        attempts, best = stats.get(p.id, (0, None))
        a = next(iter(assigned.get(p.project_id, [])), None) if p.project_id else None
        traits = p.traits or {}
        matrix = {}
        for field, choices in (("behavior_style", BEHAVIOR_STYLES), ("buying_intent", BUYING_INTENTS),
                               ("primary_objection", PRIMARY_OBJECTIONS)):
            label = str(traits.get(field) or "").partition(":")[0].strip()
            if label in {choice.ten for choice in choices.values()}:
                matrix[field] = label
        out.append({
            "id": p.id, "name": p.name, "description": p.description, "project_id": p.project_id,
            "project_name": project_name, "difficulty": p.difficulty,
            "primary_objection": (p.traits or {}).get("primary_objection"), "attempts": attempts, "best": best,
            "recommended": f"Bài trưởng nhóm giao: {a['reason']}" if a else None,
            "traits": {key: traits.get(key) for key in
                       ("behavior_style", "buying_intent", "primary_objection", "background", "xung_ho")},
            "matrix": matrix if len(matrix) == 3 else None,
        })
    project_rows = db.execute(
        select(Project.id, Project.name, Scenario.id, Scenario.name, Scenario.live_version_id)
        .join(Scenario, (Scenario.project_id == Project.id) & (Scenario.tenant_id == Project.tenant_id))
        .join(ScenarioVersion, (ScenarioVersion.id == Scenario.live_version_id) & (ScenarioVersion.tenant_id == Scenario.tenant_id))
        .where(
            Project.tenant_id == tenant, Project.id.in_(accessible_project_ids(db, me)),
            Project.status != "closed",
            Scenario.archived_at.is_(None),
            Scenario.team_id.is_(None) | (Scenario.team_id == me.team_id),
            ScenarioVersion.status == "approved",
        )
        .distinct()
        .order_by(Project.name, Project.id)
    ).all()
    projects_by_id = {}
    for pid, pname, sid, sname, vid in project_rows:
        item = projects_by_id.setdefault(pid, {"id": pid, "name": pname, "scenarios": [],
                                              "assignments": assigned.get(pid, [])})
        item["scenarios"].append({"id": sid, "name": sname, "version_id": vid})
    projects = list(projects_by_id.values())
    briefing_support(db, me, [(s, s["id"], s["version_id"], p["id"]) for p in projects for s in p["scenarios"]]
                     + [(a, a["scenario_id"], a["scenario_version_id"], a["project_id"]) for a in assignments])
    return {"personas": out, "assignments": assignments, "projects": projects, "rubric": _rubric_for_trainee(db, me)}


def briefing_support(db: Session, me: User, items: list[tuple[dict, UUID, UUID | None, str]]) -> None:
    """Gắn `support` cho từng kịch bản / bài giao trong danh mục — cùng quy tắc với tài liệu hỗ trợ trước
    cuộc gọi (`tenancy.briefing_switch`): on = có tờ phao, off = lead đã tắt, no_data = bản kịch bản
    phiên sẽ ghim chưa kèm claim. Ba truy vấn cho cả danh mục, không truy vấn từng dòng."""
    if not items:
        return
    modes = dict(db.execute(select(Scenario.id, Scenario.briefing_mode).where(
        Scenario.tenant_id == me.tenant_id, Scenario.id.in_({sid for _, sid, _, _ in items}))).all())
    projects = dict(db.execute(select(TeamProject.project_id, TeamProject.briefing_enabled).where(
        TeamProject.tenant_id == me.tenant_id, TeamProject.team_id == me.team_id)).all()) if me.team_id else {}
    with_claims = set(db.scalars(select(ScenarioVersion.id).where(
        ScenarioVersion.tenant_id == me.tenant_id, ScenarioVersion.id.in_({vid for _, _, vid, _ in items if vid}),
        func.coalesce(func.jsonb_array_length(ScenarioVersion.artifact["claims"]), 0) > 0)))
    for item, sid, vid, project_id in items:
        enabled, _ = resolve_briefing(modes.get(sid, "inherit"), projects.get(project_id))
        item["support"] = "off" if not enabled else "on" if vid in with_claims else "no_data"


# ---- Ghi phiên luyện (phòng tin nhắn / gọi thoại) ----
# Chỉ lưu phiên và lượt nói. Câu khách AI, fact-check và chấm điểm là phần tích hợp AI làm sau:
# phiên lưu ở đây chưa có điểm (báo cáo hiện «chưa chấm»).

MAX_TURNS = 200


def require_required_documents(db: Session, me: User, project_id: str, on: date | None = None) -> None:
    settings = db.get(TenantSettings, me.tenant_id)
    if not settings or not settings.block_without_required_docs:
        return
    on = on or datetime.now(UTC).date()
    docs = db.scalars(select(Document).where(Document.tenant_id == me.tenant_id,
        Document.project_id == project_id, Document.must_read, Document.index_status == "ready",
        Document.effective_from <= on, Document.effective_to >= on)).all()
    for doc in docs:
        read = db.get(DocumentRead, (me.id, project_id, doc.id))
        if not read or read.read_version != doc.version:
            raise InvalidInputError("Hãy đọc đủ tài liệu bắt buộc của dự án trước khi luyện")


def start_session(db: Session, me: User, *, project_id: str, channel: str, mode: str,
                  persona_id: UUID | None, assignment_id: UUID | None = None,
                  scenario_id: UUID | None = None, settings: dict | None = None,
                  commit: bool = True) -> PracticeSession:
    """Luyện đúng phiên bản bài được giao; luyện tự do không tự gắn một bài khác."""
    from backend.services.platform_usage import enforce_session
    enforce_session(db, me.tenant_id)
    project = require_project(db, me, project_id)
    if project.status == "closed":
        raise InvalidInputError("Dự án này đã đóng")
    snapshot = dict(settings or {})
    on = date.fromisoformat(snapshot["session_date"]) if snapshot.get("session_date") else None
    require_required_documents(db, me, project_id, on)
    assignment, version = practice_version(db, me, project_id, assignment_id, scenario_id)
    persona = practice_persona(db, me, persona_id, project_id)
    company_settings = db.get(TenantSettings, me.tenant_id)
    defaults = {"max_turns_per_session": 40, "max_session_minutes": 20, "max_sessions_per_day": 6,
                "review_margin": 7, "review_sample_pct": 10, "review_due_days": 7}
    for key, default in defaults.items():
        snapshot[key] = getattr(company_settings, key) if company_settings else default
    db.scalar(select(User.id).where(User.id == me.id, User.tenant_id == me.tenant_id).with_for_update())
    since = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    count = db.scalar(select(func.count()).select_from(PracticeSession).where(
        PracticeSession.tenant_id == me.tenant_id, PracticeSession.trainee_id == me.id,
        PracticeSession.started_at >= since)) or 0
    if count >= snapshot["max_sessions_per_day"]:
        raise ConflictError("Bạn đã đạt số phiên luyện tối đa trong ngày")
    rubric = db.scalar(select(RubricVersion).where(RubricVersion.tenant_id == me.tenant_id, RubricVersion.is_active))
    if rubric is None:
        raise InvalidInputError("Công ty chưa có khung đánh giá đang dùng. Nhờ người phụ trách thiết lập trước khi luyện.")
    session = PracticeSession(tenant_id=me.tenant_id, trainee_id=me.id, scenario_version_id=version.id,
        rubric_id=rubric.id, persona_id=persona.id if persona else None,
        persona={"name": persona.name, "difficulty": persona.difficulty, "traits": persona.traits}
        if persona else {"name": "Khách mẫu", "difficulty": 2, "traits": {}},
        channel=channel, mode=mode, assignment_id=assignment.id if assignment else None, settings=snapshot)
    db.add(session)
    if commit:
        db.commit()
    else:
        db.flush()
    return session


def practice_version(db: Session, me: User, project_id: str, assignment_id: UUID | None,
                     scenario_id: UUID | None) -> tuple[Assignment | None, ScenarioVersion]:
    """Phiên bản kịch bản mà phiên sắp mở sẽ ghim — dùng chung cho mở phiên và tờ phao trước cuộc gọi."""
    assignment = None
    if assignment_id is not None:
        assignment = db.scalar(select(Assignment).where(Assignment.id == assignment_id,
            Assignment.tenant_id == me.tenant_id, Assignment.trainee_id == me.id,
            Assignment.closed_at.is_(None)))
        if assignment is None or (scenario_id and assignment.scenario_id != scenario_id):
            raise NotFoundError("Không tìm thấy bài đang giao cho bạn")
        scenario_id = assignment.scenario_id
    query = select(Scenario).where(Scenario.tenant_id == me.tenant_id, Scenario.project_id == project_id,
        Scenario.archived_at.is_(None), Scenario.team_id.is_(None) | (Scenario.team_id == me.team_id))
    if scenario_id:
        query = query.where(Scenario.id == scenario_id)
    else:
        query = query.where(Scenario.live_version_id.is_not(None))
    scenarios = db.scalars(query.order_by(Scenario.created_at)).all()
    if not scenarios:
        raise InvalidInputError("Dự án này chưa có kịch bản được duyệt để luyện")
    if not scenario_id and len(scenarios) > 1:
        raise InvalidInputError("Hãy chọn kịch bản cụ thể để luyện")
    scenario = scenarios[0]
    version_id = assignment.scenario_version_id if assignment else scenario.live_version_id
    version = db.scalar(select(ScenarioVersion).where(ScenarioVersion.id == version_id,
        ScenarioVersion.tenant_id == me.tenant_id, ScenarioVersion.scenario_id == scenario.id,
        ScenarioVersion.status == "approved"))
    if version is None:
        raise InvalidInputError("Phiên bản kịch bản chưa được duyệt")
    return assignment, version


def practice_persona(db: Session, me: User, persona_id: UUID | None, project_id: str) -> CustomerPersona | None:
    if persona_id is None:
        return None
    persona = db.scalar(select(CustomerPersona).where(CustomerPersona.id == persona_id,
        CustomerPersona.tenant_id == me.tenant_id, CustomerPersona.is_active,
        CustomerPersona.project_id.is_(None) | (CustomerPersona.project_id == project_id)))
    if persona is None:
        raise InvalidInputError("Chân dung khách không dùng được cho dự án này")
    return persona


def _open_session(db: Session, me: User, session_id: int) -> PracticeSession:
    session = db.scalar(select(PracticeSession).where(
        PracticeSession.id == session_id, PracticeSession.tenant_id == me.tenant_id,
        PracticeSession.trainee_id == me.id).with_for_update())
    if session is None:
        raise NotFoundError("Không tìm thấy phiên này")
    if session.status != "in_progress":
        raise ConflictError("Phiên này đã kết thúc")
    require_project(db, me, lead._scenario_of(db, session)[1])
    return session


def add_turn(db: Session, me: User, session_id: int, *, speaker: str, text: str, hint_level: int | None,
             started_ms: int | None, duration_ms: int | None, interrupted: bool) -> int:
    """Thêm lượt nói kế tiếp; trả số thứ tự lượt."""
    session = _open_session(db, me, session_id)
    if (session.settings or {}).get("practice_chat"):
        raise ConflictError("Phiên AI phải gửi tin nhắn qua phòng luyện để kiểm chứng và nhận lời khách")
    turn_no = (db.scalar(select(func.max(SessionTurn.turn_no)).where(SessionTurn.session_id == session.id)) or 0) + 1
    if turn_no > min(MAX_TURNS, int((session.settings or {}).get("max_turns_per_session", 40))):
        raise ConflictError("Phiên đã quá số lượt tối đa")
    if datetime.now(UTC) - session.started_at >= timedelta(minutes=int((session.settings or {}).get("max_session_minutes", 20))):
        raise ConflictError("Phiên đã quá thời gian tối đa")
    db.add(SessionTurn(tenant_id=me.tenant_id, session_id=session.id, turn_no=turn_no, speaker=speaker,
                       text=text.strip(), hint_level=hint_level, started_ms=started_ms, duration_ms=duration_ms,
                       interrupted=interrupted))
    db.commit()
    return turn_no


def end_session(db: Session, me: User, session_id: int, *, status: str) -> None:
    """Kết thúc phiên: `completed` khi đã có lượt của sale, không thì coi là bỏ dở."""
    session = _open_session(db, me, session_id)
    has_sale_turn = db.scalar(select(func.count()).where(SessionTurn.session_id == session.id,
                                                         SessionTurn.speaker == "sale"))
    session.status = status if has_sale_turn else "abandoned"
    session.ended_at = datetime.now(UTC)
    db.commit()
