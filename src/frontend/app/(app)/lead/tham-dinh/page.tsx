import type { Metadata } from "next";
import Link from "next/link";
import PageShell from "@/components/app/PageShell";
import CallRecording from "@/components/app/CallRecording";
import { Badge, EmptyState, Meter } from "@/components/app/kit";
import { LoadError } from "@/components/app/admin/form";
import dynamic from "next/dynamic";
const ChatTranscript = dynamic(() => import("@/components/app/ChatTranscript"));
const VisionNotes = dynamic(() => import("@/components/app/VisionNotes"));
const ReviewPanel = dynamic(() => import("@/components/app/lead/ReviewPanel"));
import { formatDateTime } from "@/lib/admin";
import { axisPercent, scoreText, toneFor } from "@/lib/axes";
import {
  CHANNEL_LABEL,
  CONFIDENCE_LABEL,
  reasonMeta,
  type LeadQueue,
  type SessionDetail,
  type SessionRow,
} from "@/lib/lead";
import { pageGet } from "@/lib/page-data.server";

export const metadata: Metadata = {
  title: "Thẩm định phiên",
  robots: { index: false, follow: false },
};

const BACK =
  "rounded-lg border border-line px-3 py-2 text-[13px] font-medium text-ink2 no-underline transition-colors hover:border-blue-edge hover:text-blue";

function duration(start: string, end: string | null): string {
  if (!end) return "đang diễn ra";
  const sec = Math.max(0, Math.round((Date.parse(end) - Date.parse(start)) / 1000));
  return `${Math.floor(sec / 60)} phút ${sec % 60} giây`;
}

/** Phiên mở mặc định: mục cũ nhất trong hàng đợi, không có thì phiên mới nhất của nhóm. */
async function pickSession(requested: string | undefined): Promise<{ id: number | null; error?: string }> {
  const id = Number(requested);
  if (Number.isInteger(id) && id > 0) return { id };
  const queue = await pageGet<LeadQueue>("/api/v1/lead/queue", "hàng đợi duyệt");
  if (queue.error) return { id: null, error: queue.error };
  if (queue.data?.items.length) return { id: queue.data.items[0].session_id };
  const recent = await pageGet<SessionRow[]>("/api/v1/lead/sessions", "phiên gần đây");
  return { id: recent.data?.[0]?.id ?? null, error: recent.error };
}

