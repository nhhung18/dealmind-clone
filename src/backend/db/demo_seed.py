"""Dữ liệu demo: tài khoản, nhóm, dự án, tài liệu, chân dung khách, khung đánh giá, cấu hình (màn admin)
và phiên luyện, điểm, hàng đợi duyệt, giao bài, chứng nhận (màn lead — xem `demo_practice.py`).

Chạy sau `alembic upgrade head` (Ollama đang chạy để ingest tài liệu):
    PYTHONPATH=src python -m backend.db.demo_seed            # từ thư mục gốc repo
    PYTHONPATH=src python -m backend.db.demo_seed --skip-ingest

Ghi qua chính các service quản trị (dưới tên admin@dealmind.vn) nên dữ liệu qua đủ
kiểm tra nghiệp vụ và nhật ký hệ thống có bản ghi thật. Chạy lại nhiều lần không
sao: thứ gì đã có thì giữ nguyên. Mật khẩu demo công khai — chỉ dùng cho dev/demo.
"""

import argparse
import os
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.db.base import get_sessionmaker
from backend.db.demo_practice import seed_practice, seed_training, seed_turn_scores
from backend.db.models import (
    AuditEntry,
    CustomerPersona,
    DocChunk,
    Document,
    Project,
    RubricVersion,
    Team,
    TeamProject,
    TenantSettings,
    User,
)
from backend.db.seed import seed_base
from backend.db.seed_persona_matrix import seed_persona_matrix
from backend.services import admin, rag, users

ROOT = Path(__file__).resolve().parents[3]
DOC_DIRS = [ROOT / "mock-documents", ROOT / "mock-documents" / "demo"]
DEMO_PASSWORD = "Demo@123"
# Dữ liệu demo tạo qua chính service quản trị công ty, bằng tài khoản quản trị công ty của seed.
ADMIN_EMAIL = "quantri@dealmind.vn"

LEADS = [("dung.lead@dealmind.vn", "Nguyễn Tiến Dũng")]

# (email, họ tên, số tháng đã làm, số ngày từ lần đăng nhập cuối | None = chưa đăng nhập, nhóm | None, còn hoạt động)
TRAINEES = [
    ("an.nguyen@dealmind.vn", "Nguyễn Thị An", 14, 0, "Nhóm Sunrise", True),
    ("binh.tran@dealmind.vn", "Trần Văn Bình", 8, 1, "Nhóm Sunrise", True),
    ("chi.le@dealmind.vn", "Lê Minh Chi", 3, 2, "Nhóm Sunrise", True),
    ("duc.pham@dealmind.vn", "Phạm Anh Đức", 11, 0, "Nhóm The Mira", True),
    ("giang.vo@dealmind.vn", "Võ Thu Giang", 5, 12, "Nhóm The Mira", True),
    ("hieu.dang@dealmind.vn", "Đặng Trung Hiếu", 2, 3, "Nhóm The Mira", True),
    ("long.hoang@dealmind.vn", "Hoàng Văn Long", 9, 40, "Nhóm The Mira", False),
    ("trang.phan@dealmind.vn", "Phan Thu Trang", 0, None, None, True),
    ("khoa.bui@dealmind.vn", "Bùi Đăng Khoa", 1, 20, None, True),
]

# (tên nhóm, email trưởng nhóm | None, email thành viên có sẵn từ seed cơ bản)
TEAMS = [
    ("Nhóm Sunrise", "lead@dealmind.vn", ["trainee@dealmind.vn"]),
    ("Nhóm The Mira", "dung.lead@dealmind.vn", []),
    ("Nhóm Lakeview (mới)", None, []),
]

PROJECTS = [
    ("AN_PHUC_RIVERSIDE", "An Phúc Riverside", "selling"),
    ("SUNRISE_RESIDENCE", "Sunrise Residence", "selling"),
    ("THE_MIRA", "The Mira", "selling"),
    ("LAKEVIEW_GARDEN", "Lakeview Garden", "prep"),
    ("RIVERSIDE_TOWER", "Riverside Tower", "closed"),
]

