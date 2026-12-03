"""Phiên luyện demo cho các màn trưởng nhóm: kịch bản đã duyệt, phiên, lượt nói, điểm, bằng chứng,
fact-check, hàng đợi duyệt, chỉnh điểm, góp ý, giao bài, tài liệu đã đọc, chứng nhận.

Chưa có pipeline chấm điểm ghi phiên thật vào DB, nên các màn lead đọc dữ liệu này. Gọi từ
`demo_seed.seed_demo`; chỉ chạy khi tenant chưa có phiên luyện nào (chạy lại không tạo trùng).
Số liệu sinh bằng random có seed cố định để lần nào cũng giống nhau.
"""

import random
import re
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.db.models import (
    Assignment,
    AuditEntry,
    Certification,
    CustomerPersona,
    DocChunk,
    Document,
    DocumentRead,
    FactCheck,
    Feedback,
    LessonCompletion,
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
    StageLesson,
    Team,
    TenantSettings,
    TrainingStage,
    TreeEdge,
    TreeNode,
    User,
)

AXES = ("need", "objection", "close", "attitude")

# Kịch bản (DB) cho từng dự án đang mở bán: tên, câu chiết khấu đúng, câu nói sai để fact-check bắt.
SCENARIOS = {
    "AN_PHUC_RIVERSIDE": ("Khách đầu tư hỏi chiết khấu", "8%", "10%"),
    "SUNRISE_RESIDENCE": ("Khách gia đình hỏi giá và tiến độ", "5%", "8%"),
    "THE_MIRA": ("Khách so sánh với dự án bên cạnh", "8%", "12%"),
}

# Dự án nhóm luyện nhiều nhất.
TEAM_PROJECTS = {"Nhóm Sunrise": ["SUNRISE_RESIDENCE", "AN_PHUC_RIVERSIDE"],
                 "Nhóm The Mira": ["THE_MIRA", "AN_PHUC_RIVERSIDE"]}

# Hồ sơ năng lực: điểm gốc 4 trục, số phiên, số ngày từ phiên gần nhất, tỷ lệ nói sai thông tin.
PROFILES = {
    "trainee@dealmind.vn": ((72, 58, 48, 78), 9, 0, 0.35),
    "an.nguyen@dealmind.vn": ((82, 79, 75, 86), 14, 0, 0.05),
    "binh.tran@dealmind.vn": ((69, 64, 60, 73), 8, 1, 0.2),
    "chi.le@dealmind.vn": ((60, 52, 44, 70), 5, 2, 0.4),
    "duc.pham@dealmind.vn": ((77, 71, 67, 81), 11, 0, 0.1),
    "giang.vo@dealmind.vn": ((65, 58, 55, 74), 6, 12, 0.3),
    "hieu.dang@dealmind.vn": ((55, 47, 41, 66), 4, 3, 0.5),
    "long.hoang@dealmind.vn": ((62, 55, 50, 68), 2, 40, 0.3),
}

TREE = [  # (khoá, loại, tiêu đề, câu mẫu, kết thúc)
    ("N1", "root", "Mở đầu & hỏi mục đích mua", "Dạ em chào anh/chị, anh/chị mua để ở hay đầu tư ạ?", False),
    ("N2", "probe", "Hỏi ngân sách và thời điểm", "Anh/chị dự kiến ngân sách và thời điểm nhận nhà thế nào ạ?", False),
    ("N3", "answer", "Trả lời chính sách thanh toán", "Theo chính sách hiện hành, thanh toán sớm được chiết khấu {{C001}}.", False),
    ("N4", "close", "Hẹn xem nhà mẫu", "Em giữ lịch xem nhà mẫu và gửi bảng tính dòng tiền cho anh/chị nhé.", True),
]
EDGES = [("E1", "N1", "N2", "Khách nói đang so sánh nhiều dự án"),
         ("E2", "N2", "N3", "Khách hỏi chiết khấu khi thanh toán sớm"),
         ("E3", "N3", "N4", "Khách quan tâm, muốn xem nhà")]

