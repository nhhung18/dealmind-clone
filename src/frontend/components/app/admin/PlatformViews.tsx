"use client";

import Link from "next/link";
import { useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import {
  Activity,
  AlertTriangle,
  ArrowUpRight,
  CheckCircle2,
  Clock,
  Cpu,
  FileText,
  Filter,
  Layers,
  Lock,
  Plus,
  RefreshCw,
  RotateCcw,
  Search,
  Server,
  ShieldAlert,
  ShieldCheck,
  Terminal,
  UserCheck,
  Users,
  X,
} from "lucide-react";
import { platformWrite } from "@/app/actions/platform";
import type { ActionResult } from "@/lib/admin-users";
import {
  LIMIT_LABELS,
  LIMIT_MAX,
  rateDivisor,
  ratePerUnit,
  rateUnits,
  type AuditRow,
  type Limits,
  type Notice,
  type Operations,
  type Operator,
  type Paged,
  type Plan,
  type Rate,
  type UsageEvent,
  type UsageReport,
} from "@/lib/platform";
import { formatDateTime, toLocalDateString } from "@/lib/utils";
import PageShell from "../PageShell";
import NoticeStatistics from "./NoticeStatistics";
import OperationsDetails, { UsageEvents } from "./OperationsDetails";
import UsageChart from "./UsageChart";
import { Badge, Dot, EmptyState, TableWrap, Td, Th } from "../kit";
import {
  BTN_DANGER,
  BTN_PRIMARY,
  BTN_SECONDARY,
  BTN_WARN,
  Dialog,
  Feedback,
  Flash,
  INPUT,
  TextField,
} from "./form";

const text = (f: FormData, key: string) => String(f.get(key) ?? "").trim();
const iso = (f: FormData, key: string) => new Date(text(f, key)).toISOString();
const seg = encodeURIComponent;
const date = formatDateTime;
const money = (value: string | number) =>
  Number(value).toLocaleString("vi-VN", { maximumFractionDigits: 6 });

function useWrite() {
  const [pending, start] = useTransition();
  const [result, setResult] = useState<ActionResult | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const router = useRouter();

  function run(
    path: string,
    method: "POST" | "PATCH" | "DELETE",
    body: unknown,
    done?: (data: unknown) => void
  ) {
    setMessage(null);
    start(async () => {
      const r = await platformWrite(path, method, body);
      setResult(r);
      if (r.ok) {
        setMessage("Đã lưu thay đổi.");
        done?.(r.data);
        router.refresh();
      }
    });
  }

  return {
    pending,
    run,
    feedback: (
      <>
        <Feedback result={result} />
        <Flash message={message} />
      </>
    ),
  };
}

const LIMIT_INPUT_UNITS: Partial<Record<keyof Limits, { label: string; divisor: number }>> = {
  storage_bytes: { label: "Dung lượng (GB)", divisor: 1024 ** 3 },
  voice_seconds_month: { label: "Nhận giọng nói (phút / tháng)", divisor: 60 },
};

export function LimitFields({ limits = {}, prefix = "" }: { limits?: Limits; prefix?: string }) {
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      {Object.entries(LIMIT_LABELS).map(([key, label]) => {
        const unit = LIMIT_INPUT_UNITS[key as keyof Limits];
        const value = limits[key as keyof Limits];
        return (
        <TextField
          key={key}
          label={unit?.label ?? label}
          name={prefix + key}
          type="number"
          required={false}
          min="0"
          max={LIMIT_MAX[key as keyof Limits] / (unit?.divisor ?? 1)}
          step={unit ? "any" : key === "budget_usd" ? "0.00000001" : "1"}
          defaultValue={value == null ? "" : unit ? Number(value) / unit.divisor : value}
          hint={
            (prefix
              ? "Để trống / 0: không cộng thêm. Chỉ cộng khi hạn mức gốc hữu hạn."
              : "Để trống: không giới hạn. 0: không được sử dụng.")
            + (key === "storage_bytes" ? " 1 GB = 1.024 MB; có thể nhập số thập phân."
              : unit ? " Có thể nhập số phút thập phân." : "")
          }
        />
        );
      })}
    </div>
  );
}

export function limitsOf(f: FormData, prefix = ""): Limits {
  return Object.fromEntries(
    Object.keys(LIMIT_LABELS).map((key) => {
      const value = text(f, prefix + key);
      const unit = LIMIT_INPUT_UNITS[key as keyof Limits];
      return [key, value === "" ? null : key === "budget_usd" ? value
        : unit ? Math.round(Number(value) * unit.divisor) : Number(value)];
    })
  );
}

/* =========================================================================
   1. USAGE & COSTS VIEW (/admin/su-dung)
   ========================================================================= */