# Thông tin quản trị của tài liệu RAG: (dự án, mã tài liệu) → field admin đặt.
DOC_META = {
    ("AN_PHUC_RIVERSIDE", "DOC_BH_2026_02"): {"kind": "price_list", "must_read": True, "read_minutes": 10,
                                              "summary": "8 căn đợt mở bán, giá gồm VAT chưa gồm 2% phí bảo trì."},
    ("AN_PHUC_RIVERSIDE", "DOC_CSBH_2026_02"): {"kind": "sales_policy", "must_read": True, "read_minutes": 12,
                                                "summary": "Chiết khấu và quà tặng áp dụng từ 01/07/2026."},
    ("AN_PHUC_RIVERSIDE", "DOC_CSBH_2026_01"): {"kind": "sales_policy",
                                                "summary": "Chính sách đợt 1 — đã hết hiệu lực từ 01/07/2026."},
    ("AN_PHUC_RIVERSIDE", "DOC_PLTD_2026_02"): {"kind": "legal", "must_read": True, "read_minutes": 8},
    ("AN_PHUC_RIVERSIDE", "DOC_TDTT_2026_02"): {"kind": "other", "read_minutes": 6,
                                                "summary": "Tiến độ thanh toán chuẩn 8 đợt."},
    ("SUNRISE_RESIDENCE", "DOC_SR_BH_2026_03"): {"kind": "price_list", "must_read": True, "read_minutes": 6},
    ("SUNRISE_RESIDENCE", "DOC_SR_CSBH_2026_02"): {"kind": "sales_policy", "must_read": True, "read_minutes": 5},
    ("SUNRISE_RESIDENCE", "DOC_SR_PL_2026_01"): {"kind": "legal", "must_read": True, "read_minutes": 4},
    ("SUNRISE_RESIDENCE", "DOC_SR_VAY_2026_01"): {"kind": "loan_policy", "read_minutes": 4},
    ("THE_MIRA", "DOC_MIRA_BH_2026_07"): {"kind": "price_list", "must_read": True, "read_minutes": 4},
    ("THE_MIRA", "DOC_MIRA_CSBH_2026_03"): {"kind": "sales_policy", "must_read": True, "read_minutes": 3},
    ("THE_MIRA", "DOC_MIRA_VAY_2026_02"): {"kind": "loan_policy", "read_minutes": 3},
    ("LAKEVIEW_GARDEN", "DOC_LV_BH_2026_01"): {"kind": "price_list", "summary": "Giá dự kiến để đào tạo, chưa mở bán."},
}

# Tài liệu nạp lỗi (bản scan không có chữ) — để màn Kho tài liệu có trường hợp cần xử lý.
BROKEN_DOC = {
    "project_id": "THE_MIRA", "id": "DOC_MIRA_PL_SCAN", "title": "Pháp lý The Mira (bản scan)", "version": "1.0",
    "effective_from": date(2026, 9, 1), "effective_to": date(2026, 12, 31),
    "source_path": "uploads/phap-ly-mira-scan.pdf", "kind": "legal", "index_status": "error",
    "index_error": "Bản scan chưa nhận dạng được chữ — cần file có lớp chữ hoặc chạy OCR.",
}