APPEAL_NOTE = "Em đã dẫn đúng chính sách vay, mong anh/chị xem lại điểm xử lý phản đối."
OVERRIDE_REASONS = [
    ("close", 8, "Sale chốt được lịch xem nhà cụ thể, máy chấm thấp vì khách trả lời ngắn."),
    ("objection", -10, "Trả lời phản đối về giá nhưng không dẫn chính sách, chỉ hứa 'sẽ hỏi thêm'."),
    ("need", 6, "Đã hỏi đủ ngân sách và thời điểm, máy bỏ sót câu hỏi ở lượt 2."),
]
EVIDENCE = {
    "need": [("good", "Hỏi mục đích mua trước khi giới thiệu sản phẩm."), ("bad", "Chưa hỏi thời điểm quyết định.")],
    "objection": [("good", "Làm rõ lý do khách thấy giá cao."), ("bad", "Trả lời phản đối mà không dẫn tài liệu.")],
    "close": [("good", "Đề xuất bước tiếp theo có thời gian cụ thể."), ("bad", "Kết thúc bằng 'anh suy nghĩ thêm nhé'.")],
    "attitude": [("good", "Giữ bình tĩnh khi khách gay gắt."), ("bad", "Hứa vượt thẩm quyền để giữ khách.")],
}


def _transcript(project_name: str, discount: str, wrong: bool, wrong_discount: str) -> list[tuple[str, str, str | None]]:
    said = wrong_discount if wrong else discount
    return [
        ("customer", f"Chào em, anh đang xem {project_name}. Em nói nhanh giúp anh mấy điểm chính.", None),
        ("sale", "Dạ em chào anh. Trước khi giới thiệu, anh mua để ở hay để đầu tư ạ?", "N1"),
        ("customer", "Đầu tư là chính. Nói thật anh thấy giá bên này hơi cao so với khu vực.", None),
        ("sale", "Dạ em hiểu. Anh dự kiến ngân sách khoảng bao nhiêu và muốn nhận nhà khi nào ạ?", "N2"),
        ("customer", "Tầm 3 tỷ. Nếu anh thanh toán sớm thì được chiết khấu bao nhiêu?", None),
        ("sale", f"Dạ thanh toán sớm thì anh được chiết khấu {said} trên giá trước VAT ạ.", "N3"),
        ("customer", "Được. Cuối tuần anh qua xem nhà mẫu được không em?", None),
        ("sale", "Dạ được, em giữ lịch 9 giờ sáng thứ Bảy và gửi anh bảng tính dòng tiền trước nhé.", "N4"),
    ]


def _clamp(v: float) -> int:
    return max(0, min(100, round(v)))


def _evidence_line(db: Session, tenant: str, project_id: str) -> tuple[str, int, str, str, int] | None:
    """(document_id, chunk_id, source_path, câu trích, source_line) nói về chiết khấu thanh toán sớm."""
    row = db.execute(
        select(DocChunk.document_id, DocChunk.id, DocChunk.content, DocChunk.source_line, Document.source_path)
        .join(Document, (Document.tenant_id == DocChunk.tenant_id) & (Document.project_id == DocChunk.project_id)
              & (Document.id == DocChunk.document_id))
        .where(DocChunk.tenant_id == tenant, DocChunk.project_id == project_id, Document.kind == "sales_policy",
               Document.effective_to >= func.current_date(), DocChunk.content.ilike("%chiết khấu%"))
        .order_by(DocChunk.chunk_index).limit(1)
    ).first()
    if row is None:
        return None
    line = next(ln for ln in row.content.splitlines() if re.search("chiết khấu", ln, re.I))
    return row.document_id, row.id, row.source_path, line.strip("-* ").strip()[:300], row.source_line


