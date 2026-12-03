/** Kiểu dữ liệu các API quản trị danh mục (`/api/v1/admin/*`) — khớp `backend/models/schemas.py`. */

/** "HH:mm · dd/MM/yyyy" theo giờ Việt Nam, giống nhau ở server và trình duyệt. */
export function formatDateTime(iso: string): string {
  return new Intl.DateTimeFormat("vi-VN", {
    timeZone: "Asia/Ho_Chi_Minh",
    hour: "2-digit",
    minute: "2-digit",
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  }).format(new Date(iso));
}

export function formatDate(iso: string): string {
  return new Intl.DateTimeFormat("vi-VN", { timeZone: "Asia/Ho_Chi_Minh", dateStyle: "short" }).format(new Date(iso));
}

/** "mm:ss" — khoảng thời gian một phiên; "—" khi phiên chưa kết thúc (không có `ended_at`). */
export function formatDurationShort(startIso: string, endIso: string | null): string {
  if (!endIso) return "—";
  const sec = Math.max(0, Math.round((Date.parse(endIso) - Date.parse(startIso)) / 1000));
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

/** "5 phút trước" / "3 giờ trước" / "2 ngày trước"; quá 14 ngày thì trả về `formatDate`. */
export function formatRelative(iso: string): string {
  const sec = Math.max(0, Math.round((Date.now() - Date.parse(iso)) / 1000));
  if (sec < 60) return "vừa xong";
  const min = Math.floor(sec / 60);
  if (min < 60) return `${min} phút trước`;
  const hr = Math.floor(min / 60);
  if (hr < 24) return `${hr} giờ trước`;
  const day = Math.floor(hr / 24);
  if (day < 14) return `${day} ngày trước`;
  return formatDate(iso);
}

/* ---- Nhóm ---- */

export type AdminTeam = {
  project_ids: string[];
  id: string;
  name: string;
  lead_id: string | null;
  lead_name: string | null;
  member_count: number;
  created_at: string;
};

/* ---- Dự án ---- */

export type ProjectStatus = "prep" | "selling" | "closed";

export type AdminProject = {
  id: string;
  name: string;
  status: ProjectStatus;
  created_at: string;
  doc_kinds: DocKind[];
  /** Loại sản phẩm: lead chọn (`lead`) hoặc tự nhận từ tên dự án + tài liệu (`auto`). */
  product_type?: ProductType;
  product_source?: "lead" | "auto";
  /** Loại tài liệu bắt buộc theo loại sản phẩm (backend: document_insights.REQUIRED_KINDS). */
  required_kinds?: DocKind[];
  doc_count: number;
  persona_count: number;
  scenario_count: number;
};

export type DocKind = "price_list" | "sales_policy" | "legal" | "loan_policy" | "specs" | "warranty" | "reference" | "process" | "other";

/** Một công ty có thể bán căn hộ ở dự án này, bán xe ở dự án khác — khớp `ProductType` trong backend/models/schemas.py. */
export type ProductType = "real_estate" | "vehicle" | "general";

export const PRODUCT_TYPE_LABEL: Record<ProductType, string> = {
  real_estate: "Bất động sản",
  vehicle: "Ô tô – xe máy",
  general: "Sản phẩm khác",
};

export const PROJECT_STATUS: Record<ProjectStatus, { label: string; tone: "good" | "blue" | "muted" }> = {
  selling: { label: "Đang mở bán", tone: "good" },
  prep: { label: "Chuẩn bị", tone: "blue" },
  closed: { label: "Đã đóng", tone: "muted" },
};

export const DOC_KIND_LABEL: Record<DocKind, string> = {
  price_list: "Bảng hàng",
  sales_policy: "Chính sách bán hàng",
  legal: "Tiến độ pháp lý",
  loan_policy: "Chính sách vay",
  specs: "Thông tin sản phẩm",
  warranty: "Bảo hành – bảo trì",
  reference: "Tham khảo",
  process: "Quy trình",
  other: "Khác",
};

/** Tên loại tài liệu khác nhau theo loại sản phẩm; loại không ghi ở đây dùng DOC_KIND_LABEL. */
const PRODUCT_KIND_LABEL: Record<ProductType, Partial<Record<DocKind, string>>> = {
  real_estate: {},
  vehicle: {
    price_list: "Bảng giá xe",
    legal: "Giấy tờ – đăng ký",
    loan_policy: "Trả góp",
    specs: "Thông số kỹ thuật",
    warranty: "Bảo hành – bảo dưỡng",
  },
  general: {
    price_list: "Bảng giá",
    legal: "Pháp lý – hợp đồng",
    loan_policy: "Tài chính – trả góp",
    specs: "Thông số sản phẩm",
    warranty: "Bảo hành – hậu mãi",
  },
};

export function docKindLabel(kind: string, product?: ProductType | null): string {
  return (product && PRODUCT_KIND_LABEL[product]?.[kind as DocKind]) || DOC_KIND_LABEL[kind as DocKind] || kind;
}

/** Danh sách chọn loại tài liệu, tên theo loại sản phẩm của dự án. */
export function docKindOptions(product?: ProductType | null): { value: DocKind; label: string }[] {
  return (Object.keys(DOC_KIND_LABEL) as DocKind[]).map((k) => ({ value: k, label: docKindLabel(k, product) }));
}

/* ---- Tài liệu ---- */

export type AdminDocument = {
  project_id: string;
  project_name: string;
  id: string;
  title: string;
  version: string;
  kind: DocKind;
  effective_from: string;
  effective_to: string;
  source_path: string;
  index_status: "processing" | "ready" | "error";
  index_error: string | null;
  must_read: boolean;
  read_minutes: number | null;
  summary: string | null;
  updated_at: string;
  chunk_count: number;
  has_original: boolean; // file gốc lưu trong MinIO, tải về qua /api/project-documents/.../original
};

/* ---- Chân dung khách ---- */

export type PersonaTraits = Partial<
  Record<"behavior_style" | "buying_intent" | "primary_objection" | "background" | "xung_ho", string>
>;

export type AdminPersona = {
  id: string;
  project_id: string | null;
  project_name: string | null;
  name: string;
  description: string;
  difficulty: 1 | 2 | 3;
  traits: PersonaTraits;
  hidden_goal: string | null;
  is_active: boolean;
  created_at: string;
  session_count: number;
};

export const DIFFICULTY: Record<1 | 2 | 3, { label: string; tone: "good" | "gold" | "warn" }> = {
  1: { label: "Dễ", tone: "good" },
  2: { label: "Vừa", tone: "gold" },
  3: { label: "Khó", tone: "warn" },
};

export const PERSONA_TRAITS: { key: keyof PersonaTraits; label: string; placeholder: string }[] = [
  { key: "primary_objection", label: "Phản đối chính", placeholder: "Ví dụ: tỷ suất cho thuê thấp" },
  { key: "behavior_style", label: "Cách nói chuyện", placeholder: "Ví dụ: trả lời cụt, hay ngắt lời" },
  { key: "buying_intent", label: "Mức độ muốn mua", placeholder: "Ví dụ: đang so sánh 3 dự án" },
  { key: "background", label: "Hoàn cảnh", placeholder: "Ví dụ: 45 tuổi, đã có 2 căn cho thuê" },
  { key: "xung_ho", label: "Xưng hô", placeholder: "Ví dụ: anh – em" },
];

/* ---- Khung đánh giá ---- */

export type AxisKey = string;
export type RubricBand = { range: string; label: string; desc: string };
export type RubricCriterion = { name: string; description: string; source_quote: string };
export type RubricAxis = { axis_key: AxisKey; label: string; weight: number; description: string; bands: RubricBand[]; criteria?: RubricCriterion[]; scale_min?: number; scale_max?: number; scale_kind?: "numeric" | "binary" };
export type RubricPenalty = { rule: string; effect: string; note: string };
export type RubricSource = { filename: string; content: string; warnings: string[]; excluded_metrics: string[] };
export type RubricInput = { name?: string | null; pass_mark: number; total_scale?: number; axes: RubricAxis[]; penalties: RubricPenalty[]; source?: RubricSource | null };
export type RubricDetail = RubricVersion & RubricInput;
export type RubricTrialSession = { id: number; trainee_name: string; started_at: string };
export type RubricTrial = {
  session_id: number; total: number; original_total: number | null; pass_mark: number;
  total_scale?: number; normalized_total?: number;
  confidence: "low" | "medium" | "high"; info_errors: number; penalty: number;
  axes: { axis_key: AxisKey; score: number | null; not_assessed_reason: string | null;
    evidence: { turn_no: number; quote: string; note: string; verdict: "good" | "bad"; rewrite: string | null }[] }[];
  flags: { turn_no: number; quote: string; note: string }[];
};

export type RubricVersion = {
  id: string;
  name?: string;
  version: number;
  is_active: boolean;
  published_at: string | null;
  created_at: string;
  created_by_name: string | null;
};

export type AdminRubricState = {
  active: RubricDetail | null;
  versions: RubricVersion[];
};

export function rubricName(rubric: { name?: string | null; source?: RubricSource | null }): string {
  return (rubric.name?.trim() || rubric.source?.filename.replace(/\.[^.]*$/, "").replaceAll("_", " ").trim() || "Khung đánh giá bán hàng").slice(0, 160);
}

/** Khung gợi ý khi tenant chưa lưu khung nào — chỉ điền sẵn form, chưa lưu cho tới khi admin bấm lưu. */
export const DEFAULT_RUBRIC: { pass_mark: number; axes: RubricAxis[]; penalties: RubricPenalty[] } = {
  pass_mark: 65,
  axes: [
    {
      axis_key: "need",
      label: "Khai thác nhu cầu",
      weight: 30,
      description: "Sale có tìm ra khách thật sự cần gì, hay chỉ thuyết trình sản phẩm.",
      bands: [
        { range: "81–100", label: "Tốt", desc: "Hỏi mở, lần được ngân sách, mục đích mua và thời điểm quyết định. Tóm lại nhu cầu để khách xác nhận." },
        { range: "61–80", label: "Đạt", desc: "Nắm được nhu cầu chính nhưng bỏ sót ngân sách hoặc thời điểm." },
        { range: "41–60", label: "Chưa đạt", desc: "Hỏi vài câu đóng rồi chuyển sang giới thiệu sản phẩm." },
        { range: "0–40", label: "Yếu", desc: "Thuyết trình ngay từ đầu, không hỏi khách câu nào." },
      ],
    },
    {
      axis_key: "objection",
      label: "Xử lý phản đối",
      weight: 30,
      description: "Sale nhận ra phản đối thật đằng sau lời từ chối và trả lời có căn cứ.",
      bands: [
        { range: "81–100", label: "Tốt", desc: "Làm rõ phản đối trước khi trả lời, dẫn thông tin đúng tài liệu, kiểm tra lại khách đã yên tâm chưa." },
        { range: "61–80", label: "Đạt", desc: "Trả lời đúng nhưng chưa làm rõ gốc phản đối." },
        { range: "41–60", label: "Chưa đạt", desc: "Né tránh hoặc chuyển chủ đề khi bị hỏi khó." },
        { range: "0–40", label: "Yếu", desc: "Phản bác khách, hoặc hứa bừa cho qua." },
      ],
    },
    {
      axis_key: "close",
      label: "Chốt / next step",
      weight: 25,
      description: "Sale đọc được tín hiệu mua và đề xuất bước tiếp theo cụ thể.",
      bands: [
        { range: "81–100", label: "Tốt", desc: "Chốt được một bước cụ thể có thời gian rõ ràng, khách đồng ý." },
        { range: "61–80", label: "Đạt", desc: "Có đề xuất bước tiếp theo nhưng chung chung." },
        { range: "41–60", label: "Chưa đạt", desc: "Kết thúc bằng “anh chị suy nghĩ thêm nhé”." },
        { range: "0–40", label: "Yếu", desc: "Bỏ lỡ tín hiệu mua rõ ràng, không đề xuất gì." },
      ],
    },
    {
      axis_key: "attitude",
      label: "Thái độ tư vấn",
      weight: 15,
      description: "Giữ thế chủ động mà không gây áp lực, không hứa vượt thẩm quyền.",
      bands: [
        { range: "81–100", label: "Tốt", desc: "Bình tĩnh khi bị dồn, trung thực về giới hạn của mình." },
        { range: "61–80", label: "Đạt", desc: "Lịch sự nhưng bị động khi khách gay gắt." },
        { range: "41–60", label: "Chưa đạt", desc: "Mất bình tĩnh hoặc nói vòng vo để tránh câu hỏi." },
        { range: "0–40", label: "Yếu", desc: "Gây áp lực, hoặc hứa những điều ngoài thẩm quyền." },
      ],
    },
  ],
  penalties: [
    { rule: "Nói sai thông tin dự án", effect: "−15 điểm tổng", note: "Giá, tiến độ, pháp lý, chính sách vay lệch so với tài liệu." },
  ],
};

/* ---- Cấu hình chung ---- */

export type Sensitivity = "low" | "medium" | "high";

export type AdminSettings = {
  max_session_minutes: number;
  max_sessions_per_day: number;
  max_turns_per_session: number;
  review_margin: number;
  review_sample_pct: number;
  review_due_days: number;
  factcheck_sensitivity: Sensitivity;
  block_without_required_docs: boolean;
  min_citations_per_comment: number;
  hide_rubric_from_trainee: boolean;
  /** Chỉ đọc, do quản trị nền tảng đặt; null = không tự xóa */
  audio_retention_days: number | null;
  data_retention_days: number | null;
  updated_at: string | null;
  updated_by_name: string | null;
};

/* ---- Nhật ký ---- */

export type AuditKind = "score" | "doc" | "user" | "config" | "appeal" | "scenario";

export type AuditEntry = {
  id: number;
  created_at: string;
  actor_name: string | null;
  kind: AuditKind;
  target_type: string;
  target_id: string;
  detail: string;
};

export type CompanyAnalytics = {
  session_count: number; scored_count: number; finalized_count: number; review_pending_count: number;
  override_count: number; average_machine_score: number | null; machine_final_mae: number | null;
  daily_sessions: { date: string; sessions: number }[];
};

/* ---- Lộ trình huấn luyện ---- */

export type AdminPathLesson = {
  id: string;
  position: number;
  title: string;
  project_id: string | null;
  document_id: string | null;
  document_title: string | null;
};

export type AdminPathStage = {
  id: string;
  position: number;
  code: string;
  name: string;
  goal: string;
  practice_scenario_id: string | null;
  practice_scenario_name: string | null;
  required_sessions: number;
  min_score: number;
  lessons: AdminPathLesson[];
};

export type AdminPath = {
  stages: AdminPathStage[];
  scenarios: { id: string; name: string; project_name: string }[];
  documents: { project_id: string; id: string; title: string; project_name: string }[];
};

export type PathStageInput = {
  code: string;
  name: string;
  goal: string;
  practice_scenario_id: string | null;
  required_sessions: number;
  min_score: number;
};

export type PathLessonInput = { title: string; project_id: string | null; document_id: string | null };