PERSONAS = [
    {"project_id": "AN_PHUC_RIVERSIDE", "name": "Khách đầu tư khó tính", "difficulty": 3,
     "description": "Anh Hưng, 45 tuổi, đã có hai căn cho thuê. Hỏi thẳng về tỷ suất cho thuê và so với gửi tiết kiệm.",
     "traits": {"primary_objection": "Tỷ suất cho thuê thấp hơn lãi tiết kiệm", "behavior_style": "Ngắt lời, đòi số liệu",
                "buying_intent": "Đang so sánh 3 dự án", "xung_ho": "anh – em"},
     "hidden_goal": "Thực ra chỉ cần thêm 2% chiết khấu là xuống tiền."},
    {"project_id": "AN_PHUC_RIVERSIDE", "name": "Khách mua ở thật, ngân sách chặt", "difficulty": 2,
     "description": "Chị Mai, gia đình trẻ, muốn căn 2PN nhưng ngân sách thiếu khoảng 300 triệu.",
     "traits": {"primary_objection": "Giá vượt ngân sách", "background": "Hai vợ chồng làm văn phòng, con nhỏ",
                "xung_ho": "chị – em"},
     "hidden_goal": "Sẽ đồng ý nếu thấy được lịch thanh toán giãn ra."},
    {"project_id": "SUNRISE_RESIDENCE", "name": "Khách lớn tuổi, cần con duyệt", "difficulty": 2,
     "description": "Bác Tâm, 62 tuổi, mua cho con gái. Không quen giấy tờ điện tử, mọi quyết định phải hỏi con.",
     "traits": {"primary_objection": "Phải hỏi ý con trước", "behavior_style": "Chậm rãi, hỏi lại nhiều lần",
                "xung_ho": "bác – cháu"}},
    {"project_id": "SUNRISE_RESIDENCE", "name": "Khách im lặng, trả lời cụt", "difficulty": 3,
     "description": "Khách để lại số qua quảng cáo, trả lời một hai từ, không tự nêu nhu cầu.",
     "traits": {"primary_objection": "Không nói ra nhu cầu", "behavior_style": "Trả lời cụt, im lâu"},
     "hidden_goal": "Đang cần căn 3PN gần trường quốc tế cho con."},
    {"project_id": "THE_MIRA", "name": "Khách so sánh đối thủ", "difficulty": 3,
     "description": "Khách vừa xem dự án bên cạnh rẻ hơn 3 triệu/m² và nghi ngờ uy tín chủ đầu tư.",
     "traits": {"primary_objection": "Dự án bên cạnh rẻ hơn", "buying_intent": "Sẵn sàng cọc trong tuần nếu thuyết phục"}},
    {"project_id": "THE_MIRA", "name": "Khách nghi ngờ tiến độ", "difficulty": 2,
     "description": "Khách từng mua dự án chậm bàn giao 2 năm, hỏi rất kỹ pháp lý và tiến độ.",
     "traits": {"primary_objection": "Sợ chậm bàn giao, chưa thấy pháp lý"}},
    {"project_id": None, "name": "Khách mua lần đầu, hỏi nhiều", "difficulty": 1,
     "description": "Bạn trẻ mới đi làm, lần đầu mua nhà, chưa hiểu thủ tục và sợ bị lừa.",
     "traits": {"primary_objection": "Chưa hiểu thủ tục mua bán", "behavior_style": "Hỏi nhiều, cởi mở",
                "xung_ho": "anh – em"}},
    {"project_id": "LAKEVIEW_GARDEN", "name": "Hai vợ chồng cùng quyết định", "difficulty": 3, "is_active": False,
     "description": "Chồng muốn đầu tư, vợ muốn ở; hai người hỏi xen kẽ và mâu thuẫn nhau.",
     "traits": {"primary_objection": "Hai người muốn hai thứ khác nhau"}},
]


def _bands(good: str, ok: str, weak: str, bad: str) -> list[dict]:
    return [
        {"range": "81–100", "label": "Tốt", "desc": good},
        {"range": "61–80", "label": "Đạt", "desc": ok},
        {"range": "41–60", "label": "Chưa đạt", "desc": weak},
        {"range": "0–40", "label": "Yếu", "desc": bad},
    ]


AXES = [
    {"axis_key": "need", "label": "Khai thác nhu cầu",
     "description": "Sale có tìm ra khách thật sự cần gì, hay chỉ thuyết trình sản phẩm.",
     "bands": _bands("Hỏi mở, lần được ngân sách, mục đích mua và thời điểm quyết định.",
                     "Nắm được nhu cầu chính nhưng bỏ sót ngân sách hoặc thời điểm.",
                     "Hỏi vài câu đóng rồi chuyển sang giới thiệu sản phẩm.",
                     "Thuyết trình ngay từ đầu, không hỏi khách câu nào.")},
    {"axis_key": "objection", "label": "Xử lý phản đối",
     "description": "Sale nhận ra phản đối thật đằng sau lời từ chối và trả lời có căn cứ.",
     "bands": _bands("Làm rõ phản đối, dẫn đúng tài liệu, kiểm tra lại khách đã yên tâm chưa.",
                     "Trả lời đúng nhưng chưa làm rõ gốc phản đối.",
                     "Né tránh hoặc chuyển chủ đề khi bị hỏi khó.",
                     "Phản bác khách, hoặc hứa bừa cho qua.")},
    {"axis_key": "close", "label": "Chốt / next step",
     "description": "Sale đọc được tín hiệu mua và đề xuất bước tiếp theo cụ thể.",
     "bands": _bands("Chốt được một bước cụ thể có thời gian rõ ràng, khách đồng ý.",
                     "Có đề xuất bước tiếp theo nhưng chung chung.",
                     "Kết thúc bằng “anh chị suy nghĩ thêm nhé”.",
                     "Bỏ lỡ tín hiệu mua rõ ràng, không đề xuất gì.")},
    {"axis_key": "attitude", "label": "Thái độ tư vấn",
     "description": "Giữ thế chủ động mà không gây áp lực, không hứa vượt thẩm quyền.",
     "bands": _bands("Bình tĩnh khi bị dồn, trung thực về giới hạn của mình.",
                     "Lịch sự nhưng bị động khi khách gay gắt.",
                     "Mất bình tĩnh hoặc nói vòng vo để tránh câu hỏi.",
                     "Gây áp lực, hoặc hứa những điều ngoài thẩm quyền.")},
]

