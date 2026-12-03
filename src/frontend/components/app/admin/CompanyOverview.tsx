import Link from "next/link";
import PageShell from "../PageShell";
import ColumnChart from "../ColumnChart";
import QuotaPanel from "../QuotaPanel";
import { Badge } from "../kit";
import { LoadError } from "./form";
import type { CompanyAnalytics } from "@/lib/admin";
import type { Company, QuotaSnapshot } from "@/lib/platform";

const number = (value: number) => value.toLocaleString("vi-VN");

export default function CompanyOverview({ company, analytics, quota, error, quotaError }: {
  company: Company | null; analytics: CompanyAnalytics | null; quota: QuotaSnapshot | null;
  error?: string; quotaError?: string;
}) {
  const daily = analytics?.daily_sessions ?? [];
  const recentSessions = daily.reduce((sum, day) => sum + day.sessions, 0);
  const total = analytics?.session_count ?? 0;
  const finalized = analytics?.finalized_count ?? 0;
  const stages = analytics ? [
    { label: "Đã chốt điểm", value: finalized, color: "stroke-blue", dot: "bg-blue" },
    { label: "Điểm tạm", value: Math.max(0, analytics.scored_count - finalized), color: "stroke-blue/35", dot: "bg-blue/35" },
    { label: "Chưa có điểm", value: Math.max(0, total - analytics.scored_count), color: "stroke-line", dot: "bg-line" },
  ] : [];
  let offset = 0;
  const completion = total ? Math.round(finalized / total * 100) : null;
  const summary = company ? [
    { label: "Người dùng", value: company.user_count, hint: `${number(company.admin_count)} quản trị công ty` },
    { label: "Dự án", value: company.project_count, hint: "Trong kho công ty" },
    { label: "Tài liệu", value: company.document_count, hint: "Đã lưu vào kho tri thức" },
    { label: "Phiên luyện", value: company.session_count, hint: "Từ khi bắt đầu sử dụng" },
  ] : [];

  return <PageShell title={company?.name ?? "Tổng quan công ty"}
    desc="Tổng quan hoạt động huấn luyện, tiến độ chấm điểm và tài nguyên của công ty."
    aside={company && <Badge tone={company.is_active ? "good" : "warn"}>{company.is_active ? "Đang hoạt động" : "Đã khóa"}</Badge>}>
    <LoadError message={error} />
    {company && <dl className="company-overview-stats mb-6 grid grid-cols-2 gap-y-6 rounded-2xl bg-paper px-5 py-6 sm:px-7 lg:grid-cols-4">
      {summary.map((item, index) => <div key={item.label} className={`px-3 sm:px-5 border-line-soft ${index % 2 ? "border-l" : index ? "lg:border-l" : ""}`}>
        <dt className="text-xs font-medium text-muted">{item.label}</dt>
        <dd className="mt-2 font-display text-3xl font-semibold tracking-tight text-ink tabular-nums">{number(item.value)}</dd>
        <p className="mt-1.5 text-xs leading-relaxed text-muted">{item.hint}</p>
      </div>)}
    </dl>}

    {analytics && <div className="company-overview-charts mb-6 grid gap-5 lg:grid-cols-[minmax(0,1.8fr)_minmax(0,1fr)]">
      <section className="min-w-0 rounded-2xl bg-paper p-5 sm:p-7">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div><h2 className="text-base font-semibold tracking-tight text-ink">Nhịp luyện tập</h2>
            <p className="mt-1 text-xs text-muted">Số phiên bắt đầu mỗi ngày · 14 ngày gần nhất · UTC+7</p></div>
          <p className="text-right"><span className="font-display text-3xl font-semibold tracking-tight text-ink tabular-nums">{number(recentSessions)}</span><span className="ml-1.5 text-xs text-muted">phiên</span></p>
        </div>
        {recentSessions ? <div className="mt-7"><ColumnChart label="Số phiên luyện trong 14 ngày gần nhất"
          max={Math.max(4, ...daily.map(day => day.sessions))}
          columns={daily.map(day => ({ key: day.date, label: day.date.slice(8), value: day.sessions, hint: `${day.date} · UTC+7` }))} />
          <p className="mt-3 text-right text-xs text-muted">{`${daily[0].date.slice(8)}/${daily[0].date.slice(5, 7)} – ${daily[daily.length - 1].date.slice(8)}/${daily[daily.length - 1].date.slice(5, 7)}`}</p>
        </div>
          : <div className="mt-7 flex min-h-56 flex-col items-center justify-center rounded-xl bg-mist px-6 text-center">
            <p className="text-sm font-medium text-ink">Chưa có phiên luyện trong 14 ngày gần nhất</p>
            <p className="mt-2 max-w-sm text-xs leading-relaxed text-muted">Phiên luyện mới sẽ xuất hiện tại đây khi nhân viên bắt đầu luyện tập.</p>
          </div>}
        <p className="mt-5 border-t border-line-soft pt-4 text-xs text-muted">Bao gồm mọi phiên đã bắt đầu, kể cả phiên đang luyện và bỏ dở.</p>
      </section>

      <section className="min-w-0 rounded-2xl bg-paper p-5 sm:p-7">
        <h2 className="text-base font-semibold tracking-tight text-ink">Trạng thái chấm điểm</h2>
        <p className="mt-1 text-xs text-muted">{number(total)} phiên · Toàn bộ thời gian</p>
        <figure aria-label="Phân bổ trạng thái chấm điểm phiên luyện" className="my-5 flex flex-wrap items-center justify-center gap-5">
          <svg viewBox="0 0 160 160" className="h-36 w-36 shrink-0" role="img" aria-label={completion === null ? "Chưa có phiên luyện" : `${completion}% phiên đã chốt điểm`}>
            <circle cx="80" cy="80" r="62" fill="none" strokeWidth="13" className="stroke-line-soft" />
            {total > 0 && stages.map(stage => {
              const length = stage.value / total * 100;
              const start = offset; offset += length;
              return <circle key={stage.label} cx="80" cy="80" r="62" fill="none" strokeWidth="13" pathLength="100"
                strokeDasharray={`${length} ${100 - length}`} strokeDashoffset={-start} transform="rotate(-90 80 80)" className={stage.color}>
                <title>{`${stage.label}: ${number(stage.value)} phiên`}</title>
              </circle>;
            })}
            <text x="80" y="79" textAnchor="middle" className="fill-ink font-display text-[25px] font-semibold">{completion === null ? "—" : `${completion}%`}</text>
            <text x="80" y="99" textAnchor="middle" className="fill-muted text-[12px]">đã chốt điểm</text>
          </svg>
          <figcaption className="min-w-32 flex-1 space-y-3 text-xs">
            {stages.map(stage => <div key={stage.label} className="flex items-center gap-2">
              <span aria-hidden="true" className={`h-2 w-2 rounded-sm ${stage.dot}`} /><span className="flex-1 text-muted">{stage.label}</span>
              <span className="font-mono font-medium text-ink">{number(stage.value)}</span>
            </div>)}
          </figcaption>
        </figure>
        <div className="grid grid-cols-2 gap-4 border-t border-line-soft pt-4">
          <div><p className="text-xs text-muted">Điểm AI /100 · rubric đang dùng</p><p className="mt-1.5 font-mono text-lg font-semibold text-ink">{analytics.average_machine_score?.toFixed(1) ?? "—"}</p></div>
          <div><p className="text-xs text-muted">Chờ lead duyệt</p><p className={`mt-1.5 font-mono text-lg font-semibold ${analytics.review_pending_count > 0 ? "text-warn" : "text-ink"}`}>{number(analytics.review_pending_count)}<span className="ml-1 text-xs font-normal text-muted">mục</span></p></div>
        </div>
        <Link href="/cong-ty/chat-luong" className="mt-5 inline-flex items-center gap-2 rounded-md text-xs font-semibold text-blue transition-colors hover:text-blue-hi focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-blue">Xem chất lượng chấm điểm <span aria-hidden="true">↗</span></Link>
      </section>
    </div>}
    <LoadError message={quotaError} />
    {quota && <QuotaPanel data={quota} showInternalLimits={false} />}
  </PageShell>;
}