export function UsageView({ data, filters = {} }: { data: UsageReport; filters?: Record<string, string> }) {
  const s = data.summary;
  const [tab, setTab] = useState<"companies" | "services" | "daily">("companies");

  return (
    <PageShell
      title="Sử dụng & Chi phí Hạ tầng AI"
      desc="Giám sát mức tiêu thụ token, cuộc gọi suy luận và chi phí ước tính theo bảng giá cấu hình tại thời điểm phát sinh yêu cầu."
    >
      {/* Filter Bar Island */}
      <div className="mb-6 rounded-2xl border border-line bg-paper p-4 shadow-bento">
        <form className="flex flex-wrap items-end gap-3" method="get">
          <div className="min-w-[200px] flex-1">
            <label htmlFor="usage-tenant" className="mb-1 block text-xs font-semibold text-ink">Mã công ty (Tenant ID)</label>
            <input
              name="tenant_id"
              id="usage-tenant"
              defaultValue={filters.tenant_id ?? ""}
              list={data.companies.length > 0 ? "usage-tenant-list" : undefined}
              placeholder="Để trống xem toàn hệ thống hoặc chọn công ty..."
              className={INPUT}
            />
            {data.companies.length > 0 && (
              <datalist id="usage-tenant-list">
                {data.companies.map((c) => (
                  <option key={c.tenant_id} value={c.tenant_id}>
                    {c.tenant_id}
                  </option>
                ))}
              </datalist>
            )}
          </div>
          <div>
            <label htmlFor="usage-since" className="mb-1 block text-xs font-semibold text-ink">Từ ngày</label>
            <input
              id="usage-since"
              name="since"
              type="date"
              defaultValue={filters.since ?? (data.since ? toLocalDateString(new Date(data.since)) : "")}
              className={INPUT}
            />
          </div>
          <div>
            <label htmlFor="usage-until" className="mb-1 block text-xs font-semibold text-ink">Đến hết ngày</label>
            <input
              id="usage-until"
              name="until"
              type="date"
              defaultValue={filters.until ?? (data.until ? toLocalDateString(new Date(data.until)) : "")}
              className={INPUT}
            />
          </div>
          <div className="flex items-center gap-1.5 pb-0.5">
            <button
              type="button"
              className="rounded-lg border border-line bg-mist/60 px-2.5 py-2 text-[11px] font-semibold text-ink hover:border-blue transition-colors"
              onClick={() => {
                const today = toLocalDateString();
                const since = document.getElementById("usage-since") as HTMLInputElement;
                const until = document.getElementById("usage-until") as HTMLInputElement;
                if (since) since.value = today;
                if (until) until.value = today;
              }}
            >
              Hôm nay
            </button>
            <button
              type="button"
              className="rounded-lg border border-line bg-mist/60 px-2.5 py-2 text-[11px] font-semibold text-ink hover:border-blue transition-colors"
              onClick={() => {
                const now = new Date();
                const sevenDaysAgo = toLocalDateString(new Date(now.getTime() - 6 * 86400000));
                const today = toLocalDateString(now);
                const since = document.getElementById("usage-since") as HTMLInputElement;
                const until = document.getElementById("usage-until") as HTMLInputElement;
                if (since) since.value = sevenDaysAgo;
                if (until) until.value = today;
              }}
            >
              7 ngày
            </button>
            <button
              type="button"
              className="rounded-lg border border-line bg-mist/60 px-2.5 py-2 text-[11px] font-semibold text-ink hover:border-blue transition-colors"
              onClick={() => {
                const now = new Date();
                const thirtyDaysAgo = toLocalDateString(new Date(now.getTime() - 29 * 86400000));
                const today = toLocalDateString(now);
                const since = document.getElementById("usage-since") as HTMLInputElement;
                const until = document.getElementById("usage-until") as HTMLInputElement;
                if (since) since.value = thirtyDaysAgo;
                if (until) until.value = today;
              }}
            >
              30 ngày
            </button>
          </div>
          <div className="flex gap-2">
            <button className={`${BTN_PRIMARY} flex items-center gap-1.5 h-10`}>
              <Search className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Xem báo cáo</span>
            </button>
            <Link href="/admin/su-dung" className={`${BTN_SECONDARY} flex items-center gap-1.5 h-10`}>
              <RotateCcw className="h-3.5 w-3.5 text-muted" aria-hidden="true" />
              <span>Đặt lại</span>
            </Link>
          </div>
        </form>
      </div>

      {/* KPI Cards */}
      <div className="mb-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
        <div className="rounded-2xl border border-line bg-paper p-5 shadow-bento">
          <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-muted">
            <span>Lượt gọi dịch vụ</span>
            <Cpu className="h-4 w-4 text-muted" aria-hidden="true" />
          </div>
          <div className="mt-3 font-display text-3xl font-extrabold tabular-nums text-ink">
            {s.requests.toLocaleString("vi-VN")}
          </div>
          <p className="mt-2 text-xs text-muted">
            {s.running} đang xử lý · <span className={s.errors > 0 ? "text-flag font-semibold" : ""}>{s.errors} lỗi</span>
          </p>
        </div>

        <div className="rounded-2xl border border-line bg-paper p-5 shadow-bento">
          <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-muted">
            <span>Chi phí định giá (USD)</span>
            <Activity className="h-4 w-4 text-teal" aria-hidden="true" />
          </div>
          <div className="mt-3 font-display text-3xl font-extrabold tabular-nums text-teal">
            ${money(s.estimated_cost_usd)}
          </div>
          <p className="mt-2 text-xs text-muted">
            {s.unpriced ? `${s.unpriced} lượt chưa định giá` : "Theo lượng tiêu thụ được ghi nhận"}
          </p>
        </div>

        <div className="rounded-2xl border border-line bg-paper p-5 shadow-bento">
          <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-muted">
            <span>Token vào / ra</span>
            <Layers className="h-4 w-4 text-muted" aria-hidden="true" />
          </div>
          <div className="mt-3 font-display text-2xl font-extrabold tabular-nums text-ink">
            {(s.input_tokens / 1000).toFixed(0)}k / {(s.output_tokens / 1000).toFixed(0)}k
          </div>
          <p className="mt-2 text-xs text-muted">Token vào bao gồm cả token cache</p>
        </div>

        <div className="rounded-2xl border border-line bg-paper p-5 shadow-bento">
          <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-muted">
            <span>Độ trễ p95</span>
            <Clock className="h-4 w-4 text-muted" aria-hidden="true" />
          </div>
          <div className="mt-3 font-display text-3xl font-extrabold tabular-nums text-ink">
            {s.p95_ms === null ? "—" : `${s.p95_ms} ms`}
          </div>
          <p className="mt-2 text-xs text-muted">
            {Math.ceil(s.voice_seconds / 60)} phút nhận diện âm thanh
          </p>
        </div>
      </div>

      {/* Cảnh báo ngân sách & đối soát */}
      {data.alerts.map((a, i) => (
        <div
          key={i}
          role="status"
          className="mb-4 flex items-center gap-2.5 rounded-xl border border-warn-edge bg-warn-soft px-4 py-3 text-xs font-medium text-warn"
        >
          <AlertTriangle className="h-4 w-4 shrink-0 text-warn" aria-hidden="true" />
          <span>
            <b>{a.tenant_id}:</b> {a.message}
          </span>
        </div>
      ))}

      {/* Khung tổng hợp tiêu thụ gồm 3 Tabs */}
      <div className="overflow-hidden rounded-2xl border border-line bg-paper shadow-bento">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line-soft bg-mist/40 px-5 py-3">
          <div className="grid w-full grid-cols-3 rounded-xl border border-line bg-mist p-0.5 text-xs font-semibold sm:inline-flex sm:w-auto">
            <button
              type="button"
              onClick={() => setTab("companies")}
              aria-pressed={tab === "companies"}
              className={`rounded-lg px-3 py-1.5 transition-all ${
                tab === "companies"
                  ? "bg-paper text-blue shadow-2xs"
                  : "text-muted hover:text-ink"
              }`}
            >
              Công ty ({data.companies.length})
            </button>
            <button
              type="button"
              onClick={() => setTab("services")}
              aria-pressed={tab === "services"}
              className={`rounded-lg px-3 py-1.5 transition-all ${
                tab === "services"
                  ? "bg-paper text-blue shadow-2xs"
                  : "text-muted hover:text-ink"
              }`}
            >
              Dịch vụ AI ({data.services.length})
            </button>
            <button
              type="button"
              onClick={() => setTab("daily")}
              aria-pressed={tab === "daily"}
              className={`rounded-lg px-3 py-1.5 transition-all ${
                tab === "daily"
                  ? "bg-paper text-blue shadow-2xs"
                  : "text-muted hover:text-ink"
              }`}
            >
              Theo ngày ({data.daily.length})
            </button>
          </div>

          <span className="text-xs text-muted font-mono">
            {tab === "companies"
              ? "Chi phí và lượt gọi theo từng doanh nghiệp thuê nền tảng"
              : tab === "services"
                ? "Chi phí phân bổ theo từng module AI (LLM, Voice, RAG)"
                : "Biến động lưu lượng và chi phí từng ngày"}
          </span>
        </div>

        <UsageChart data={data} group={tab} />
        <details className="border-t border-line-soft">
          <summary className="cursor-pointer px-5 py-3 text-xs font-semibold text-muted hover:bg-mist/40 hover:text-ink">Xem bảng số liệu chi tiết</summary>
        {tab === "companies" && (
          <TableWrap>
            <thead>
              <tr className="border-b border-line bg-mist/60 text-[11px] font-mono uppercase tracking-[0.1em] text-muted">
                <th className="px-5 py-3.5 font-semibold min-w-[240px]">Công ty (Tenant ID)</th>
                <th className="px-4 py-3.5 text-right font-semibold min-w-[120px]">Lượt gọi</th>
                <th className="px-4 py-3.5 text-right font-semibold min-w-[100px]">Lỗi</th>
                <th className="px-4 py-3.5 text-right font-semibold min-w-[140px]">Chi phí (USD)</th>
                <th className="px-4 py-3.5 text-right font-semibold min-w-[120px]">Chưa định giá</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line-soft">
              {data.companies.length === 0 ? (
                <tr>
                  <td colSpan={5} className="py-8 text-center text-xs text-muted">
                    Chưa có công ty nào phát sinh chi phí trong kỳ lọc.
                  </td>
                </tr>
              ) : (
                data.companies.map((c) => (
                  <tr key={c.tenant_id} className="hover:bg-mist/40 transition-colors">
                    <td className="px-5 py-3.5 font-semibold">
                      <Link
                        href={`/admin/cong-ty/${seg(c.tenant_id)}`}
                        className="text-blue hover:underline font-mono"
                      >
                        {c.tenant_id}
                      </Link>
                    </td>
                    <td className="px-4 py-3.5 text-right font-mono tabular-nums text-ink">
                      {c.requests.toLocaleString("vi-VN")}
                    </td>
                    <td className={`px-4 py-3.5 text-right font-mono tabular-nums ${c.errors > 0 ? "text-flag font-semibold" : "text-muted"}`}>
                      {c.errors}
                    </td>
                    <td className="px-4 py-3.5 text-right font-mono font-semibold tabular-nums text-ink">
                      ${money(c.estimated_cost_usd)}
                    </td>
                    <td className="px-4 py-3.5 text-right font-mono tabular-nums text-muted">
                      {c.unpriced}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </TableWrap>
        )}

        {tab === "services" && (
          <TableWrap>
            <thead>
              <tr className="border-b border-line bg-mist/60 text-[11px] font-mono uppercase tracking-[0.1em] text-muted">
                <th className="px-5 py-3.5 font-semibold min-w-[240px]">Dịch vụ</th>
                <th className="px-4 py-3.5 text-right font-semibold min-w-[120px]">Lượt gọi</th>
                <th className="px-4 py-3.5 text-right font-semibold min-w-[140px]">Chi phí (USD)</th>
                <th className="px-4 py-3.5 text-right font-semibold min-w-[120px]">Chưa định giá</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line-soft">
              {data.services.length === 0 ? (
                <tr>
                  <td colSpan={4} className="py-8 text-center text-xs text-muted">
                    Chưa có dịch vụ nào phát sinh chi phí trong kỳ lọc.
                  </td>
                </tr>
              ) : (
                data.services.map((srv) => (
                  <tr key={srv.service} className="hover:bg-mist/40 transition-colors">
                    <td className="px-5 py-3.5 font-mono font-semibold text-ink">
                      {srv.service}
                    </td>
                    <td className="px-4 py-3.5 text-right font-mono tabular-nums text-ink">
                      {srv.requests.toLocaleString("vi-VN")}
                    </td>
                    <td className="px-4 py-3.5 text-right font-mono font-semibold tabular-nums text-ink">
                      ${money(srv.estimated_cost_usd)}
                    </td>
                    <td className="px-4 py-3.5 text-right font-mono tabular-nums text-muted">
                      {srv.unpriced}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </TableWrap>
        )}

        {tab === "daily" && (
          <TableWrap>
            <thead>
              <tr className="border-b border-line bg-mist/60 text-[11px] font-mono uppercase tracking-[0.1em] text-muted">
                <th className="px-5 py-3.5 font-semibold min-w-[180px]">Ngày</th>
                <th className="px-4 py-3.5 text-right font-semibold min-w-[120px]">Lượt gọi</th>
                <th className="px-4 py-3.5 text-right font-semibold min-w-[100px]">Lỗi</th>
                <th className="px-4 py-3.5 text-right font-semibold min-w-[140px]">Chi phí (USD)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line-soft">
              {data.daily.length === 0 ? (
                <tr>
                  <td colSpan={4} className="py-8 text-center text-xs text-muted">
                    Chưa có dữ liệu theo ngày trong kỳ lọc.
                  </td>
                </tr>
              ) : (
                data.daily.map((d) => (
                  <tr key={d.date} className="hover:bg-mist/40 transition-colors">
                    <td className="px-5 py-3.5 font-mono text-ink">{d.date}</td>
                    <td className="px-4 py-3.5 text-right font-mono tabular-nums text-ink">
                      {d.requests.toLocaleString("vi-VN")}
                    </td>
                    <td className={`px-4 py-3.5 text-right font-mono tabular-nums ${d.errors > 0 ? "text-flag font-semibold" : "text-muted"}`}>
                      {d.errors}
                    </td>
                    <td className="px-4 py-3.5 text-right font-mono font-semibold tabular-nums text-ink">
                      ${money(d.estimated_cost_usd)}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </TableWrap>
        )}
        </details>
      </div>
    </PageShell>
  );
}

/* =========================================================================
   2. PLANS & SERVICE RATES VIEW (/admin/goi-dich-vu)
   ========================================================================= */
export function PlansView({
  plans,
  rates,
  access = "viewer",
}: {
  plans: Plan[];
  rates: Rate[];
  access?: string;
}) {
  const w = useWrite();
  const canWrite = ["owner", "billing"].includes(access);
  const [editing, setEditing] = useState<Plan | "new" | null>(null);

  const [selectedService, setSelectedService] = useState("customer");
  const [rateProvider, setRateProvider] = useState("openai");
  const [rateModel, setRateModel] = useState("gpt-4.1-mini");
  const [rateUnit, setRateUnit] = useState("input_tokens");
  const [perMillion, setPerMillion] = useState("0.15");
  const ratePrice = ratePerUnit(perMillion, rateUnit);

  const SERVICE_NAMES: Record<string, string> = {
    customer: "customer · Hội thoại khách AI",
    grader: "grader · Bộ máy chấm điểm",
    fact_check: "fact_check · Fact-check RAG",
    embedding: "embedding · Vector Embedding",
    scenario: "scenario · Dựng kịch bản",
    stt: "stt · Nhận dạng giọng nói (STT)",
    tts: "tts · Tổng hợp giọng nói (TTS)",
  };

  const RATE_PRESETS = [
    { label: "OpenAI GPT-5.6 Terra Input ($2.00 / 1M)", service: "scenario", provider: "openai", model: "gpt-5.6-terra", unit: "input_tokens", per1M: "2" },
    { label: "OpenAI GPT-5.6 Terra Cache ($0.20 / 1M)", service: "scenario", provider: "openai", model: "gpt-5.6-terra", unit: "cached_tokens", per1M: "0.20" },
    { label: "OpenAI GPT-5.6 Terra Cache write ($2.50 / 1M)", service: "scenario", provider: "openai", model: "gpt-5.6-terra", unit: "cache_write_tokens", per1M: "2.50" },
    { label: "OpenAI GPT-5.6 Terra Output ($12.00 / 1M)", service: "scenario", provider: "openai", model: "gpt-5.6-terra", unit: "output_tokens", per1M: "12" },
    { label: "OpenAI GPT-4.1 Input ($2.00 / 1M)", service: "grader", provider: "openai", model: "gpt-4.1", unit: "input_tokens", per1M: "2" },
    { label: "OpenAI GPT-4.1 Cache ($0.50 / 1M)", service: "grader", provider: "openai", model: "gpt-4.1", unit: "cached_tokens", per1M: "0.50" },
    { label: "OpenAI GPT-4.1 Output ($8.00 / 1M)", service: "grader", provider: "openai", model: "gpt-4.1", unit: "output_tokens", per1M: "8" },
    { label: "OpenAI GPT-4.1-mini Input ($0.40 / 1M)", service: "customer", provider: "openai", model: "gpt-4.1-mini", unit: "input_tokens", per1M: "0.40" },
    { label: "OpenAI GPT-4.1-mini Cache ($0.10 / 1M)", service: "customer", provider: "openai", model: "gpt-4.1-mini", unit: "cached_tokens", per1M: "0.10" },
    { label: "OpenAI GPT-4.1-mini Output ($1.60 / 1M)", service: "customer", provider: "openai", model: "gpt-4.1-mini", unit: "output_tokens", per1M: "1.60" },
    { label: "OpenAI GPT-6 Luna Input ($0.10 / 1M)", service: "customer", provider: "openai", model: "gpt-6-luna", unit: "input_tokens", per1M: "0.10" },
    { label: "OpenAI GPT-6 Luna Cache ($0.01 / 1M)", service: "customer", provider: "openai", model: "gpt-6-luna", unit: "cached_tokens", per1M: "0.01" },
    { label: "OpenAI GPT-6 Luna Cache write ($0.125 / 1M)", service: "fact_check", provider: "openai", model: "gpt-6-luna", unit: "cache_write_tokens", per1M: "0.125" },
    { label: "OpenAI GPT-6 Luna Output ($0.50 / 1M)", service: "customer", provider: "openai", model: "gpt-6-luna", unit: "output_tokens", per1M: "0.50" },
    { label: "Google Gemini 2.5 Flash Input ($0.30 / 1M)", service: "customer", provider: "gemini", model: "gemini-2.5-flash", unit: "input_tokens", per1M: "0.30" },
    { label: "Google Gemini 2.5 Flash Cache ($0.03 / 1M)", service: "customer", provider: "gemini", model: "gemini-2.5-flash", unit: "cached_tokens", per1M: "0.03" },
    { label: "Google Gemini 2.5 Flash Output ($2.50 / 1M)", service: "customer", provider: "gemini", model: "gemini-2.5-flash", unit: "output_tokens", per1M: "2.50" },
    { label: "OpenAI Embedding Text-3-Small ($0.02 / 1M)", service: "embedding", provider: "openai", model: "text-embedding-3-small", unit: "input_tokens", price: "0.00000002", per1M: "0.02" },
    { label: "ElevenLabs Scribe STT ($0.22 / giờ audio)", service: "stt", provider: "elevenlabs", model: "scribe_v2", unit: "seconds", per1M: "0.22" },
    { label: "OpenAI TTS-1 ($15.00 / 1M ký tự)", service: "tts", provider: "openai", model: "tts-1", unit: "characters", price: "0.000015", per1M: "15" },
    { label: "Google Gemini TTS Input ($0.50 / 1M token)", service: "tts", provider: "gemini", model: "gemini-2.5-flash-preview-tts", unit: "input_tokens", per1M: "0.50" },
    { label: "Google Gemini TTS Output ($10.00 / 1M token)", service: "tts", provider: "gemini", model: "gemini-2.5-flash-preview-tts", unit: "output_tokens", per1M: "10" },
  ];

  return (
    <PageShell
      title="Gói dịch vụ & Bảng giá AI"
      desc="Cấu hình gói thuê bao doanh nghiệp, áp dụng hạn mức tài nguyên và thiết lập đơn giá đơn vị cho từng model AI."
      aside={
        canWrite ? (
          <button
            className={`${BTN_PRIMARY} flex items-center gap-1.5`}
            onClick={() => setEditing("new")}
          >
            <Plus className="h-4 w-4" aria-hidden="true" />
            <span>Thêm gói mới</span>
          </button>
        ) : undefined
      }
    >
      {w.feedback}

      {/* Danh sách gói dịch vụ */}
      <div className="mb-8 overflow-hidden rounded-2xl border border-line bg-paper shadow-bento">
        <div className="border-b border-line-soft bg-mist/40 px-5 py-3.5">
          <h2 className="text-sm font-bold text-ink">Danh mục Gói Dịch vụ Đang Cung cấp</h2>
        </div>
        <TableWrap>
          <thead>
            <tr className="border-b border-line bg-mist/60 text-[11px] font-mono uppercase tracking-[0.1em] text-muted">
              <th className="px-5 py-3.5 font-semibold min-w-[220px]">Tên gói & Mã</th>
              <th className="px-4 py-3.5 font-semibold min-w-[160px]">Đơn giá / tháng</th>
              <th className="px-4 py-3.5 font-semibold min-w-[130px]">Trạng thái</th>
              <th className="px-5 py-3.5 text-right font-semibold min-w-[120px]">Thao tác</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line-soft">
            {plans.map((p) => (
              <tr key={p.code} className="hover:bg-mist/40 transition-colors">
                <td className="px-5 py-4">
                  <span className="block font-bold text-ink">{p.name}</span>
                  <span className="font-mono text-xs text-muted">{p.code}</span>
                </td>
                <td className="px-4 py-4 font-mono font-semibold tabular-nums text-ink">
                  {(p.currency === "USD" ? p.price_minor / 100 : p.price_minor).toLocaleString("vi-VN")}{" "}
                  {p.currency}
                </td>
                <td className="px-4 py-4">
                  <Badge tone={p.is_active ? "good" : "muted"} className="gap-1.5">
                    <Dot tone={p.is_active ? "good" : "muted"} />
                    <span>{p.is_active ? "Đang phát hành" : "Ngừng cấp mới"}</span>
                  </Badge>
                </td>
                <td className="px-5 py-4 text-right">
                  <button
                    className={BTN_SECONDARY}
                    disabled={!canWrite}
                    onClick={() => setEditing(p)}
                  >
                    Chỉnh sửa
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </TableWrap>
      </div>

      {/* Modal Chỉnh sửa / Thêm gói */}
      {editing && (
        <Dialog
          title={editing === "new" ? "Tạo gói dịch vụ mới" : `Cập nhật gói ${editing.name}`}
          wide
          onClose={() => setEditing(null)}
        >
          <form
            className="space-y-4 p-6"
            onSubmit={(e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              w.run(
                "/api/v1/platform/plans",
                "POST",
                {
                  code: text(f, "code"),
                  name: text(f, "name"),
                  currency: text(f, "currency"),
                  price_minor: Number(text(f, "price_minor")),
                  limits: limitsOf(f),
                  is_active: f.has("is_active"),
                },
                () => setEditing(null)
              );
            }}
          >
            <div className="grid gap-3 sm:grid-cols-2">
              <TextField
                label="Mã gói"
                name="code"
                defaultValue={editing === "new" ? "" : editing.code}
                readOnly={editing !== "new"}
                pattern="[A-Za-z0-9_-]+"
                maxLength={64}
                placeholder="vd: enterprise_v1"
              />
              <TextField
                label="Tên gói hiển thị"
                name="name"
                defaultValue={editing === "new" ? "" : editing.name}
                minLength={2}
                maxLength={120}
                placeholder="vd: Doanh nghiệp Tiêu chuẩn"
              />
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <label className="block text-sm font-semibold text-ink">
                Đơn vị tiền tệ
                <select
                  name="currency"
                  className={`${INPUT} mt-1.5`}
                  defaultValue={editing === "new" ? "VND" : editing.currency}
                >
                  <option>VND</option>
                  <option>USD</option>
                </select>
              </label>
              <TextField
                label="Giá gói (Đơn vị nhỏ nhất)"
                name="price_minor"
                max={10 ** 15}
                type="number"
                min="0"
                step="1"
                defaultValue={editing === "new" ? 0 : editing.price_minor}
                hint="VND: đồng (vd: 10000000). USD: cent (100 cent = 1 USD)."
              />
            </div>

            <div className="border-t border-line-soft pt-3">
              <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted">
                Hạn mức tài nguyên mặc định
              </h3>
              <LimitFields limits={editing === "new" ? {} : editing.limits} />
            </div>

            <label className="flex items-center gap-2 text-sm font-medium text-ink">
              <input
                name="is_active"
                type="checkbox"
                defaultChecked={editing === "new" || editing.is_active}
                className="h-4 w-4 rounded accent-blue"
              />
              Cho phép cấp gói này cho khách hàng mới
            </label>

            {editing !== "new" && (
              <p className="rounded-xl border border-warn-edge bg-warn-soft p-3 text-xs text-warn">
                Lưu ý: Thay đổi hạn mức sẽ lập tức cập nhật hạn mức mặc định cho toàn bộ công ty đang gắn mã gói này.
              </p>
            )}

            {w.feedback}
            <div className="flex justify-end gap-2 border-t border-line-soft pt-3">
              <button
                type="button"
                className={BTN_SECONDARY}
                onClick={() => setEditing(null)}
              >
                Hủy
              </button>
              <button disabled={w.pending || !canWrite} className={BTN_PRIMARY}>
                Lưu cấu hình gói
              </button>
            </div>
          </form>
        </Dialog>
      )}

      {/* Cấu hình đơn giá AI */}
      <div className="rounded-2xl border border-line bg-paper p-6 shadow-bento">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line-soft pb-4 mb-4">
          <div>
            <h2 className="text-base font-bold text-ink">Thêm Đơn giá Dịch vụ AI (Unit Pricing)</h2>
            <p className="mt-0.5 text-xs text-muted">
              Thiết lập đơn giá cho mỗi token, giây âm thanh hoặc request để hệ thống tự động ghi nhận chi phí thực tế.
            </p>
          </div>

          {/* Nút chọn nhanh cấu hình mẫu */}
          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold text-muted">Áp dụng mẫu có sẵn:</span>
            <select
              className="h-9 rounded-xl border border-line bg-mist/60 px-3 text-xs font-semibold text-blue focus:border-blue focus:outline-hidden"
              defaultValue=""
              onChange={(e) => {
                const preset = RATE_PRESETS.find((p) => p.label === e.target.value);
                if (preset) {
                  setSelectedService(preset.service);
                  setRateProvider(preset.provider);
                  setRateModel(preset.model);
                  setRateUnit(preset.unit);
                  setPerMillion(preset.per1M);
                }
              }}
            >
              <option value="" disabled>-- Chọn cấu hình mẫu phổ biến --</option>
              {RATE_PRESETS.map((p) => (
                <option key={p.label} value={p.label}>
                  {p.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        <p className="mb-4 text-xs text-muted">Gemini TTS: giá Standard trả phí, kiểm ngày 12/10/2026 theo <a className="underline" href="https://ai.google.dev/gemini-api/docs/pricing#gemini-2.5-flash-preview-tts" target="_blank" rel="noopener noreferrer">bảng giá Google</a>. Có thể sửa theo hợp đồng của bạn.</p>
        <form
          className="mb-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-3 rounded-xl border border-line-soft bg-mist/40 p-4"
          onSubmit={(e) => {
            e.preventDefault();
            if (!ratePrice) return;
            const f = new FormData(e.currentTarget);
            w.run("/api/v1/platform/rates", "POST", {
              service: text(f, "service"),
              provider: text(f, "provider"),
              model: text(f, "model"),
              unit: text(f, "unit"),
              usd_per_unit: text(f, "usd_per_unit"),
            });
          }}
        >
          <label className="text-xs font-semibold text-ink">
            Dịch vụ
            <select
              name="service"
              className={`${INPUT} mt-1`}
              value={selectedService}
              onChange={(e) => {
                const service = e.target.value;
                setSelectedService(service);
                setRateUnit(rateUnits(service, rateProvider)[0]);
                setPerMillion("");
              }}
            >
              {Object.entries(SERVICE_NAMES).map(([val, label]) => (
                <option key={val} value={val}>
                  {label}
                </option>
              ))}
            </select>
          </label>

          <div>
            <label className="text-xs font-semibold text-ink">
              Nhà cung cấp
              <input
                name="provider"
                maxLength={64}
                list="rate-provider-options"
                className={`${INPUT} mt-1`}
                value={rateProvider}
                onChange={(e) => {
                  const provider = e.target.value;
                  setRateProvider(provider);
                  if (!rateUnits(selectedService, provider).includes(rateUnit)) {
                    setRateUnit(rateUnits(selectedService, provider)[0]);
                    setPerMillion("");
                  }
                }}
                placeholder="openai / gemini / elevenlabs"
                required
              />
            </label>
            <datalist id="rate-provider-options">
              <option value="openai">OpenAI</option>
              <option value="gemini">Google Gemini</option>
              <option value="elevenlabs">ElevenLabs</option>
              <option value="dealmind">DealMind (Local)</option>
            </datalist>
          </div>

          <div>
            <label className="text-xs font-semibold text-ink">
              Tên Model
              <input
                name="model"
                maxLength={120}
                list="rate-model-options"
                className={`${INPUT} mt-1`}
                value={rateModel}
                onChange={(e) => setRateModel(e.target.value)}
                placeholder="gpt-4.1-mini / gemini-2.5-flash"
                required
              />
            </label>
            <datalist id="rate-model-options">
              <option value="gpt-5.6-terra">gpt-5.6-terra</option>
              <option value="gpt-4.1">gpt-4.1</option>
              <option value="gpt-6-luna">gpt-6-luna</option>
              <option value="gpt-4.1-mini">gpt-4.1-mini</option>
              <option value="gemini-2.5-flash">gemini-2.5-flash</option>
              <option value="gemini-3.5-flash-lite">gemini-3.5-flash-lite</option>
              <option value="text-embedding-3-small">text-embedding-3-small</option>
              <option value="scribe_v2">scribe_v2</option>
              <option value="tts-1">tts-1</option>
              <option value="gemini-2.5-flash-preview-tts">gemini-2.5-flash-preview-tts</option>
              <option value="dh_live_mini">dh_live_mini</option>
            </datalist>
          </div>

          <label className="text-xs font-semibold text-ink">
            Đơn vị tính
            <select
              name="unit"
              className={`${INPUT} mt-1`}
              value={rateUnit}
              onChange={(e) => setRateUnit(e.target.value)}
            >
              {[
                { v: "input_tokens", l: "input_tokens (Token đầu vào)" },
                { v: "output_tokens", l: "output_tokens (Token đầu ra)" },
                { v: "cached_tokens", l: "cached_tokens (Token bộ nhớ đệm)" },
                { v: "cache_write_tokens", l: "cache_write_tokens (Token ghi bộ nhớ đệm)" },
                { v: "seconds", l: "seconds (Giây âm thanh)" },
                { v: "characters", l: "characters (Ký tự văn bản)" },
                { v: "requests", l: "requests (Lượt gọi yêu cầu)" },
              ].filter(({ v }) => rateUnits(selectedService, rateProvider).includes(v)).map(({ v, l }) => (
                <option key={v} value={v}>
                  {l}
                </option>
              ))}
            </select>
          </label>

          <div>
            <label className="text-xs font-semibold text-ink">
              {rateUnit.includes("tokens")
                ? "Đơn giá (USD / 1 Triệu tokens)"
                : rateUnit === "characters"
                  ? "Đơn giá (USD / 1 Triệu ký tự)"
                  : rateUnit === "seconds"
                    ? "Đơn giá (USD / 1 Giờ audio)"
                    : "Đơn giá (USD / 1 Lượt gọi)"}
              <input
                type="number"
                step="any"
                min="0"
                className={`${INPUT} mt-1`}
                max={1000000 * rateDivisor(rateUnit)}
                value={perMillion}
                placeholder={rateUnit.includes("tokens") ? "vd: 0.15" : rateUnit === "seconds" ? "vd: 0.40" : "0"}
                onChange={(e) => setPerMillion(e.target.value)}
                required
              />
            </label>
            <input type="hidden" name="usd_per_unit" value={ratePrice} />
            <p className="mt-1 text-[11px] text-muted font-mono truncate">
              ➔ Quy đổi hệ thống: {ratePrice ? `$${ratePrice}` : "—"} / đơn vị lẻ
            </p>
            {perMillion && !ratePrice && <p role="alert" className="mt-1 text-xs text-flag">Đơn giá quy đổi không hợp lệ hoặc nhỏ hơn độ chính xác 12 chữ số thập phân. Hãy nhập lại giá.</p>}
          </div>

          <div className="sm:col-span-2 lg:col-span-3 flex justify-end pt-2">
            <button disabled={w.pending || !canWrite || !ratePrice} className={`${BTN_PRIMARY} h-10 px-5`}>
              Lưu đơn giá mới
            </button>
          </div>
        </form>

        <TableWrap>
          <thead>
            <tr className="border-b border-line bg-mist/60 text-[11px] font-mono uppercase tracking-[0.1em] text-muted">
              <th className="px-5 py-3 font-semibold">Dịch vụ & Model</th>
              <th className="px-4 py-3 font-semibold">Nhà cung cấp</th>
              <th className="px-4 py-3 font-semibold">Đơn vị</th>
              <th className="px-4 py-3 text-right font-semibold">Đơn giá niêm yết</th>
              <th className="px-5 py-3 text-right font-semibold">Thời điểm tạo</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line-soft">
            {rates.map((r) => {
              const num = Number(r.usd_per_unit);
              let displayLabel = `$${r.usd_per_unit}`;
              let subLabel = "";

              if (r.unit.includes("tokens")) {
                const per1M = (num * 1000000).toLocaleString("en-US", { maximumFractionDigits: 4 });
                displayLabel = `$${per1M} / 1M tokens`;
                subLabel = `$${num.toFixed(10).replace(/\.?0+$/, "")} / token`;
              } else if (r.unit === "characters") {
                const per1M = (num * 1000000).toLocaleString("en-US", { maximumFractionDigits: 2 });
                displayLabel = `$${per1M} / 1M ký tự`;
                subLabel = `$${num.toFixed(8).replace(/\.?0+$/, "")} / ký tự`;
              } else if (r.unit === "seconds") {
                const perHour = (num * 3600).toLocaleString("en-US", { maximumFractionDigits: 2 });
                displayLabel = `$${perHour} / 1 giờ`;
                subLabel = `$${num.toFixed(8).replace(/\.?0+$/, "")} / giây`;
              } else if (num === 0) {
                displayLabel = "Miễn phí ($0.00)";
              }

              return (
                <tr key={r.id} className="hover:bg-mist/40 transition-colors text-xs">
                  <td className="px-5 py-3 font-semibold text-ink">
                    {r.service} · <span className="font-mono text-muted">{r.model}</span>
                  </td>
                  <td className="px-4 py-3 font-mono">{r.provider}</td>
                  <td className="px-4 py-3 font-mono text-muted">{r.unit}</td>
                  <td className="px-4 py-3 text-right">
                    <span className="block font-mono font-semibold text-ink">
                      {displayLabel}
                    </span>
                    {subLabel && (
                      <span className="block font-mono text-[12px] text-muted">
                        {subLabel}
                      </span>
                    )}
                  </td>
                  <td className="px-5 py-3 text-right text-muted">{date(r.created_at)}</td>
                </tr>
              );
            })}
          </tbody>
        </TableWrap>
      </div>
    </PageShell>
  );
}

/* =========================================================================
   3. PLATFORM AUDIT LOG VIEW (/admin/nhat-ky)
   ========================================================================= */
export function AuditView({ data }: { data: Paged<AuditRow> }) {
  const [activeChanges, setActiveChanges] = useState<{ id: string; action: string; changes: Record<string, unknown> } | null>(null);

  const auditTenants = Array.from(
    new Set(data.items.map((i) => i.tenant_id).filter((t): t is string => Boolean(t)))
  );
  const auditOperators = Array.from(
    new Set(data.items.map((i) => i.operator_id).filter((op): op is string => Boolean(op)))
  );

  return (
    <PageShell
      title="Nhật ký Nền tảng (Audit Log)"
      desc="Lịch sử các thao tác bảo mật, gán hạn mức và thay đổi trạng thái của đội ngũ vận hành hệ thống."
    >
      {/* Filter Bar */}
      <div className="mb-6 rounded-2xl border border-line bg-paper p-4 shadow-bento">
        <form method="get" className="flex flex-wrap items-end gap-3">
          <div className="min-w-[180px] flex-1">
            <TextField
              name="tenant_id"
              label="Mã công ty"
              required={false}
              list={auditTenants.length > 0 ? "audit-tenant-options" : undefined}
              placeholder="Tất cả hoặc chọn gợi ý..."
            />
            {auditTenants.length > 0 && (
              <datalist id="audit-tenant-options">
                {auditTenants.map((t) => (
                  <option key={t} value={t} />
                ))}
              </datalist>
            )}
          </div>
          <div className="min-w-[180px] flex-1">
            <TextField
              name="operator_id"
              label="Mã người thao tác"
              required={false}
              list={auditOperators.length > 0 ? "audit-operator-options" : undefined}
              placeholder="UUID hoặc chọn gợi ý..."
            />
            {auditOperators.length > 0 && (
              <datalist id="audit-operator-options">
                {auditOperators.map((op) => (
                  <option key={op} value={op} />
                ))}
              </datalist>
            )}
          </div>
          <div className="min-w-[160px] flex-1">
            <TextField
              name="action"
              label="Hành động"
              required={false}
              list="audit-action-options"
              placeholder="Chọn hoặc gõ hành động..."
            />
            <datalist id="audit-action-options">
              <option value="company.create">Tạo công ty mới</option>
              <option value="company.profile">Cập nhật hồ sơ/trạng thái công ty</option>
              <option value="company.deletion_requested">Yêu cầu xóa công ty</option>
              <option value="company.deletion_cancelled">Hủy yêu cầu xóa công ty</option>
              <option value="operator.create">Tạo quản trị viên</option>
              <option value="operator.update">Cập nhật quyền quản trị viên</option>
              <option value="operations.retry">Thử lại tác vụ nền</option>
              <option value="usage.reconcile">Đối soát chi phí</option>
              <option value="notice.create">Đăng thông báo hệ thống</option>
              <option value="notice.cancel">Thu hồi thông báo</option>
              <option value="plan.save">Lưu gói dịch vụ</option>
            </datalist>
          </div>
          <div className="flex gap-2">
            <button className={`${BTN_PRIMARY} flex items-center gap-1.5 h-10`}>
              <Search className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Lọc nhật ký</span>
            </button>
            <Link href="/admin/nhat-ky" className={`${BTN_SECONDARY} flex items-center gap-1.5 h-10`}>
              <RotateCcw className="h-3.5 w-3.5 text-muted" aria-hidden="true" />
              <span>Đặt lại</span>
            </Link>
          </div>
        </form>
      </div>

      <div className="mb-3 flex items-center justify-between text-xs text-muted font-mono px-1">
        <span>Tổng {data.total} bản ghi</span>
        <span>
          Đang xem {data.offset + (data.items.length ? 1 : 0)}–{data.offset + data.items.length}
        </span>
      </div>

      <div className="overflow-hidden rounded-2xl border border-line bg-paper shadow-bento mb-4">
        <TableWrap>
          <thead>
            <tr className="border-b border-line bg-mist/60 text-[11px] font-mono uppercase tracking-[0.1em] text-muted">
              <th className="px-5 py-3.5 font-semibold min-w-[180px]">Thời điểm</th>
              <th className="px-4 py-3.5 font-semibold min-w-[140px]">Tổ chức</th>
              <th className="px-4 py-3.5 font-semibold min-w-[220px]">Hành động & Người thực hiện</th>
              <th className="px-4 py-3.5 font-semibold min-w-[200px]">Căn cứ / Lý do</th>
              <th className="px-5 py-3.5 text-right font-semibold min-w-[120px]">Chi tiết</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line-soft">
            {data.items.map((a) => (
              <tr key={a.id} className="hover:bg-mist/40 transition-colors text-xs">
                <td className="px-5 py-3.5 font-mono text-muted">{date(a.created_at)}</td>
                <td className="px-4 py-3.5 font-semibold text-ink">
                  {a.tenant_id ? (
                    <span className="font-mono text-blue">{a.tenant_id}</span>
                  ) : (
                    <span className="text-muted">Nền tảng</span>
                  )}
                </td>
                <td className="px-4 py-3.5">
                  <span className="block font-mono font-semibold text-ink">{a.action}</span>
                  <span className="block font-mono text-[11px] text-muted truncate max-w-[220px]">
                    {a.operator_id ?? "Hệ thống"}
                  </span>
                </td>
                <td className="px-4 py-3.5 text-ink2">{a.reason ?? "—"}</td>
                <td className="px-5 py-3.5 text-right">
                  <button
                    className="inline-flex items-center gap-1 rounded-lg border border-line bg-paper px-2.5 py-1 text-xs font-semibold text-ink hover:border-blue transition-colors"
                    onClick={() => setActiveChanges({ id: a.id, action: a.action, changes: a.changes })}
                  >
                    <FileText className="h-3 w-3 text-muted" aria-hidden="true" />
                    <span>Xem chi tiết</span>
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </TableWrap>
      </div>

      <Pagination offset={data.offset} limit={data.limit} total={data.total} />

      {/* Modal hiển thị JSON Changes sạch sẽ, không làm vỡ bảng */}
      {activeChanges && (
        <Dialog
          title={`Chi tiết thay đổi · ${activeChanges.id}`}
          wide
          onClose={() => setActiveChanges(null)}
        >
          <div className="p-5">
            {Object.hasOwn(activeChanges.changes, "before") && Object.hasOwn(activeChanges.changes, "after") ? (
              <>
              <div className="grid gap-3 sm:grid-cols-2">
                {["before", "after"].map((key) => <section key={key}>
                  <h3 className="mb-2 text-sm font-semibold">{key === "before" ? "Trước thay đổi" : "Sau thay đổi"}</h3>
                  <pre className="max-h-96 overflow-auto rounded-xl border border-line bg-mist/60 p-4 font-mono text-xs text-ink">{JSON.stringify(activeChanges.changes[key], null, 2)}</pre>
                </section>)}
              </div>
              {Object.keys(activeChanges.changes).some((key) => key !== "before" && key !== "after") && <pre className="mt-3 overflow-auto text-xs">{JSON.stringify(Object.fromEntries(Object.entries(activeChanges.changes).filter(([key]) => key !== "before" && key !== "after")), null, 2)}</pre>}
              </>
            ) : ["company.profile", "company.admin"].includes(activeChanges.action) && Object.values(activeChanges.changes).some((value) => Array.isArray(value) && value.length === 2) ? (
              <>
                <TableWrap><thead><tr><Th>Trường</Th><Th>Trước thay đổi</Th><Th>Sau thay đổi</Th></tr></thead>
                  <tbody>{Object.entries(activeChanges.changes).filter(([, value]) => Array.isArray(value) && value.length === 2).map(([field, value]) => {
                    const pair = value as unknown[];
                    return <tr key={field}><Td>{field}</Td><Td><pre className="whitespace-pre-wrap break-all text-xs">{JSON.stringify(pair[0], null, 2)}</pre></Td><Td><pre className="whitespace-pre-wrap break-all text-xs">{JSON.stringify(pair[1], null, 2)}</pre></Td></tr>;
                  })}</tbody>
                </TableWrap>
                {Object.values(activeChanges.changes).some((value) => !Array.isArray(value) || value.length !== 2) && <pre className="mt-3 overflow-auto text-xs">{JSON.stringify(Object.fromEntries(Object.entries(activeChanges.changes).filter(([, value]) => !Array.isArray(value) || value.length !== 2)), null, 2)}</pre>}
              </>
            ) : (
              <>
                <p className="mb-2 text-xs text-muted">Chi tiết sự kiện được lưu; không có snapshot trước/sau.</p>
                <pre className="max-h-96 overflow-auto rounded-xl border border-line bg-mist/60 p-4 font-mono text-xs text-ink leading-relaxed">{JSON.stringify(activeChanges.changes, null, 2)}</pre>
              </>
            )}
          </div>
        </Dialog>
      )}
    </PageShell>
  );
}

export function Pagination({
  offset,
  limit,
  total,
}: {
  offset: number;
  limit: number;
  total: number;
}) {
  const router = useRouter();

  function move(next: number) {
    const q = new URLSearchParams(window.location.search);
    q.set("offset", String(next));
    router.push(`${window.location.pathname}?${q}`);
  }

  return (
    <div className="flex items-center gap-3">
      <button
        disabled={offset === 0}
        className={`${BTN_SECONDARY} text-xs`}
        onClick={() => move(Math.max(0, offset - limit))}
      >
        Trang trước
      </button>
      <button
        disabled={offset + limit >= total}
        className={`${BTN_SECONDARY} text-xs`}
        onClick={() => move(offset + limit)}
      >
        Trang sau
      </button>
    </div>
  );
}

/* =========================================================================
   4. SYSTEM NOTICES VIEW (/admin/thong-bao)
   ========================================================================= */
export function NoticesView({
  notices,
  access = "viewer",
}: {
  notices: Notice[];
  access?: string;
}) {
  const w = useWrite();
  const canWrite = ["owner", "support"].includes(access);
  const [openCreate, setOpenCreate] = useState(false);

  const noticeTenants = Array.from(
    new Set(notices.map((n) => n.tenant_id).filter((t): t is string => Boolean(t)))
  );

  return (
    <PageShell
      title="Thông báo Vận hành & Bảo trì"
      desc="Phát hành thông báo trong ứng dụng cho toàn bộ người dùng hoặc nhắm riêng theo từng công ty."
      aside={
        canWrite ? (
          <button
            className={`${BTN_PRIMARY} flex items-center gap-1.5`}
            onClick={() => setOpenCreate(true)}
          >
            <Plus className="h-4 w-4" aria-hidden="true" />
            <span>Đăng thông báo mới</span>
          </button>
        ) : undefined
      }
    >
      {w.feedback}

      {/* Modal Đăng thông báo */}
      {openCreate && (
        <Dialog title="Đăng thông báo vận hành mới" wide onClose={() => setOpenCreate(false)}>
          <form
            className="space-y-4 p-6"
            onSubmit={(e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              w.run(
                "/api/v1/platform/notices",
                "POST",
                {
                  tenant_id: text(f, "tenant_id") || null,
                  title: text(f, "title"),
                  body: text(f, "body"),
                  level: text(f, "level"),
                  starts_at: iso(f, "starts_at"),
                  expires_at: iso(f, "expires_at"),
                },
                () => setOpenCreate(false)
              );
            }}
          >
            <TextField label="Tiêu đề thông báo" name="title" minLength={3} maxLength={160} placeholder="vd: Bảo trì máy chủ nâng cấp model" />
            <TextField
              label="Mã công ty"
              name="tenant_id"
              required={false}
              list={noticeTenants.length > 0 ? "notice-tenant-options" : undefined}
              hint="Để trống: áp dụng toàn hệ thống."
              placeholder="Để trống hoặc chọn công ty..."
            />
            {noticeTenants.length > 0 && (
              <datalist id="notice-tenant-options">
                {noticeTenants.map((t) => (
                  <option key={t} value={t} />
                ))}
              </datalist>
            )}
            <label className="block text-sm font-semibold text-ink">
              Nội dung thông báo
              <textarea
                className={`${INPUT} mt-1.5 leading-relaxed`}
                name="body"
                required
                minLength={3}
                maxLength={4000}
                rows={4}
                placeholder="Nhập nội dung chi tiết thông báo..."
              />
            </label>
            <div className="grid gap-3 sm:grid-cols-2">
              <TextField label="Bắt đầu hiệu lực" name="starts_at" type="datetime-local" />
              <TextField label="Kết thúc hiệu lực" name="expires_at" type="datetime-local" />
            </div>
            <label className="block text-sm font-semibold text-ink">
              Mức độ cảnh báo
              <select className={`${INPUT} mt-1.5`} name="level">
                <option value="info">Thông tin chung (Info)</option>
                <option value="warning">Cảnh báo bảo trì (Warning)</option>
                <option value="critical">Sự cố nghiêm trọng (Critical)</option>
              </select>
            </label>
            <div className="flex justify-end gap-2 border-t border-line-soft pt-3">
              <button type="button" className={BTN_SECONDARY} onClick={() => setOpenCreate(false)}>
                Hủy
              </button>
              <button disabled={w.pending || !canWrite} className={BTN_PRIMARY}>
                Đăng thông báo
              </button>
            </div>
          </form>
        </Dialog>
      )}

      {/* Danh sách thông báo */}
      {notices.length === 0 ? (
        <EmptyState
          title="Chưa có thông báo nào"
          desc="Các thông báo bảo trì hoặc sự cố được đăng tải sẽ xuất hiện tại đây."
        />
      ) : (
        <div className="space-y-4">
          {notices.map((n) => {
            const now = new Date();
            const isExpired = new Date(n.expires_at) <= now;
            const isScheduled = new Date(n.starts_at) > now;
            const badgeTone = n.level === "critical" ? "warn" : n.level === "warning" ? "warn" : "blue";

            return (
              <article
                key={n.id}
                className="rounded-2xl border border-line bg-paper p-5 shadow-bento transition-all hover:shadow-bento-hover"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <Badge tone={badgeTone}>
                        {n.level === "critical" ? "Sự cố nghiêm trọng" : n.level === "warning" ? "Cảnh báo" : "Thông tin"}
                      </Badge>
                      <h2 className="text-base font-bold text-ink">{n.title}</h2>
                    </div>
                    <span className="font-mono text-xs text-muted">
                      {n.tenant_id ? `Công ty: ${n.tenant_id}` : "Toàn nền tảng"}
                    </span>
                  </div>

                  <span className={`font-mono text-xs ${n.cancelled_at ? "text-flag" : isExpired || isScheduled ? "text-muted" : "text-ok font-semibold"}`}>
                    {n.cancelled_at ? "Đã thu hồi" : isExpired ? "Đã hết hạn" : isScheduled ? "Đã lên lịch" : "Đang phát sóng"}
                  </span>
                </div>

                <NoticeStatistics id={n.id} />
                <p className="my-3 text-sm leading-relaxed text-ink2 whitespace-pre-wrap rounded-xl bg-mist/40 p-3.5 border border-line-soft">
                  {n.body}
                </p>

                <div className="flex items-center justify-between text-xs text-muted pt-2 border-t border-line-soft">
                  <span className="font-mono">
                    {date(n.starts_at)} → {date(n.expires_at)}
                  </span>
                  {!n.cancelled_at && canWrite && (
                    <button
                      className={`${BTN_WARN} text-xs py-1 px-3`}
                      disabled={w.pending}
                      onClick={() => w.run(`/api/v1/platform/notices/${n.id}`, "DELETE", undefined)}
                    >
                      Thu hồi thông báo
                    </button>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      )}
    </PageShell>
  );
}

/* =========================================================================
   5. PLATFORM OPERATORS VIEW (/admin/quan-tri-vien)
   ========================================================================= */
export function OperatorsView({ operators }: { operators: Operator[] }) {
  const w = useWrite();
  const [editing, setEditing] = useState<Operator | "new" | null>(null);
  const labels: Record<string, string> = {
    owner: "Chủ nền tảng (Owner)",
    support: "Kỹ thuật hỗ trợ (Support)",
    billing: "Tài chính & Gói (Billing)",
    viewer: "Chỉ xem (Viewer)",
  };

  return (
    <PageShell
      title="Đội ngũ Quản trị Nền tảng"
      desc="Phân quyền bảo mật đa cấp cho các thành viên vận hành: Chủ nền tảng, Kỹ thuật hỗ trợ và Quản trị tài chính."
      aside={
        <button className={`${BTN_PRIMARY} flex items-center gap-1.5`} onClick={() => setEditing("new")}>
          <Plus className="h-4 w-4" aria-hidden="true" />
          <span>Thêm quản trị viên</span>
        </button>
      }
    >
      {w.feedback}

      <div className="overflow-hidden rounded-2xl border border-line bg-paper shadow-bento">
        <TableWrap>
          <thead>
            <tr className="border-b border-line bg-mist/60 text-[11px] font-mono uppercase tracking-[0.1em] text-muted">
              <th className="px-5 py-3.5 font-semibold min-w-[220px]">Quản trị viên</th>
              <th className="px-4 py-3.5 font-semibold min-w-[180px]">Vai trò & Quyền</th>
              <th className="px-4 py-3.5 font-semibold min-w-[130px]">Trạng thái</th>
              <th className="px-5 py-3.5 text-right font-semibold min-w-[120px]">Thao tác</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line-soft">
            {operators.map((o) => (
              <tr key={o.id} className="hover:bg-mist/40 transition-colors">
                <td className="px-5 py-4">
                  <span className="block font-bold text-ink">{o.full_name}</span>
                  <span className="font-mono text-xs text-muted">{o.email}</span>
                </td>
                <td className="px-4 py-4">
                  <Badge tone={o.access === "owner" ? "blue" : "plain"}>
                    {labels[o.access] ?? o.access}
                  </Badge>
                </td>
                <td className="px-4 py-4">
                  <Badge tone={o.is_active ? "good" : "warn"} className="gap-1.5">
                    <Dot tone={o.is_active ? "good" : "warn"} />
                    <span>{o.is_active ? "Hoạt động" : "Đã khóa"}</span>
                  </Badge>
                </td>
                <td className="px-5 py-4 text-right">
                  <button className={BTN_SECONDARY} onClick={() => setEditing(o)}>
                    Quản lý
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </TableWrap>
      </div>

      {/* Modal Quản lý Operator */}
      {editing && (
        <Dialog
          title={editing === "new" ? "Thêm quản trị viên nền tảng" : `Chỉnh sửa: ${editing.email}`}
          onClose={() => setEditing(null)}
        >
          <form
            className="space-y-4 p-6"
            onSubmit={(e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              w.run(
                editing === "new" ? "/api/v1/platform/operators" : `/api/v1/platform/operators/${editing.id}`,
                editing === "new" ? "POST" : "PATCH",
                editing === "new"
                  ? {
                      email: text(f, "email"),
                      full_name: text(f, "full_name"),
                      password: String(f.get("password")),
                      access: text(f, "access"),
                    }
                  : {
                      access: text(f, "access"),
                      is_active: f.has("is_active"),
                      reason: text(f, "reason"),
                    },
                () => setEditing(null)
              );
            }}
          >
            {editing === "new" && (
              <>
                <TextField label="Họ và tên" name="full_name" minLength={2} placeholder="vd: Lê Hoàng Minh" />
                <TextField label="Email công việc" name="email" type="email" placeholder="minh@dealmind.ai" />
                <TextField
                  label="Mật khẩu tạm thời"
                  name="password"
                  type="password"
                  minLength={8}
                  maxLength={128}
                  autoComplete="new-password"
                  hint="Người nhận bắt buộc phải đổi mật khẩu trước khi truy cập."
                />
              </>
            )}

            <label className="block text-sm font-semibold text-ink">
              Phân quyền truy cập
              <select
                className={`${INPUT} mt-1.5`}
                name="access"
                defaultValue={editing === "new" ? "viewer" : editing.access}
              >
                {Object.entries(labels).map(([v, label]) => (
                  <option value={v} key={v}>
                    {label}
                  </option>
                ))}
              </select>
            </label>

            {editing !== "new" && (
              <>
                <label className="flex items-center gap-2 text-sm font-medium text-ink">
                  <input
                    type="checkbox"
                    name="is_active"
                    defaultChecked={editing.is_active}
                    className="h-4 w-4 rounded accent-blue"
                  />
                  Cho phép tài khoản này đăng nhập vào hệ thống
                </label>
                <TextField label="Lý do thay đổi" name="reason" minLength={3} placeholder="Ghi nhận nhật ký..." />
              </>
            )}

            {w.feedback}
            <div className="flex justify-end gap-2 border-t border-line-soft pt-3">
              <button type="button" className={BTN_SECONDARY} onClick={() => setEditing(null)}>
                Hủy
              </button>
              <button disabled={w.pending} className={BTN_PRIMARY}>
                Lưu tài khoản
              </button>
            </div>
          </form>
        </Dialog>
      )}
    </PageShell>
  );
}

/* =========================================================================
   6. OPERATIONS & HEALTH VIEW (/admin/van-hanh)
   ========================================================================= */
export function OperationsView({
  data,
  access = "viewer",
}: {
  data: Operations;
  access?: string;
}) {
  const w = useWrite();
  const canWrite = ["owner", "support"].includes(access);
  const [retry, setRetry] = useState<{ path: string; label: string } | null>(null);
  const [queueTab, setQueueTab] = useState<"sessions" | "documents">("sessions");

  const opTenants = Array.from(
    new Set([
      ...data.sessions.map((s) => s.tenant_id),
      ...data.documents.map((d) => d.tenant_id),
    ])
  );

  const states: Record<string, { label: string; tone: "good" | "warn" | "muted" }> = {
    healthy: { label: "Hoạt động bình thường", tone: "good" },
    error: { label: "Sự cố kết nối", tone: "warn" },
    configured: { label: "Đã cấu hình, chưa kiểm tra", tone: "muted" },
    authenticated: { label: "Đã xác thực API", tone: "good" },
    browser_local: { label: "Chạy tại trình duyệt", tone: "muted" },
    checking: { label: "Đang kiểm tra", tone: "muted" },
    not_configured: { label: "Chưa cấu hình", tone: "muted" },
  };

  return (
    <PageShell
      title="Vận hành & Giám sát Dịch vụ"
      desc="Kiểm tra kết nối hạ tầng DB, kho MinIO và các provider AI. Giám sát và thử lại các tác vụ hàng đợi gặp sự cố."
    >
      {w.feedback}

      {/* Sức khỏe dịch vụ Grid */}
      <div className="mb-8">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-sm font-bold text-ink">Kiểm tra Kết nối Hạ tầng & Provider AI</h2>
          <span className="font-mono text-xs text-muted">Kiểm tra lúc: {date(data.checked_at)}</span>
        </div>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {data.checks
            .filter((c) => c.service !== "avatar")
            .map((c) => {
            const st = states[c.status] ?? { label: c.status, tone: "muted" };

            return (
              <div
                key={c.service}
                className="rounded-2xl border border-line bg-paper p-4 shadow-bento transition-all hover:shadow-bento-hover"
              >
                <div className="flex items-center justify-between">
                  <span className="font-bold text-sm text-ink">{c.service}</span>
                  <Badge tone={st.tone} className="gap-1.5">
                    <Dot tone={st.tone} />
                    <span>{st.label}</span>
                  </Badge>
                </div>
                <div className="mt-2.5 flex items-center justify-between text-xs text-muted">
                  <span>Thời gian phản hồi</span>
                  <span className="font-mono font-semibold text-ink">
                    {c.latency_ms !== null ? `${c.latency_ms} ms` : "—"}
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Tác vụ hàng đợi nền */}
      <div className="mb-8 overflow-hidden rounded-2xl border border-line bg-paper shadow-bento">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line-soft bg-mist/40 px-5 py-3">
          <div className="inline-flex rounded-xl border border-line bg-mist p-0.5 text-xs font-semibold">
            <button
              type="button"
              onClick={() => setQueueTab("sessions")}
              className={`rounded-lg px-3 py-1.5 transition-all ${
                queueTab === "sessions"
                  ? "bg-paper text-blue shadow-2xs"
                  : "text-muted hover:text-ink"
              }`}
            >
              Chấm điểm phiên luyện ({data.sessions.length})
            </button>
            <button
              type="button"
              onClick={() => setQueueTab("documents")}
              className={`rounded-lg px-3 py-1.5 transition-all ${
                queueTab === "documents"
                  ? "bg-paper text-blue shadow-2xs"
                  : "text-muted hover:text-ink"
              }`}
            >
              Lập chỉ mục RAG ({data.documents.length})
            </button>
          </div>

          <form method="get" className="flex items-center gap-2">
            <input
              name="tenant_id"
              list={opTenants.length > 0 ? "op-tenant-options" : undefined}
              placeholder="Lọc theo mã công ty..."
              className="h-8 rounded-lg border border-line bg-paper px-2.5 text-xs text-ink"
            />
            {opTenants.length > 0 && (
              <datalist id="op-tenant-options">
                {opTenants.map((tid) => (
                  <option key={tid} value={tid} />
                ))}
              </datalist>
            )}
            <button className={`${BTN_SECONDARY} text-xs py-1 px-2.5`}>Lọc</button>
          </form>
        </div>

        {queueTab === "sessions" ? (
          <TableWrap>
            <thead>
              <tr className="border-b border-line bg-mist/60 text-[11px] font-mono uppercase tracking-[0.1em] text-muted">
                <th className="px-5 py-3.5 font-semibold">Công ty</th>
                <th className="px-4 py-3.5 font-semibold">Mã phiên</th>
                <th className="px-4 py-3.5 font-semibold">Trạng thái</th>
                <th className="px-5 py-3.5 text-right font-semibold">Thao tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line-soft">
              {data.sessions.length === 0 ? (
                <tr>
                  <td colSpan={4} className="py-6 text-center text-xs text-muted">
                    Không có phiên chấm điểm nào bị lỗi.
                  </td>
                </tr>
              ) : (
                data.sessions.map((s) => (
                  <tr key={s.id} className="hover:bg-mist/40 transition-colors text-xs">
                    <td className="px-5 py-3.5 font-mono font-semibold text-ink">{s.tenant_id}</td>
                    <td className="px-4 py-3.5 font-mono">{s.id}</td>
                    <td className="px-4 py-3.5">
                      <Badge tone={s.status === "error" ? "warn" : "plain"}>
                        {s.status === "error" ? "Gặp sự cố" : "Đang chờ xử lý"}
                      </Badge>
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      {s.status === "error" && (
                        <button
                          className={BTN_SECONDARY}
                          disabled={!canWrite}
                          onClick={() =>
                            setRetry({
                              path: `/api/v1/platform/tenants/${seg(s.tenant_id)}/retry-sessions/${s.id}`,
                              label: `Chấm lại phiên ${s.id}`,
                            })
                          }
                        >
                          Thử lại
                        </button>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </TableWrap>
        ) : (
          <TableWrap>
            <thead>
              <tr className="border-b border-line bg-mist/60 text-[11px] font-mono uppercase tracking-[0.1em] text-muted">
                <th className="px-5 py-3.5 font-semibold">Công ty</th>
                <th className="px-4 py-3.5 font-semibold">Mã dự án & Tài liệu</th>
                <th className="px-4 py-3.5 font-semibold">Trạng thái</th>
                <th className="px-5 py-3.5 text-right font-semibold">Thao tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line-soft">
              {data.documents.length === 0 ? (
                <tr>
                  <td colSpan={4} className="py-6 text-center text-xs text-muted">
                    Không có tài liệu đang xử lý hoặc báo lỗi trong bộ lọc.
                  </td>
                </tr>
              ) : (
                data.documents.map((d) => (
                  <tr key={d.tenant_id + d.project_id + d.id} className="hover:bg-mist/40 transition-colors text-xs">
                    <td className="px-5 py-3.5 font-mono font-semibold text-ink">{d.tenant_id}</td>
                    <td className="px-4 py-3.5 font-mono text-muted">{d.project_id} / {d.id}</td>
                    <td className="px-4 py-3.5">
                      <Badge tone={d.status === "error" ? "warn" : "plain"}>
                        {d.status === "error" ? "Gặp sự cố" : "Đang xử lý"}
                      </Badge>
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      {d.status === "error" && (
                        <button
                          className={BTN_SECONDARY}
                          disabled={!canWrite}
                          onClick={() =>
                            setRetry({
                              path: `/api/v1/platform/tenants/${seg(d.tenant_id)}/retry-documents/${seg(d.project_id)}/${seg(d.id)}`,
                              label: `Lập chỉ mục lại ${d.id}`,
                            })
                          }
                        >
                          Thử lại
                        </button>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </TableWrap>
        )}
      </div>

      <OperationsDetails data={data} canWrite={canWrite} onRetry={setRetry} />
      <UsageEvents events={data.events} canReconcile={["owner", "billing"].includes(access)} pending={w.pending} feedback={w.feedback}
        onReconcile={(eventId, body, done) => w.run(`/api/v1/platform/usage/${seg(eventId)}/reconcile`, "POST", body, done)} />

      {/* Dialog thử lại tác vụ */}
      {retry && (
        <Dialog title={retry.label} onClose={() => setRetry(null)}>
          <form
            className="space-y-4 p-6"
            onSubmit={(e) => {
              e.preventDefault();
              w.run(retry.path, "POST", { reason: text(new FormData(e.currentTarget), "reason") }, () =>
                setRetry(null)
              );
            }}
          >
            <p className="rounded-xl border border-warn-edge bg-warn-soft p-3 text-xs text-warn">
              Lưu ý: Tác vụ thử lại có thể phát sinh thêm chi phí API gọi mô hình AI. Giới hạn tối đa 3 lần thử lại mỗi giờ.
            </p>
            <TextField label="Lý do thử lại tác vụ" name="reason" minLength={3} maxLength={1000} placeholder="vd: Timeout mạng hoặc kiểm tra lại sau khi cấu hình API key" />
            {w.feedback}
            <div className="flex justify-end gap-2 border-t border-line-soft pt-3">
              <button type="button" className={BTN_SECONDARY} onClick={() => setRetry(null)}>
                Hủy
              </button>
              <button disabled={w.pending || !canWrite} className={BTN_PRIMARY}>
                Xếp hàng thử lại
              </button>
            </div>
          </form>
        </Dialog>
      )}
    </PageShell>
  );
}