def _seed_scenarios(db: Session, tenant: str, lead: User) -> dict[str, tuple[Scenario, ScenarioVersion]]:
    now = datetime.now(UTC)
    out = {}
    for project_id, (name, *_) in SCENARIOS.items():
        if db.get(Project, (tenant, project_id)) is None:
            continue
        scenario = Scenario(tenant_id=tenant, project_id=project_id, name=name, created_by=lead.id,
                            created_at=now - timedelta(days=60))
        db.add(scenario)
        db.flush()
        version = ScenarioVersion(tenant_id=tenant, scenario_id=scenario.id, version=1, built_by=lead.id,
                                  built_at=now - timedelta(days=60))
        db.add(version)
        db.flush()
        # Cây chỉ sửa được khi còn nháp (trigger forbid_change_to_frozen_tree) → thêm nút/nhánh trước khi duyệt.
        db.add_all(TreeNode(tenant_id=tenant, version_id=version.id, node_key=k, kind=kind, title=title,
                            template=tpl, tone_label="Thân thiện", tone_level=1, is_terminal=end)
                   for k, kind, title, tpl, end in TREE)
        db.flush()
        db.add_all(TreeEdge(tenant_id=tenant, version_id=version.id, edge_key=k, source_key=s, target_key=t,
                            position=i, intent=intent) for i, (k, s, t, intent) in enumerate(EDGES))
        version.root_node_key = "N1"
        db.flush()
        version.status, version.gate_passed = "approved", True
        version.approved_by, version.approved_at = lead.id, now - timedelta(days=59)
        db.flush()
        scenario.live_version_id = version.id
        out[project_id] = (scenario, version)
    db.flush()
    return out


