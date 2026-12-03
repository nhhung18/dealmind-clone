from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

NotificationCategory = Literal["assignment", "feedback", "review", "scoring", "system_alert"]


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: str
    recipient_id: UUID
    sender_id: UUID | None
    category: NotificationCategory
    title: str
    body: str
    action_url: str | None
    reference_type: str | None
    reference_id: str | None
    is_read: bool
    read_at: datetime | None
    created_at: datetime


class NotificationListResponse(BaseModel):
    items: list[NotificationResponse]
    unread_count: int
    limit: int
    offset: int
    has_more: bool


class NotificationUnreadCount(BaseModel):
    unread_count: int


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=5000, description="Tin nhắn từ user")


class ChatResponse(BaseModel):
    response: str = Field(..., description="Phản hồi từ agent")
    analysis: str = Field(default="", description="Phân tích nội bộ")


class FactCheckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]
    session_date: date
    claim: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]


class FactCheckResponse(BaseModel):
    verdict: Literal["CORRECT", "INCORRECT", "NOT_FOUND", "UNVERIFIABLE"]
    document_id: str | None
    chunk_id: int | None
    source_path: str | None
    source_line: int | None
    evidence_quote: str | None
    explanation: str


class PingResponse(BaseModel):
    status: Literal["ok"]
    # Git SHA của bản đang chạy (build arg APP_VERSION khi deploy), "dev" khi chạy local
    version: str


# Email chuẩn hoá về chữ thường; CHECK trong bảng users cũng đòi như vậy.
Email = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_lower=True, min_length=3, max_length=254, pattern=r"^[^@\s]+@[^@\s]+$"),
]
Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]


class AuthUser(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    full_name: str
    role: Literal["trainee", "lead", "company_admin", "admin"]
    tenant_id: str
    tenant_name: str | None = None
    must_change_password: bool = False
    platform_access: str | None = None


class AuthResponse(BaseModel):
    token: str
    expires_at: datetime
    user: AuthUser


# ---- Quản trị tài khoản (admin) ----

# Vai trò trong một công ty — quản trị công ty cấp được; `admin` (quản trị hệ thống) thì không.
RoleName = Literal["trainee", "lead", "company_admin"]
FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]


class AdminUserCreate(BaseModel):
    # Tenant lấy từ admin đang đăng nhập, không nhận từ request.
    model_config = ConfigDict(extra="forbid")

    email: Email
    full_name: FullName
    role: RoleName
    password: Password


class AdminUserUpdate(BaseModel):
    """Chỉ gửi field muốn đổi. `is_active = false` là khoá tài khoản."""

    model_config = ConfigDict(extra="forbid")

    email: Email | None = None
    full_name: FullName | None = None
    role: RoleName | None = None
    is_active: bool | None = None


class AdminPasswordReset(BaseModel):
    model_config = ConfigDict(extra="forbid")

    password: Password


class AdminUser(BaseModel):
    id: UUID
    email: str
    full_name: str
    role: RoleName
    team_id: UUID | None
    team_name: str | None
    is_active: bool
    last_login_at: datetime | None
    created_at: datetime


# ---- Quản trị danh mục (admin): nhóm, dự án, tài liệu, chân dung khách, khung đánh giá, cấu hình, nhật ký ----
# Không model nào nhận tenant_id: tenant luôn lấy từ admin đang đăng nhập.

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
LongText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
ShortNote = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TeamCreate(_Input):
    name: Name
    lead_id: UUID | None = None


class TeamUpdate(_Input):
    """Chỉ gửi field muốn đổi; `lead_id: null` là bỏ trưởng nhóm."""

    name: Name | None = None
    lead_id: UUID | None = None


class TeamMemberAdd(_Input):
    user_id: UUID


class AdminTeam(BaseModel):
    id: UUID
    name: str
    lead_id: UUID | None
    lead_name: str | None
    member_count: int
    created_at: datetime
    project_ids: list[str] = Field(default_factory=list)


ProjectStatus = Literal["prep", "selling", "closed"]
# Loại sản phẩm của dự án — quyết định từ khóa phân loại và loại tài liệu bắt buộc (services/document_insights.py)
ProductType = Literal["real_estate", "vehicle", "general"]
# Mã dự án cũng là project_id trong front matter tài liệu RAG, nên chỉ nhận ký tự an toàn.
ProjectCode = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=2, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
]


