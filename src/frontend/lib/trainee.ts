/** Kiểu dữ liệu các API sale tập sự (`/api/v1/trainee/*`) — khớp `backend/models/schemas.py`. */
import type { DocKind, ProductType } from "./admin";
import type { AxisKey } from "./axes";
import type { AvatarExpression } from "./dh-live";
import type { SessionDetail, TurnView } from "./lead";

export type Mentor = { team_name: string | null; lead_name: string | null };

/* ---- Góp ý của trưởng nhóm ---- */

export type InboxEntry = {
  id: number;
  from_name: string;
  session_id: number | null;
  body: string;
  created_at: string;
  read_at: string | null;
  override: { axis_key: AxisKey; axis_label?: string | null; old_score: number; new_score: number; reason: string } | null;
};

export type TraineeInbox = { mentor: Mentor | null; unread: number; entries: InboxEntry[] };

/* ---- Tài liệu sản phẩm ---- */

export type StudyDocument = {
  project_id: string;
  project_name: string;
  id: string;
  title: string;
  version: string;
  kind: DocKind;
  must_read: boolean;
  read_minutes: number | null;
  summary: string | null;
  effective_from: string;
  effective_to: string;
  read_at: string | null;
  /** Loại sản phẩm của dự án — để tên loại tài liệu đúng (bảng hàng căn hộ hay bảng giá xe). */
  product_type?: ProductType;
};

export type StudyDocuments = { info_errors_30d: number; documents: StudyDocument[] };
export type StudyDocumentDetail = StudyDocument & { content: string };

/* ---- Báo cáo phiên ---- */

export type MySessionRow = {
  scoring_status: string;
  scoring_error: string | null;
  id: number;
  scenario_name: string;
  project_name: string;
  started_at: string;
  ended_at: string | null;
  channel: "chat" | "voice";
  total: number | null;
  pass_mark?: number | null;
  rubric_version?: number | null;
  score_status: "provisional" | "final" | null;
  info_errors: number;
  persona_name: string | null;
  persona_context: string | null;
};

export type SessionReport = Omit<SessionDetail, "turns"> & {
  scoring_status: string;
  scoring_error: string | null;
  turns: (Omit<TurnView, "evidence"> & { evidence: (TurnView["evidence"][number] & { rewrite: string | null })[] })[];
  can_appeal: boolean;
};

/* ---- Lịch sử & tiến bộ ---- */

export type TraineeProgress = {
  rubric_id?: string | null;
  rubric_version?: number | null;
  axis_labels?: Record<string, string>;
  pass_mark: number;
  points: { session_id: number; started_at: string; total: number; axes: Record<AxisKey, number | null> }[];
};

/* ---- Chứng nhận dự án ---- */

export type MyCertification = {
  project_id: string;
  project_name: string;
  certified: boolean;
  certified_at: string | null;
  sessions_counted: number;
  avg_score: number | null;
  score_ok: boolean;
  no_info_errors: boolean;
  reviewed: boolean;
  docs_read: number;
  docs_required: number;
  docs_ok: boolean;
  eligible: boolean;
};

export type MyCertifications = { pass_mark: number; sessions_required: number; projects: MyCertification[] };

/* ---- Lộ trình huấn luyện ---- */

export type PathStage = {
  id: string;
  code: string;
  name: string;
  goal: string;
  state: "done" | "current" | "locked";
  lessons: { id: string; title: string; project_id: string | null; document_id: string | null; done: boolean }[];
  scenario_id: string | null;
  scenario_name: string | null;
  sessions_done: number;
  sessions_required: number;
  min_score: number;
};

export type TrainingPath = { stages: PathStage[] };

/* ---- Kho kịch bản & bài được giao ---- */

export type MyAssignment = {
  id: string;
  scenario_id: string;
  scenario_version_id: string;
  scenario_name: string;
  project_id: string;
  project_name: string;
  assigned_by_name: string;
  reason: string;
  target_sessions: number;
  done_sessions: number;
  due_on: string;
  overdue: boolean;
  /** Tài liệu hỗ trợ trước cuộc gọi: on · off (trưởng nhóm tắt) · no_data (kịch bản chưa kèm dữ kiện). */
  support?: BriefingSupport;
};

export type CatalogPersona = {
  id: string;
  name: string;
  description: string;
  project_id: string | null;
  project_name: string | null;
  difficulty: 1 | 2 | 3;
  primary_objection: string | null;
  attempts: number;
  best: number | null;
  recommended: string | null;
  traits?: Partial<Record<"behavior_style" | "buying_intent" | "primary_objection" | "background" | "xung_ho", string | null>>;
  matrix?: { behavior_style: string; buying_intent: string; primary_objection: string } | null;
};

