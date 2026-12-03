import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import PageShell from "@/components/app/PageShell";
import { AxisBar, ConnectedStatGrid, Panel, Row, StatCell, StatTile } from "@/components/app/ui";
import { Badge } from "@/components/app/kit";
import { LoadError } from "@/components/app/admin/form";
import { formatDate } from "@/lib/admin";
import { labelsFor, averageAxes, weakestAxis } from "@/lib/axes";
import { pageGet } from "@/lib/page-data.server";
import { getSession } from "@/lib/session.server";
import type {
  MyCertifications,
  MySessionRow,
  StudyDocuments,
  TraineeCatalog,
  TraineeInbox,
  TraineeProgress,
  TrainingPath,
} from "@/lib/trainee";

export const metadata: Metadata = {
  title: "Bảng điều khiển",
  robots: { index: false, follow: false },
};

const RECENT = 5;
const CHART_POINTS = 12; // số phiên hiển thị trên sparkline

/* ─── SVG Sparkline (AnalyticsOverviewChart pattern) ─── */
function ScoreSparkline({
  data,
  passMark,
  width = 400,
  height = 100,
}: {
  data: number[];
  passMark: number;
  width?: number;
  height?: number;
}) {
  if (data.length < 2) return null;
  const pad = { top: 8, right: 8, bottom: 8, left: 8 };
  const w = width - pad.left - pad.right;
  const h = height - pad.top - pad.bottom;
  const maxV = Math.max(...data, 100);
  const minV = Math.min(...data, 0);
  const range = maxV - minV || 1;

  const x = (i: number) => pad.left + (i / (data.length - 1)) * w;
  const y = (v: number) => pad.top + h - ((v - minV) / range) * h;

  const pts = data.map((v, i) => `${x(i)},${y(v)}`).join(" ");
  const area = `M${x(0)},${y(data[0])} ` + data.map((v, i) => `L${x(i)},${y(v)}`).join(" ") + ` L${x(data.length - 1)},${pad.top + h} L${pad.left},${pad.top + h} Z`;

  const passY = y(passMark);

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      className="w-full h-auto"
      aria-label="Biểu đồ điểm theo phiên"
      role="img"
    >
      <defs>
        <linearGradient id="score-grad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="var(--dm-blue)" stopOpacity="0.18" />
          <stop offset="100%" stopColor="var(--dm-blue)" stopOpacity="0.02" />
        </linearGradient>
      </defs>
      {/* pass mark line */}
      <line
        x1={pad.left} y1={passY}
        x2={pad.left + w} y2={passY}
        stroke="var(--dm-line)"
        strokeWidth="1"
        strokeDasharray="4 3"
      />
      {/* area fill */}
      <path d={area} fill="url(#score-grad)" />
      {/* line */}
      <polyline
        points={pts}
        fill="none"
        stroke="var(--dm-blue)"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      {/* dots */}
      {data.map((v, i) => (
        <circle key={i} cx={x(i)} cy={y(v)} r="3" fill="var(--dm-blue)" />
      ))}
    </svg>
  );
}

/* ─── Axis skill row (ProgressCard pattern) ─── */
function AxisSkillRow({
  label,
  value,
  max = 100,
  weak = false,
}: {
  label: string;
  value: number | null;
  max?: number;
  weak?: boolean;
}) {
  const pct = value === null ? 0 : Math.max(0, Math.min(100, (value / max) * 100));
  const color =
    value === null
      ? "bg-mist2"
      : value >= 75
      ? "bg-ok"
      : value >= 60
        ? "bg-blue"
        : value >= 40
          ? "bg-gold"
          : "bg-flag";

  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex items-center justify-between gap-2">
        <span className={`text-[13.5px] font-medium ${weak ? "text-flag" : "text-ink2"}`}>{label}</span>
        <span className={`font-mono text-[13.5px] font-bold tabular-nums ${weak ? "text-flag" : "text-ink"}`}>
          {value ?? "Chưa đủ cơ sở"}
        </span>
      </div>
      <div className="h-1.5 w-full overflow-hidden rounded-full bg-mist2">
        <div
          className={`h-full rounded-full transition-all duration-700 ${color}`}
          style={{ width: `${pct}%` }}
          role={value === null ? undefined : "meter"}
          aria-valuenow={value ?? undefined}
          aria-valuemin={0}
          aria-valuemax={max}
          aria-label={label}
        />
      </div>
    </div>
  );
}