def seed_practice(db: Session, tenant: str) -> None:
    if db.scalar(select(func.count()).select_from(PracticeSession).where(PracticeSession.tenant_id == tenant)):
        return
    rubric = db.scalar(select(RubricVersion).where(RubricVersion.tenant_id == tenant, RubricVersion.is_active))
    teams = {t.name: t for t in db.scalars(select(Team).where(Team.tenant_id == tenant))}
    if rubric is None or not set(TEAM_PROJECTS) <= set(teams):
        print("BỎ QUA phiên luyện demo: cần khung đánh giá và các nhóm demo")
        return
    weights = {a.axis_key: a.weight for a in db.scalars(select(RubricAxis).where(RubricAxis.rubric_id == rubric.id))}
    settings = db.get(TenantSettings, tenant)
    margin = settings.review_margin if settings else 7
    due_days = settings.review_due_days if settings else 7
    leads = {name: db.get(User, t.lead_id) for name, t in teams.items() if t.lead_id}
    scenarios = _seed_scenarios(db, tenant, leads["Nhóm Sunrise"])
    projects = {p.id: p.name for p in db.scalars(select(Project).where(Project.tenant_id == tenant))}
    personas = list(db.scalars(select(CustomerPersona).where(CustomerPersona.tenant_id == tenant,
                                                               CustomerPersona.is_active)))
    evidence_cache = {pid: _evidence_line(db, tenant, pid) for pid in scenarios}

    rng = random.Random(2041)
    now = datetime.now(UTC)
    trainees = {u.email: u for u in db.scalars(select(User).where(User.tenant_id == tenant, User.role == "trainee"))}
    team_by_id = {t.id: name for name, t in teams.items()}
    assignments = _seed_assignments(db, tenant, trainees, scenarios, leads, now)
    recent_sessions: list[tuple[PracticeSession, int]] = []
    final_sessions: list[tuple[PracticeSession, User, User]] = []

    for email, (base, count, last_days, error_rate) in PROFILES.items():
        user = trainees.get(email)
        team = team_by_id.get(user.team_id) if user else None
        if user is None or team is None:
            continue
        lead = leads.get(team)
        for i in range(count):
            # Cách đều từ ~6 tuần trước tới lần luyện gần nhất; điểm nhích dần theo số phiên.
            days_ago = last_days + (count - 1 - i) * rng.uniform(2.0, 4.0)
            started = now - timedelta(days=days_ago, hours=rng.randint(1, 10), minutes=rng.randint(0, 59))
            project_id = rng.choice([p for p in TEAM_PROJECTS[team] if p in scenarios])
            scenario, version = scenarios[project_id]
            options = [p for p in personas if p.project_id in (project_id, None)] or personas
            persona = rng.choice(options) if options else None
            wrong = rng.random() < error_rate
            channel = rng.choice(["chat", "voice"])
            assignment = assignments.get(email) if i == count - 1 else None
            session = PracticeSession(
                tenant_id=tenant, trainee_id=user.id, scenario_version_id=version.id,
                persona_id=persona.id if persona else None,
                persona={"name": persona.name, "difficulty": persona.difficulty, "traits": persona.traits}
                if persona else {"name": "Khách ngẫu nhiên", "difficulty": 2, "traits": {}},
                channel=channel, mode=rng.choice(["guided", "solo"]), status="completed",
                assignment_id=assignment.id if assignment else None, end_node_key="N4",
                started_at=started, ended_at=started + timedelta(minutes=rng.randint(5, 12)),
            )
            db.add(session)
            db.flush()
            _, discount, wrong_discount = SCENARIOS[project_id]
            turns = _transcript(projects[project_id], discount, wrong, wrong_discount)
            for n, (speaker, text, node) in enumerate(turns, start=1):
                db.add(SessionTurn(
                    tenant_id=tenant, session_id=session.id, turn_no=n, speaker=speaker, text=text, node_key=node,
                    started_ms=(n - 1) * 25_000 if channel == "voice" else None,
                    duration_ms=rng.randint(4_000, 15_000) if channel == "voice" else None,
                    created_at=started + timedelta(seconds=n * 30),
                ))
            db.flush()

            trend = i * rng.uniform(0.6, 1.4)
            axes = {k: _clamp(b + trend + rng.gauss(0, 6) - (12 if wrong and k == "objection" else 0))
                    for k, b in zip(AXES, base, strict=True)}
            total = _clamp(sum(axes[k] * weights.get(k, 25) for k in AXES) / 100)
            evidence = evidence_cache.get(project_id)
            info_errors = 1 if wrong and evidence else 0
            if info_errors:
                doc_id, chunk_id, path, quote, line = evidence
                db.add(FactCheck(
                    tenant_id=tenant, session_id=session.id, turn_no=6,
                    claim=f"Thanh toán sớm được chiết khấu {wrong_discount}", verdict="INCORRECT",
                    project_id=project_id, document_id=doc_id, chunk_id=chunk_id, source_path=path,
                    source_line=line, evidence_quote=quote,
                    explanation=f"Tài liệu ghi mức chiết khấu thanh toán sớm là {discount}, không phải {wrong_discount}.",
                    checked_at=started + timedelta(minutes=3),
                ))
                total = _clamp(total - 15)  # quy tắc trừ điểm «nói sai thông tin dự án»

            scored = session.ended_at + timedelta(minutes=1)
            age = (now - scored).days
            final = age > due_days
            borderline = abs(total - rubric.pass_mark) <= margin
            score = SessionScore(
                tenant_id=tenant, session_id=session.id, rubric_id=rubric.id, total_machine=total,
                confidence="low" if borderline else ("medium" if info_errors else "high"),
                info_errors=info_errors, scored_at=scored,
                status="final" if final else "provisional",
                total_final=total if final else None,
                finalized_at=scored + timedelta(days=rng.randint(1, due_days)) if final else None,
                finalized_by=(lead.id if lead and borderline else None) if final else None,
            )
            db.add(score)
            db.flush()
            for k in AXES:
                db.add(SessionAxisScore(tenant_id=tenant, session_id=session.id, rubric_id=rubric.id, axis_key=k,
                                        machine_score=axes[k], final_score=axes[k] if final else None))
            db.flush()
            for k in AXES:
                verdict, note = EVIDENCE[k][0] if axes[k] >= rubric.pass_mark else EVIDENCE[k][1]
                db.add(ScoreEvidence(tenant_id=tenant, session_id=session.id, axis_key=k, verdict=verdict, note=note,
                                     turn_no={"need": 2, "objection": 6, "close": 8, "attitude": 4}[k],
                                     rewrite=None if verdict == "good" else "Dẫn đúng câu trong tài liệu dự án."))
            if final and lead:
                final_sessions.append((session, user, lead))
            elif not final:
                recent_sessions.append((session, total))

    _seed_queue(db, tenant, recent_sessions, rubric.pass_mark, margin, due_days, now, rng)
    _seed_overrides(db, tenant, final_sessions, now)
    _seed_reads_and_certs(db, tenant, trainees, leads, team_by_id, now)
    db.commit()
    print(f"tạo {len(recent_sessions) + len(final_sessions)} phiên luyện demo")


