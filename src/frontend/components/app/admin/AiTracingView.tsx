"use client";

import Link from "next/link";
import { useState } from "react";
import {
  Activity,
  ArrowLeft,
  ArrowUpRight,
  CheckCircle2,
  Clock,
  Cpu,
  Database,
  GitBranch,
  Layers,
  RotateCcw,
  Search,
  Server,
  ShieldAlert,
  Terminal,
} from "lucide-react";
import type { AiRun, AiTraceDetail, AiTraces } from "@/lib/ai-tracing";
import { formatDateTime, toLocalDateString } from "@/lib/utils";
import PageShell from "../PageShell";
import { EmptyState, TableWrap, Td, Th } from "../kit";
import { BTN_PRIMARY, BTN_SECONDARY, INPUT, TextField } from "./form";

const latency = (ms: number | null) => (ms === null ? "—" : `${(ms / 1000).toFixed(2)} s`);
const statusText: Record<string, string> = { success: "Thành công", error: "Gặp sự cố", pending: "Đang thực thi" };

function Status({ run }: { run: AiRun }) {
  const tone = run.status === "error" ? "warn" : run.status === "success" ? "good" : "muted";
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 font-mono text-[11px] font-semibold border ${
        tone === "good"
          ? "border-ok-edge bg-ok-soft text-ok"
          : tone === "warn"
            ? "border-flag-edge bg-flag-soft text-flag"
            : "border-line bg-mist text-muted"
      }`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${tone === "good" ? "bg-ok" : tone === "warn" ? "bg-flag" : "bg-muted"}`} />
      <span>{statusText[run.status] ?? run.status}</span>
    </span>
  );
}

/* =========================================================================
   1. AI TRACING LIST VIEW (/admin/ai-tracing)
   ========================================================================= */
