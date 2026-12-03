"use client";

import Link from "next/link";
import { useState } from "react";
import type { UsageReport } from "@/lib/platform";

const services: Record<string, string> = {
  customer: "Hội thoại khách AI", grader: "Chấm điểm", fact_check: "Kiểm chứng phát ngôn",
  embedding: "Embedding tài liệu", scenario: "Dựng kịch bản", stt: "Nhận dạng giọng nói",
  tts: "Tổng hợp giọng nói", avatar: "Avatar",
};
const number = (value: number) => value.toLocaleString("vi-VN", { maximumFractionDigits: 8 });

export default function UsageChart({ data, group }: { data: UsageReport; group: "companies" | "services" | "daily" }) {
  const [metric, setMetric] = useState<"cost" | "requests">("cost");
  const rows = group === "companies"
    ? data.companies.map((row) => ({ ...row, id: row.tenant_id, label: row.tenant_id }))
    : group === "services"
      ? data.services.map((row) => ({ ...row, id: row.service, label: services[row.service] ?? row.service }))
      : data.daily.map((row) => ({ ...row, id: row.date, label: row.date }));
  const points = rows.map((row) => ({ ...row, value: metric === "cost" ? Number(row.estimated_cost_usd) : row.requests }))
    .sort((a, b) => group === "daily" ? a.id.localeCompare(b.id) : b.value - a.value || a.id.localeCompare(b.id));
  const maximum = points.reduce((max, point) => Math.max(max, point.value), 0);
  const scale = maximum || 1;
  const format = (value: number) => metric === "cost" ? `$${number(value)}` : number(value);
  const label = metric === "cost" ? "Chi phí đã định giá (USD)" : "Lượt gọi AI";
  const unpriced = rows.reduce((sum, row) => sum + row.unpriced, 0);
  const width = 800, height = 260, left = 90, right = 28, top = 20, bottom = 42;
  const plotWidth = width - left - right, baseline = height - bottom, plotHeight = baseline - top;
  const firstDay = group === "daily" && points.length ? Date.parse(points[0].id) : 0;
  const lastDay = group === "daily" && points.length ? Date.parse(points[points.length - 1].id) : 0;
  const daySlots = Math.max(1, (lastDay - firstDay) / 86400000 + 1);
  const barWidth = Math.min(40, plotWidth / daySlots * 0.6);
  const x = (day: string) => left + ((Date.parse(day) - firstDay) / 86400000 + 0.5) / daySlots * plotWidth;
  const ticks = maximum ? [...new Set([0, 0.25, 0.5, 0.75, 1].map((ratio) => metric === "requests" ? Math.ceil(maximum * ratio) : maximum * ratio))] : [0];

  return <figure className="p-5 sm:p-6">
    <div className="mb-6 flex flex-wrap items-start justify-between gap-3">
      <div>
        <h2 className="text-base font-semibold tracking-tight text-ink">{group === "daily" ? "Xu hướng sử dụng theo ngày" : group === "companies" ? "Mức tiêu thụ theo công ty" : "Phân bổ theo dịch vụ AI"}</h2>
        <p className="mt-1 text-xs text-muted">{label}{group === "daily" ? " · ngày UTC" : " · sắp xếp từ cao xuống thấp"}</p>
      </div>
      <div className="inline-flex rounded-lg bg-mist p-1 text-xs font-medium" aria-label="Chỉ số biểu đồ">
        {(["cost", "requests"] as const).map((value) => <button key={value} type="button" aria-pressed={metric === value}
          onClick={() => setMetric(value)} className={`rounded-md px-3 py-1.5 transition-colors ${metric === value ? "bg-paper text-ink shadow-2xs" : "text-muted hover:text-ink"}`}>
          {value === "cost" ? "Chi phí" : "Lượt gọi"}
        </button>)}
      </div>
    </div>

    {!points.length ? <div className="rounded-xl bg-mist/60 px-5 py-12 text-center text-sm text-muted">Chưa có dữ liệu sử dụng trong kỳ lọc.</div>
      : group === "daily" ? <div className="grid grid-cols-[5rem_minmax(0,1fr)] gap-x-3">
        <div className="relative h-[218px]" aria-hidden="true">
          {ticks.map((tick) => <span key={tick} className="absolute right-0 -translate-y-1/2 font-mono text-[11px] tabular-nums text-muted" style={{ top: baseline - tick / scale * plotHeight }}>{format(tick)}</span>)}
        </div>
        <svg viewBox={`0 0 ${plotWidth} ${baseline}`} preserveAspectRatio="none" className="h-[218px] w-full" role="img" aria-label={`${label} theo ngày UTC`}>
          <title>{`${label} theo ngày UTC; số liệu chi tiết ở bảng bên dưới.`}</title>
          {ticks.map((tick) => <g key={tick}>
            <line x1={0} x2={plotWidth} y1={baseline - tick / scale * plotHeight} y2={baseline - tick / scale * plotHeight} stroke="var(--dm-line)" strokeDasharray={tick ? "3 5" : undefined} />
          </g>)}
          {points.map((point) => <g key={point.id}>
            <rect x={x(point.id) - left - barWidth / 2} y={baseline - point.value / scale * plotHeight} width={barWidth} height={point.value / scale * plotHeight}
              rx="3" fill="var(--dm-teal)" tabIndex={0} role="img" aria-label={`${point.label}: ${format(point.value)}`}>
              <title>{`${point.label}: ${format(point.value)} · ${point.requests} lượt gọi · ${point.errors} lỗi · ${point.unpriced} chưa định giá`}</title>
            </rect>
          </g>)}
        </svg>
        <div className="relative col-start-2 h-7 text-[11px] text-muted" aria-hidden="true">
          {points.map((point, index) => (index === 0 || index === points.length - 1 || index % Math.ceil(points.length / 6) === 0) &&
            <span key={point.id} className={`absolute top-2 -translate-x-1/2 font-mono ${points.length > 4 && index !== 0 && index !== points.length - 1 ? "hidden sm:block" : ""}`} style={{ left: `${(x(point.id) - left) / plotWidth * 100}%` }}>{point.id.slice(8)}/{point.id.slice(5, 7)}</span>)}
        </div>
      </div> : <div className="max-h-[420px] space-y-5 overflow-y-auto pr-1">
        {points.map((point) => <div key={point.id} className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-2 sm:grid-cols-[minmax(8rem,12rem)_minmax(0,1fr)_auto]">
          <div className="min-w-0 sm:order-1">
            {group === "companies" ? <Link className="break-all text-sm font-semibold text-ink hover:text-teal-hi hover:underline" href={`/admin/cong-ty/${encodeURIComponent(point.id)}`}>{point.label}</Link>
              : <span className="block text-sm font-medium text-ink">{point.label}</span>}
            {group === "services" && <span className="font-mono text-[11px] text-muted">{point.id}</span>}
            {point.unpriced > 0 && <span className="block text-[11px] text-warn">{number(point.unpriced)} lượt chưa định giá</span>}
          </div>
          <span className="text-right font-mono text-sm font-semibold tabular-nums text-ink sm:order-3">{format(point.value)}</span>
          <div className="col-span-2 h-3 overflow-hidden rounded-sm bg-mist sm:order-2 sm:col-span-1" role="img" aria-label={`${point.label}: ${format(point.value)}`}>
            <div className="h-full rounded-sm bg-teal" style={{ width: `${point.value / scale * 100}%` }} />
          </div>
        </div>)}
      </div>}
    <figcaption className={`mt-6 border-t border-line-soft pt-3 text-xs leading-relaxed ${unpriced > 0 ? "text-warn" : "text-muted"}`}>
      {unpriced > 0 ? `${number(unpriced)} lượt chưa định giá. Biểu đồ chi phí chỉ gồm phần đã có giá; tổng chi phí còn chưa đầy đủ.`
        : "Chi phí ước tính theo đơn giá được lưu khi gọi AI."}
      {group === "daily" && " Cột nằm theo ngày thực tế; ngày không có bản ghi không được thêm số liệu."}
    </figcaption>
  </figure>;
}