class ProjectCreate(_Input):
    id: ProjectCode
    name: Name
    status: ProjectStatus = "prep"


class ProjectUpdate(_Input):
    name: Name | None = None
    status: ProjectStatus | None = None


class AdminProject(BaseModel):
    id: str
    name: str
    status: ProjectStatus
    created_at: datetime
    doc_kinds: list[str]  # loại của các tài liệu đã lập chỉ mục (tính độ phủ)
    product_type: ProductType = "general"  # lead chọn, hoặc tự nhận (product_source = "auto")
    product_source: Literal["lead", "auto"] = "auto"
    required_kinds: list[str] = Field(default_factory=list)  # loại bắt buộc theo loại sản phẩm
    doc_count: int
    persona_count: int
    scenario_count: int


class LeadProjectCreate(ProjectCreate):
    # Bỏ trống nếu lead chỉ phụ trách đúng 1 nhóm — hệ thống tự gán; phụ trách
    # nhiều nhóm thì phải chỉ rõ nhóm nào dùng dự án này.
    team_id: UUID | None = None


class LeadProject(BaseModel):
    id: str
    name: str
    status: ProjectStatus
    created_at: datetime


class ProjectDeleteResult(BaseModel):
    # "deleted": chưa có dữ liệu, xoá hẳn. "closed": còn tài liệu/kịch bản/phiên — tự chuyển Đã đóng.
    mode: Literal["deleted", "closed"]


DocKind = Literal["price_list", "sales_policy", "legal", "loan_policy", "specs", "warranty", "reference", "process",
                  "other"]


class DocumentUpdate(_Input):
    """Chỉ các cột admin quản lý. Tiêu đề, phiên bản, ngày hiệu lực lấy từ file nguồn khi ingest."""

    kind: DocKind | None = None
    must_read: bool | None = None
    read_minutes: int | None = Field(default=None, ge=1, le=600)
    summary: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None = None


class AdminDocument(BaseModel):
    project_id: str
    project_name: str
    id: str
    title: str
    version: str
    kind: DocKind
    effective_from: date
    effective_to: date
    source_path: str
    index_status: Literal["processing", "ready", "error"]
    index_error: str | None
    must_read: bool
    read_minutes: int | None
    summary: str | None
    updated_at: datetime
    chunk_count: int
    has_original: bool = False  # có file gốc trong object storage để tải về


class PersonaTraits(_Input):
    behavior_style: ShortNote | None = None
    buying_intent: ShortNote | None = None
    primary_objection: ShortNote | None = None
    background: ShortNote | None = None
    xung_ho: ShortNote | None = None


class PersonaCreate(_Input):
    project_id: str | None = None  # None = dùng cho mọi dự án
    name: Name
    description: LongText
    difficulty: int = Field(ge=1, le=3)
    traits: PersonaTraits = PersonaTraits()
    hidden_goal: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None = None
    is_active: bool = True


class PersonaUpdate(_Input):
    project_id: str | None = None
    name: Name | None = None
    description: LongText | None = None
    difficulty: int | None = Field(default=None, ge=1, le=3)
    traits: PersonaTraits | None = None
    hidden_goal: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None = None
    is_active: bool | None = None


class AdminPersona(BaseModel):
    id: UUID
    project_id: str | None
    project_name: str | None
    name: str
    description: str
    difficulty: int
    traits: dict[str, str]
    hidden_goal: str | None
    is_active: bool
    created_at: datetime
    session_count: int


AxisKey = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,63}$")]


class RubricBand(_Input):
    range: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]
    label: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    desc: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class RubricAxisIn(_Input):
    axis_key: AxisKey
    label: Name
    weight: int = Field(ge=0, le=100)
    description: LongText
    scale_min: int = Field(default=0, ge=0, le=999)
    scale_max: int = Field(default=100, ge=1, le=1000)
    scale_kind: Literal["numeric", "binary"] = "numeric"
    bands: list[RubricBand] = Field(default_factory=list, max_length=20)
    criteria: list["RubricCriterion"] = Field(default_factory=list, max_length=12)


