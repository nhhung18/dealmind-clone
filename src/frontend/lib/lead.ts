/** Kiểu dữ liệu các API trưởng nhóm (`/api/v1/lead/*`) — khớp `backend/models/schemas.py`. */
import type { Axes, AxisKey } from "./axes";

export type ProjectRef = { id: string; name: string };

export type MemberStatus = "active" | "idle" | "risk";

export type LeadMember = {
  id: string;
  full_name: string;
  email: string;
  team_name: string;
  months: number;
  is_active: boolean;
  total_sessions: number;
  sessions_week: number;
  /** trung bình các phiên gần nhất; null = chưa luyện phiên nào */
  score: number | null;
  axes: Axes | null;
  /** số lần nói sai thông tin trong 30 ngày */
  info_errors: number;
  last_session_at: string | null;
  status: MemberStatus;
  certified: string[];
};

export type LeadTeam = {
  rubric_id?: string | null;
  rubric_version?: number | null;
  axis_labels?: Record<string, string>;
  pass_mark: number;
  team_names: string[];
  selling_projects: ProjectRef[];
  members: LeadMember[];
};

export const MEMBER_STATUS: Record<MemberStatus, { label: string; tone: "good" | "warn" }> = {
  active: { label: "Đang luyện", tone: "good" },
  idle: { label: "Ngưng luyện", tone: "warn" },
  risk: { label: "Cần kèm gấp", tone: "warn" },
};

/* ---- Hàng đợi duyệt ---- */

export type QueueReason = "borderline" | "appeal" | "sample" | "flagged";

export type QueueItem = {
  rubric_version?: number | null;
  pass_mark?: number;
  id: number;
  session_id: number;
  trainee_id: string;
  trainee_name: string;
  scenario_name: string;
  project_name: string;
  channel: "chat" | "voice";
  axes: Axes;
  total: number;
  info_errors: number;
  reason: QueueReason;
  note: string | null;
  enqueued_at: string;
  due_at: string;
  overdue: boolean;
};

export type LeadQueue = {
  pass_mark: number;
  margin: number;
  sessions_week: number;
  reviewed_week: number;
  items: QueueItem[];
};

export const CHANNEL_LABEL: Record<"chat" | "voice", string> = { chat: "Tin nhắn", voice: "Gọi điện" };

export function reasonMeta(passMark: number, margin: number): Record<QueueReason, { label: string; tone: "warn" | "plain"; why: string }> {
  return {
    borderline: {
      label: "Sát ngưỡng",
      tone: "warn",
      why: `Điểm rơi trong biên ±${margin} quanh ngưỡng đạt ${passMark} — máy không đủ chắc để tự kết luận.`,
    },
    appeal: { label: "Khiếu nại", tone: "warn", why: "Sale không đồng ý với điểm và yêu cầu người chấm lại." },
    sample: { label: "Mẫu ngẫu nhiên", tone: "plain", why: "Phiên rõ ràng vẫn được lấy mẫu để đối chiếu định kỳ." },
    flagged: { label: "Gắn cờ", tone: "warn", why: "Hệ thống nghi có dấu hiệu lách máy chấm, cần người xác nhận." },
  };
}

/** Lý do được duyệt hàng loạt — khiếu nại và gắn cờ luôn phải mở phiên ra xem. */
export const BULK_REASONS: QueueReason[] = ["borderline", "sample"];

/** "4 giờ", "2 ngày" — khoảng thời gian từ `iso` tới `now`. */
export function since(iso: string, now: number): string {
  const minutes = Math.max(0, Math.floor((now - Date.parse(iso)) / 60_000));
  if (minutes < 60) return `${minutes} phút`;
  if (minutes < 24 * 60) return `${Math.floor(minutes / 60)} giờ`;
  return `${Math.floor(minutes / (24 * 60))} ngày`;
}

/* ---- Thẩm định phiên ---- */

export type SessionRow = {
  id: number;
  trainee_id: string;
  trainee_name: string;
  scenario_name: string;
  started_at: string;
  channel: "chat" | "voice";
  total: number | null;
  score_status: "provisional" | "final" | null;
};

export type SessionAxis = {
  scale_min?: number;
  scale_max?: number;
  scale_kind?: "numeric" | "binary";
  axis_key: AxisKey;
  label: string;
  /** null: công ty ẩn chi tiết khung đánh giá với sale (chỉ ở báo cáo của sale) */
  weight: number | null;
  machine_score: number | null;
  final_score: number | null;
  not_assessed_reason?: string | null;
  good: number;
  bad: number;
};

export type FactCheckView = {
  verdict: "CORRECT" | "INCORRECT" | "NOT_FOUND" | "UNVERIFIABLE";
  claim: string;
  evidence_quote: string | null;
  source_path: string | null;
  source_line: number | null;
  explanation: string;
};

export type TurnView = {
  turn_no: number;
  speaker: "customer" | "sale";
  text: string;
  /** lượt sale: điểm câu trả lời 0–100; null = chưa chấm */
  score: number | null;
  /** phòng gọi: có ghi âm lượt sale, nghe qua /api/session-audio/{phiên}/{lượt} */
  has_audio?: boolean;
  vision?: { status?: string; summary?: string; analyzed_at?: string; affects_score?: boolean } | null;
  evidence: { axis_key: AxisKey; verdict: "good" | "bad"; note: string }[];
  fact_checks: FactCheckView[];
};

