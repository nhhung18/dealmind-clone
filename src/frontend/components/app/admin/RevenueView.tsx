"use client";

import Link from "next/link";
import type { RevenueReport } from "@/lib/platform";
import { PAYMENT_SOURCE_LABELS, paymentAmount } from "@/lib/platform";
import RevenueChart from "./RevenueChart";
import { Badge, TableWrap, Td, Th } from "../kit";
import { BTN_PRIMARY, BTN_SECONDARY, INPUT } from "./form";

export default function RevenueView({ data, filters = {} }: { data: RevenueReport; filters?: Record<string, string> }) {
  const pageHref = (offset: number) => {
    const query = new URLSearchParams(Object.entries({ ...filters, since: data.since, until: data.until, mode: data.mode, limit: String(data.limit), offset: String(offset) }).map(([key, value]) => [`revenue_${key}`, value]));
    return `/admin?${query}#doanh-thu`;
  };
  return (
    <section id="doanh-thu" aria-labelledby="revenue-heading" className="mb-7 scroll-mt-6 rounded-2xl border border-line bg-paper p-4 shadow-bento sm:p-6">
      <h2 id="revenue-heading" className="text-base font-bold text-ink">Doanh thu & Giao dịch</h2>
      <p className="mb-5 mt-1 text-xs text-muted">Tiền thu theo ngày thanh toán thực tế của các công ty.</p>
      <form action="/admin#doanh-thu" method="get" className="mb-5 grid items-end gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <input type="hidden" name="revenue_mode" defaultValue={data.mode} />
        <label className="min-w-0 text-sm text-muted">Mã công ty<input className={INPUT} name="revenue_tenant_id" defaultValue={filters.tenant_id ?? ""} placeholder="Tất cả công ty" /></label>
        <label className="text-sm text-muted">Từ ngày<input className={INPUT} type="date" name="revenue_since" defaultValue={data.since} required /></label>
        <label className="text-sm text-muted">Đến ngày<input className={INPUT} type="date" name="revenue_until" defaultValue={data.until} required /></label>
        <button className={BTN_PRIMARY} type="submit">Lọc giao dịch</button>
      </form>

      <RevenueChart data={data} />
      {data.adjustments?.map(row => <div key={`${row.currency}/${row.source}`} className="mb-3 rounded-lg border border-line bg-mist p-3 text-sm">
        <p>{PAYMENT_SOURCE_LABELS[row.source]} · {row.currency}: đã hoàn {paymentAmount(row.refunded_minor, row.currency)} · còn lại sau hoàn {paymentAmount(row.net_after_refunds_minor, row.currency)}</p>
        {row.invoices_requiring_review > 0 && <p role="status" className="mt-1 text-warn">{row.invoices_requiring_review} hóa đơn có hoàn tiền/tranh chấp cần quản trị đối soát. Quyền sử dụng được giữ nguyên.</p>}
      </div>)}
      <p className="mb-4 text-xs text-muted">Khoản điều chỉnh thuộc các hóa đơn trong bộ lọc ngày thanh toán gốc; số còn lại chưa trừ tranh chấp, phí hoặc thuế.</p>
      <details open={data.offset > 0 || filters.offset !== undefined}>
      <summary className="mb-3 cursor-pointer text-sm font-semibold text-ink">Lịch sử giao dịch · {data.total.toLocaleString("vi-VN")}</summary>
      <TableWrap>
        <thead><tr><Th>Ngày trả</Th><Th>Công ty</Th><Th>Gói dịch vụ</Th><Th>Mã giao dịch / hóa đơn</Th><Th>Số tiền</Th><Th>Nguồn</Th><Th>Trạng thái</Th><Th>Kỳ dịch vụ</Th><Th>Ghi chú</Th></tr></thead>
        <tbody>
          {data.items.length === 0 && <tr><td colSpan={9} className="p-8 text-center text-sm text-muted">Chưa có giao dịch trong bộ lọc này.</td></tr>}
          {data.items.map(row => <tr key={row.id}>
            <Td>{row.paid_on}</Td>
            <Td><Link className="font-semibold text-blue hover:underline" href={`/admin/cong-ty/${encodeURIComponent(row.tenant_id)}`}>{row.company_name}</Link><p className="text-xs text-muted">{row.tenant_id}</p></Td>
            <Td>
              {row.plan_name ? (
                <div>
                  <span className="font-semibold text-ink">{row.plan_name}</span>
                  {row.plan_code && <p className="font-mono text-xs text-muted">{row.plan_code}</p>}
                </div>
              ) : row.plan_code ? (
                <span className="font-mono text-xs text-muted">{row.plan_code}</span>
              ) : (
                <span className="text-muted">—</span>
              )}
            </Td>
            <Td><span className="font-mono text-xs">{row.reference}</span></Td>
            <Td><span className="whitespace-nowrap font-mono font-semibold">{paymentAmount(row.amount_minor, row.currency)}</span></Td>
            <Td><Badge tone={row.source === "stripe_test" || row.source === "stripe_unknown" ? "muted" : "good"}>{PAYMENT_SOURCE_LABELS[row.source]}</Badge></Td>
            <Td>{row.adjustments && Object.keys(row.adjustments).length ? <><Badge tone="warn">Cần đối soát</Badge><p className="mt-1 text-xs">Đã hoàn {paymentAmount(row.refunded_minor ?? "0", row.currency)}</p>{Object.values(row.adjustments).flatMap(charge => Object.entries(charge.disputes ?? {})).map(([id, dispute]) => <p key={id} className="text-xs text-warn">Tranh chấp {id}: {dispute.status}</p>)}</> : row.source === "manual" ? "Đã ghi nhận" : "Đã thanh toán"}</Td>
            <Td><span className="whitespace-nowrap text-xs">{row.period_start} → {row.period_end}</span></Td>
            <Td>{row.note || "—"}</Td>
          </tr>)}
        </tbody>
      </TableWrap>
      <nav aria-label="Phân trang giao dịch" className="mt-4 flex items-center justify-between gap-3 text-sm">
        <span className="text-muted">{data.items.length ? `${data.offset + 1}–${Math.min(data.offset + data.items.length, data.total)} / ${data.total}` : `0 / ${data.total} giao dịch`}</span>
        <div className="flex gap-2">
          {data.offset > 0 && <Link className={BTN_SECONDARY} href={pageHref(Math.max(0, data.offset - data.limit))}>Trang trước</Link>}
          {data.offset + data.limit < data.total && <Link className={BTN_SECONDARY} href={pageHref(data.offset + data.limit)}>Trang sau</Link>}
        </div>
      </nav>
      </details>
    </section>
  );
}