class RubricCriterion(_Input):
    name: Name
    description: LongText
    source_quote: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""


class RubricSource(_Input):
    filename: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
    content: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40000)]
    warnings: list[Annotated[str, Field(max_length=1000)]] = Field(default_factory=list, max_length=20)
    excluded_metrics: list[Annotated[str, Field(max_length=1000)]] = Field(default_factory=list, max_length=20)


class RubricPenalty(_Input):
    rule: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    effect: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    note: ShortNote = ""


class RubricCreate(_Input):
    """Lưu bản nháp mới; áp dụng là thao tác riêng, phiên đã mở giữ phiên bản cũ."""

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)] | None = None
    pass_mark: int = Field(ge=0, le=1000)
    total_scale: int = Field(default=100, ge=1, le=1000)
    axes: list[RubricAxisIn] = Field(min_length=1, max_length=30)
    penalties: list[RubricPenalty] = Field(default_factory=list, max_length=20)
    source: RubricSource | None = None


class AdminRubricVersion(BaseModel):
    id: UUID
    name: str
    version: int
    is_active: bool
    published_at: datetime | None = None
    created_at: datetime
    created_by_name: str | None


class AdminRubric(AdminRubricVersion):
    pass_mark: int
    total_scale: int = 100
    penalties: list[RubricPenalty]
    axes: list[RubricAxisIn]
    source: RubricSource | None = None


class AdminRubricState(BaseModel):
    active: AdminRubric | None
    versions: list[AdminRubricVersion]


class SettingsUpdate(_Input):
    max_session_minutes: int | None = Field(default=None, ge=1, le=240)
    max_sessions_per_day: int | None = Field(default=None, ge=1, le=100)
    max_turns_per_session: int | None = Field(default=None, ge=1, le=500)
    review_margin: int | None = Field(default=None, ge=0, le=50)
    review_sample_pct: int | None = Field(default=None, ge=0, le=100)
    review_due_days: int | None = Field(default=None, ge=1, le=90)
    factcheck_sensitivity: Literal["low", "medium", "high"] | None = None
    block_without_required_docs: bool | None = None
    min_citations_per_comment: int | None = Field(default=None, ge=0, le=10)
    hide_rubric_from_trainee: bool | None = None


class AdminSettings(BaseModel):
    """Giá trị mặc định trùng server_default của bảng tenant_settings (khi tenant chưa lưu lần nào)."""

    max_session_minutes: int = 20
    max_sessions_per_day: int = 6
    max_turns_per_session: int = 40
    review_margin: int = 7
    review_sample_pct: int = 10
    review_due_days: int = 7
    factcheck_sensitivity: Literal["low", "medium", "high"] = "medium"
    block_without_required_docs: bool = False
    min_citations_per_comment: int = 1
    hide_rubric_from_trainee: bool = False
    # Chỉ đọc: quản trị nền tảng đặt theo hợp đồng (company_profiles); None = không tự xóa
    audio_retention_days: int | None = None
    data_retention_days: int | None = None
    updated_at: datetime | None = None
    updated_by_name: str | None = None


class AdminAuditEntry(BaseModel):
    id: int
    created_at: datetime
    actor_name: str | None  # None = hệ thống
    kind: Literal["score", "doc", "user", "config", "appeal", "scenario"]
    target_type: str
    target_id: str
    detail: str


# ---- Trưởng nhóm (lead) ----
# Lead chỉ đọc/ghi dữ liệu của sale thuộc các nhóm mình phụ trách; tenant lấy từ người đăng nhập.

AxisScores = dict[AxisKey, int | None]


class ProjectRef(BaseModel):
    id: str
    name: str


class LeadMember(BaseModel):
    id: UUID
    full_name: str
    email: str
    team_name: str
    months: int
    is_active: bool
    total_sessions: int
    sessions_week: int
    score: float | None  # trung bình các phiên gần nhất; None = chưa luyện
    axes: AxisScores | None
    info_errors: int  # nói sai thông tin trong 30 ngày
    last_session_at: datetime | None
    status: Literal["active", "idle", "risk"]
    certified: list[str]


