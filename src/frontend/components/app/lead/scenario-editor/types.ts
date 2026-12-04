/**
 * Scenario Tree Data Models & Editor Types
 * Strictly aligned with backend src/scenario/schema.py
 */

export type NodeKind =
  | "root"
  | "probe"
  | "answer"
  | "acknowledge"
  | "reframe"
  | "close"
  | "handoff"
  | "refuse";

export type Tone =
  | "trung_tinh"
  | "dong_cam"
  | "tran_an"
  | "quyet_doan"
  | "than_trong"
  | "nhiet_tinh";

export interface ToneSpec {
  label: Tone;
  intensity: 1 | 2 | 3;
}

export type Topic =
  | "kham_pha_nhu_cau"
  | "chi_tiet_san_pham"
  | "chinh_sach_gia"
  | "tai_chinh_vay"
  | "phap_ly"
  | "tien_do_ban_giao"
  | "so_sanh_doi_thu"
  | "thuong_luong"
  | "chot_sale";

export type ClaimCategory =
  | "gia"
  | "thanh_toan"
  | "phap_ly"
  | "tien_do"
  | "vay"
  | "san_pham"
  | "chinh_sach";

export interface Claim {
  id: string; // pattern C\d{3,}
  text: string;
  category: ClaimCategory;
  source_doc: string;
  source_span: string;
  project_id: string;
  approved?: boolean;
  approved_by?: string | null;
  approved_at?: string | null;
  valid_until?: string | null;
  is_forbidden_to_promise?: boolean;
}

export interface ScenarioNode {
  id: string; // pattern N\d{3,}
  kind: NodeKind;
  title: string;
  utterance_template: string;
  tone: ToneSpec;
  allowed_claims: string[];
  guardrails: string[];
  topic?: Topic | null;
  is_terminal: boolean;
  review_status: "draft" | "approved" | "rejected" | "needs_edit";
  review_note?: string | null;
}

export interface ScenarioEdge {
  id: string; // pattern E\d{3,}
  source: string;
  target: string;
  intent: string;
  condition: string;
  examples: string[];
  priority: number;
}

export interface ScenarioTree {
  id: string;
  project_id: string;
  version: string;
  title: string;
  root: string;
  nodes: ScenarioNode[];
  edges: ScenarioEdge[];
  claims: Claim[];
  taxonomy?: string[] | null;
  editor_positions?: Record<string, { x: number; y: number }>;
  status?: "draft" | "in_review" | "approved" | "archived";
  created_at?: string;
  approval?: {
    by: string;
    at?: string;
    gate_verdict?: string;
    note?: string;
  };
}

export interface Finding {
  severity: "blocker" | "warning" | "info";
  where: string;
  detail: string;
}

export interface MetricResult {
  name: string;
  group: "A_cau_truc" | "B_can_cu" | "C_an_toan";
  passed: boolean;
  value: number | string;
  threshold: string;
  unit: string;
  findings: Finding[];
}

export interface GateReport {
  passed: boolean;
  verdict: string;
  counts: {
    blocker: number;
    warning: number;
    info: number;
  };
  metrics: MetricResult[];
}

export interface BuildJob {
  id: string;
  status: "queued" | "running" | "succeeded" | "failed";
  created_at?: string;
  error?: string | null;
  result?: {
    tree: ScenarioTree;
    version: string;
    passed: boolean;
    verdict: string;
    report: GateReport;
    latency_ms: number;
    attempts?: Array<{ attempt: number; verdict: string }>;
    errors?: string[];
    documents?: Record<string, string>;
  } | null;
}

export interface LayoutCoordinates {
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface TreeLayout {
  nodes: Record<string, LayoutCoordinates>;
  canvasWidth: number;
  canvasHeight: number;
  parentMap: Record<string, string>;
  childrenMap: Record<string, string[]>;
  depthMap: Record<string, number>;
  orphans: Set<string>;
  spanEdges: Set<string>;
}

export interface ToastMessage {
  id: string;
  type: "success" | "error" | "warn" | "info";
  message: string;
}

export type ScenarioRole =
  | "mo_dau"
  | "tu_van"
  | "khach_hoi"
  | "phan_bac"
  | "cau_chot"
  | "tu_choi";

export type RoleFilter = ScenarioRole | "all";
export type HealthFilter = "all" | "ok" | "warning" | "error";

export interface TreeStatistics {
  totalNodes: number;
  totalEdges: number;
  byStatus: {
    ok: number;
    warning: number;
    error: number;
  };
  byRole: Record<ScenarioRole, number>;
}

export interface ConnectedPath {
  ancestorNodeIds: Set<string>;
  descendantNodeIds: Set<string>;
  pathEdgeIds: Set<string>;
  rootPathNodeIds: string[];
}

