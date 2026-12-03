import type { Metadata } from "next";
import Link from "next/link";
import PageShell from "@/components/app/PageShell";
import CallRecording from "@/components/app/CallRecording";
import { Avatar, Badge, Dot, EmptyState, Meter } from "@/components/app/kit";
import { HINT, LoadError } from "@/components/app/admin/form";
import { LockedOverlay } from "@/components/ui/locked-overlay";
import AppealBox from "@/components/app/trainee/AppealBox";
import RetryScoring from "@/components/app/trainee/RetryScoring";
import ScoringPending from "@/components/app/trainee/ScoringPending";
import TranscriptPanel from "@/components/app/trainee/TranscriptPanel";
import VisionNotes from "@/components/app/VisionNotes";
import { formatDateTime, formatDurationShort, formatRelative } from "@/lib/admin";
import { axisPercent, scoreText, toneFor, type Axes, type AxisKey } from "@/lib/axes";
import { CHANNEL_LABEL } from "@/lib/lead";
import { pageGet } from "@/lib/page-data.server";
import type { MySessionRow, SessionReport, TraineeProgress } from "@/lib/trainee";

export const metadata: Metadata = {
  title: "Phân tích",
  robots: { index: false, follow: false },
};

type TabKey = "feedback" | "analytics" | "leaderboard" | "objections";
const TABS: { key: TabKey; label: string; locked?: boolean }[] = [
  { key: "feedback", label: "Feedback" },
  { key: "analytics", label: "Analytics" },
  { key: "leaderboard", label: "Leaderboard", locked: true },
  { key: "objections", label: "Theo tiêu chí" },
];

/* ---- hình học biểu đồ xu hướng (tab Analytics) ---- */
const W = 560;
const H = 190;
const PAD = { l: 32, r: 10, t: 12, b: 24 };
const chartLabel = (iso: string) => {
  const parts = new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Ho_Chi_Minh", day: "2-digit", month: "2-digit" }).formatToParts(new Date(iso));
  return `${parts.find((p) => p.type === "day")?.value}/${parts.find((p) => p.type === "month")?.value}`;
};