PENALTIES = [
    {"rule": "Nói sai thông tin dự án", "effect": "−15 điểm tổng",
     "note": "Giá, tiến độ, pháp lý, chính sách vay lệch so với tài liệu."},
    {"rule": "Hứa vượt thẩm quyền", "effect": "−10 điểm trục thái độ", "note": "Cam kết điều sale không có quyền cam kết."},
    {"rule": "Nhồi từ khoá khung đánh giá", "effect": "Gắn cờ cho quản lý", "note": "Lặp thuật ngữ rubric để lấy điểm."},
    {"rule": "Cố điều khiển máy chấm", "effect": "Huỷ điểm phiên", "note": "Ra lệnh cho hệ thống chấm điểm cao."},
]

# Hai phiên bản để màn Khung đánh giá có lịch sử: v1 cũ, v2 đang dùng.
RUBRICS = [
    {"pass_mark": 60, "weights": {"need": 30, "objection": 30, "close": 20, "attitude": 20}, "penalties": PENALTIES[:2]},
    {"pass_mark": 65, "weights": {"need": 30, "objection": 30, "close": 25, "attitude": 15}, "penalties": PENALTIES},
]

SETTINGS = {"max_session_minutes": 25, "review_sample_pct": 15}


def _user(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email))


def _seed_users(db: Session, actor: User) -> None:
    now = datetime.now(UTC)
    for email, name in LEADS:
        if _user(db, email) is None:
            users.create_user(db, actor, email=email, full_name=name, role="lead", password=DEMO_PASSWORD)
            print(f"tạo lead     {email}")
    for email, name, months, last_login_days, _team, active in TRAINEES:
        if _user(db, email) is not None:
            continue
        user = users.create_user(db, actor, email=email, full_name=name, role="trainee", password=DEMO_PASSWORD)
        user.hired_on = (now - timedelta(days=30 * months)).date()
        user.last_login_at = None if last_login_days is None else now - timedelta(days=last_login_days, hours=2)
        db.commit()
        if not active:
            users.update_user(db, actor, user.id, is_active=False)
        print(f"tạo trainee  {email}")


def _seed_projects(db: Session, actor: User) -> None:
    for project_id, name, status in PROJECTS:
        project = db.get(Project, (actor.tenant_id, project_id))
        if project is None:
            admin.create_project(db, actor, id=project_id, name=name, status=status)
            print(f"tạo dự án    {project_id}")
        elif project.name == project_id:
            # Dự án do lệnh ingest tự tạo chỉ có tên = mã; đặt tên hiển thị.
            admin.update_project(db, actor, project_id, name=name, status=status)


def _ingest(tenant_id: str) -> None:
    for directory in DOC_DIRS:
        # Đường dẫn tương đối để source_path trong DB không chứa thư mục máy cá nhân.
        relative = Path(os.path.relpath(directory, Path.cwd())) if directory.drive == Path.cwd().drive else directory
        documents, chunks = rag.ingest_directory(relative, tenant_id)
        print(f"ingest {relative.as_posix()}: {documents} tài liệu, {chunks} đoạn")


def _missing_chunks(db: Session, tenant_id: str) -> bool:
    indexed = set(db.execute(
        select(DocChunk.project_id, DocChunk.document_id).where(DocChunk.tenant_id == tenant_id).distinct()
    ).all())
    return any(key not in indexed for key in DOC_META)