class LeadTeam(BaseModel):
    pass_mark: float
    rubric_id: UUID | None = None
    rubric_version: int | None = None
    axis_labels: dict[str, str] = Field(default_factory=dict)
    team_names: list[str]
    selling_projects: list[ProjectRef]
    members: list[LeadMember]


QueueReason = Literal["borderline", "appeal", "sample", "flagged"]


class QueueItem(BaseModel):
    rubric_version: int | None = None
    pass_mark: float = 65
    id: int
    session_id: int
    trainee_id: UUID
    trainee_name: str
    scenario_name: str
    project_name: str
    channel: Literal["chat", "voice"]
    axes: AxisScores  # điểm máy
    total: float
    info_errors: int
    reason: QueueReason
    note: str | None
    enqueued_at: datetime
    due_at: datetime
    overdue: bool


class LeadQueue(BaseModel):
    pass_mark: float
    margin: int
    sessions_week: int  # phiên cả nhóm luyện trong 7 ngày
    reviewed_week: int  # mục bạn đã duyệt trong 7 ngày
    items: list[QueueItem]


class QueueApprove(_Input):
    ids: list[int] = Field(min_length=1, max_length=200)


class ApproveResult(BaseModel):
    approved: int


class SessionRow(BaseModel):
    id: int
    trainee_id: UUID
    trainee_name: str
    scenario_name: str
    started_at: datetime
    channel: Literal["chat", "voice"]
    total: float | None  # điểm chốt, hoặc điểm máy khi còn tạm
    score_status: Literal["provisional", "final"] | None


class SessionScoreOut(BaseModel):
    total_machine: float
    total_final: float | None
    status: Literal["provisional", "final"]
    confidence: Literal["low", "medium", "high"]
    info_errors: int
    finalized_at: datetime | None
    finalized_by_name: str | None


class SessionAxisOut(BaseModel):
    axis_key: AxisKey
    label: str
    scale_min: int = 0
    scale_max: int = 100
    scale_kind: Literal["numeric", "binary"] = "numeric"
    weight: int | None  # None: công ty ẩn chi tiết khung đánh giá với sale
    machine_score: int | None
    final_score: int | None
    not_assessed_reason: str | None = None
    good: int  # số dẫn chứng cộng
    bad: int


class EvidenceOut(BaseModel):
    axis_key: AxisKey
    verdict: Literal["good", "bad"]
    note: str


class FactCheckOut(BaseModel):
    verdict: Literal["CORRECT", "INCORRECT", "NOT_FOUND", "UNVERIFIABLE"]
    claim: str
    evidence_quote: str | None
    source_path: str | None
    source_line: int | None
    explanation: str


class TurnOut(BaseModel):
    turn_no: int
    speaker: Literal["customer", "sale"]
    text: str
    score: int | None  # lượt sale: điểm câu trả lời 0–100; None = chưa chấm
    has_audio: bool = False  # phòng gọi: có ghi âm lượt sale trong MinIO
    vision: dict | None = None
    evidence: list[EvidenceOut]
    fact_checks: list[FactCheckOut]


class OpenReview(BaseModel):
    id: int
    reason: QueueReason
    note: str | None
    due_at: datetime
    overdue: bool


class OverrideOut(BaseModel):
    axis_key: AxisKey
    old_score: int
    new_score: int
    reason: str
    by_name: str
    created_at: datetime


class SessionDetail(BaseModel):
    rubric_version: int | None = None
    rubric_id: UUID | None = None
    total_scale: int = 100
    customer_hangup_reason: Literal["abuse", "dissatisfied"] | None = None
    scoring_status: str = "pending"
    scoring_error: str | None = None
    id: int
    trainee_id: UUID
    trainee_name: str
    trainee_months: int
    scenario_name: str
    project_id: str
    project_name: str
    channel: Literal["chat", "voice"]
    mode: Literal["guided", "solo"]
    status: Literal["in_progress", "completed", "abandoned", "expired"]
    persona_name: str | None
    started_at: datetime
    ended_at: datetime | None
    pass_mark: float
    margin: float  # biên độ theo thang tổng của rubric đã ghim
    score: SessionScoreOut | None
    axes: list[SessionAxisOut]
    turns: list[TurnOut]
    review: OpenReview | None
    overrides: list[OverrideOut]
    # Ghi chú camera của Agent sau cuộc gọi (backend/services/vision_review.py) — không tính điểm
    vision_review: dict | None = None


