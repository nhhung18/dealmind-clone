"use client";

import { useState } from "react";
import type { RevenueReport } from "@/lib/platform";
import { paymentAmount } from "@/lib/platform";
import { INPUT } from "./form";

const groups = [
  { label: "Tiền thu thật", sources: ["manual", "stripe_live"], color: "var(--dm-teal)" },
  { label: "Thử nghiệm", sources: ["stripe_test"], color: "var(--dm-warn)" },
  { label: "Chưa xác minh", sources: ["stripe_unknown"], color: "var(--dm-muted)" },
];

export default function RevenueChart({ data }: { data: RevenueReport }) {
  const currencies = [...new Set(data.totals.map(row => row.currency))];
  const [selectedCurrency, setCurrency] = useState(currencies[0] ?? "VND");
  const currency = currencies.includes(selectedCurrency) ? selectedCurrency : currencies[0] ?? "VND";
  const byDate = new Map<string, bigint[]>();
  for (const row of data.daily) if (row.currency === currency) {
    const amounts = byDate.get(row.date) ?? groups.map(() => 0n);
    amounts[groups.findIndex(group => group.sources.includes(row.source))] += BigInt(row.amount_minor);
    byDate.set(row.date, amounts);
  }
  const points = [...byDate].sort(([a], [b]) => a.localeCompare(b)).map(([date, amounts]) => ({ date, amounts }));
  const maximum = points.reduce((max, point) => point.amounts.reduce((m, value) => value > m ? value : m, max), 0n);
  const scale = maximum || 1n;
  const ticks = [...new Set([0n, maximum / 2n, maximum])];
  const firstDay = Date.parse(data.since), lastDay = Date.parse(data.until);
  const daySlots = Math.max(1, (lastDay - firstDay) / 86400000 + 1);
  const width = 800, height = 260, left = 110, baseline = 220, plotWidth = width - left - 20, plotHeight = 190;
  const groupWidth = Math.min(66, plotWidth / daySlots * 0.8), barWidth = groupWidth / groups.length;
  const x = (day: string) => left + ((Date.parse(day) - firstDay) / 86400000 + 0.5) / daySlots * plotWidth;
  // Only chart geometry uses Number; sums, labels and tooltips keep exact minor units.
  const barHeight = (amount: bigint) => Number(amount * 1000000n / scale) / 1000000 * plotHeight;

  return <figure aria-label="Doanh thu theo ngày" className="mb-5 rounded-xl border border-line-soft bg-paper p-4 sm:p-5">
    <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
      <figcaption>
        <h3 className="text-sm font-semibold text-ink">Tiền thu theo ngày</h3>
        <p className="mt-1 text-xs text-muted">{data.since} → {data.until} · ngày thanh toán UTC · {currency}</p>
      </figcaption>
      {currencies.length > 1 && <label className="text-xs text-muted" htmlFor="revenue-currency">Tiền tệ
        <select id="revenue-currency" className={INPUT} value={currency} onChange={event => setCurrency(event.target.value)}>
          {currencies.map(value => <option key={value} value={value}>{value}</option>)}
        </select>
      </label>}
    </div>
    <div className="mb-4 grid gap-3 sm:grid-cols-2">
      {groups.map(group => {
        const rows = data.totals.filter(row => row.currency === currency && group.sources.includes(row.source));
        return <div key={group.label}>
          <p className="flex items-center gap-2 text-xs text-muted"><span className="h-2 w-2 rounded-sm" style={{ backgroundColor: group.color }} aria-hidden="true" />{group.label}</p>
          <p className="mt-1 break-words font-mono text-lg font-semibold text-ink">{paymentAmount(rows.reduce((sum, row) => sum + BigInt(row.amount_minor), 0n).toString(), currency)}</p>
          <p className="text-xs text-muted">{rows.reduce((sum, row) => sum + row.transactions, 0).toLocaleString("vi-VN")} giao dịch</p>
        </div>;
      })}
    </div>
    {!points.length ? <p className="rounded-lg bg-mist/50 px-4 py-10 text-center text-sm text-muted">Chưa có giao dịch để vẽ biểu đồ trong bộ lọc này.</p> : <div className="overflow-x-auto">
      <svg viewBox={`0 0 ${width} ${height}`} className="min-w-[520px] w-full" role="img" aria-label={`Tiền thu theo ngày (${currency}); tách tiền thật, thử nghiệm và chưa xác minh`}>
        <title>Tiền thu theo ngày; di chuột hoặc focus cột để đọc số tiền. Tổng và biểu đồ gồm toàn bộ bộ lọc.</title>
        {ticks.map(tick => <g key={tick.toString()}>
          <line x1={left} x2={width - 20} y1={baseline - barHeight(tick)} y2={baseline - barHeight(tick)} stroke="var(--dm-line)" strokeDasharray={tick ? "3 5" : undefined} />
              <text x={left - 8} y={baseline - barHeight(tick) + 4} textAnchor="end" fontSize="12" fill="var(--dm-muted)">{paymentAmount(tick.toString(), currency)}</text>
        </g>)}
        {points.map((point, index) => <g key={point.date}>
          {point.amounts.map((amount, groupIndex) => <rect key={groups[groupIndex].label}
            x={x(point.date) - groupWidth / 2 + groupIndex * barWidth} y={baseline - barHeight(amount)}
            width={barWidth} height={barHeight(amount)} rx="2" fill={groups[groupIndex].color}
            tabIndex={0} role="img" aria-label={`${point.date} · ${groups[groupIndex].label}: ${paymentAmount(amount.toString(), currency)}`}>
            <title>{`${point.date} · ${groups[groupIndex].label}: ${paymentAmount(amount.toString(), currency)}`}</title>
          </rect>)}
          {(index === 0 || index === points.length - 1 || index % Math.ceil(points.length / 6) === 0) &&
            <text x={x(point.date)} y={baseline + 22} textAnchor="middle" fontSize="11" fill="var(--dm-muted)">{point.date.slice(8)}/{point.date.slice(5, 7)}</text>}
        </g>)}
      </svg>
    </div>}
    <p className="mt-3 text-xs leading-relaxed text-muted">Biểu đồ là tiền thu gốc, tách thử nghiệm khỏi tiền thật. Hoàn tiền và tranh chấp hiển thị riêng bên dưới; chưa trừ phí, thuế hoặc phân bổ doanh thu kế toán.</p>
    {points.length > 0 && <details className="mt-3 text-xs text-muted">
      <summary className="cursor-pointer font-medium text-ink">Xem số tiền từng ngày</summary>
      <div className="mt-2 overflow-x-auto"><table className="w-full text-left">
        <thead><tr><th scope="col" className="p-2">Ngày</th>{groups.map(group => <th key={group.label} scope="col" className="p-2">{group.label} ({currency})</th>)}</tr></thead>
        <tbody>{points.map(point => <tr key={point.date}><th scope="row" className="p-2 font-normal">{point.date}</th>{point.amounts.map((amount, index) => <td key={index} className="p-2 font-mono">{paymentAmount(amount.toString(), currency)}</td>)}</tr>)}</tbody>
      </table></div>
    </details>}
  </figure>;
}
