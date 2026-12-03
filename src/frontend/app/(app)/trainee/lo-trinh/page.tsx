import type { Metadata } from "next";
import Link from "next/link";
import PageShell from "@/components/app/PageShell";
import { Badge, EmptyState, Meter } from "@/components/app/kit";
import { ConnectedStatGrid, StatCell, StatTile } from "@/components/app/ui";
import { LoadError } from "@/components/app/admin/form";
import LessonButton from "@/components/app/trainee/LessonButton";
import { pageGet } from "@/lib/page-data.server";
import type { TrainingPath } from "@/lib/trainee";

export const metadata: Metadata = {
  title: "Lộ trình huấn luyện",
  robots: { index: false, follow: false },
};

const STATE_META = {
  done: { label: "Hoàn thành", tone: "good" as const },
  current: { label: "Đang học", tone: "blue" as const },
  locked: { label: "Chưa mở", tone: "muted" as const },
};

export default async function Page() {
  const { data, error } = await pageGet<TrainingPath>("/api/v1/trainee/path", "lộ trình huấn luyện");
  const PATH = (data?.stages ?? []).map((s) => ({
    ...s,
    practice: { scenario: s.scenario_name ?? "—", done: s.sessions_done, need: s.sessions_required, minScore: s.min_score },
  }));
  const done = PATH.filter((s) => s.state === "done").length;
  const current = PATH.find((s) => s.state === "current");
  const lessonsLeft = PATH.filter((s) => s.state !== "done").reduce(
    (n, s) => n + s.lessons.filter((l) => !l.done).length,
    0,
  );

  return (
    <PageShell
      title="Lộ trình huấn luyện"
      desc="Các chặng đi lần lượt. Chặng sau chỉ mở khi chặng trước đạt đủ số phiên và điểm tối thiểu — không nhảy cóc được."
    >
      <LoadError message={error} />
      {PATH.length === 0 && <EmptyState title="Chưa có lộ trình" desc="Quản trị chưa thiết lập các chặng huấn luyện." />}

      <div className="mb-5" data-tour="path-progress">
        <ConnectedStatGrid cols={4}>
          <StatCell label="Chặng hoàn thành" value={`${done}/${PATH.length}`} hint="Tính từ khi bắt đầu" tone="blue" />
          <StatCell label="Đang ở chặng" value={current?.code ?? "—"} hint={current?.name ?? ""} />
          <StatCell label="Bài học còn lại" value={String(lessonsLeft)} hint="Trên toàn lộ trình" />
          <StatCell
            label="Phiên chặng này"
            value={current ? `${current.practice.done}/${current.practice.need}` : "—"}
            hint={current ? `Điểm tối thiểu ${current.practice.minScore}` : "Đã xong mọi chặng"}
            tone="warn"
          />
        </ConnectedStatGrid>
      </div>

      <div className="flex flex-col" data-tour="path-stages">
        {PATH.map((s, i) => {
          const m = STATE_META[s.state];
          const lessonsDone = s.lessons.filter((l) => l.done).length;
          const locked = s.state === "locked";
          const last = i === PATH.length - 1;

          return (
            <div key={s.code} className="grid grid-cols-[auto_minmax(0,1fr)] gap-4">
              {/* cột mốc */}
              <div className="flex flex-col items-center">
                <span
                  aria-hidden="true"
                  className={`grid h-9 w-9 shrink-0 place-items-center rounded-full border-2 font-mono text-[16px] font-bold ${
                    s.state === "done"
                      ? "border-ok bg-ok text-white"
                      : s.state === "current"
                        ? "border-brand-dark bg-brand-dark text-white ring-4 ring-brand-dark/10"
                        : "border-line bg-paper text-muted"
                  }`}
                >
                  {s.state === "done" ? (
                    <svg viewBox="0 0 16 16" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2.6">
                      <path d="M3 8.5l3.5 3.5L13 4.5" strokeLinecap="round" strokeLinejoin="round" />
                    </svg>
                  ) : (
                    s.code
                  )}
                </span>
                {!last && (
                  <span
                    aria-hidden="true"
                    className={`w-0.5 flex-1 ${s.state === "done" ? "bg-ok/40" : "bg-line"}`}
                  />
                )}
              </div>

              {/* nội dung chặng */}
              <section className={`mb-4 min-w-0 ${locked ? "opacity-60" : ""}`}>
                <div className="card overflow-hidden">
                  <div className="border-b border-line-soft px-4.5 py-3.5">
                    <div className="mb-1.5 flex flex-wrap items-center gap-2.5">
                      <h2 className="font-display text-[17px] font-bold">{s.name}</h2>
                      <Badge tone={m.tone}>{m.label}</Badge>
                    </div>
                    <p className="max-w-[70ch] text-[16px] leading-[1.55] text-ink2">
                      {s.goal}
                    </p>
                  </div>

                  <div className="grid gap-4 p-4.5 md:grid-cols-2">
                    {/* bài học */}
                    <div>
                      <div className="mb-2 flex items-baseline justify-between gap-3">
                        <h3 className="font-mono text-[11.5px] font-medium tracking-[0.12em] uppercase text-muted">
                          Bài học
                        </h3>
                        <span className="font-mono text-[16px] tabular-nums text-muted">
                          {lessonsDone}/{s.lessons.length}
                        </span>
                      </div>
                      <ul className="flex list-none flex-col gap-1.5">
                        {s.lessons.map((l) => (
                          <li key={l.id} className="flex items-start gap-2">
                            <span
                              aria-hidden="true"
                              className={`mt-0.5 grid h-3.5 w-3.5 shrink-0 place-items-center rounded-[3px] border ${
                                l.done
                                  ? "border-ok bg-ok text-white"
                                  : "border-line bg-paper text-transparent"
                              }`}
                            >
                              <svg viewBox="0 0 16 16" className="h-2.5 w-2.5" fill="none" stroke="currentColor" strokeWidth="3">
                                <path d="M3 8.5l3.5 3.5L13 4.5" strokeLinecap="round" strokeLinejoin="round" />
                              </svg>
                            </span>
                            <span
                              className={`text-[16px] leading-[1.45] ${l.done ? "text-muted" : "text-ink2"}`}
                            >
                              {l.document_id && l.project_id ? (
                                <Link
                                  href={`/trainee/tai-lieu/${encodeURIComponent(l.project_id)}/${encodeURIComponent(l.document_id)}`}
                                  className="text-inherit underline decoration-line underline-offset-2 hover:text-blue"
                                >
                                  {l.title}
                                </Link>
                              ) : (
                                l.title
                              )}
                            </span>
                            {!l.done && !locked && <LessonButton lessonId={l.id} />}
                          </li>
                        ))}
                      </ul>
                    </div>

                    {/* yêu cầu luyện */}
                    <div>
                      <h3 className="mb-2 font-mono text-[11.5px] font-medium tracking-[0.12em] uppercase text-muted">
                        Yêu cầu luyện
                      </h3>
                      <p className="mb-2 text-[16px] leading-[1.45] text-ink2">
                        Kịch bản{" "}
                        <b className="font-semibold text-ink">{s.practice.scenario}</b>,
                        đạt tối thiểu {s.practice.minScore} điểm.
                      </p>
                      <div className="mb-1.5 flex items-baseline justify-between gap-3">
                        <span className="font-mono text-[16px] text-muted">Tiến độ</span>
                        <span className="font-mono text-[16px] font-semibold tabular-nums text-ink">
                          {s.practice.done}/{s.practice.need} phiên
                        </span>
                      </div>
                      <Meter
                        value={s.practice.done}
                        max={s.practice.need}
                        tone={s.practice.done >= s.practice.need ? "good" : "blue"}
                      />

                      {s.state === "current" && (
                        <Link
                          href="/trainee/phong-luyen"
                          className="mt-3 inline-flex rounded-lg bg-brand-dark px-3.5 py-2 text-[16px] font-semibold text-white no-underline transition-colors hover:bg-brand-dark-hover"
                        >
                          Luyện chặng này
                        </Link>
                      )}
                      {locked && (
                        <p className="mt-3 font-mono text-[16px] text-muted">
                          Mở khi hoàn thành chặng trước
                        </p>
                      )}
                    </div>
                  </div>
                </div>
              </section>
            </div>
          );
        })}
      </div>
    </PageShell>
  );
}