class SessionReview(_Input):
    """Chốt điểm phiên. `scores` chỉ cần trục muốn đổi; đổi điểm thì bắt buộc có `reason`."""

    scores: dict[AxisKey, Annotated[int, Field(ge=0, le=1000)]] = Field(default_factory=dict)
    reason: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] | None = None
    feedback: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None = None


class FeedbackOverride(BaseModel):
    axis_key: AxisKey
    axis_label: str | None = None
    old_score: int
    new_score: int
    reason: str


class FeedbackEntry(BaseModel):
    id: int
    to_id: UUID
    to_name: str
    session_id: int | None
    body: str
    created_at: datetime
    read_at: datetime | None
    override: FeedbackOverride | None


class LeadFeedback(BaseModel):
    feedback_30d: int
    overrides_30d: int
    unread: int
    reviewed_30d: int  # phiên bạn đã chốt điểm trong 30 ngày
    override_rate: int | None  # % phiên bạn chốt có sửa điểm; None khi chưa chốt phiên nào
    entries: list[FeedbackEntry]


class FeedbackCreate(_Input):
    to_user: UUID
    session_id: int | None = None
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class ScenarioRef(BaseModel):
    id: UUID
    name: str
    project_id: str
    project_name: str


class AssignmentOut(BaseModel):
    scenario_version_id: UUID | None = None
    id: UUID
    trainee_id: UUID
    trainee_name: str
    scenario_id: UUID
    scenario_name: str
    project_name: str
    reason: str
    target_sessions: int
    done_sessions: int  # phiên đã hoàn thành gắn với bài này
    due_on: date
    created_at: datetime
    closed_at: datetime | None
    overdue: bool


class LeadAssignments(BaseModel):
    scenarios: list[ScenarioRef]
    assignments: list[AssignmentOut]


class AssignmentCreate(_Input):
    trainee_ids: list[UUID] = Field(min_length=1, max_length=50)
    scenario_id: UUID
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]
    target_sessions: int = Field(ge=1, le=20)
    due_on: date


class CreatedCount(BaseModel):
    created: int


class TeamOption(BaseModel):
    id: UUID
    name: str


class LeadScenario(BaseModel):
    id: UUID
    name: str
    project_id: str
    project_name: str
    team_id: UUID | None  # None = dùng chung toàn công ty
    team_name: str | None
    live_version: int | None
    latest_version: int | None
    latest_status: Literal["draft", "approved", "retired"] | None
    versions: int
    team_sessions: int
    open_assignments: int
    created_by_name: str
    created_at: datetime
    archived_at: datetime | None
    editable: bool
    briefing_mode: Literal["inherit", "on", "off"] = "inherit"
    # Kết quả cho sale nhóm bạn; None = theo dự án nhưng các nhóm của bạn đặt khác nhau
    briefing_on: bool | None = True
    has_claims: bool = False  # bản đang dùng kèm claim — không có thì sale thấy «chưa có dữ kiện»


class ProjectBriefing(BaseModel):
    team_id: UUID
    team_name: str
    project_id: str
    project_name: str
    enabled: bool


class LeadScenarios(BaseModel):
    teams: list[TeamOption]
    scenarios: list[LeadScenario]
    project_briefing: list[ProjectBriefing] = Field(default_factory=list)


class ScenarioUpdate(_Input):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)] | None = None
    team_id: UUID | None = None
    # Tài liệu hỗ trợ: inherit = theo dự án của nhóm sale; on/off = kịch bản này ghi đè
    briefing_mode: Literal["inherit", "on", "off"] | None = None


class ProjectBriefingUpdate(_Input):
    """Lead bật/tắt tài liệu hỗ trợ mặc định của một dự án cho riêng nhóm mình."""
    team_id: UUID
    project_id: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
    enabled: Annotated[bool, Field(strict=True)]



class Candidate(BaseModel):
    id: UUID
    full_name: str
    email: str
    created_at: datetime
    last_login_at: datetime | None
    hired_on: date | None