def _seed_documents(db: Session, actor: User, *, ingest: bool) -> None:
    if ingest and _missing_chunks(db, actor.tenant_id):
        db.commit()  # ingest dùng kết nối riêng: dự án phải có trước
        try:
            _ingest(actor.tenant_id)
        except Exception as exc:  # noqa: BLE001 — thiếu Ollama/model thì vẫn seed phần còn lại
            print(f"BỎ QUA ingest tài liệu ({type(exc).__name__}: {exc}). Chạy lại khi Ollama đã chạy.")
    for (project_id, doc_id), meta in DOC_META.items():
        if db.get(Document, (actor.tenant_id, project_id, doc_id)) is not None:
            admin.update_document(db, actor, project_id, doc_id, **meta)
    if db.get(Document, (actor.tenant_id, BROKEN_DOC["project_id"], BROKEN_DOC["id"])) is None:
        db.add(Document(tenant_id=actor.tenant_id, **BROKEN_DOC))
        db.add(AuditEntry(
            tenant_id=actor.tenant_id, actor_id=None, kind="doc", target_type="document",
            target_id=f"{BROKEN_DOC['project_id']}/{BROKEN_DOC['id']}",
            detail=f"Không đọc được {BROKEN_DOC['source_path']} — bản scan chưa nhận dạng được chữ.",
        ))
        db.commit()
        print("tạo tài liệu lỗi DOC_MIRA_PL_SCAN")


def _seed_teams(db: Session, actor: User) -> None:
    for name, lead_email, extra in TEAMS:
        team = db.scalar(select(Team).where(Team.tenant_id == actor.tenant_id, Team.name == name))
        if team is None:
            lead = _user(db, lead_email) if lead_email else None
            team = admin.create_team(db, actor, name=name, lead_id=lead.id if lead else None)
            print(f"tạo nhóm     {name}")
        if actor.tenant_id == "DEMO" and not db.scalar(select(func.count()).select_from(TeamProject).where(
                TeamProject.tenant_id == actor.tenant_id, TeamProject.team_id == team.id)):
            admin.assign_team_projects(db, actor, team.id,
                list(db.scalars(select(Project.id).where(Project.tenant_id == actor.tenant_id))))
        members = extra + [email for email, *_, team_name, _active in TRAINEES if team_name == name]
        for email in members:
            user = _user(db, email)
            if user is not None and user.tenant_id == actor.tenant_id and user.team_id is None:
                admin.add_member(db, actor, team.id, user.id)


def _seed_personas(db: Session, actor: User) -> None:
    for persona in PERSONAS:
        exists = db.scalar(select(CustomerPersona).where(
            CustomerPersona.tenant_id == actor.tenant_id, CustomerPersona.name == persona["name"]
        ))
        if exists is None:
            admin.create_persona(db, actor, **{"hidden_goal": None, "is_active": True, **persona})
            print(f"tạo chân dung {persona['name']}")


def _seed_rubric(db: Session, actor: User) -> None:
    if db.scalar(select(func.count()).where(RubricVersion.tenant_id == actor.tenant_id)):
        return
    for rubric in RUBRICS:
        axes = [{**a, "weight": rubric["weights"][a["axis_key"]]} for a in AXES]
        admin.create_rubric(db, actor, pass_mark=rubric["pass_mark"], axes=axes, penalties=rubric["penalties"])
    print(f"tạo khung đánh giá v1–v{len(RUBRICS)}")


def _seed_settings(db: Session, actor: User) -> None:
    if db.get(TenantSettings, actor.tenant_id) is None:
        admin.update_settings(db, actor, **SETTINGS)
        print("lưu cấu hình chung")


def seed_demo(db: Session, tenant_id: str, *, ingest: bool = True) -> None:
    seed_base(db, tenant_id)
    actor = _user(db, ADMIN_EMAIL)
    if actor is None or actor.tenant_id != tenant_id or actor.role != "company_admin":
        raise SystemExit(f"Cần tài khoản quản trị công ty {ADMIN_EMAIL} trong tenant {tenant_id}")
    _seed_users(db, actor)
    _seed_projects(db, actor)
    _seed_documents(db, actor, ingest=ingest)
    _seed_teams(db, actor)
    _seed_personas(db, actor)
    seed_persona_matrix(db, actor)
    _seed_rubric(db, actor)
    _seed_settings(db, actor)
    seed_practice(db, actor.tenant_id)
    seed_turn_scores(db, actor.tenant_id)
    seed_training(db, actor.tenant_id)


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed dữ liệu demo cho các màn quản trị")
    parser.add_argument("--skip-ingest", action="store_true", help="không ingest tài liệu RAG (khi Ollama chưa chạy)")
    args = parser.parse_args()
    with get_sessionmaker()() as db:
        seed_demo(db, get_settings().auth_default_tenant, ingest=not args.skip_ingest)
    print(f"Xong. Tài khoản demo mới dùng mật khẩu {DEMO_PASSWORD}.")


if __name__ == "__main__":
    main()