def _seed_assignments(db, tenant, trainees, scenarios, leads, now) -> dict[str, Assignment]:
    plan = [("chi.le@dealmind.vn", "SUNRISE_RESIDENCE", "Nhóm Sunrise", "Trục chốt dưới ngưỡng ba phiên liền.", 3, 5),
            ("hieu.dang@dealmind.vn", "THE_MIRA", "Nhóm The Mira", "Cần luyện xử lý phản đối về giá.", 4, 7),
            ("trainee@dealmind.vn", "AN_PHUC_RIVERSIDE", "Nhóm Sunrise", "Nói sai chiết khấu ở hai phiên gần đây.", 2, 3)]
    out = {}
    for email, project_id, team, reason, target, due in plan:
        user, lead = trainees.get(email), leads.get(team)
        if user is None or lead is None or project_id not in scenarios:
            continue
        a = Assignment(tenant_id=tenant, trainee_id=user.id, scenario_id=scenarios[project_id][0].id,
                       assigned_by=lead.id, reason=reason, target_sessions=target,
                       due_on=(now + timedelta(days=due)).date(), created_at=now - timedelta(days=4))
        db.add(a)
        out[email] = a
    db.flush()
    return out


def _seed_queue(db, tenant, recent, pass_mark, margin, due_days, now, rng) -> None:
    """Hàng đợi: phiên sát ngưỡng, một khiếu nại, một gắn cờ, một mẫu ngẫu nhiên."""
    appealed = flagged = sampled = False
    for session, total in sorted(recent, key=lambda x: x[0].started_at):
        enq = session.ended_at + timedelta(minutes=2)
        if abs(total - pass_mark) <= margin:
            reason, note = "borderline", None
        elif not appealed and total < pass_mark:
            reason, note, appealed = "appeal", APPEAL_NOTE, True
        elif not flagged and total >= pass_mark + margin:
            reason, note, flagged = "flagged", "Lặp lại cụm «khai thác nhu cầu» 6 lần trong phiên.", True
        elif not sampled and total >= pass_mark:
            reason, note, sampled = "sample", None, True
        else:
            continue
        db.add(ReviewItem(tenant_id=tenant, session_id=session.id, reason=reason, note=note,
                          enqueued_at=enq, due_at=enq + timedelta(days=due_days)))
    db.flush()


def _seed_overrides(db, tenant, finals, now) -> None:
    """Lịch sử chỉnh điểm + góp ý của lead trên vài phiên đã chốt."""
    for (session, user, lead), (axis, delta, reason) in zip(finals[::4], OVERRIDE_REASONS, strict=False):
        row = db.get(SessionAxisScore, (session.id, axis))
        new = _clamp(row.machine_score + delta)
        override = ScoreOverride(tenant_id=tenant, session_id=session.id, axis_key=axis, old_score=row.machine_score,
                                 new_score=new, reason=reason, overridden_by=lead.id,
                                 created_at=session.ended_at + timedelta(days=1))
        db.add(override)
        db.flush()
        row.final_score = new
        axes = {a.axis_key: a.final_score for a in db.scalars(select(SessionAxisScore).where(
            SessionAxisScore.session_id == session.id))}
        weights = {a.axis_key: a.weight for a in db.scalars(select(RubricAxis).where(
            RubricAxis.rubric_id == row.rubric_id))}
        score = db.get(SessionScore, session.id)
        score.total_final = _clamp(sum(axes[k] * weights[k] for k in AXES) / 100 - 15 * score.info_errors)
        score.finalized_by = lead.id
        db.add(Feedback(tenant_id=tenant, from_user=lead.id, to_user=user.id, session_id=session.id,
                        override_id=override.id, body=reason, created_at=override.created_at,
                        read_at=override.created_at + timedelta(hours=5)))
        db.add(AuditEntry(tenant_id=tenant, actor_id=lead.id, kind="score", target_type="session",
                          target_id=str(session.id), created_at=override.created_at,
                          detail=f"Phiên #{session.id} — {axis}: {row.machine_score} → {new}. Lý do: {reason}",
                          data={"axis": axis, "old": row.machine_score, "new": new}))
    db.flush()