class LeadCandidates(BaseModel):
    teams: list[TeamOption]
    candidates: list[Candidate]


class CandidateApprove(_Input):
    team_id: UUID
    hired_on: date | None = None


class CertificationStatus(BaseModel):
    project_id: str
    certified: bool
    certified_at: datetime | None
    certified_by_name: str | None  # None + certified = hệ thống tự cấp
    sessions_counted: int  # số phiên gần nhất của dự án được xét
    avg_score: float | None
    score_ok: bool
    no_info_errors: bool
    reviewed: bool  # ít nhất một phiên đã qua tay người
    docs_read: int
    docs_required: int
    docs_ok: bool
    eligible: bool  # đủ cả bốn điều kiện


class CertificationMember(BaseModel):
    id: UUID
    full_name: str
    months: int
    is_active: bool
    projects: list[CertificationStatus]


class LeadCertifications(BaseModel):
    pass_mark: float
    sessions_required: int
    projects: list[ProjectRef]
    members: list[CertificationMember]


class CertificationGrant(_Input):
    user_id: UUID
    project_id: str


# ---- Sale tập sự (trainee) ----
# Chỉ dữ liệu của chính người đăng nhập; không endpoint nào nhận user_id từ request.


class Mentor(BaseModel):
    team_name: str | None
    lead_name: str | None


class InboxEntry(BaseModel):
    id: int
    from_name: str
    session_id: int | None
    body: str
    created_at: datetime
    read_at: datetime | None
    override: FeedbackOverride | None


class TraineeInbox(BaseModel):
    mentor: Mentor | None
    unread: int
    entries: list[InboxEntry]


class ChangedCount(BaseModel):
    changed: int


class StudyDocument(BaseModel):
    project_id: str
    project_name: str
    id: str
    title: str
    version: str
    kind: DocKind
    must_read: bool
    read_minutes: int | None
    summary: str | None
    effective_from: date
    effective_to: date
    read_at: datetime | None
    product_type: ProductType = "general"  # để hiện đúng tên loại tài liệu (bảng hàng căn hộ hay bảng giá xe)


class StudyDocuments(BaseModel):
    info_errors_30d: int
    documents: list[StudyDocument]


class StudyDocumentDetail(StudyDocument):
    content: str  # văn bản ghép từ các đoạn đã lập chỉ mục (Markdown đơn giản)


class MySessionRow(BaseModel):
    scoring_status: str = "pending"
    scoring_error: str | None = None
    id: int
    scenario_name: str
    project_name: str
    started_at: datetime
    ended_at: datetime | None = None
    channel: Literal["chat", "voice"]
    total: float | None
    pass_mark: float | None = None  # ngưỡng quy đổi /100 của rubric đã ghim
    rubric_version: int | None = None
    score_status: Literal["provisional", "final"] | None
    info_errors: int
    # Chân dung khách đã dùng cho phiên — snapshot JSON trên session, không phải bảng riêng.
    persona_name: str | None = None
    persona_context: str | None = None  # "hoàn cảnh" của khách, nếu persona có khai báo


class ReportEvidence(EvidenceOut):
    rewrite: str | None  # gợi ý viết lại — chỉ hiện ở báo cáo của sale


class ReportTurn(TurnOut):
    evidence: list[ReportEvidence]


class SessionReport(SessionDetail):
    turns: list[ReportTurn]
    can_appeal: bool


class AppealCreate(_Input):
    note: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=1000)]


class ProgressPoint(BaseModel):
    session_id: int
    started_at: datetime
    total: float
    axes: AxisScores


class TraineeProgress(BaseModel):
    pass_mark: float
    rubric_id: UUID | None = None
    rubric_version: int | None = None
    axis_labels: dict[str, str] = Field(default_factory=dict)
    points: list[ProgressPoint]  # cũ nhất trước


class MyCertification(BaseModel):
    project_id: str
    project_name: str
    certified: bool
    certified_at: datetime | None
    sessions_counted: int
    avg_score: float | None
    score_ok: bool
    no_info_errors: bool
    reviewed: bool
    docs_read: int
    docs_required: int
    docs_ok: bool
    eligible: bool