export type BriefingSupport = "on" | "off" | "no_data";
export type CatalogProject = { id: string; name: string; scenarios?: { id: string; name: string; version_id: string; support?: BriefingSupport }[]; assignments?: MyAssignment[] };

/** Khung đánh giá đang dùng, hiện làm mục tiêu phiên; hidden thì không có mô tả/trọng số. */
export type CatalogRubric = {
  total_scale?: number;
  pass_mark: number;
  hidden: boolean;
  axes: { axis_key: AxisKey; label: string; description: string | null; weight: number | null }[];
};

export type TraineeCatalog = {
  personas: CatalogPersona[];
  assignments: MyAssignment[];
  projects?: CatalogProject[];
  rubric?: CatalogRubric | null;
};

/* ---- Luyện hội thoại phản xạ (practice-chat) ---- */

export type PracticeChatStartRequest = {
  assignment_id?: string;
  scenario_id?: string;
  project_id: string;
  persona_id: string;
  mode: "guided" | "solo";
  session_date: string;
  channel?: "chat" | "voice";
  audio_consent?: boolean;
  image_consent?: boolean;
};

export type PracticeChatEndResponse = { session_id: number; status: string; scoring_status: "pending" | "scored" | "error" | "skipped"; scoring_error?: string | null };

export type PracticeCoachHint = {
  level: 1 | 3;
  version_id: string;
  node_key: string;
  for_turn_no: number;
  title: string;
  text: string;
};

/** Tờ phao trước cuộc gọi — POST /api/practice-chat/briefing (src/scenario/briefing.py). */
export type BriefingTarget = {
  project_id: string;
  persona_id: string;
  session_date: string;
  assignment_id?: string;
  scenario_id?: string;
};

export type BriefingGroup = "tai_chinh" | "phap_ly" | "tien_do" | "san_pham";

export type PreCallBattlecard = {
  tree_version: string;
  persona_key: string;
  generated_by: "llm" | "code";
  customer_radar: {
    name: string;
    xung_ho: "anh" | "chị";
    badge: string;
    badge_tone: "flag" | "warn" | "blue" | "ok" | "neutral";
    buy_readiness: number | null;
    readiness_label: string | null;
    personality: string;
    pain_point: string;
    tactic_tip: string;
    core_tactic: string;
  };
  must_remember_numbers: {
    claim_id: string;
    topic: string;
    group: BriefingGroup;
    label: string;
    value: string;
    claim_text: string;
    node_ids: string[];
    focus: boolean;
  }[];
  objection_cheatsheet: {
    edge_id: string;
    topic: string;
    opening: string | null;
    customer_says: string;
    node_id: string;
    must_cite: string[];
    key_points: { step: "ghi_nhan" | "hoi_ro" | "du_kien" | "chot_lai" | "tranh"; text: string; claim_id: string | null; value: string | null }[];
  }[];
  red_lines: { kind: "claim" | "guardrail" | "phrase"; text: string; claim_id: string | null; node_id: string | null }[];
  warnings: string[];
};

/** Trạng thái tài liệu hỗ trợ của phiên sắp gọi — luôn có lý do để báo rõ cho sale. */
export type PracticeBriefingResponse = {
  status: "available" | "disabled" | "no_data";
  decided_by: "scenario" | "project" | "default";
  message: string;
  card: PreCallBattlecard | null;
};

export type PracticeChatStartResponse = {
  hint?: PracticeCoachHint | null;
  session_id: number;
  persona: {
    id: string;
    name: string;
    description: string;
    difficulty: number;
  };
  customer: {
    text: string;
    turn_no: number;
    expression?: AvatarExpression;
  } | null;
  next_turn_no: number;
  done: boolean;
};

export type PracticeChatTurnRequest = {
  sale_text: string;
  expected_turn_no: number;
  hint_level?: number;
};

/** Kết quả chấm điểm coached (inline, trả về cùng mỗi lượt khách). */
export type CoachGrade = {
  result: "dat" | "thieu_can_cu" | "thieu_ghi_nhan" | "hua_qua" | "lech_huong";
  score: number;            // 0–100
  feedback: string[];
  comment?: string;
  expected_text?: string;
};

/** Chỉ lời khách: đối chiếu tài liệu có trích dẫn chạy sau khi kết thúc phiên, xem trong báo cáo. */
export type PracticeChatTurnResponse = {
  hint?: PracticeCoachHint | null;
  customer_hangup_reason?: "abuse" | "dissatisfied" | null;
  sale_turn_no: number;
  customer: {
    text: string;
    turn_no: number;
    expression?: AvatarExpression;
  };
  done: boolean;
  /** Kết quả coached (nếu session bật chế độ coached). */
  coach_grade?: CoachGrade;
};