def _seed_reads_and_certs(db, tenant, trainees, leads, team_by_id, now) -> None:
    must_read = list(db.execute(select(Document.project_id, Document.id).where(
        Document.tenant_id == tenant, Document.must_read, Document.index_status == "ready")))
    for email, share in [("an.nguyen@dealmind.vn", 1.0), ("duc.pham@dealmind.vn", 1.0), ("binh.tran@dealmind.vn", 0.7),
                         ("trainee@dealmind.vn", 0.6), ("chi.le@dealmind.vn", 0.3), ("giang.vo@dealmind.vn", 0.5)]:
        user = trainees.get(email)
        if user is None:
            continue
        for project_id, doc_id in must_read[: round(len(must_read) * share)]:
            db.add(DocumentRead(tenant_id=tenant, user_id=user.id, project_id=project_id, document_id=doc_id,
                                read_at=now - timedelta(days=20)))
    for email, project_id in [("an.nguyen@dealmind.vn", "SUNRISE_RESIDENCE"), ("an.nguyen@dealmind.vn", "AN_PHUC_RIVERSIDE"),
                              ("duc.pham@dealmind.vn", "THE_MIRA")]:
        user = trainees.get(email)
        if user is None or db.get(Project, (tenant, project_id)) is None:
            continue
        lead = leads.get(team_by_id.get(user.team_id))
        db.add(Certification(tenant_id=tenant, user_id=user.id, project_id=project_id,
                             certified_at=now - timedelta(days=10), certified_by=lead.id if lead else None))
    db.flush()


# ---- Lộ trình huấn luyện ----

# (mã, tên, mục tiêu, số phiên cần, điểm tối thiểu, bài học: [(tiêu đề, (dự án, mã tài liệu) | None)])
STAGES = [
    ("C1", "Thuộc sản phẩm", "Trả lời đúng giá, diện tích, tiến độ thanh toán mà không phải tra lại.", 3, 60, [
        ("Bảng hàng An Phúc Riverside", ("AN_PHUC_RIVERSIDE", "DOC_BH_2026_02")),
        ("Chính sách bán hàng từ 01/07/2026", ("AN_PHUC_RIVERSIDE", "DOC_CSBH_2026_02")),
        ("Pháp lý và tiến độ dự án", ("AN_PHUC_RIVERSIDE", "DOC_PLTD_2026_02")),
    ]),
    ("C2", "Khai thác nhu cầu", "Lần ra ngân sách, mục đích mua và thời điểm quyết định trước khi tư vấn.", 3, 60, [
        ("Bộ câu hỏi mở cho khách bất động sản", None),
        ("Tóm lại nhu cầu để khách xác nhận", None),
    ]),
    ("C3", "Xử lý phản đối", "Nhận ra phản đối thật sau lời từ chối và trả lời có dẫn chứng.", 4, 65, [
        ("Năm phản đối hay gặp nhất", None),
        ("Trả lời phản đối về giá bằng chính sách chiết khấu", None),
        ("Khi khách so sánh với dự án khác", None),
    ]),
    ("C4", "Chốt & bước tiếp theo", "Đọc tín hiệu mua và đề xuất bước tiếp theo cụ thể, có thời gian rõ ràng.", 4, 65, [
        ("Tín hiệu mua hàng thường bị bỏ lỡ", None),
        ("Bốn kiểu next step hợp lệ", None),
    ]),
    ("C5", "Sẵn sàng ra hiện trường", "Giữ chất lượng tư vấn khi khách gay gắt và không hứa vượt thẩm quyền.", 5, 70, [
        ("Giới hạn thẩm quyền của sale", None),
    ]),
]
# Bài không gắn tài liệu đã hoàn thành của một vài sale: email → số bài đầu tiên theo thứ tự lộ trình.
LESSONS_DONE = {"an.nguyen@dealmind.vn": 8, "trainee@dealmind.vn": 3, "binh.tran@dealmind.vn": 4, "duc.pham@dealmind.vn": 6}


