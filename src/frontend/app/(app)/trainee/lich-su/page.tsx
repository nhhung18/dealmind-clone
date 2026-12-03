import type { Metadata } from "next";
import Link from "next/link";
import PageShell from "@/components/app/PageShell";
import ChatTranscript from "@/components/app/ChatTranscript";
import VisionNotes from "@/components/app/VisionNotes";
import CallRecording from "@/components/app/CallRecording";
import { Badge, EmptyState } from "@/components/app/kit";
import { LoadError } from "@/components/app/admin/form";
import { formatDateTime } from "@/lib/admin";
import { CHANNEL_LABEL } from "@/lib/lead";
import { pageGet } from "@/lib/page-data.server";
import type { MySessionRow, SessionReport } from "@/lib/trainee";

export const metadata: Metadata = {
  title: "Lịch sử hội thoại",
  robots: { index: false, follow: false },
};

const FILTERS = [
  ["all", "Tất cả"],
  ["chat", CHANNEL_LABEL.chat],
  ["voice", CHANNEL_LABEL.voice],
] as const;
type Filter = (typeof FILTERS)[number][0];

const STATUS_LABEL: Record<SessionReport["status"], string> = {
  in_progress: "đang diễn ra",
  completed: "đã kết thúc",
  abandoned: "bỏ dở",
  expired: "hết hạn",
};

function duration(start: string, end: string | null): string {
  if (!end) return "chưa kết thúc";
  const sec = Math.max(0, Math.round((Date.parse(end) - Date.parse(start)) / 1000));
  return `${Math.floor(sec / 60)} phút ${sec % 60} giây`;
}

function href(filter: Filter, session?: number): string {
  const q = new URLSearchParams();
  if (filter !== "all") q.set("kenh", filter);
  if (session) q.set("session", String(session));
  const s = q.toString();
  return s ? `/trainee/lich-su?${s}` : "/trainee/lich-su";
}

export default async function Page({ searchParams }: { searchParams: Promise<{ session?: string; kenh?: string }> }) {
  const params = await searchParams;
  const filter: Filter = params.kenh === "chat" || params.kenh === "voice" ? params.kenh : "all";
  const requested = Number(params.session);

  const list = await pageGet<MySessionRow[]>("/api/v1/trainee/sessions", "phiên của bạn");
  const sessions = (list.data ?? []).filter((s) => filter === "all" || s.channel === filter);
  // Phiên được yêu cầu luôn mở được (backend vẫn kiểm phiên thuộc chính bạn), kể cả khi nằm ngoài bộ lọc.
  const id = Number.isInteger(requested) && requested > 0 ? requested : sessions[0]?.id;
  const report = id ? await pageGet<SessionReport>(`/api/v1/trainee/sessions/${id}`, "hội thoại") : null;
  const S = report?.data ?? null;

  return (
    <PageShell
      title="Lịch sử hội thoại"
      desc="Đọc lại nguyên văn từng phiên luyện giữa bạn và khách AI — nhắn tin hay gọi thoại — kèm điểm từng câu sau khi phiên được chấm."
      aside={
        <Link href="/trainee/phong-luyen" className="btn btn-primary">
          Luyện phiên mới
        </Link>
      }
    >
      <LoadError message={list.error ?? report?.error} />

      <nav aria-label="Lọc theo kênh" className="mb-4 flex flex-wrap gap-2">
        {FILTERS.map(([key, label]) => (
          <Link
            key={key}
            href={href(key)}
            aria-current={filter === key ? "page" : undefined}
            className={`rounded-lg border px-3 py-1.5 text-[13px] font-medium no-underline transition-colors ${
              filter === key ? "border-blue-edge bg-blue-soft text-blue" : "border-line text-ink2 hover:border-blue-edge hover:text-blue"
            }`}
          >
            {label}
          </Link>
        ))}
      </nav>

      {sessions.length === 0 && !S ? (
        <EmptyState
          title={filter === "all" ? "Bạn chưa có phiên luyện nào" : `Chưa có phiên ${CHANNEL_LABEL[filter].toLowerCase()} nào`}
          desc="Hội thoại hiện ở đây ngay khi bạn bắt đầu một phiên trong phòng luyện tập."
        />
      ) : (
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,2fr)] lg:items-start">
          <section className="card overflow-hidden lg:sticky lg:top-4">
            <div className="border-b border-line-soft bg-mist px-4.5 py-3">
              <h2 className="text-[14px] font-bold">Các phiên</h2>
              <p className="font-mono text-[12px] text-muted">{sessions.length} phiên · tối đa 60 phiên gần nhất</p>
            </div>
            <ul className="max-h-[36rem] list-none overflow-y-auto">
              {sessions.map((r) => (
                <li key={r.id} className="border-b border-line-soft last:border-b-0">
                  <Link
                    href={href(filter, r.id)}
                    aria-current={r.id === S?.id ? "true" : undefined}
                    className={`flex items-center justify-between gap-3 px-4.5 py-2.5 text-[12.5px] text-ink2 no-underline hover:bg-mist ${
                      r.id === S?.id ? "bg-blue-soft" : ""
                    }`}
                  >
                    <span className="min-w-0">
                      <span className="block truncate font-semibold text-ink">{r.scenario_name}</span>
                      <span className="block truncate font-mono text-[12px] text-muted">
                        #{r.id} · {CHANNEL_LABEL[r.channel]} · {formatDateTime(r.started_at)}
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

          {S ? (
            <section className="card flex h-[40rem] flex-col overflow-hidden lg:h-[44rem]">
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-line-soft bg-mist px-4.5 py-3">
                <div className="min-w-0">
                  <h2 className="text-[14px] font-bold">
                    Phiên #{S.id} · {S.scenario_name}
                  </h2>
                  <p className="mt-1.5 flex flex-wrap gap-2">
                    <Badge>{S.project_name}</Badge>
                    <Badge tone="muted">{CHANNEL_LABEL[S.channel]}</Badge>
                    <Badge tone="muted">{STATUS_LABEL[S.status]}</Badge>
                    <Badge tone="muted">{duration(S.started_at, S.ended_at)}</Badge>
                  </p>
                  <p className="mt-1.5 font-mono text-[12px] text-muted">
                    khách AI · {S.persona_name ?? "Khách hàng AI"} · {formatDateTime(S.started_at)}
                  </p>
                </div>
                <Link href={`/trainee/bao-cao?session=${S.id}`} className="shrink-0 text-[13px] font-medium text-blue no-underline hover:underline">
                  Xem báo cáo điểm →
                </Link>
              </div>
              {S.scoring_status === "pending" && S.ended_at && (
                <p className="border-b border-line-soft bg-blue-soft px-4.5 py-2 text-[12.5px] text-ink2">
                  Đang đối chiếu tài liệu và chấm điểm — điểm từng câu sẽ hiện khi chấm xong.
                </p>
              )}
              {S.channel === "voice" && S.ended_at && (
                <CallRecording key={S.id} sessionId={S.id} className="border-b border-line-soft px-4.5 py-2.5" />
              )}
              <VisionNotes review={S.vision_review} />
              <ChatTranscript
                sessionId={S.id}
                turns={S.turns}
                saleName={S.trainee_name}
                customerName={S.persona_name ?? "Khách hàng AI"}
              />
            </section>
          ) : (
            <EmptyState title="Chọn một phiên để đọc lại" desc="Bấm vào một phiên ở danh sách bên cạnh." />
          )}
        </div>
      )}
    </PageShell>
  );
}