export function AiTracingView({
  data,
  filters,
  companies = [],
}: {
  data: AiTraces;
  filters: Record<string, string>;
  companies?: { id: string; name: string }[];
}) {
  const c = data.configuration;
  const currentPage = Number(filters.page || data.page || 1) || 1;

  const pageHref = (p: number) => {
    const q = new URLSearchParams();
    for (const [k, v] of Object.entries(filters)) {
      if (v && k !== "page") q.set(k, v);
    }
    q.set("page", String(p));
    return `/admin/ai-tracing?${q.toString()}`;
  };

  const recentSessionIds = Array.from(
    new Set(
      data.items
        .map((it) => it.metadata?.session_id)
        .filter((s): s is string => Boolean(s) && String(s).trim() !== "")
    )
  );

  return (
    <PageShell
      title="Giám sát Luồng AI (Langfuse Tracing)"
      desc="Tra cứu số liệu vận hành AI theo công ty và phiên luyện tập. Không hiển thị prompt, tài liệu hoặc nội dung hội thoại của khách hàng."
      aside={
        c.configured ? (
          <a
            href={c.host && c.host !== "https://cloud.langfuse.com" && /^https?:\/\//.test(c.host) ? c.host : "https://cloud.langfuse.com/project/cmv3w38g002hcad0f5wf7wl75/traces"}
            target="_blank"
            rel="noopener noreferrer"
            className={`${BTN_SECONDARY} flex items-center gap-1.5`}
          >
            <span>Mở Langfuse Cloud</span>
            <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
          </a>
        ) : undefined
      }
    >
      {data.message && (
        <div role="status" className="mb-5 flex items-center gap-2 rounded-xl border border-flag-edge bg-flag-soft p-4 text-xs font-medium text-flag">
          <ShieldAlert className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{data.message}</span>
        </div>
      )}

      {c.last_error_at && (
        <div role="status" className="mb-5 rounded-xl border border-warn-edge bg-warn-soft p-3.5 text-xs text-warn">
          Lần gửi lỗi gần nhất: {formatDateTime(c.last_error_at)} · Mã: <b className="font-mono">{c.last_error_code}</b>. Hệ thống vẫn tiếp tục hoạt động.
        </div>
      )}

      {/* Filter Bar */}
      <div className="mb-6 rounded-2xl border border-line bg-paper p-5 shadow-bento">
        <form action="/admin/ai-tracing" method="get" className="grid items-end gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {companies.length > 0 ? (
            <label className="block text-xs font-semibold text-ink">
              Mã công ty
              <select
                name="tenant_id"
                className={`${INPUT} mt-1`}
                defaultValue={filters.tenant_id ?? ""}
              >
                <option value="">Tất cả công ty</option>
                {companies.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name ? `${c.name} (${c.id})` : c.id}
                  </option>
                ))}
                {filters.tenant_id && !companies.some((c) => c.id === filters.tenant_id) && (
                  <option value={filters.tenant_id}>{filters.tenant_id}</option>
                )}
              </select>
            </label>
          ) : (
            <TextField
              label="Mã công ty"
              name="tenant_id"
              defaultValue={filters.tenant_id ?? ""}
              maxLength={120}
              required={false}
              placeholder="vd: vinfast..."
            />
          )}

          <div>
            <TextField
              label="Mã phiên luyện tập"
              name="session_id"
              type="number"
              min={1}
              step={1}
              list={recentSessionIds.length > 0 ? "tracing-session-options" : undefined}
              defaultValue={filters.session_id ?? ""}
              required={false}
              placeholder={recentSessionIds.length > 0 ? "Chọn hoặc gõ số phiên..." : "vd: 42..."}
            />
            {recentSessionIds.length > 0 && (
              <datalist id="tracing-session-options">
                {recentSessionIds.map((sid) => (
                  <option key={sid} value={sid}>
                    Phiên #{sid} (vết gần đây)
                  </option>
                ))}
              </datalist>
            )}
          </div>
          <label className="block text-xs font-semibold text-ink">
            Trạng thái luồng
            <select
              name="status"
              className={`${INPUT} mt-1`}
              defaultValue={filters.status ?? ""}
            >
              <option value="">Tất cả trạng thái</option>
              <option value="success">Thành công (Success)</option>
              <option value="error">Gặp sự cố (Error)</option>
              <option value="pending">Đang thực thi (Pending)</option>
            </select>
          </label>
          <label className="block text-xs font-semibold text-ink">
            Số lượng hiển thị
            <select
              name="limit"
              className={`${INPUT} mt-1`}
              defaultValue={filters.limit ?? String(data.limit ?? 50)}
            >
              <option value="50">50 vết</option>
              <option value="100">100 vết</option>
              <option value="200">200 vết</option>
              <option value="500">500 vết</option>
            </select>
          </label>
          <TextField
            label="Từ ngày"
            name="since"
            type="date"
            defaultValue={filters.since ?? toLocalDateString(new Date(data.since))}
            required={false}
          />
          <TextField
            label="Đến hết ngày"
            name="until"
            type="date"
            defaultValue={filters.until ?? toLocalDateString(new Date(data.until))}
            required={false}
          />
          <div className="flex gap-2 sm:col-span-2">
            <button type="submit" className={`${BTN_PRIMARY} flex items-center gap-1.5 h-10`}>
              <Search className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Tra cứu vết</span>
            </button>
            <Link href="/admin/ai-tracing" className={`${BTN_SECONDARY} flex items-center gap-1.5 h-10`}>
              <RotateCcw className="h-3.5 w-3.5 text-muted" aria-hidden="true" />
              <span>Đặt lại</span>
            </Link>
          </div>
        </form>
      </div>

      <div className="mb-3 flex items-center justify-between text-xs text-muted font-mono px-1">
        <span>Đang hiển thị {data.items.length} vết (tối đa {data.limit} vết/trang)</span>
        <span>Múi giờ dữ liệu: Giờ Việt Nam (UTC+7)</span>
      </div>

      {/* Trace Table */}
      {!data.items.length ? (
        <EmptyState
          title="Không tìm thấy vết thực thi AI nào"
          desc={
            c.enabled && c.configured
              ? "Hãy chạy một phiên luyện tập hoặc cuộc gọi AI rồi tải lại trang, hoặc thử nới rộng khoảng ngày lọc."
              : "Vui lòng cấu hình biến môi trường Langfuse trên máy chủ và kích hoạt ghi trace để bắt đầu thu thập."
          }
        />
      ) : (
        <div className="overflow-hidden rounded-2xl border border-line bg-paper shadow-bento">
          <TableWrap>
            <thead>
              <tr className="border-b border-line bg-mist/60 text-[11px] font-mono uppercase tracking-[0.1em] text-muted">
                <th className="px-5 py-3.5 font-semibold min-w-[220px]">Tên luồng & Thời gian</th>
                <th className="px-4 py-3.5 font-semibold min-w-[160px]">Công ty & Phiên</th>
                <th className="px-4 py-3.5 font-semibold min-w-[130px]">Trạng thái</th>
                <th className="px-4 py-3.5 text-right font-semibold min-w-[100px]">Độ trễ</th>
                <th className="px-5 py-3.5 font-semibold min-w-[200px]">Request ID</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line-soft">
              {data.items.map((run) => (
                <tr key={run.id} className="hover:bg-mist/40 transition-colors text-xs">
                  <td className="px-5 py-3.5">
                    <Link
                      href={`/admin/ai-tracing/${encodeURIComponent(run.trace_id || run.id)}`}
                      className="font-bold text-sm text-ink hover:text-blue hover:underline block"
                    >
                      {run.name}
                    </Link>
                    <span className="font-mono text-[11px] text-muted">{formatDateTime(run.started_at)}</span>
                  </td>
                  <td className="px-4 py-3.5">
                    <span className="font-mono font-semibold text-ink block">{run.metadata.tenant_id}</span>
                    <span className="font-mono text-[11px] text-muted">
                      {run.metadata.session_id ? `Phiên: ${run.metadata.session_id}` : "Toàn cục"}
                    </span>
                  </td>
                  <td className="px-4 py-3.5">
                    <Status run={run} />
                  </td>
                  <td className="px-4 py-3.5 text-right font-mono font-semibold tabular-nums text-ink">
                    {latency(run.latency_ms)}
                  </td>
                  <td className="px-5 py-3.5">
                    <span className="block font-mono text-[11px] text-muted truncate max-w-[200px]">
                      {run.metadata.request_id ?? "—"}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </TableWrap>
          <div className="flex items-center justify-between border-t border-line-soft p-4 text-xs font-mono">
            <span className="text-muted">
              Trang {currentPage} · {data.items.length} vết
            </span>
            <div className="flex gap-2">
              {currentPage > 1 && (
                <Link className={BTN_SECONDARY} href={pageHref(currentPage - 1)}>
                  Trang trước
                </Link>
              )}
              {data.items.length >= data.limit && (
                <Link className={BTN_SECONDARY} href={pageHref(currentPage + 1)}>
                  Trang sau
                </Link>
              )}
            </div>
          </div>
        </div>
      )}
    </PageShell>
  );
}

/* =========================================================================
   2. AI TRACE DETAIL VIEW (/admin/ai-tracing/[trace])
   ========================================================================= */
export function AiTraceDetailView({ data }: { data: AiTraceDetail }) {
  const { root } = data;
  const byId = new Map(data.runs.map((run) => [run.id, run]));

  function depthOf(run: AiRun) {
    let n = 0;
    let parent = run.parent_id;
    const seen = new Set([run.id]);
    while (parent && byId.has(parent) && !seen.has(parent)) {
      seen.add(parent);
      n++;
      parent = byId.get(parent)!.parent_id;
    }
    return n;
  }

  return (
    <PageShell
      title={`Vết thực thi · ${root.name}`}
      desc="Cây thực thi và số liệu kỹ thuật từng bước. Không hiển thị prompt, tài liệu hoặc nội dung hội thoại của khách hàng."
      aside={
        <Link href="/admin/ai-tracing" className={`${BTN_SECONDARY} flex items-center gap-1.5`}>
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Về AI Tracing</span>
        </Link>
      }
    >
      {/* Root Run Overview Banner */}
      <div className="mb-6 rounded-2xl border border-line bg-paper p-5 shadow-bento">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line-soft pb-3.5">
          <div className="flex items-center gap-3">
            <Status run={root} />
            <span className="font-mono text-sm font-semibold text-ink">
              {latency(root.latency_ms)}
            </span>
            <span className="text-xs text-muted font-mono">{formatDateTime(root.started_at)}</span>
          </div>
          <span className="break-all font-mono text-xs text-muted">ID: {root.id}</span>
        </div>

        <div className="mt-3.5 grid gap-3 sm:grid-cols-4 text-xs font-mono">
          <div>
            <span className="text-muted block text-[11px] font-sans">Công ty (Tenant ID)</span>
            <b className="break-all text-ink">{root.metadata.tenant_id}</b>
          </div>
          <div>
            <span className="text-muted block text-[11px] font-sans">Mã phiên</span>
            <span className="text-ink">{root.metadata.session_id ?? "—"}</span>
          </div>
          <div className="sm:col-span-2">
            <span className="text-muted block text-[11px] font-sans">Request ID</span>
            <span className="text-muted truncate block">{root.metadata.request_id ?? "—"}</span>
          </div>
        </div>
      </div>

      {data.truncated && (
        <div role="status" className="mb-4 rounded-xl border border-warn-edge bg-warn-soft p-3 text-xs text-warn">
          Vết lớn: chỉ hiển thị tối đa 200 bước, các bước trung gian có thể bị thiếu.
        </div>
      )}

      {/* Execution Timeline Tree with Visual Rail Nodes */}
      <div className="space-y-4">
        {data.runs.map((run) => {
          const depth = Math.min(depthOf(run), 5);

          return (
            <div
              key={run.id}
              className="relative transition-all"
              style={{ paddingLeft: `${depth * 24}px` }}
            >
              {/* Node Card */}
              <div className="overflow-hidden rounded-2xl border border-line bg-paper shadow-bento transition-all hover:shadow-bento-hover">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line-soft bg-mist/50 px-4 py-3">
                  <div className="flex items-center gap-2">
                    <GitBranch className="h-4 w-4 text-blue" aria-hidden="true" />
                    <h3 className="font-bold text-sm text-ink">{run.name}</h3>
                  </div>
                  <div className="flex items-center gap-2.5 text-xs font-mono">
                    <span className="font-semibold text-ink">{latency(run.latency_ms)}</span>
                    <Status run={run} />
                  </div>
                </div>

                <div className="p-4 text-xs space-y-2.5">
                  <div className="flex flex-wrap items-center justify-between text-muted font-mono">
                    <span>
                      {run.metadata.provider ?? "Internal"} / <b className="text-ink">{run.metadata.model ?? "Logic"}</b>
                    </span>
                    <span>Bắt đầu: {formatDateTime(run.started_at)}</span>
                  </div>

                  <div className="flex flex-wrap items-center gap-3 font-mono bg-mist/50 rounded-xl p-2.5 border border-line-soft">
                    <span>
                      Tokens: In <b className="text-ink">{run.metadata.input_tokens ?? "—"}</b> / Cache <b className="text-ink">{run.metadata.cached_tokens ?? "—"}</b> / Out <b className="text-ink">{run.metadata.output_tokens ?? "—"}</b>
                    </span>
                    {run.metadata.cost_usd !== undefined && (
                      <span className="text-teal font-semibold">
                        · Chi phí: ${run.metadata.cost_usd} USD
                      </span>
                    )}
                  </div>

                  {run.metadata.error_code && (
                    <p className="rounded-lg bg-flag-soft border border-flag-edge p-2 text-flag font-mono font-medium">
                      Mã lỗi: {run.metadata.error_code}
                    </p>
                  )}

                  {/* Metadata Key-Value Drawer */}
                  <details className="mt-2 text-xs">
                    <summary className="cursor-pointer font-medium text-muted hover:text-ink">
                      Xem toàn bộ thông số kỹ thuật (Metadata JSON)
                    </summary>
                    <div className="mt-2 rounded-xl bg-mist/60 border border-line-soft p-3 font-mono text-[11px] max-h-48 overflow-auto">
                      <pre className="whitespace-pre-wrap text-ink leading-relaxed">
                        {JSON.stringify({ run_id: run.id, parent_id: run.parent_id, ...run.metadata }, null, 2)}
                      </pre>
                    </div>
                  </details>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </PageShell>
  );
}