class MyCertifications(BaseModel):
    pass_mark: float
    sessions_required: int
    projects: list[MyCertification]


class PathLesson(BaseModel):
    id: UUID
    title: str
    project_id: str | None  # bài gắn tài liệu: xong khi đã đọc tài liệu đó
    document_id: str | None
    done: bool


class PathStage(BaseModel):
    id: UUID
    code: str
    name: str
    goal: str
    state: Literal["done", "current", "locked"]
    lessons: list[PathLesson]
    scenario_id: UUID | None
    scenario_name: str | None
    sessions_done: int  # phiên đạt điểm tối thiểu trên kịch bản của chặng
    sessions_required: int
    min_score: int


class TrainingPath(BaseModel):
    stages: list[PathStage]


class MyAssignment(BaseModel):
    scenario_id: UUID
    scenario_version_id: UUID | None = None
    id: UUID
    scenario_name: str
    project_id: str
    project_name: str
    assigned_by_name: str
    reason: str
    target_sessions: int
    done_sessions: int
    due_on: date
    overdue: bool
    # Tài liệu hỗ trợ trước cuộc gọi (chỉ danh mục phòng luyện điền): on · off (lead tắt) · no_data
    support: Literal["on", "off", "no_data"] | None = None


class CatalogPersona(BaseModel):
    id: UUID
    name: str
    description: str
    project_id: str | None
    project_name: str | None  # None = dùng cho mọi dự án
    difficulty: int
    primary_objection: str | None
    attempts: int  # số phiên bạn đã luyện với chân dung này
    best: float | None  # điểm cao nhất của bạn
    recommended: str | None  # lý do đề xuất (bài trưởng nhóm giao)
    traits: PersonaTraits = Field(default_factory=PersonaTraits)
    matrix: dict[str, str] | None = None


class ProjectRef(BaseModel):
    scenarios: list[dict] = Field(default_factory=list)
    assignments: list[MyAssignment] = Field(default_factory=list)
    id: str
    name: str


class CatalogRubricAxis(BaseModel):
    axis_key: AxisKey
    label: str
    description: str | None  # None khi công ty ẩn chi tiết khung đánh giá
    weight: int | None
    scale_min: int = 0
    scale_max: int = 100
    scale_kind: Literal["numeric", "binary"] = "numeric"


class CatalogRubric(BaseModel):
    """Khung đánh giá đang dùng — hiện làm «mục tiêu phiên» trong phòng luyện."""

    pass_mark: int
    total_scale: int = 100
    hidden: bool
    axes: list[CatalogRubricAxis]


class TraineeCatalog(BaseModel):
    personas: list[CatalogPersona]
    assignments: list[MyAssignment]
    projects: list[ProjectRef] = Field(default_factory=list)
    rubric: CatalogRubric | None = None


class PracticeStart(_Input):
    assignment_id: UUID | None = None
    scenario_id: UUID | None = None
    project_id: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
    channel: Literal["chat", "voice"]
    mode: Literal["guided", "solo"] = "solo"
    persona_id: UUID | None = None


class PracticeStarted(BaseModel):
    id: int
    scenario_name: str
    assignment_id: UUID | None


class PracticeTurn(_Input):
    speaker: Literal["customer", "sale"]
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
    hint_level: int | None = Field(default=None, ge=0, le=3)  # mức gợi ý đã mở (chế độ có trợ giúp)
    started_ms: int | None = Field(default=None, ge=0)  # mốc tính từ đầu phiên (phòng gọi)
    duration_ms: int | None = Field(default=None, ge=0)
    interrupted: bool = False


class TurnAdded(BaseModel):
    turn_no: int


class PracticeEnd(_Input):
    status: Literal["completed", "abandoned"] = "completed"


# ---- Phòng luyện tin nhắn (AI customer + fact-check) ----

class ChatPersonaOut(BaseModel):
    id: str
    name: str
    description: str
    difficulty: int


CustomerExpression = Literal["neutral", "interested", "confused", "skeptical", "angry"]


class ChatCustomerTurnOut(BaseModel):
    text: str
    turn_no: int
    expression: CustomerExpression = "neutral"


