export type Company = {
  id: string; name: string; is_active: boolean;
  /** Quản trị công ty đang hoạt động, tạo sớm nhất. */
  admin_email: string | null; admin_name: string | null; admin_count: number;
  user_count: number; project_count: number; document_count: number; session_count: number;
};

export type PlatformDashboard = {
  tenant_count: number; active_tenant_count: number; user_count: number;
  project_count: number; document_count: number; session_count: number;
};

export type Limits = Partial<Record<"active_users" | "storage_bytes" | "sessions_month" | "voice_seconds_month" | "tts_characters_month" | "scenario_runs_month" | "ingestion_tokens_month" | "concurrent_jobs", number | null>> & { budget_usd?: string | null };
export type CompanyProfile = {
  access_state: "available" | "expired" | "scheduled" | "suspended" | "pending_deletion" | "deleted";
  tenant_id: string; status: "trial" | "active" | "suspended" | "terminated";
  contact_name: string | null; contact_email: string | null; contact_phone: string | null;
  notes: string | null; status_reason: string | null; starts_on: string | null; ends_on: string | null;
  plan_code: string | null; limits: Limits; effective_limits: Limits; extra_limits: Limits; extra_until: string | null;
  audio_retention_days: number | null; data_retention_days: number | null;
  deletion_due_at: string | null; deleted_at: string | null; onboarding: Record<string, boolean>;
};
export type Plan = { code: string; name: string; currency: "VND" | "USD"; price_minor: number; limits: Limits; is_active: boolean };
export type Payment = { id: string; reference: string; amount_minor: number; currency: string; paid_on: string; period_start: string; period_end: string; note: string | null; plan_code?: string | null; plan_name?: string | null; refunded_minor?: string; adjustments?: Record<string, { refunded_minor: number; disputes?: Record<string, { status: string; amount_minor: number }> }> };
export type PaymentSource = "manual" | "stripe_live" | "stripe_test" | "stripe_unknown";
export type RevenueReport = Paged<Omit<Payment, "amount_minor"> & { amount_minor: string; tenant_id: string; company_name: string; source: PaymentSource; created_at: string }> & {
  since: string; until: string; mode: "all" | "real" | "test" | "unknown";
  totals: { currency: string; source: PaymentSource; amount_minor: string; transactions: number }[];
  daily: { date: string; currency: string; source: PaymentSource; amount_minor: string; transactions: number }[];
  adjustments?: { currency: string; source: PaymentSource; refunded_minor: string; net_after_refunds_minor: string; invoices_requiring_review: number }[];
};
export const PAYMENT_SOURCE_LABELS: Record<PaymentSource, string> = {
  manual: "Thủ công", stripe_live: "Stripe", stripe_test: "Stripe", stripe_unknown: "Chưa xác minh",
};

export function paymentAmount(amount: string | number, currency: string): string {
  const value = BigInt(amount);
  if (currency === "USD") return `${(value / 100n).toLocaleString("vi-VN")},${(value % 100n).toString().padStart(2, "0")} USD`;
  return `${value.toLocaleString("vi-VN")} ${currency === "VND" ? "₫" : `${currency} (đơn vị nhỏ)`}`;
}
export type Rate = { id: string; service: string; provider: string; model: string; unit: string; usd_per_unit: string; created_at: string };
export type UsageSummary = { requests: number; errors: number; running: number; stale: number; unpriced: number; estimated_cost_usd: string; p95_ms: number | null; input_tokens: number; output_tokens: number; voice_seconds: number };
export type UsageReport = { since: string; until: string; summary: UsageSummary; alerts: { tenant_id: string; message: string }[]; companies: (UsageSummary & { tenant_id: string })[]; services: (UsageSummary & { service: string })[]; daily: (UsageSummary & { date: string })[] };
export type AuditRow = { id: string; operator_id: string | null; tenant_id: string | null; action: string; target_id: string; reason: string | null; changes: Record<string, unknown>; created_at: string };
export type Notice = { id: string; tenant_id: string | null; title: string; body: string; level: string; starts_at: string; expires_at: string; cancelled_at: string | null; read_at?: string | null };
export type Operator = { id: string; email: string; full_name: string; is_active: boolean; access: "owner" | "support" | "billing" | "viewer"; last_login_at: string | null };
export type UsageEvent = { request_id?: string | null; actor_id?: string | null; session_id?: number | null; job_id?: string | null; id: string; tenant_id: string; service: string; provider: string; model: string; status: string; units: Record<string, number>; cost_usd: string | null; error_code: string | null; created_at: string; expires_at: string };
export type Job = { id: string; tenant_id: string; kind: string; status: string; attempt: number; request_id: string | null; target_id: string; created_at: string; started_at: string | null; finished_at: string | null; error_code: string | null };
export type HealthCheck = { id?: string; service: string; status: string; latency_ms: number | null; error_code?: string | null; checked_at?: string };
export type AvatarConnection = { id: string; tenant_id: string; session_id: number; provider: string; status: string; observed_seconds: number; created_at: string; last_seen_at: string | null };
export type RequestActivity = { request_id: string; events: UsageEvent[]; audit: AuditRow[]; jobs: Job[]; limit: number };
export type Operations = { jobs?: Job[]; avatars?: AvatarConnection[]; health_history?: HealthCheck[]; checked_at: string; checks: { service: string; status: string; latency_ms: number | null }[]; backup: { report: { backup_at: string; status: string; restore_checked_at: string | null; note: string } | null }; documents: { tenant_id: string; project_id: string; id: string; status: string }[]; sessions: { tenant_id: string; id: number; status: string }[]; events: UsageEvent[] };
export type Paged<T> = { items: T[]; total: number; offset: number; limit: number };

