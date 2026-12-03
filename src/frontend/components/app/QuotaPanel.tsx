import { formatQuotaValue, quotaLabel } from "@/lib/platform";
import type { QuotaSnapshot } from "@/lib/platform";

export default function QuotaPanel({ data, showInternalLimits = true }: { data: QuotaSnapshot; showInternalLimits?: boolean }) {
  const metrics = Object.entries(data.metrics).filter(([key]) => showInternalLimits || !["budget_usd", "concurrent_jobs"].includes(key));
  const resetDates = [...new Set(metrics.flatMap(([, metric]) => metric.resets_at ? [metric.resets_at] : []))];
  return <section className="mb-6 rounded-2xl border border-line bg-paper p-5">
    <h2 className="text-base font-bold text-ink">Hạn mức đang sử dụng</h2>
    <p className="mt-1 text-xs text-muted">{data.plan?.name ?? "Chưa gắn gói"} · Kỳ tháng UTC · Số đã dùng gồm phần đang xử lý và dự trù chưa xác nhận.</p>
    {resetDates.length === 1 && <p className="mt-1 text-xs text-muted">Kỳ mới: {new Date(resetDates[0]).toLocaleDateString("vi-VN", { timeZone: "UTC" })} UTC</p>}
    <div className={showInternalLimits ? "mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3" : "mt-5 flex flex-col divide-y divide-line-soft"}>{metrics.map(([key, v]) => {
      const used = v.used === null ? null : Number(v.used);
      const maximum = v.limit === null ? null : Number(v.limit);
      const percent = v.status !== "unknown" && used !== null && Number.isFinite(used) && maximum !== null && Number.isFinite(maximum) && maximum > 0
        ? Math.floor(Math.max(0, used) / maximum * 100) : null;
      const usageLabel = v.status === "unknown" || used === null ? "Chưa xác định" : maximum === null ? "0% đã sử dụng" : maximum === 0 ? "Không bao gồm" : percent === null ? "Chưa xác định" : `${percent.toLocaleString("vi-VN")}% đã sử dụng`;
      return <div key={key} className={showInternalLimits ? "rounded-xl border border-line-soft p-3" : "py-4 first:pt-0 last:pb-0"}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-xs text-muted">{quotaLabel(key)}</h3>
        <span className="text-xs font-semibold text-ink">{usageLabel}</span>
      </div>
      <div role={percent === null ? undefined : "progressbar"} aria-hidden={percent === null ? true : undefined}
        aria-label={percent === null ? undefined : quotaLabel(key)} aria-valuemin={percent === null ? undefined : 0}
        aria-valuemax={percent === null ? undefined : 100} aria-valuenow={percent === null ? undefined : Math.min(100, percent)}
        aria-valuetext={percent === null ? undefined : usageLabel} className="mt-3 h-2 overflow-hidden rounded-full bg-mist2">
        <div className={`h-full rounded-full ${percent !== null && percent >= 100 ? "bg-flag" : percent !== null && percent >= 80 ? "bg-warn" : "bg-teal"}`} style={{ width: `${percent === null ? 0 : Math.min(100, percent)}%` }} />
      </div>
      <p className="mt-2 font-mono text-sm font-semibold text-ink">Đã sử dụng: {v.used === null ? "Chưa đo được" : formatQuotaValue(key, v.used)} / {v.limit === null ? "Không giới hạn" : formatQuotaValue(key, v.limit)}</p>
      {(v.status === "unknown" || v.limit !== null) && <p className={`mt-1 text-xs ${v.status === "available" ? "text-muted" : "text-warn"}`}>{v.status === "unknown" || v.remaining === null ? "Cần đo lại hoặc đối soát" : `Còn lại: ${formatQuotaValue(key, v.remaining)}`}</p>}
      {resetDates.length > 1 && v.resets_at && <p className="mt-1 text-[12px] text-muted">Kỳ mới: {new Date(v.resets_at).toLocaleDateString("vi-VN", { timeZone: "UTC" })} UTC</p>}
    </div>;
    })}</div>
    {showInternalLimits && (data.unpriced_events ?? 0) > 0 && <p role="status" className="mt-3 text-xs text-warn">{data.unpriced_events} lượt chưa định giá; ngân sách còn lại chưa thể xác nhận.</p>}
  </section>;
}