export default async function Page({ searchParams }: { searchParams: Promise<{ session?: string }> }) {
  const picked = await pickSession((await searchParams).session);
  const [detail, recent] = await Promise.all([
    picked.id ? pageGet<SessionDetail>(`/api/v1/lead/sessions/${picked.id}`, "phiên này") : null,
    pageGet<SessionRow[]>("/api/v1/lead/sessions", "phiên gần đây"),
  ]);
  const S = detail?.data ?? null;

  if (!S) {
    return (
      <PageShell
        title="Thẩm định phiên"
        desc="Đọc lại nguyên văn hội thoại cùng bằng chứng hệ thống đã dùng để chấm."
        aside={<Link href="/lead/hang-doi" className={BACK}>← Về hàng đợi</Link>}
      >
        <LoadError message={detail?.error ?? picked.error} />
        <EmptyState title="Chưa có phiên nào để thẩm định" desc="Nhóm của bạn chưa có phiên luyện nào được chấm điểm." />
      </PageShell>
    );
  }

  const total = S.score ? (S.score.total_final ?? S.score.total_machine) : null;
  const AXIS_LABEL = Object.fromEntries(S.axes.map((a) => [a.axis_key, a.label]));
  const passed = total !== null && total >= S.pass_mark;
  const reason = S.review ? reasonMeta(S.pass_mark, S.margin)[S.review.reason] : null;
  const others = (recent.data ?? []).filter((r) => r.id !== S.id).slice(0, 8);

  return (
    <PageShell
      title={`Phiên #${S.id} — ${S.trainee_name}`}
      desc="Đọc lại nguyên văn hội thoại cùng bằng chứng hệ thống đã dùng để chấm. Mỗi nhận xét đều chỉ về một câu cụ thể, nên bạn kiểm lại được thay vì phải tin."
      aside={<Link href="/lead/hang-doi" className={BACK}>← Về hàng đợi</Link>}
    >
      {/* thông tin phiên */}
      {S.customer_hangup_reason && <p className="mb-4 rounded-xl border border-flag-edge bg-flag-soft px-4 py-3 text-sm text-ink">
        Khách chủ động kết thúc {S.customer_hangup_reason === "abuse" ? "vì bị xúc phạm hoặc đe doạ." : "vì không hài lòng với tư vấn và không muốn tiếp tục."}
      </p>}
      <div className="card mb-4 flex flex-wrap items-center gap-x-6 gap-y-3 px-4.5 py-3.5">
        {[
          ["Kịch bản", S.scenario_name],
          ["Dự án", S.project_name],
          ["Kênh", CHANNEL_LABEL[S.channel]],
          ["Thời lượng", duration(S.started_at, S.ended_at)],
          ["Số lượt", `${S.turns.length} lượt`],
          ["Thời điểm", formatDateTime(S.started_at)],
        ].map(([k, v]) => (
          <span key={k}>
            <span className="block font-mono text-[12px] tracking-[0.12em] uppercase text-muted">{k}</span>
            <span className="block text-[13px] font-medium text-ink">{v}</span>
          </span>
        ))}
        {S.score && (
          <span className="ml-auto flex items-center gap-2.5">
            <Badge tone={S.score.confidence === "low" ? "warn" : "plain"}>Độ tin cậy {CONFIDENCE_LABEL[S.score.confidence]}</Badge>
            <Badge tone={S.score.status === "final" ? "good" : "blue"}>{S.score.status === "final" ? "Đã chốt" : "Điểm tạm"}</Badge>
            <span className="text-right">
              <span className={`block font-display text-[26px] leading-none font-extrabold tabular-nums ${passed ? "text-ok" : "text-flag"}`}>
                {total}
              </span>
              <span className="block font-mono text-[12px] text-muted">ngưỡng đạt {S.pass_mark}</span>
            </span>
          </span>
        )}
      </div>

      <div className="grid gap-4 lg:grid-cols-[minmax(0,1.55fr)_minmax(0,1fr)] lg:items-start">
        {/* transcript */}
        <section className="card flex h-[36rem] flex-col overflow-hidden lg:h-[44rem]">
          <div className="flex items-center justify-between gap-3 border-b border-line-soft bg-mist px-4.5 py-3">
            <h2 className="text-[14px] font-bold">Nguyên văn hội thoại</h2>
            <span className="font-mono text-[12px] text-muted">khách hàng AI · {S.persona_name ?? S.scenario_name}</span>
          </div>
          {S.channel === "voice" && S.ended_at && (
            <CallRecording key={S.id} sessionId={S.id} className="border-b border-line-soft px-4.5 py-2.5" />
          )}
          <VisionNotes review={S.vision_review} />
          <ChatTranscript axisLabels={AXIS_LABEL} sessionId={S.id} turns={S.turns} saleName={S.trainee_name} customerName={S.persona_name ?? "Khách hàng AI"} />
          <p className="border-t border-line-soft bg-mist px-4.5 py-3 text-[12.5px] leading-[1.55] text-muted">
            Hội thoại kết thúc khi khách rút lui. Hệ thống đánh dấu lượt cuối là{" "}
            <b className="font-semibold text-ink">thời điểm mất khách</b>.
          </p>
        </section>

        <div className="flex flex-col gap-4 lg:sticky lg:top-4">
          <section className="card overflow-hidden">
            <div className="border-b border-line-soft bg-mist px-4.5 py-3">
              <h2 className="text-[14px] font-bold">Điểm hệ thống chấm</h2>
            </div>
            <div className="flex flex-col gap-4 p-4.5">
              <p className="text-[13px] text-muted">Rubric {S.rubric_version ? `v${S.rubric_version}` : "của phiên"}. Trục chưa đủ cơ sở không tính vào tổng; tổng quy đổi theo các trục đã chấm.</p>
              {S.axes.map((a) => {
                const v = a.final_score ?? a.machine_score;
                return (
                  <div key={a.axis_key}>
                    <div className="mb-1.5 flex items-baseline justify-between gap-3">
                      <span className="text-[13px] font-medium text-ink2">
                        {a.label}
                        <span className="ml-1.5 font-mono text-[12px] text-muted">{a.weight}%</span>
                      </span>
                      <span className="font-mono text-[13px] font-semibold tabular-nums text-ink">
                        {a.final_score !== null && a.final_score !== a.machine_score && (
                          <span className="mr-1.5 text-[11px] font-normal text-muted line-through">{a.machine_score}</span>
                        )}
                        {scoreText(v, a)}
                      </span>
                    </div>
                    {v === null ? <p className="text-[13px] text-muted">{a.not_assessed_reason}</p> : <Meter value={axisPercent(v, a)} tone={toneFor(axisPercent(v, a), S.pass_mark * 100 / (S.total_scale ?? 100))} />}
                    <p className="mt-1 font-mono text-[12px] text-muted">
                      {a.good} dẫn chứng cộng · {a.bad} dẫn chứng trừ
                    </p>
                  </div>
                );
              })}
            </div>
            {S.score && (
              <div className="border-t border-line-soft bg-mist px-4.5 py-3">
                <p className="flex items-baseline justify-between gap-3">
                  <span className="text-[13px] font-semibold text-ink">Điểm tổng</span>
                  <span className={`font-mono text-[16px] font-bold tabular-nums ${passed ? "text-ok" : "text-flag"}`}>{total}/{S.total_scale ?? 100}</span>
                </p>
                <p className="mt-1 text-[12px] leading-[1.5] text-muted">
                  Máy chấm {S.score.total_machine}
                  {S.score.info_errors > 0 ? `, đã trừ vì ${S.score.info_errors} lỗi thông tin` : ""}.{" "}
                  {passed ? "Đạt ngưỡng." : `Dưới ngưỡng đạt ${S.pass_mark}.`}
                </p>
              </div>
            )}
          </section>

          <ReviewPanel key={S.id} session={S} />

          {S.review && reason && (
            <section className="rounded-xl border border-dashed border-blue-edge bg-blue-soft p-4">
              <h2 className="mb-1.5 flex items-center gap-2 text-[13px] font-bold text-ink">
                Vì sao phiên này cần bạn <Badge tone={reason.tone}>{reason.label}</Badge>
              </h2>
              <p className="text-[12.5px] leading-[1.55] text-ink2">{reason.why}</p>
              {S.review.note && <p className="mt-1.5 text-[12.5px] leading-[1.55] text-ink">«{S.review.note}»</p>}
              <p className="mt-1.5 font-mono text-[11px] text-muted">
                Hạn duyệt {formatDateTime(S.review.due_at)}
                {S.review.overdue ? " · quá hạn" : ""}
              </p>
            </section>
          )}

          {S.overrides.length > 0 && (
            <section className="card overflow-hidden">
              <div className="border-b border-line-soft px-4.5 py-3">
                <h2 className="text-[14px] font-bold">Lịch sử chỉnh điểm</h2>
              </div>
              <ul className="list-none">
                {S.overrides.map((o, i) => (
                  <li key={i} className="border-b border-line-soft px-4.5 py-2.5 text-[12.5px] leading-[1.5] last:border-b-0">
                    <span className="font-semibold text-ink">{AXIS_LABEL[o.axis_key]}</span>{" "}
                    <span className="font-mono text-ink2">{o.old_score} → {o.new_score}</span>
                    <span className="block text-muted">{o.reason}</span>
                    <span className="block font-mono text-[12px] text-muted">
                      {o.by_name} · {formatDateTime(o.created_at)}
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          )}

          {others.length > 0 && (
            <section className="card overflow-hidden">
              <div className="border-b border-line-soft px-4.5 py-3">
                <h2 className="text-[14px] font-bold">Phiên khác của nhóm</h2>
              </div>
              <ul className="list-none">
                {others.map((r) => (
                  <li key={r.id} className="border-b border-line-soft last:border-b-0">
                    <Link
                      href={`/lead/tham-dinh?session=${r.id}`}
                      className="flex items-center justify-between gap-3 px-4.5 py-2.5 text-[12.5px] text-ink2 no-underline hover:bg-mist"
                    >
                      <span className="min-w-0">
                        <span className="block truncate font-semibold text-ink">{r.trainee_name}</span>
                        <span className="block truncate font-mono text-[12px] text-muted">
                          #{r.id} · {r.scenario_name}
                        </span>
                      </span>
                      <span className="shrink-0 font-mono tabular-nums">
                        {r.total ?? "—"}
                        {r.score_status === "provisional" && <span className="ml-1 text-[12px] text-blue">tạm</span>}
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>
      </div>
    </PageShell>
  );
}