export const LIMIT_LABELS: Record<keyof Limits, string> = {
  active_users: "Tài khoản hoạt động", storage_bytes: "Dung lượng (byte)", sessions_month: "Phiên luyện / tháng",
  voice_seconds_month: "Nhận giọng nói (giây / tháng)", concurrent_jobs: "Tác vụ AI đồng thời", budget_usd: "Ngân sách AI (USD / tháng)",
  tts_characters_month: "Tổng hợp giọng nói (ký tự / tháng)", scenario_runs_month: "Xử lý kịch bản (lượt / tháng)",
  ingestion_tokens_month: "Nạp tài liệu (token / tháng)",
};

export function formatQuotaValue(key: string, value: number | string): string {
  const quantity = Number(value);
  if (key === "storage_bytes") {
    const unit = quantity >= 1024 ** 3 ? "GB" : "MB";
    const size = quantity / 1024 ** (unit === "GB" ? 3 : 2);
    return `${size > 0 && size < 0.01 ? "< 0,01" : size.toLocaleString("vi-VN", { maximumFractionDigits: 2 })} ${unit}`;
  }
  if (key === "voice_seconds_month") {
    const hours = Math.floor(quantity / 3600);
    const minutes = Math.floor(quantity % 3600 / 60);
    const seconds = quantity % 60;
    return [hours && `${hours.toLocaleString("vi-VN")} giờ`, minutes && `${minutes} phút`, seconds && `${seconds.toLocaleString("vi-VN", { maximumFractionDigits: 2 })} giây`].filter(Boolean).join(" ") || "0 giây";
  }
  return quantity.toLocaleString("vi-VN", { maximumFractionDigits: 8 });
}

export function quotaLabel(key: string): string {
  if (key === "storage_bytes") return "Dung lượng lưu trữ";
  if (key === "voice_seconds_month") return "Nhận giọng nói / tháng";
  return LIMIT_LABELS[key as keyof Limits];
}
export const STATUS_LABELS = { trial: "Dùng thử", active: "Đang sử dụng", suspended: "Tạm ngưng", terminated: "Chấm dứt" };
export const ACCESS_LABELS = { available: "Có quyền sử dụng", expired: "Đã hết hạn", scheduled: "Chưa đến ngày sử dụng", suspended: "Đã khóa truy cập", pending_deletion: "Đang chờ xóa", deleted: "Đã xóa dữ liệu" };

export type QuotaSnapshot = { tenant_id: string; as_of: string; plan: { code: string; name: string } | null; unpriced_events?: number; metrics: Record<string, { used: number | string | null; limit: number | string | null; remaining: number | string | null; status: string; resets_at: string | null }> };

export const LIMIT_MAX: Record<keyof Limits, number> = {
  active_users: 1000000, storage_bytes: 10 ** 15, sessions_month: 10000000,
  voice_seconds_month: 10 ** 10, concurrent_jobs: 10000, budget_usd: 1000000,
  tts_characters_month: 10 ** 10, scenario_runs_month: 10000000, ingestion_tokens_month: 10 ** 12,
};

export function rateDivisor(unit: string): number {
  return unit.includes("tokens") || unit === "characters" ? 1000000 : unit === "seconds" ? 3600 : 1;
}

export function ratePerUnit(displayedPrice: string, unit: string): string {
  if (!displayedPrice.trim()) return "";
  const value = Number(displayedPrice) / rateDivisor(unit);
  if (!Number.isFinite(value) || value < 0 || value > 1000000) return "";
  const rounded = value.toFixed(12);
  return value > 0 && Number(rounded) === 0 ? "" : rounded.replace(/\.?0+$/, "");
}

export function rateUnits(service: string, provider: string): string[] {
  if (service === "embedding") return ["input_tokens"];
  if (service === "stt") return ["seconds"];
  if (service === "tts") return provider === "openai" ? ["characters"] : provider === "gemini" ? ["input_tokens", "output_tokens"] : ["characters", "input_tokens", "output_tokens"];
  if (service === "avatar") return ["seconds", "requests"];
  return provider === "openai" ? ["input_tokens", "cached_tokens", "cache_write_tokens", "output_tokens"] : ["input_tokens", "cached_tokens", "output_tokens"];
}
