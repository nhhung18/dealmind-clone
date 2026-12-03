"use client";

import Link from "next/link";
import { useState } from "react";
import {
  ArrowUpRight,
  Building2,
  CheckCircle2,
  Cpu,
  PieChart,
  Play,
  TrendingUp,
} from "lucide-react";
import PageShell from "../PageShell";
import { Badge } from "../kit";
import { ConnectedStatGrid } from "../ui";
import { LoadError } from "./form";
import RevenueView from "./RevenueView";
import type { Company, PlatformDashboard, RevenueReport, UsageReport } from "@/lib/platform";

function initialsOf(name: string) {
  const parts = name.trim().split(/\s+/);
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase() || "DM";
  return (parts[parts.length - 2][0] + parts[parts.length - 1][0]).toUpperCase();
}

export default function PlatformDashboardView({
  dashboard,
  usage,
  error,
  revenue,
  revenueFilters,
  revenueError,
}: {
  dashboard: (PlatformDashboard & { tenants: Company[]; review_pending_count: number; override_count?: number; average_machine_score?: number | null; machine_final_mae?: number | null }) | null;
  usage: UsageReport | null;
  error?: string;
  revenue?: RevenueReport | null;
  revenueFilters?: Record<string, string>;
  revenueError?: string;
}) {
  const [metricTab, setMetricTab] = useState<"cost" | "requests" | "tokens">("cost");
  const [hoverIndex, setHoverIndex] = useState<number | null>(null);
  const [highlightedService, setHighlightedService] = useState<string | null>(null);

  // Tính toán các chỉ số tài chính và quy mô
  const activeTenants = dashboard?.active_tenant_count ?? 0;
  const totalTenants = dashboard?.tenant_count ?? 0;
  const totalSessions = dashboard?.session_count ?? 0;
  const totalUsers = dashboard?.user_count ?? 0;

  // Chi phí AI ước tính từ sổ sử dụng
  const actualCostUsd = Number(usage?.summary?.estimated_cost_usd ?? "0");
  const totalRequests = usage?.summary?.requests ?? 0;
  const totalTokens = (usage?.summary?.input_tokens ?? 0) + (usage?.summary?.output_tokens ?? 0);
  const totalVoiceSeconds = usage?.summary?.voice_seconds ?? 0;
  const p95Latency = usage?.summary?.p95_ms ?? null;
  const totalErrors = usage?.summary?.errors ?? 0;

  // Dữ liệu chuỗi thời gian cho biểu đồ đường (Area Trend Chart)
  const dailyData = usage?.daily && usage.daily.length > 0 ? usage.daily : [];

  // Chuẩn bị tọa độ cho biểu đồ Area Chart SVG
  const chartWidth = 760;
  const chartHeight = 220;
  const paddingX = 40;
  const paddingY = 30;
  const plotWidth = chartWidth - paddingX * 2;
  const plotHeight = chartHeight - paddingY * 2;

  const maxVal = Math.max(
    ...dailyData.map((d) => {
      if (metricTab === "cost") return Number(d.estimated_cost_usd);
      if (metricTab === "requests") return d.requests;
      return (d.input_tokens + d.output_tokens) / 1000;
    }),
    0
  ) || 1;

  const points = dailyData.map((d, i) => {
    const val = metricTab === "cost"
      ? Number(d.estimated_cost_usd) || 0
      : metricTab === "requests"
        ? d.requests
        : ((d.input_tokens || 0) + (d.output_tokens || 0)) / 1000;
    const x = dailyData.length === 1 ? chartWidth / 2 : paddingX + (i / (dailyData.length - 1)) * plotWidth;
    const y = chartHeight - paddingY - (val / (maxVal * 1.15)) * plotHeight;
    return { x, y, data: d, val };
  });

  // Đoạn thẳng giữ đúng giá trị giữa các ngày, không tạo đỉnh giả do spline.
  const smoothLine = points.map((p, i) => `${i ? "L" : "M"} ${p.x} ${p.y}`).join(" ");
  const areaPath = points.length > 0
    ? `${smoothLine} L ${points[points.length - 1].x} ${chartHeight - paddingY} L ${points[0].x} ${chartHeight - paddingY} Z`
    : "";

  // Dữ liệu phân bổ chi phí dịch vụ AI (Donut Chart)
  const serviceLabels: Record<string, { label: string; color: string }> = {
    customer: { label: "Khách hàng AI (Hội thoại)", color: "var(--dm-teal)" },
    grader: { label: "Bộ máy chấm điểm Rubric", color: "var(--dm-blue)" },
    fact_check: { label: "Kiểm chứng Fact-Check RAG", color: "var(--dm-blue)" },
    stt: { label: "Nhận dạng giọng nói (STT)", color: "var(--dm-gold)" },
    tts: { label: "Tổng hợp giọng nói (TTS)", color: "var(--dm-ok)" },
    avatar: { label: "Mô phỏng biểu cảm Avatar", color: "var(--dm-flag)" },
    embedding: { label: "Vector Embedding tài liệu", color: "var(--dm-slab-blue)" },
  };

  const rawServices = usage?.services ?? [];

  const totalServiceCost = rawServices.reduce((acc, s) => acc + (Number(s.estimated_cost_usd) || 0), 0) || 1;
  const donutRadius = 62;
  const donutCircumference = 2 * Math.PI * donutRadius;
  let accumulatedPercent = 0;

  const donutSlices = rawServices.map((s) => {
    const cost = Number(s.estimated_cost_usd) || 0;
    const pct = cost / totalServiceCost;
    const strokeDasharray = `${(donutCircumference * pct).toFixed(2)} ${donutCircumference.toFixed(2)}`;
    const strokeDashoffset = (-donutCircumference * accumulatedPercent).toFixed(2);
    accumulatedPercent += pct;
    return {
      ...s,
      cost,
      pct: Math.round(pct * 100),
      strokeDasharray,
      strokeDashoffset,
      meta: serviceLabels[s.service] ?? { label: s.service, color: "var(--dm-muted)" },
    };
  });

  return (
    <PageShell
      title="Tổng quan nền tảng"
      desc="Nắm bắt quy mô khách hàng, mức sử dụng AI và những việc cần theo dõi."
    >
      <LoadError message={error} />

      {/* ==================== 1. KPI CONNECTED STAT GRID ==================== */}
      <div className="mb-7">
        <ConnectedStatGrid cols={4}>
          {/* Cell 1: Công ty hoạt động */}
          <div className="group border-r border-b border-line bg-paper p-5 transition-colors hover:bg-mist/30">
            <div className="flex items-start justify-between">
              <p className="text-[11.5px] font-semibold uppercase tracking-wider text-muted">Công ty hoạt động</p>
              <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-teal-soft text-teal">
                <Building2 className="h-4 w-4" aria-hidden="true" />
              </div>
            </div>
            <p className="mt-3 font-display text-[28px] font-extrabold tracking-tight tabular-nums text-ink">
              {dashboard ? activeTenants.toLocaleString("vi-VN") : "—"}
            </p>
            <p className="mt-0.5 text-xs text-muted">/ {dashboard ? totalTenants : "—"} công ty</p>
            <div className="mt-3 flex items-center justify-between border-t border-line-soft pt-2.5 text-[11.5px]">
              <span className="text-muted">{dashboard ? totalUsers : "—"} tài khoản</span>
              <span className="inline-flex items-center gap-1 font-semibold text-teal">
                <TrendingUp className="h-3 w-3" aria-hidden="true" />
                <span>Toàn nền tảng</span>
              </span>
            </div>
          </div>

          {/* Cell 2: Chi phí AI */}
          <div className="group border-r border-b border-line bg-paper p-5 transition-colors hover:bg-mist/30">
            <div className="flex items-start justify-between">
              <p className="text-[11.5px] font-semibold uppercase tracking-wider text-muted">Chi phí AI ước tính</p>
              <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-blue-soft text-blue">
                <Cpu className="h-4 w-4" aria-hidden="true" />
              </div>
            </div>
            <p className="mt-3 font-display text-[28px] font-extrabold tracking-tight tabular-nums text-blue">
              {usage ? `$${actualCostUsd.toFixed(3)}` : "—"}
            </p>
            <p className="mt-0.5 font-mono text-xs text-muted">USD kỳ báo cáo</p>
            <div className="mt-3 flex items-center justify-between border-t border-line-soft pt-2.5 text-[11.5px] text-muted">
              <span>{usage ? `${(totalTokens / 1_000).toFixed(1)}k tokens` : "Chưa tải được"}</span>
              <span>{usage ? `${Math.ceil(totalVoiceSeconds / 60)}p voice` : ""}</span>
            </div>
          </div>

          {/* Cell 3: Lượt gọi AI */}
          <div className="group border-r border-b border-line bg-paper p-5 transition-colors hover:bg-mist/30">
            <div className="flex items-start justify-between">
              <p className="text-[11.5px] font-semibold uppercase tracking-wider text-muted">Lượt gọi AI</p>
              <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-ok-soft text-ok">
                <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
              </div>
            </div>
            <p className="mt-3 font-display text-[28px] font-extrabold tracking-tight tabular-nums text-ok">
              {usage ? totalRequests.toLocaleString("vi-VN") : "—"}
            </p>
            <p className="mt-0.5 text-xs text-muted">yêu cầu thành công</p>
            <div className="mt-3 flex items-center justify-between border-t border-line-soft pt-2.5 text-[11.5px]">
              <span className={`font-semibold ${totalErrors > 0 ? "text-flag" : "text-muted"}`}>
                {usage ? `${totalErrors} lỗi` : "Chưa tải được"}
              </span>
              <span className="font-mono text-muted">p95: {p95Latency !== null ? `${p95Latency}ms` : "—"}</span>
            </div>
          </div>

          {/* Cell 4: Hoạt động luyện tập */}
          <div className="group border-r border-b border-line bg-paper p-5 transition-colors hover:bg-mist/30">
            <div className="flex items-start justify-between">
              <p className="text-[11.5px] font-semibold uppercase tracking-wider text-muted">Hoạt động luyện tập</p>
              <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-warn-soft text-warn">
                <Play className="h-4 w-4" aria-hidden="true" />
              </div>
            </div>
            <p className="mt-3 font-display text-[28px] font-extrabold tracking-tight tabular-nums text-ink">
              {dashboard ? totalSessions.toLocaleString("vi-VN") : "—"}
            </p>
            <p className="mt-0.5 font-mono text-xs text-muted">phiên luyện tập</p>
            <div className="mt-3 flex items-center justify-between border-t border-line-soft pt-2.5 text-[11.5px] text-muted">
              <span className="font-medium text-ink">{dashboard ? dashboard.project_count : "—"} dự án</span>
              <span className="font-semibold text-warn">{dashboard?.review_pending_count ?? "—"} chờ duyệt</span>
            </div>
          </div>
        </ConnectedStatGrid>
      </div>

      {revenue ? <RevenueView data={revenue} filters={revenueFilters} /> : <section id="doanh-thu" className="mb-7 rounded-[28px] border border-line bg-paper p-6 shadow-section">
        <h2 className="mb-3 text-base font-bold text-ink">Doanh thu & Giao dịch</h2>
        <LoadError message={revenueError || "Chưa tải được dữ liệu doanh thu."} />
      </section>}

      {/* ==================== 2. INTERACTIVE CHARTS GRID ==================== */}
      <div className="mb-7 grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Biểu đồ xu hướng Area Chart (2 Cột) */}
        <div className="rounded-[28px] border border-line bg-paper p-6 shadow-section lg:col-span-2">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between border-b border-line pb-4">
            <div>
              <h2 className="text-[15px] font-bold text-ink">Sử dụng AI theo ngày</h2>
              <p className="mt-1 text-xs text-muted">{usage ? `${usage.since.slice(0, 10)} → ${usage.until.slice(0, 10)} · UTC` : "Chưa tải được dữ liệu sử dụng"}</p>
            </div>
            {/* Tabs chọn chỉ số — pill segmented control */}
            <div className="inline-flex rounded-[20px] border border-line bg-mist p-1 text-[12.5px] font-semibold">
              {(["cost", "requests", "tokens"] as const).map((tab) => (
                <button
                  key={tab}
                  type="button"
                  onClick={() => setMetricTab(tab)}
                  aria-pressed={metricTab === tab}
                  className={`rounded-[16px] px-3.5 py-1.5 transition-all ${
                    metricTab === tab ? "bg-paper text-blue shadow-section" : "text-muted hover:text-ink"
                  }`}
                >
                  {tab === "cost" ? "Chi phí ($)" : tab === "requests" ? "Lượt gọi" : "Tokens (k)"}
                </button>
              ))}
            </div>
          </div>

          {/* SVG Interactive Area Chart */}
          {dailyData.length === 0 ? <p className="grid min-h-56 place-items-center text-sm text-muted">{usage ? "Chưa có lượt sử dụng AI trong kỳ này." : "Không thể hiển thị biểu đồ khi chưa tải được dữ liệu."}</p> : <div className="relative mt-5">
            <svg
              viewBox={`0 0 ${chartWidth} ${chartHeight}`}
              className="w-full overflow-visible"
              role="img"
              aria-label="Biểu đồ sử dụng AI theo ngày. Số liệu đầy đủ trong bảng bên dưới."
              onMouseLeave={() => setHoverIndex(null)}
            >
              <defs>
                <linearGradient id="areaGradient" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="var(--dm-teal)" stopOpacity="0.32" />
                  <stop offset="60%" stopColor="var(--dm-teal)" stopOpacity="0.08" />
                  <stop offset="100%" stopColor="var(--dm-teal)" stopOpacity="0" />
                </linearGradient>
              </defs>

              {/* Lưới ngang (Horizontal Gridlines) */}
              {[0, 0.33, 0.66, 1].map((pct, i) => {
                const y = chartHeight - paddingY - pct * plotHeight;
                const labelVal = (maxVal * 1.15 * pct);
                const displayVal = metricTab === "cost"
                  ? `$${labelVal.toLocaleString("en-US", { maximumSignificantDigits: 3 })}`
                  : metricTab === "requests"
                    ? Math.round(labelVal)
                    : `${Math.round(labelVal)}k`;
                return (
                  <g key={i}>
                    <line
                      x1={paddingX}
                      y1={y}
                      x2={chartWidth - paddingX}
                      y2={y}
                      stroke="var(--dm-line-soft)"
                      strokeDasharray="4 4"
                      strokeWidth="1"
                    />
                    <text
                      x={paddingX - 8}
                      y={y + 3}
                      textAnchor="end"
                      className="fill-muted font-mono text-[12px]"
                    >
                      {displayVal}
                    </text>
                  </g>
                );
              })}

              {/* Vùng đổ màu Gradient Fill */}
              {areaPath && (
                <path d={areaPath} fill="url(#areaGradient)" className="transition-all duration-500" />
              )}

              {/* Đường spline chính */}
              {smoothLine && (
                <path
                  d={smoothLine}
                  fill="none"
                  stroke="var(--dm-teal)"
                  strokeWidth="2.5"
                  strokeLinecap="round"
                  pathLength={1000}
                  className="animate-stroke-draw"
                />
              )}

              {/* Điểm tương tác (Interactive Hover Points) */}
              {points.map((p, i) => (
                <g key={i} className="cursor-pointer" onMouseEnter={() => setHoverIndex(i)}>
                  <rect
                    x={p.x - plotWidth / (points.length * 2)}
                    y={paddingY}
                    width={plotWidth / points.length}
                    height={plotHeight}
                    fill="transparent"
                  />
                  <circle
                    cx={p.x}
                    cy={p.y}
                    r={hoverIndex === i ? "5.5" : "3.5"}
                    fill="var(--dm-paper)"
                    stroke="var(--dm-teal)"
                    strokeWidth={hoverIndex === i ? "2.5" : "1.8"}
                    className="transition-all duration-200"
                  />
                  <text
                    x={p.x}
                    y={chartHeight - 8}
                    textAnchor="middle"
                    className={`font-mono text-[12px] transition-colors ${
                      hoverIndex === i ? "fill-blue font-bold" : "fill-muted"
                    }`}
                  >
                    {(i === 0 || i === points.length - 1 || i % Math.max(1, Math.ceil(points.length / 6)) === 0) ? p.data.date.slice(5) : ""}
                  </text>
                </g>
              ))}

              {/* Đường dóng đứng khi Hover */}
              {hoverIndex !== null && points[hoverIndex] && (
                <line
                  x1={points[hoverIndex].x}
                  y1={paddingY}
                  x2={points[hoverIndex].x}
                  y2={chartHeight - paddingY}
                  stroke="var(--dm-teal)"
                  strokeDasharray="2 2"
                  strokeWidth="1"
                  className="pointer-events-none"
                />
              )}
            </svg>

            {/* Tooltip */}
            {hoverIndex !== null && points[hoverIndex] && (
              <div
                className="pointer-events-none absolute -top-3 z-20 -translate-x-1/2 rounded-[16px] border border-line bg-paper/95 p-3 text-xs shadow-luxury backdrop-blur-md"
                style={{ left: `${(points[hoverIndex].x / chartWidth) * 100}%` }}
              >
                <div className="flex items-center justify-between gap-3 font-mono text-[11px] text-muted border-b border-line-soft pb-1.5 mb-1.5">
                  <span>{points[hoverIndex].data.date}</span>
                  <span className="font-semibold text-teal">
                    {metricTab === "cost" ? `$${Number(points[hoverIndex].data.estimated_cost_usd).toFixed(3)} USD` : metricTab === "requests" ? `${points[hoverIndex].data.requests} reqs` : `${Math.round(points[hoverIndex].val)}k tokens`}
                  </span>
                </div>
                <div className="grid grid-cols-2 gap-x-4 gap-y-1 text-[11.5px]">
                  <span className="text-muted">Lượt gọi AI:</span>
                  <span className="font-mono font-semibold text-ink text-right">{points[hoverIndex].data.requests}</span>
                  <span className="text-muted">Lỗi tác vụ:</span>
                  <span className={`font-mono font-semibold text-right ${points[hoverIndex].data.errors > 0 ? "text-flag" : "text-ok"}`}>{points[hoverIndex].data.errors}</span>
                  <span className="text-muted">Chi phí:</span>
                  <span className="font-mono font-semibold text-ink text-right">${points[hoverIndex].data.estimated_cost_usd}</span>
                </div>
              </div>
            )}
          </div>}
          {dailyData.length > 0 && <details className="mt-4 border-t border-line pt-3 text-xs">
            <summary className="cursor-pointer font-semibold text-ink2">Xem số liệu theo ngày</summary>
            <div className="mt-3 max-h-64 overflow-auto"><table className="w-full text-left tabular-nums">
              <caption className="sr-only">Mức sử dụng AI theo ngày UTC</caption>
              <thead><tr>{["Ngày", "Chi phí (USD)", "Lượt gọi", "Tokens", "Lỗi"].map(label => <th key={label} scope="col" className="whitespace-nowrap px-2 py-2 font-semibold">{label}</th>)}</tr></thead>
              <tbody>{dailyData.map(d => <tr key={d.date} className="border-t border-line-soft"><th scope="row" className="whitespace-nowrap px-2 py-2 font-medium">{d.date}</th><td className="px-2 py-2">{d.estimated_cost_usd}</td><td className="px-2 py-2">{d.requests}</td><td className="px-2 py-2">{d.input_tokens + d.output_tokens}</td><td className="px-2 py-2">{d.errors}</td></tr>)}</tbody>
            </table></div>
          </details>}
        </div>

        {/* Donut Chart - Cơ cấu chi phí AI */}
        <div className="rounded-[28px] border border-line bg-paper p-6 shadow-section">
          <div className="flex items-center justify-between border-b border-line pb-3.5">
            <div>
              <h2 className="text-[15px] font-bold text-ink">Cơ cấu Chi phí Dịch vụ</h2>
              <p className="mt-0.5 text-xs text-muted">Tỷ trọng chi phí AI theo module</p>
            </div>
            <PieChart className="h-4 w-4 text-muted" aria-hidden="true" />
          </div>

          {/* SVG Donut Ring */}
          <div className="relative my-4 flex justify-center">
            <svg width="150" height="150" viewBox="0 0 150 150" className="rotate-[-90deg]">
              <circle cx="75" cy="75" r={donutRadius} fill="none" stroke="var(--dm-mist)" strokeWidth="14" />
              {donutSlices.map((slice, i) => (
                <circle
                  key={i}
                  cx="75"
                  cy="75"
                  r={donutRadius}
                  fill="none"
                  stroke={slice.meta.color}
                  strokeWidth={highlightedService === slice.service ? "18" : "14"}
                  strokeDasharray={slice.strokeDasharray}
                  strokeDashoffset={slice.strokeDashoffset}
                  className="cursor-pointer transition-all duration-300"
                  onMouseEnter={() => setHighlightedService(slice.service)}
                  onMouseLeave={() => setHighlightedService(null)}
                />
              ))}
            </svg>
            <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
              <span className="font-mono text-[11px] uppercase tracking-wider text-muted">Tổng cộng</span>
              <span className="font-display text-lg font-extrabold tabular-nums text-ink">
                {usage ? `$${actualCostUsd.toFixed(3)}` : "—"}
              </span>
            </div>
          </div>

          {/* Legend */}
          <div className="max-h-[170px] space-y-1 overflow-y-auto pr-1">
            {donutSlices.length === 0 && <p className="py-3 text-sm text-muted">{usage ? "Chưa có dữ liệu dịch vụ trong kỳ này." : "Chưa tải được dữ liệu dịch vụ."}</p>}
            {donutSlices.map((s) => (
              <div
                key={s.service}
                className={`flex cursor-pointer items-center justify-between rounded-[12px] px-2.5 py-1.5 text-xs transition-colors ${
                  highlightedService === s.service ? "bg-mist font-semibold" : "text-ink2 hover:bg-mist/60"
                }`}
                onMouseEnter={() => setHighlightedService(s.service)}
                onMouseLeave={() => setHighlightedService(null)}
              >
                <div className="flex min-w-0 items-center gap-2">
                  <span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ backgroundColor: s.meta.color }} />
                  <span className="truncate">{s.meta.label}</span>
                </div>
                <div className="flex shrink-0 items-center gap-2 font-mono">
                  <span className="text-muted">{s.pct}%</span>
                  <span className="font-semibold text-ink">${s.cost < 0.05 && s.cost > 0 ? s.cost.toFixed(3) : s.cost.toFixed(2)}</span>
                </div>
              </div>
            ))}
          </div>
          {usage && <p className="mt-3 text-xs leading-relaxed text-muted">{usage.summary.unpriced} lượt chưa định giá · Tổng chỉ gồm chi phí đã tính được.</p>}
        </div>
      </div>

      {/* ==================== 3. TOP ORGANIZATIONS ==================== */}
      <div className="mb-7">
        <div className="overflow-hidden rounded-[28px] border border-line bg-paper shadow-section">
          {/* Header */}
          <div className="flex items-center justify-between px-6 py-4 border-b border-line">
            <div>
              <h2 className="text-[15px] font-bold text-ink">Mức độ Tiêu thụ theo Tổ chức</h2>
              <p className="mt-0.5 text-xs text-muted">Phân bổ chi phí và lưu lượng giữa các doanh nghiệp khách hàng</p>
            </div>
            <Link
              href="/admin/cong-ty"
              className="inline-flex items-center gap-1 rounded-[12px] border border-line bg-mist px-3 py-1.5 text-xs font-semibold text-ink2 transition-colors hover:border-blue/20 hover:bg-blue-soft hover:text-blue"
            >
              <span>Xem tất cả {totalTenants} công ty</span>
              <ArrowUpRight className="h-3 w-3" aria-hidden="true" />
            </Link>
          </div>

          {(!dashboard?.tenants || dashboard.tenants.length === 0) ? (
            <p className="py-10 text-center text-sm text-muted">{dashboard ? "Chưa có công ty nào trong hệ thống." : "Chưa tải được danh sách công ty."}</p>
          ) : (
            <div>
              {dashboard.tenants.slice(0, 5).map((c, idx) => {
                const tenantCost = usage?.companies.find((co) => co.tenant_id === c.id);
                const costVal = tenantCost ? Number(tenantCost.estimated_cost_usd) : null;
                const relativePct = Math.min(100, Math.round((c.session_count / Math.max(totalSessions, 1)) * 100));

                return (
                  <div
                    key={c.id}
                    className={`flex flex-wrap items-center gap-4 px-6 py-4 transition-colors hover:bg-mist/40 ${idx < (dashboard.tenants.length - 1) && idx < 4 ? "border-b border-line-soft" : ""}`}
                  >
                    {/* Rank + Avatar + Name */}
                    <div className="flex min-w-0 flex-1 items-center gap-3">
                      <span className="w-5 shrink-0 text-center font-mono text-[12px] font-bold text-muted">
                        {idx + 1}
                      </span>
                      <span className="grid h-8 w-8 shrink-0 place-items-center rounded-xl bg-blue font-mono text-[11px] font-bold text-white">
                        {initialsOf(c.name)}
                      </span>
                      <div className="min-w-0">
                        <Link
                          href={`/admin/cong-ty/${encodeURIComponent(c.id)}`}
                          className="block truncate text-[13.5px] font-semibold text-ink hover:underline"
                        >
                          {c.name}
                        </Link>
                        <span className="font-mono text-[11px] text-muted">{c.user_count} người dùng</span>
                      </div>
                    </div>

                    {/* Progress bar + pct */}
                    <div className="flex w-40 shrink-0 items-center gap-2 lg:w-52">
                      <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-mist">
                        <div
                          className="h-full rounded-full bg-teal transition-all duration-700"
                          style={{ width: `${relativePct}%` }}
                        />
                      </div>
                      <span className="w-8 shrink-0 text-right font-mono text-[11.5px] text-muted">{relativePct}%</span>
                    </div>

                    {/* Sessions + cost + status */}
                    <div className="flex shrink-0 items-center gap-5">
                      <div className="text-right">
                        <span className="block font-mono text-[13px] font-semibold tabular-nums text-ink">{c.session_count} phiên</span>
                        <span className="font-mono text-[11px] text-muted">{costVal !== null ? `$${costVal.toFixed(3)}` : usage ? "Không có lượt sử dụng" : "..."}</span>
                      </div>
                      <Badge tone={c.is_active ? "good" : "warn"}>
                        {c.is_active ? "Hoạt động" : "Đã khóa"}
                      </Badge>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </PageShell>
  );
}