class PracticeChatStartRequest(_Input):
    assignment_id: UUID | None = None
    scenario_id: UUID | None = None
    model_config = ConfigDict(extra="forbid")

    project_id: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
    persona_id: UUID
    mode: Literal["guided", "solo"]
    session_date: date
    channel: Literal["chat", "voice"] = "chat"
    audio_consent: Annotated[bool, Field(strict=True)] = False
    image_consent: Annotated[bool, Field(strict=True)] = False


class PracticeBriefingRequest(_Input):
    """Tờ phao trước cuộc gọi: cùng bộ chọn với lúc mở phiên, để đọc đúng kịch bản phiên sẽ ghim."""
    model_config = ConfigDict(extra="forbid")

    project_id: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
    persona_id: UUID
    assignment_id: UUID | None = None
    scenario_id: UUID | None = None
    session_date: date


class PracticeCoachHint(BaseModel):
    level: Literal[1, 3]
    version_id: str
    node_key: str
    for_turn_no: int
    title: str
    text: str


class PracticeChatStartResponse(BaseModel):
    session_id: int
    persona: ChatPersonaOut
    customer: ChatCustomerTurnOut | None = None
    next_turn_no: int = 1
    hint: PracticeCoachHint | None = None
    done: bool = False


class PracticeChatTurnRequest(_Input):
    model_config = ConfigDict(extra="forbid")

    sale_text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
    expected_turn_no: int = Field(ge=1, le=200)
    hint_level: int | None = Field(default=None, ge=0, le=3)


class PracticeChatTurnResponse(BaseModel):
    """Chỉ lời khách: fact-check có trích dẫn chạy ở tiến trình hậu kiểm, xem trong báo cáo phiên."""

    sale_turn_no: int
    customer: ChatCustomerTurnOut
    done: bool = False
    customer_hangup_reason: Literal["abuse", "dissatisfied"] | None = None
    hint: PracticeCoachHint | None = None


class PracticeChatEndRequest(_Input):
    model_config = ConfigDict(extra="forbid")


class PracticeChatEndResponse(BaseModel):
    session_id: int
    status: str
    scoring_status: Literal["pending", "scored", "error", "skipped"]
    scoring_error: str | None = None


# ---- Lộ trình huấn luyện (quản trị công ty) ----

PathCode = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=12)]
PathName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
PathGoal = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=500)]
LessonTitle = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200)]
RefId = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]


class PathStageIn(_Input):
    code: PathCode
    name: PathName
    goal: PathGoal
    practice_scenario_id: UUID | None = None
    required_sessions: int = Field(ge=1, le=50)
    min_score: int = Field(ge=0, le=100)


class PathStageUpdate(_Input):
    """Chỉ field gửi lên mới đổi; `practice_scenario_id: null` gỡ kịch bản luyện."""

    code: PathCode | None = None
    name: PathName | None = None
    goal: PathGoal | None = None
    practice_scenario_id: UUID | None = None
    required_sessions: int | None = Field(default=None, ge=1, le=50)
    min_score: int | None = Field(default=None, ge=0, le=100)


class PathLessonIn(_Input):
    title: LessonTitle
    project_id: RefId | None = None  # bài gắn tài liệu: cần cả dự án và tài liệu
    document_id: RefId | None = None


class PathLessonUpdate(_Input):
    title: LessonTitle | None = None
    project_id: RefId | None = None
    document_id: RefId | None = None


class PathMove(_Input):
    direction: Literal["up", "down"]


class AdminPathLesson(BaseModel):
    id: UUID
    position: int
    title: str
    project_id: str | None
    document_id: str | None
    document_title: str | None


class AdminPathStage(BaseModel):
    id: UUID
    position: int
    code: str
    name: str
    goal: str
    practice_scenario_id: UUID | None
    practice_scenario_name: str | None
    required_sessions: int
    min_score: int
    lessons: list[AdminPathLesson]


class PathScenarioOption(BaseModel):
    id: UUID
    name: str
    project_name: str


class PathDocumentOption(BaseModel):
    project_id: str
    id: str
    title: str
    project_name: str


class AdminPath(BaseModel):
    stages: list[AdminPathStage]
    scenarios: list[PathScenarioOption]
    documents: list[PathDocumentOption]