export default async function Page({ searchParams }: { searchParams: Promise<{ session?: string; tab?: string }> }) {
  const params = await searchParams;
  const requested = Number(params.session);
  const tab: TabKey = (TABS.find((t) => t.key === params.tab)?.key ?? "feedback") as TabKey;

  const list = await pageGet<MySessionRow[]>("/api/v1/trainee/sessions", "phiên của bạn");
  const sessions = list.data ?? [];
  const id = Number.isInteger(requested) && requested > 0 ? requested : sessions[0]?.id;
  const report = id ? await pageGet<SessionReport>(`/api/v1/trainee/sessions/${id}`, "báo cáo phiên") : null;
  const S = report?.data ?? null;
  const progress = tab === "analytics" ? await pageGet<TraineeProgress>("/api/v1/trainee/progress", "xu hướng điểm") : null;

  if (!S) {
    return (
      <PageShell title="Phân tích" desc="Điểm của bạn, kèm đúng câu đã tạo ra điểm đó.">
        <LoadError message={report?.error ?? list.error} />
        <EmptyState title="Chưa có báo cáo nào" desc="Báo cáo hiện ở đây sau khi phiên luyện của bạn được chấm điểm." />
      </PageShell>
    );
  }

  const total = S.score ? (S.score.total_final ?? S.score.total_machine) : null;
  const AXIS_LABEL = Object.fromEntries(S.axes.map((a) => [a.axis_key, a.label]));
  const passed = total !== null && total >= S.pass_mark;
  const saleTurns = S.turns.filter((t) => t.speaker === "sale");
  const wrongTurns = S.turns.flatMap((t) => t.fact_checks.filter((c) => c.verdict === "INCORRECT").map((c) => ({ turn: t, check: c })));
  const badEvidence = S.turns.flatMap((t) => t.evidence.filter((e) => e.verdict === "bad").map((e) => ({ turn: t, e })));
  const goodEvidence = S.turns.flatMap((t) => t.evidence.filter((e) => e.verdict === "good").map((e) => ({ turn: t, e })));
  const criterionEvidence = S.axes.map((axis) => ({
    axis,
    entries: [...badEvidence, ...goodEvidence].filter(({ e }) => e.axis_key === axis.axis_key),
  }));
  const weakest = S.axes.filter((a) => a.machine_score !== null).sort((a, b) => axisPercent(a.final_score ?? a.machine_score!, a) - axisPercent(b.final_score ?? b.machine_score!, b))[0];
  const others = sessions.filter((s) => s.id !== S.id).slice(0, 10);
  const buyerName = S.persona_name ?? "Khách AI";
  const tabHref = (t: TabKey) => `/trainee/bao-cao?session=${S.id}&tab=${t}`;

  return (
    <PageShell
      title={`Báo cáo phiên #${S.id}`}
      desc="Điểm của bạn, kèm đúng câu đã tạo ra điểm đó. Phần quan trọng nhất không phải con số mà là cột gợi ý viết lại bên dưới."
    >
      {S.scoring_status === "error" && <RetryScoring sessionId={S.id} />}
      {S.scoring_status === "pending" && S.ended_at && <ScoringPending />}
      {S.customer_hangup_reason && <p className="mb-4 rounded-xl border border-flag-edge bg-flag-soft px-4 py-3 text-sm text-ink">
        Khách chủ động kết thúc {S.customer_hangup_reason === "abuse" ? "vì bị xúc phạm hoặc đe doạ." : "vì không hài lòng với tư vấn và không muốn tiếp tục."}
      </p>}

      {/* Header bar: tác nhân, kịch bản, thời gian, điểm, hành động */}
      <div className="mb-4 flex flex-wrap items-center gap-2.5 rounded-2xl border border-line bg-paper px-4 py-3">
        <Link href="/trainee/tien-bo" className="flex items-center gap-1 font-mono text-[16px] font-semibold text-ink2 no-underline hover:text-ink">
          ← Lịch sử phiên
        </Link>
        <span className="h-4 w-px bg-line" aria-hidden="true" />
        <span className="flex items-center gap-1.5 rounded-lg border border-line bg-mist px-2 py-1">
          <Avatar name={S.trainee_name} size="sm" />
          <span className="text-[16px] font-semibold text-ink">{S.trainee_name}</span>
        </span>
        <span className="flex items-center gap-1.5 rounded-lg border border-line bg-mist px-2 py-1">
          <Avatar name={buyerName} size="sm" />
          <span className="text-[16px] font-semibold text-ink">{buyerName}</span>
          <Badge tone="blue">AI</Badge>
        </span>
        <Badge>{S.scenario_name}</Badge>
        <Badge tone="muted">{CHANNEL_LABEL[S.channel]}</Badge>
        <span className="font-mono text-[16px] text-muted">{formatRelative(S.started_at)}</span>
        <span className="ml-auto flex items-center gap-2">
          <span className="flex items-center gap-1.5 font-mono text-[16px] font-semibold text-ink">
            <Dot tone={total === null ? "muted" : toneFor(total * 100 / (S.total_scale ?? 100), S.pass_mark * 100 / (S.total_scale ?? 100))} />
            Điểm: {total ?? "—"}/{S.total_scale ?? 100}
          </span>
          <Link href="/trainee/phong-luyen" className="btn btn-primary">
            Luyện lại kịch bản này
          </Link>
        </span>
      </div>

      {/* Thân trang: 2 cột — transcript (trái) / feedback & tab (phải) */}
      <div className="mb-4 grid gap-4 lg:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)]">
        <section className="card p-4.5" data-tour="report-transcript">
          <h2 className="mb-3 text-[16px] font-bold">Transcript</h2>
          {S.channel === "voice" && S.ended_at && (
            <CallRecording key={S.id} sessionId={S.id} className="mb-3 rounded-lg border border-line bg-mist px-3 py-2.5" />
          )}
          <VisionNotes review={S.vision_review} className="mb-3 rounded-lg border" />
          <TranscriptPanel
            sessionId={S.id}
            turns={S.turns}
            repName={S.trainee_name}
            buyerName={buyerName}
          />
        </section>

        <section className="card overflow-hidden">
          <nav aria-label="Chi tiết phiên" className="flex border-b border-line-soft">
            {TABS.map((t) => (
              <Link
                key={t.key}
                href={tabHref(t.key)}
                aria-current={tab === t.key ? "page" : undefined}
                className={`flex-1 px-3 py-2.5 text-center text-[16px] font-semibold no-underline transition-colors ${
                  tab === t.key ? "border-b-2 border-brand-dark text-ink" : "text-muted hover:text-ink2"
                } ${t.locked ? "opacity-60" : ""}`}
              >
                {t.label}
                {t.locked && <span className="ml-1 font-mono text-[16px]">🔒</span>}
              </Link>
            ))}
          </nav>

          <div className="p-4.5">
            {tab === "feedback" && (
              <div className="flex flex-col gap-4">
                <div data-tour="report-axes">
                  <h3 className="mb-3.5 text-[16px] font-bold">Tiêu chí đánh giá</h3>
                  <p className={`mb-3 ${HINT}`}>Chấm theo rubric {S.rubric_version ? `v${S.rubric_version}` : "của phiên"}. Trục chưa đủ cơ sở không tính vào tổng; trọng số các trục còn lại được quy đổi về 100%.</p>
                  <div className="grid gap-4 sm:grid-cols-2">
                    {S.axes.map((a) => {
                      const v = a.final_score ?? a.machine_score;
                      return (
                        <div key={a.axis_key}>
                          <div className="mb-1.5 flex items-baseline justify-between gap-3">
                            <span className="text-[16px] font-medium text-ink2">
                              {a.label}
                              {a.weight !== null && <span className="ml-1.5 font-mono text-[16px] text-muted">{a.weight}%</span>}
                            </span>
                            <span className="font-mono text-[16px] font-semibold tabular-nums text-ink">
                              {a.final_score !== null && a.final_score !== a.machine_score && (
                                <span className="mr-1.5 text-[16px] font-normal text-muted line-through">{a.machine_score}</span>
                              )}
                              {scoreText(v, a)}
                            </span>
                          </div>
                          {v === null ? <p className={HINT}>{a.not_assessed_reason}</p> : <Meter value={axisPercent(v, a)} tone={toneFor(axisPercent(v, a), S.pass_mark * 100 / (S.total_scale ?? 100))} />}
                        </div>
                      );
                    })}
                  </div>
                  {S.overrides.length > 0 && (
                    <p className="mt-3 border-t border-line-soft pt-3 text-[16px] leading-[1.5] text-muted">
                      Trưởng nhóm đã sửa {S.overrides.length} trục — xem lý do ở{" "}
                      <Link href="/trainee/gop-y" className="text-blue">Góp ý của trưởng nhóm</Link>.
                    </p>
                  )}
                </div>

                {wrongTurns.length > 0 && (
                  <div className="flex flex-col gap-3">
                    <h3 className="text-[16px] font-bold text-flag">{wrongTurns.length} lượt nói sai thông tin dự án</h3>
                    {wrongTurns.map(({ turn, check }, i) => (
                      <article key={i} className="rounded-xl border border-flag-edge bg-flag-soft p-3.5">
                        <p className="mb-1.5 text-[16px] leading-[1.55] text-ink">
                          Bạn nói: <q className="font-medium not-italic">{turn.text}</q>
                        </p>
                        <p className="mb-1.5 text-[16px] leading-[1.5] text-ink2">{check.explanation}</p>
                        {check.evidence_quote && (
                          <p className="text-[16px] leading-[1.5] text-ink2">
                            Tài liệu ghi: <b className="font-semibold text-ink">{check.evidence_quote}</b>
                          </p>
                        )}
                      </article>
                    ))}
                  </div>
                )}

                {badEvidence.length > 0 && (
                  <div>
                    <h3 className="mb-1 text-[16px] font-bold">{badEvidence.length} câu nên nói khác đi</h3>
                    <p className="mb-2.5 text-[16px] leading-[1.5] text-muted">What to improve — đọc để thấy khác nhau giữa câu bạn nói và câu có dẫn chứng.</p>
                    <div className="flex flex-col gap-2.5">
                      {badEvidence.map(({ turn, e }, i) => (
                        <article key={i} className="overflow-hidden rounded-xl border border-line">
                          <div className="border-b border-line-soft px-3.5 py-2.5">
                            <p className="mb-1 flex flex-wrap items-center gap-1.5">
                              <span className="font-mono text-[11.5px] font-bold tracking-[0.1em] uppercase text-muted">lượt {turn.turn_no}</span>
                              <Badge>{AXIS_LABEL[e.axis_key]}</Badge>
                            </p>
                            <p className="text-[16px] leading-[1.55] text-ink">{turn.text}</p>
                            <p className="mt-1 text-[16px] leading-[1.5] text-muted">{e.note}</p>
                          </div>
                          {e.rewrite && (
                            <div className="bg-ok-soft px-3.5 py-2.5">
                              <p className="mb-1 font-mono text-[11.5px] font-bold tracking-[0.1em] uppercase text-ok">Thử nói thế này</p>
                              <p className="text-[16px] leading-[1.55] text-ink">{e.rewrite}</p>
                            </div>
                          )}
                        </article>
                      ))}
                    </div>
                  </div>
                )}

                {goodEvidence.length > 0 && (
                  <div>
                    <h3 className="mb-2.5 text-[16px] font-bold">{goodEvidence.length} câu bạn làm tốt</h3>
                    <div className="flex flex-col gap-2">
                      {goodEvidence.map(({ turn, e }, i) => (
                        <article key={i} className="rounded-lg border-l-[3px] border-l-ok bg-ok-soft/40 p-3">
                          <p className="mb-1 text-[16px] leading-[1.55] text-ink">{turn.text}</p>
                          <p className="flex flex-wrap items-center gap-1.5">
                            <Badge tone="good">{AXIS_LABEL[e.axis_key]}</Badge>
                            <span className="text-[16px] text-muted">{e.note}</span>
                          </p>
                        </article>
                      ))}
                    </div>
                  </div>
                )}

                <div className="border-t border-line-soft pt-4">
                  <h3 className="mb-2 text-[16px] font-bold">Làm gì tiếp</h3>
                  <ol className="flex list-none flex-col gap-2">
                    {[
                      wrongTurns.length > 0
                        ? ["Đọc lại tài liệu dự án", "Để không nói sai thông tin lần nữa", "/trainee/tai-lieu"]
                        : ["Xem lại tài liệu dự án", "Giữ thông tin luôn đúng", "/trainee/tai-lieu"],
                      ["Luyện lại đúng kịch bản này", weakest ? `Tập trung vào ${AXIS_LABEL[weakest.axis_key].toLowerCase()}` : "Giữ phong độ", "/trainee/phong-luyen"],
                      ["Xem lịch sử phiên", "So với chính bạn trước đó", "/trainee/tien-bo"],
                    ].map(([label, note, href], i) => (
                      <li key={label}>
                        <Link href={href} className="flex items-center gap-3 rounded-lg border border-line bg-paper px-3.5 py-2.5 no-underline transition-colors hover:border-blue">
                          <span className="font-mono text-[16px] font-bold text-blue">{String(i + 1).padStart(2, "0")}</span>
                          <span className="min-w-0 flex-1">
                            <span className="block text-[16px] font-semibold text-ink">{label}</span>
                            <span className="block text-[16px] text-muted">{note}</span>
                          </span>
                          <span aria-hidden="true" className="font-mono text-[16px] text-blue">→</span>
                        </Link>
                      </li>
                    ))}
                  </ol>
                  <div className="mt-3" data-tour="report-appeal">
                    <AppealBox sessionId={S.id} canAppeal={S.can_appeal} pending={S.review?.reason === "appeal"} />
                  </div>
                </div>
              </div>
            )}

            {tab === "analytics" && (() => {
              if (progress?.error) return <LoadError message={progress.error} />;
              const points = progress?.data?.points ?? [];
              const passMark = progress?.data?.pass_mark ?? S.pass_mark;
              const HISTORY = points.map((p) => ({ session: p.session_id, label: chartLabel(p.started_at), total: p.total, axes: p.axes as Axes }));
              if (HISTORY.length < 2) {
                return <EmptyState title="Chưa đủ phiên để vẽ xu hướng" desc="Cần ít nhất hai phiên đã được chấm điểm." />;
              }
              const Y_MIN = Math.max(0, Math.floor((Math.min(...HISTORY.map((p) => p.total), passMark) - 5) / 10) * 10);
              const Y_MAX = Math.min(100, Math.ceil((Math.max(...HISTORY.map((p) => p.total), passMark) + 5) / 10) * 10);
              const x = (i: number) => PAD.l + (i * (W - PAD.l - PAD.r)) / (HISTORY.length - 1);
              const y = (v: number) => PAD.t + ((Y_MAX - v) / (Y_MAX - Y_MIN)) * (H - PAD.t - PAD.b);
              const line = HISTORY.map((p, i) => `${i === 0 ? "M" : "L"}${x(i)},${y(p.total)}`).join(" ");
              const first = HISTORY[0];
              const last = HISTORY[HISTORY.length - 1];
              const deltas = Object.keys(progress?.data?.axis_labels ?? {}).map((k) => [k, last.axes[k] != null && first.axes[k] != null ? last.axes[k]! - first.axes[k]! : null] as [AxisKey, number | null]);
              return (
                <div className="flex flex-col gap-4">
                  <div>
                    <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2">
                      <h3 className="text-[16px] font-bold">Điểm quy đổi /100 · rubric v{progress?.data?.rubric_version} · {HISTORY.length} phiên</h3>
                      <p className="font-mono text-[16px] text-muted">{first.label} → {last.label}</p>
                    </div>
                    <div className="overflow-x-auto">
                      <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full min-w-[420px]" role="img" aria-label={`Biểu đồ điểm từ ${first.total} đến ${last.total}`}>
                        <path d={line} fill="none" stroke="var(--dm-blue)" strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
                        {HISTORY.map((p, i) => (
                          <circle key={p.session} cx={x(i)} cy={y(p.total)} r={i === HISTORY.length - 1 ? 4.5 : 2.5}
                            fill={i === HISTORY.length - 1 ? "var(--dm-blue)" : "var(--dm-paper)"} stroke="var(--dm-blue)" strokeWidth="1.6" />
                        ))}
                        <text x={x(HISTORY.length - 1)} y={y(last.total) - 10} textAnchor="end" fill="var(--dm-blue)" fontSize="11" fontWeight="700" fontFamily="var(--font-mono)">{last.total}</text>
                      </svg>
                    </div>
                  </div>
                  <div>
                    <h3 className="mb-3 text-[16px] font-bold">Tiêu chí: phiên đầu → phiên gần nhất (quy đổi /100)</h3>
                    <div className="grid gap-3 sm:grid-cols-2">
                      {deltas.map(([k, d]) => (
                        <div key={k} className="flex items-center justify-between gap-2 rounded-lg border border-line-soft px-3 py-2">
                          <span className="text-[16px] text-ink2">{progress?.data?.axis_labels?.[k] ?? k}</span>
                          <Badge tone={d === null ? "muted" : d > 0 ? "good" : d < 0 ? "warn" : "muted"}>{d === null ? "Chưa đủ cơ sở" : d > 0 ? `+${d}` : d}</Badge>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              );
            })()}

            {tab === "objections" && (
              <div className="flex flex-col gap-4">
                {criterionEvidence.map(({ axis, entries }) => (
                  <section key={axis.axis_key}>
                    <h3 className="mb-2 text-[16px] font-bold">{axis.label}</h3>
                    {entries.length === 0 ? (
                      <p className={HINT}>{axis.not_assessed_reason ?? "Chưa có bằng chứng cho tiêu chí này."}</p>
                    ) : entries.map(({ turn, e }, i) => (
                      <article key={i} className={`mb-2 rounded-xl border p-3.5 ${e.verdict === "good" ? "border-ok-edge bg-ok-soft/40" : "border-flag-edge bg-flag-soft"}`}>
                        <p className="mb-1 flex items-center gap-1.5 font-mono text-[11.5px] font-bold tracking-[0.1em] uppercase text-muted">lượt {turn.turn_no}</p>
                        <p className="text-[16px] leading-[1.55] text-ink">{turn.text}</p>
                        <p className="mt-1 text-[16px] leading-[1.5] text-ink2">{e.note}</p>
                      </article>
                    ))}
                  </section>
                ))}
                {criterionEvidence.length === 0 && <EmptyState title="Chưa có kết quả theo tiêu chí" desc="Bằng chứng sẽ hiện ở đây sau khi phiên được chấm." />}
              </div>
            )}

            {tab === "leaderboard" && (
              <div className="relative min-h-[220px]">
                <LockedOverlay title="Bảng xếp hạng" description="Chưa triển khai — sẽ mở khi có đủ dữ liệu để so sánh giữa các sale." />
              </div>
            )}
          </div>
        </section>
      </div>

      {saleTurns.length > 0 && (
        <p className="mb-4 font-mono text-[16px] text-muted">
          {saleTurns.length} lượt bạn nói · bắt đầu {formatDateTime(S.started_at)} · kéo dài {formatDurationShort(S.started_at, S.ended_at)}
        </p>
      )}

      {others.length > 0 && (
        <section className="card overflow-hidden">
          <div className="border-b border-line-soft px-4.5 py-3">
            <h2 className="text-[16px] font-bold">Phiên khác của bạn</h2>
          </div>
          <ul className="list-none">
            {others.map((r) => (
              <li key={r.id} className="border-b border-line-soft last:border-b-0">
                <Link href={`/trainee/bao-cao?session=${r.id}`} className="flex items-center justify-between gap-3 px-4.5 py-2.5 text-[16px] text-ink2 no-underline hover:bg-mist">
                  <span className="min-w-0">
                    <span className="block truncate font-semibold text-ink">{r.scenario_name}</span>
                    <span className="block truncate font-mono text-[16px] text-muted">
                      #{r.id} · {formatDateTime(r.started_at)}
                    </span>
                  </span>
                  <span className="shrink-0 font-mono tabular-nums">
                    {r.total === null ? "—" : `${r.total}/100`}
                    {r.score_status === "provisional" && <span className="ml-1 text-[16px] text-blue">tạm</span>}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}
    </PageShell>
  );
}