export default async function TraineeDashboard() {
  const session = await getSession();
  if (!session) redirect("/login");

  const [progress, sessions, inbox, docs, path, certs, catalog] = await Promise.all([
    pageGet<TraineeProgress>("/api/v1/trainee/progress", "điểm của bạn"),
    pageGet<MySessionRow[]>("/api/v1/trainee/sessions", "phiên gần đây"),
    pageGet<TraineeInbox>("/api/v1/trainee/feedback", "góp ý"),
    pageGet<StudyDocuments>("/api/v1/trainee/documents", "tài liệu"),
    pageGet<TrainingPath>("/api/v1/trainee/path", "lộ trình"),
    pageGet<MyCertifications>("/api/v1/trainee/certifications", "chứng nhận"),
    pageGet<TraineeCatalog>("/api/v1/trainee/catalog", "bài được giao"),
  ]);
  const error = [progress, sessions, inbox, docs, path, certs, catalog].find((r) => r.error)?.error;

  const passMark = progress.data?.pass_mark ?? 65;
  const AXIS_LABEL = labelsFor(progress.data?.axis_labels);
  const AXIS_KEYS = Object.keys(progress.data?.axis_labels ?? {});
  const points = progress.data?.points ?? [];
  const recent = points.slice(-RECENT);
  const total = recent.length
    ? Number((recent.reduce((n, p) => n + p.total, 0) / recent.length).toFixed(10))
    : null;
  const axes = recent.length
    ? averageAxes(recent.map((p) => p.axes))
    : null;
  const weak = axes ? weakestAxis(axes) : null;
  const gain =
    points.length >= 2 && total !== null ? total - points[0].total : null;
  const firstName = session.name.split(" ").slice(-1)[0];

  const week = Date.now() - 7 * 86_400_000;
  const sessionsWeek = (sessions.data ?? []).filter(
    (s) => Date.parse(s.started_at) >= week
  ).length;
  const stage = path.data?.stages.find((s) => s.state === "current");
  const unreadFeedback = inbox.data?.unread ?? 0;
  const mentorName = inbox.data?.mentor?.lead_name ?? "trưởng nhóm";
  const unreadDocs = (docs.data?.documents ?? []).filter(
    (d) => d.must_read && !d.read_at
  ).length;
  const infoErrors = docs.data?.info_errors_30d ?? 0;
  const certProjects = certs.data?.projects ?? [];
  const certified = certProjects.filter((c) => c.certified).length;
  const assignments = catalog.data?.assignments ?? [];
  const lastThree = (sessions.data ?? []).filter((s) => s.total !== null).slice(0, 3);

  /* Sparkline data — last CHART_POINTS sessions with a score */
  const chartData = points
    .filter((p) => p.total !== null)
    .slice(-CHART_POINTS)
    .map((p) => p.total);

  return (
    <PageShell
      title={`Chào ${firstName}, hôm nay luyện gì?`}
      desc="Kết quả gần đây, kỹ năng cần cải thiện và việc đang chờ bạn."
      aside={
        <span className="flex flex-wrap gap-2.5">
          <Link href="/trainee/phong-luyen?mode=voice" className="btn btn-primary">
            Gọi thử với khách AI{" "}
            <span aria-hidden="true" className="font-mono text-[14px]">→</span>
          </Link>
          <Link href="/trainee/phong-luyen" className="btn btn-secondary">
            Luyện bằng tin nhắn
          </Link>
        </span>
      }
    >
      <LoadError message={error} />

      {/* ── Row 1: 4 connected stat tiles (admin template border-with-radius pattern) ── */}
      <div className="mb-4">
        <ConnectedStatGrid cols={4}>
          <StatCell
            label="Điểm hiện tại"
            value={total === null ? "—" : String(total)}
            unit="/100"
            hint={`Ngưỡng đạt ${passMark}`}
            tone={total !== null && total >= passMark ? "good" : "warn"}
            delta={
              gain !== null
                ? { value: `${Math.abs(gain)} điểm`, positive: gain >= 0 }
                : undefined
            }
          />
          <StatCell
            label="Phiên tuần này"
            value={String(sessionsWeek)}
            hint="Trong 7 ngày qua"
            tone="blue"
          />
          <StatCell
            label="Lỗi thông tin"
            value={String(infoErrors)}
            hint="30 ngày qua · phát ngôn sai tài liệu"
            tone={infoErrors > 0 ? "warn" : "good"}
          />
          <StatCell
            label="Chứng nhận"
            value={`${certified}/${certProjects.length}`}
            hint={certified ? "Được lead duyệt" : "Chưa được duyệt"}
            tone={certified ? "good" : "plain"}
          />
        </ConnectedStatGrid>
      </div>

      {/* ── Row 2: Score chart + Axis skills ── */}
      <div className="mb-4 grid gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        {/* Score trend card — AnalyticsOverviewChart pattern */}
        <div className="rounded-[28px] border border-line bg-paper p-5 shadow-bento">
          <div className="mb-4 flex items-start justify-between gap-3">
            <div>
              <p className="text-[13px] font-semibold uppercase tracking-wider text-muted">
                Xu hướng điểm
              </p>
              <p className="mt-1 flex items-baseline gap-2">
                <span className="font-display text-[28px] font-extrabold tracking-tight tabular-nums text-ink">
                  {total ?? "—"}
                </span>
                {total !== null && (
                  <span className="text-[13px] text-muted">/100</span>
                )}
                {gain !== null && (
                  <span
                    className={`inline-flex items-center gap-0.5 rounded-full border px-2 py-0.5 font-mono text-[12px] font-semibold ${
                      gain >= 0
                        ? "border-ok-edge bg-ok-soft text-ok"
                        : "border-flag-edge bg-flag-soft text-flag"
                    }`}
                  >
                    <svg viewBox="0 0 10 10" className="h-2.5 w-2.5" fill="currentColor" aria-hidden="true">
                      {gain >= 0 ? <path d="M5 2L9 8H1L5 2Z"/> : <path d="M5 8L1 2H9L5 8Z"/>}
                    </svg>
                    {Math.abs(gain)} điểm
                  </span>
                )}
              </p>
              <p className="mt-0.5 text-[12px] text-muted">
                Trung bình {RECENT} phiên gần nhất · ngưỡng đạt {passMark}
              </p>
            </div>
            <Link
              href="/trainee/tien-bo"
              className="shrink-0 rounded-full border border-line px-3 py-1.5 text-[12px] font-semibold text-ink2 no-underline hover:bg-mist transition-colors"
            >
              Xem chi tiết →
            </Link>
          </div>

          {chartData.length >= 2 ? (
            <div className="h-[90px] w-full">
              <ScoreSparkline data={chartData} passMark={passMark} />
            </div>
          ) : (
            <div className="flex h-[90px] items-center justify-center rounded-xl bg-mist">
              <p className="text-[13px] text-muted">Cần ít nhất 2 phiên có điểm để hiển thị biểu đồ</p>
            </div>
          )}

          {/* session mini-labels */}
          {chartData.length >= 2 && (
            <div className="mt-2 flex justify-between px-1 text-[11px] text-muted tabular-nums">
              <span>Phiên đầu</span>
              <span>Gần nhất</span>
            </div>
          )}
        </div>

        {/* Axis skills card — AnalyticsTopRef ProgressCard pattern */}
        <div className="rounded-[28px] border border-line bg-paper p-5 shadow-bento">
          <div className="mb-4 flex items-center justify-between gap-2">
            <div>
              <p className="text-[13px] font-semibold uppercase tracking-wider text-muted">
                {AXIS_KEYS.length} tiêu chí kỹ năng
              </p>
              {weak && (
                <p className="mt-0.5 text-[12px] text-muted">
                  Yếu nhất: <span className="font-semibold text-flag">{AXIS_LABEL[weak]}</span>
                </p>
              )}
            </div>
            <Link
              href="/trainee/tien-bo"
              className="shrink-0 rounded-full border border-line px-3 py-1.5 text-[12px] font-semibold text-ink2 no-underline hover:bg-mist transition-colors"
            >
              Chi tiết →
            </Link>
          </div>

          {axes ? (
            <div className="flex flex-col gap-3.5">
              {AXIS_KEYS.map((k) => (
                <AxisSkillRow
                  key={k}
                  label={AXIS_LABEL[k]}
                  value={axes[k]}
                  weak={k === weak}
                />
              ))}
            </div>
          ) : (
            <div className="flex flex-1 items-center justify-center rounded-xl bg-mist py-8">
              <p className="text-[13px] text-muted">Chưa có dữ liệu</p>
            </div>
          )}
        </div>
      </div>

      {/* ── Row 3: Today tasks + Recent sessions + Stage card ── */}
      <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_280px]">
        {/* Today tasks */}
        <Panel title="Việc hôm nay" action={{ href: "/trainee/lo-trinh", label: "Xem lộ trình" }}>
          {assignments.map((a) => (
            <Row
              key={a.id}
              primary={`Bài giao: ${a.scenario_name}`}
              secondary={`${a.done_sessions}/${a.target_sessions} phiên · hạn ${formatDate(a.due_on)}`}
              badge={{ text: a.overdue ? "Quá hạn" : "Được giao", tone: a.overdue ? "warn" : "plain" }}
              href="/trainee/kich-ban"
            />
          ))}
          {stage && (
            <Row
              primary={`Luyện ${stage.scenario_name ?? "kịch bản chặng"}`}
              secondary={`Chặng ${stage.code} · còn ${Math.max(0, stage.sessions_required - stage.sessions_done)} phiên đạt ${stage.min_score}+`}
              badge={{ text: "Lộ trình", tone: "plain" }}
              href="/trainee/lo-trinh"
            />
          )}
          {unreadDocs > 0 && (
            <Row
              primary={`${unreadDocs} tài liệu bắt buộc chưa đọc`}
              secondary="Điều kiện để đạt chứng nhận dự án"
              badge={{ text: "Tài liệu", tone: "plain" }}
              href="/trainee/tai-lieu"
            />
          )}
          {unreadFeedback > 0 && (
            <Row
              primary={`${unreadFeedback} góp ý mới từ ${mentorName}`}
              secondary="Đọc để biết vì sao điểm đổi"
              badge={{ text: "Chưa đọc", tone: "blue" }}
              href="/trainee/gop-y"
            />
          )}
          {!assignments.length && !stage && !unreadDocs && !unreadFeedback && (
            <p className="px-4 py-8 text-center text-[13.5px] text-muted">
              Không có việc bắt buộc — luyện thêm kịch bản khó nhé.
            </p>
          )}
        </Panel>

        {/* Recent sessions */}
        <Panel title="Phiên gần đây" action={{ href: "/trainee/tien-bo", label: "Xem tiến bộ" }}>
          {lastThree.length === 0 ? (
            <p className="px-4 py-8 text-center text-[13.5px] text-muted">Chưa có phiên nào được chấm.</p>
          ) : (
            lastThree.map((s) => (
              <Row
                key={s.id}
                primary={`#${s.id} · ${s.scenario_name}`}
                secondary={`${formatDate(s.started_at)}${s.info_errors ? ` · ${s.info_errors} lỗi TT` : ""}`}
                meta={s.total !== null ? `${s.total}đ` : undefined}
                badge={{
                  text: (s.total ?? 0) >= passMark ? "Đạt" : "Chưa đạt",
                  tone: (s.total ?? 0) >= passMark ? "good" : "warn",
                }}
                href={`/trainee/bao-cao?session=${s.id}`}
              />
            ))
          )}
        </Panel>

        {/* Stage mini-card — vertical info panel */}
        <div className="flex flex-col gap-3">
          {stage ? (
            <div className="rounded-[28px] border border-line bg-paper p-5 shadow-bento">
              <div className="mb-3 flex items-center gap-2">
                <p className="text-[12px] font-semibold uppercase tracking-wider text-muted">Chặng đang học</p>
                <Badge tone="blue">{stage.code}</Badge>
              </div>
              <p className="mb-1 text-[15px] font-semibold leading-snug text-ink">{stage.name}</p>
              <p className="mb-3 text-[13px] leading-[1.55] text-muted">{stage.goal}</p>

              {/* mini progress */}
              <div className="mb-3">
                <div className="mb-1.5 flex justify-between text-[12px]">
                  <span className="text-muted">Tiến độ</span>
                  <span className="font-mono font-semibold text-ink">
                    {stage.sessions_done}/{stage.sessions_required} phiên
                  </span>
                </div>
                <div className="h-2 w-full overflow-hidden rounded-full bg-mist2">
                  <div
                    className="h-full rounded-full bg-blue transition-all duration-700"
                    style={{
                      width: `${Math.min(100, (stage.sessions_done / Math.max(1, stage.sessions_required)) * 100)}%`,
                    }}
                  />
                </div>
              </div>

              <Link
                href="/trainee/lo-trinh"
                className="inline-flex items-center gap-1 rounded-full bg-blue px-4 py-2 text-[13px] font-semibold text-white no-underline transition-colors hover:bg-blue-hi"
              >
                Mở lộ trình →
              </Link>
            </div>
          ) : (
            <div className="rounded-[28px] border border-dashed border-line bg-mist/50 p-5 text-center">
              <p className="text-[13px] text-muted">Chưa có chặng đang học</p>
            </div>
          )}

          {/* quick links */}
          <div className="rounded-[28px] border border-line bg-paper p-4 shadow-bento">
            <p className="mb-3 text-[12px] font-semibold uppercase tracking-wider text-muted">
              Truy cập nhanh
            </p>
            <div className="flex flex-col gap-1.5">
              {[
                { href: "/trainee/tai-lieu", label: "Tài liệu dự án" },
                { href: "/trainee/lich-su", label: "Lịch sử phiên luyện" },
                { href: "/trainee/chung-nhan", label: "Chứng nhận của bạn" },
                { href: "/trainee/gop-y", label: "Góp ý từ trưởng nhóm" },
              ].map((link) => (
                <Link
                  key={link.href}
                  href={link.href}
                  className="flex items-center justify-between rounded-lg px-3 py-2 text-[13.5px] font-medium text-ink2 no-underline transition-colors hover:bg-mist hover:text-ink"
                >
                  <span>{link.label}</span>
                  <span className="text-muted">→</span>
                </Link>
              ))}
            </div>
          </div>
        </div>
      </div>
    </PageShell>
  );
}