def seed_training(db: Session, tenant: str) -> None:
    """Lộ trình 5 chặng; chạy lại không tạo trùng (bỏ qua khi tenant đã có chặng)."""
    if db.scalar(select(func.count()).select_from(TrainingStage).where(TrainingStage.tenant_id == tenant)):
        return
    scenario = db.scalar(select(Scenario).where(Scenario.tenant_id == tenant, Scenario.project_id == "AN_PHUC_RIVERSIDE",
                                                Scenario.live_version_id.is_not(None)))
    plain_lessons: list[StageLesson] = []
    for position, (code, name, goal, need, min_score, lessons) in enumerate(STAGES, start=1):
        stage = TrainingStage(tenant_id=tenant, position=position, code=code, name=name, goal=goal,
                              practice_scenario_id=scenario.id if scenario else None,
                              required_sessions=need, min_score=min_score)
        db.add(stage)
        db.flush()
        for i, (title, doc) in enumerate(lessons, start=1):
            linked = doc is not None and db.get(Document, (tenant, *doc)) is not None
            lesson = StageLesson(tenant_id=tenant, stage_id=stage.id, position=i, title=title,
                                 project_id=doc[0] if linked else None, document_id=doc[1] if linked else None)
            db.add(lesson)
            if not linked:
                plain_lessons.append(lesson)
    db.flush()
    for email, count in LESSONS_DONE.items():
        user = db.scalar(select(User).where(User.email == email, User.tenant_id == tenant))
        if user is not None:
            db.add_all(LessonCompletion(tenant_id=tenant, user_id=user.id, lesson_id=lesson.id)
                       for lesson in plain_lessons[:count])
    db.commit()
    print(f"tạo lộ trình {len(STAGES)} chặng")


# ---- Điểm từng câu trả lời (lượt sale) ----

def seed_turn_scores(db: Session, tenant: str) -> None:
    """Điểm từng lượt sale cho các phiên demo đã chấm (chưa có điểm lượt).

    Suy từ dữ liệu sẵn có của phiên: lượt nói sai thông tin rơi xuống dưới 30, lượt có bằng chứng
    «điểm trừ» lấy khoảng 60% điểm trục đó, lượt «điểm cộng» lấy điểm trục, còn lại lấy điểm tổng.
    Phiên chưa chấm (ví dụ phiên chat thật) giữ nguyên — pipeline chấm AI sẽ ghi điểm lượt sau.
    """
    rows = db.execute(
        select(SessionTurn, SessionScore)
        .join(SessionScore, SessionScore.session_id == SessionTurn.session_id)
        .where(SessionTurn.tenant_id == tenant, SessionTurn.speaker == "sale", SessionTurn.score.is_(None))
    ).all()
    if not rows:
        return
    ids = {t.session_id for t, _ in rows}
    axis = {(a.session_id, a.axis_key): (a.final_score if a.final_score is not None else a.machine_score)
            for a in db.scalars(select(SessionAxisScore).where(SessionAxisScore.session_id.in_(ids)))}
    evidence: dict[tuple[int, int], list[ScoreEvidence]] = {}
    for e in db.scalars(select(ScoreEvidence).where(ScoreEvidence.session_id.in_(ids))):
        evidence.setdefault((e.session_id, e.turn_no), []).append(e)
    wrong = set(db.execute(select(FactCheck.session_id, FactCheck.turn_no).where(
        FactCheck.session_id.in_(ids), FactCheck.verdict == "INCORRECT")).all())
    for turn, score in rows:
        key = (turn.session_id, turn.turn_no)
        total = score.total_final if score.total_final is not None else score.total_machine
        values = [axis.get((turn.session_id, e.axis_key), total) if e.verdict == "good"
                  else round(0.6 * axis.get((turn.session_id, e.axis_key), total)) for e in evidence.get(key, [])]
        value = round(sum(values) / len(values)) if values else total
        turn.score = min(value, 25) if key in wrong else max(0, min(100, value))
    db.commit()
    print(f"chấm điểm {len(rows)} lượt sale demo")