/** Ghi chú camera của Agent sau cuộc gọi — không tính điểm (backend/services/vision_review.py). */
export type VisionReview = {
  status: string;
  generated_by: "llm" | "code";
  turns_analyzed: number;
  overall: string;
  notes: { turn_no: number; kind: string; note: string; advice: string }[];
};

export type SessionDetail = {
  vision_review?: VisionReview | null;
  rubric_version?: number | null;
  rubric_id?: string | null;
  total_scale?: number;
  customer_hangup_reason?: "abuse" | "dissatisfied" | null;
  scoring_status?: string;
  scoring_error?: string | null;
  id: number;
  trainee_id: string;
  trainee_name: string;
  trainee_months: number;
  scenario_name: string;
  project_id: string;
  project_name: string;
  channel: "chat" | "voice";
  mode: "guided" | "solo";
  status: "in_progress" | "completed" | "abandoned" | "expired";
  persona_name: string | null;
  started_at: string;
  ended_at: string | null;
  pass_mark: number;
  margin: number;
  score: {
    total_machine: number;
    total_final: number | null;
    status: "provisional" | "final";
    confidence: "low" | "medium" | "high";
    info_errors: number;
    finalized_at: string | null;
    finalized_by_name: string | null;
  } | null;
  axes: SessionAxis[];
  turns: TurnView[];
  review: { id: number; reason: QueueReason; note: string | null; due_at: string; overdue: boolean } | null;
  overrides: { axis_key: AxisKey; old_score: number; new_score: number; reason: string; by_name: string; created_at: string }[];
};

export const CONFIDENCE_LABEL: Record<"low" | "medium" | "high", string> = { low: "thấp", medium: "vừa", high: "cao" };

/* ---- Góp ý & chỉnh điểm ---- */

export type FeedbackEntry = {
  id: number;
  to_id: string;
  to_name: string;
  session_id: number | null;
  body: string;
  created_at: string;
  read_at: string | null;
  override: { axis_key: AxisKey; axis_label?: string | null; old_score: number; new_score: number; reason: string } | null;
};

export type LeadFeedback = {
  feedback_30d: number;
  overrides_30d: number;
  unread: number;
  reviewed_30d: number;
  override_rate: number | null;
  entries: FeedbackEntry[];
};

/* ---- Giao bài luyện ---- */

export type ScenarioRef = { id: string; name: string; project_id: string; project_name: string };

export type Assignment = {
  id: string;
  trainee_id: string;
  trainee_name: string;
  scenario_id: string;
  scenario_name: string;
  project_name: string;
  reason: string;
  target_sessions: number;
  done_sessions: number;
  due_on: string;
  created_at: string;
  closed_at: string | null;
  overdue: boolean;
};

export type LeadAssignments = { scenarios: ScenarioRef[]; assignments: Assignment[] };

/* ---- Chứng nhận dự án ---- */

export type CertificationStatus = {
  project_id: string;
  certified: boolean;
  certified_at: string | null;
  certified_by_name: string | null;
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

export type LeadCertifications = {
  pass_mark: number;
  sessions_required: number;
  projects: ProjectRef[];
  members: { id: string; full_name: string; months: number; is_active: boolean; projects: CertificationStatus[] }[];
};

/* ---- Màu điểm từng câu trả lời của sale ---- */

export type ScoreBand = "good" | "mid" | "bad";

/** Xanh khi trên 70, đỏ khi dưới 30, vàng ở giữa; null = lượt chưa được chấm. */
export function scoreBand(score: number | null): ScoreBand | null {
  if (score === null) return null;
  if (score > 70) return "good";
  if (score < 30) return "bad";
  return "mid";
}

export const SCORE_BAND_META: Record<ScoreBand, { label: string; bubble: string; chip: string }> = {
  good: { label: "Tốt · trên 70", bubble: "border-ok-edge bg-ok-soft", chip: "bg-ok text-white" },
  mid: { label: "Trung bình · 30–70", bubble: "border-gold-edge bg-gold-soft", chip: "bg-gold text-white" },
  bad: { label: "Yếu · dưới 30", bubble: "border-flag-edge bg-flag-soft", chip: "bg-flag text-white" },
};

export type LeadScenario = {
  id: string;
  name: string;
  project_id: string;
  project_name: string;
  team_id: string | null;
  team_name: string | null;
  live_version: number | null;
  latest_version: number | null;
  latest_status: "draft" | "approved" | "retired" | null;
  versions: number;
  team_sessions: number;
  open_assignments: number;
  created_by_name: string;
  created_at: string;
  archived_at: string | null;
  editable: boolean;
  /** Tài liệu hỗ trợ: inherit = theo dự án của nhóm; on/off = kịch bản ghi đè. */
  briefing_mode: BriefingMode;
  /** Kết quả cho sale nhóm bạn; null = các nhóm của bạn đặt khác nhau ở dự án này. */
  briefing_on: boolean | null;
  /** Bản đang dùng kèm dữ kiện — không có thì sale thấy «chưa có dữ kiện» dù đang bật. */
  has_claims: boolean;
};

export type BriefingMode = "inherit" | "on" | "off";
export type ProjectBriefing = { team_id: string; team_name: string; project_id: string; project_name: string; enabled: boolean };
export type LeadScenarios = { teams: { id: string; name: string }[]; scenarios: LeadScenario[]; project_briefing: ProjectBriefing[] };

export type Candidate = {
  id: string;
  full_name: string;
  email: string;
  created_at: string;
  last_login_at: string | null;
  hired_on: string | null;
};

export type LeadCandidates = { teams: { id: string; name: string }[]; candidates: Candidate[] };
