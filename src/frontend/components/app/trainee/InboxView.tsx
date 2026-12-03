"use client";

import Link from "next/link";
import { useState, useTransition } from "react";
import PageShell from "../PageShell";
import { PaginationBar } from "../PaginationBar";
import { Avatar, Badge, EmptyState } from "../kit";
import { StatTile } from "../ui";
import { BTN_SECONDARY, Feedback, LoadError } from "../admin/form";
import { markFeedbackRead } from "@/app/actions/trainee";
import { formatDateTime } from "@/lib/admin";
import type { ActionResult } from "@/lib/admin-users";
import { AXIS_LABEL } from "@/lib/axes";
import type { TraineeInbox } from "@/lib/trainee";
import { usePagination } from "@/lib/use-pagination";

export default function InboxView({ inbox, loadError }: { inbox: TraineeInbox | null; loadError?: string }) {
  const [error, setError] = useState<ActionResult | null>(null);
  const [pending, start] = useTransition();
  const entries = inbox?.entries ?? [];
  const { page, totalPages, paged: pagedEntries, setPage } = usePagination(entries, 12);
  const unread = inbox?.unread ?? 0;
  const mentor = inbox?.mentor;

  const read = (id: number | "all") =>
    start(async () => {
      const r = await markFeedbackRead(id);
      setError(r.ok ? null : r);
    });

  return (
    <PageShell
      title="Góp ý của trưởng nhóm"
      desc="Nhận xét của người đã bán thật, đọc sau khi hệ thống chấm. Đây là chỗ bạn biết được những thứ máy không nhìn ra."
      aside={
        <button type="button" disabled={pending || unread === 0} onClick={() => read("all")} className={BTN_SECONDARY}>
          Đánh dấu tất cả đã đọc
        </button>
      }
    >
      <LoadError message={loadError} />
      {error && (
        <div className="mb-5">
          <Feedback result={error} />
        </div>
      )}

      <div className="mb-5 grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
        <StatTile label="Chưa đọc" value={String(unread)} hint="Góp ý mới từ trưởng nhóm" tone={unread > 0 ? "warn" : "good"} />
        <StatTile label="Tổng góp ý" value={String(entries.length)} hint="Gần đây nhất ở trên" />
        <StatTile label="Điểm được sửa" value={String(entries.filter((e) => e.override).length)} hint="Trưởng nhóm chỉnh lại sau khi xem" tone="blue" />
        <StatTile
          label="Người kèm bạn"
          value={mentor?.lead_name?.split(" ").slice(-1)[0] ?? "—"}
          hint={mentor ? `${mentor.lead_name ?? "Chưa có trưởng nhóm"} · ${mentor.team_name ?? ""}` : "Bạn chưa được gán nhóm"}
        />
      </div>

      <p className="mb-5 rounded-lg border border-line bg-mist px-4 py-2.5 text-[14px] leading-[1.55] text-ink2">
        Khi trưởng nhóm sửa điểm, lý do sửa được hiện riêng bên trên phần nhận xét — để bạn biết{" "}
        <b className="font-semibold text-ink">vì sao điểm đổi</b>, không chỉ thấy con số nhảy. Nếu thấy điểm chưa sát, bạn có quyền
        khiếu nại từ màn báo cáo phiên.
      </p>

      {entries.length === 0 ? (
        <EmptyState title="Chưa có góp ý nào" desc="Góp ý của trưởng nhóm sau khi xem phiên luyện của bạn sẽ hiện ở đây." />
      ) : (
        <div className="flex flex-col gap-3.5">
          {pagedEntries.map((f) => (
            <article key={f.id} className={`card overflow-hidden ${f.read_at ? "" : "border-blue-edge"}`}>
              <div className="flex flex-wrap items-center gap-3 border-b border-line-soft px-4.5 py-3">
                <Avatar name={f.from_name} />
                <span className="min-w-0">
                  <span className="flex items-center gap-2">
                    <span className="text-[14px] font-semibold text-ink">{f.from_name}</span>
                    {!f.read_at && <Badge tone="blue">Mới</Badge>}
                  </span>
                  <span className="block font-mono text-[14px] text-muted">
                    {f.session_id ? `Phiên #${f.session_id} · ` : ""}
                    {formatDateTime(f.created_at)}
                  </span>
                </span>
                <span className="ml-auto flex items-center gap-2">
                  {f.override && (
                    <>
                      <Badge>{f.override.axis_label ?? AXIS_LABEL[f.override.axis_key] ?? f.override.axis_key}</Badge>
                      <Badge tone="good">
                        {f.override.old_score} → {f.override.new_score}
                      </Badge>
                    </>
                  )}
                  {!f.read_at && (
                    <button type="button" disabled={pending} onClick={() => read(f.id)} className={BTN_SECONDARY}>
                      Đã đọc
                    </button>
                  )}
                </span>
              </div>

              {f.override && (
                <div className="border-b border-line-soft bg-ok-soft px-4.5 py-2.5">
                  <p className="mb-0.5 font-mono text-[11.5px] font-bold tracking-[0.12em] uppercase text-ok">Vì sao điểm được sửa</p>
                  <p className="text-[14px] leading-[1.55] text-ink2">{f.override.reason}</p>
                </div>
              )}

              <p className="px-4.5 py-3.5 text-[14px] leading-[1.7] whitespace-pre-line text-ink">{f.body}</p>

              {f.session_id && (
                <div className="border-t border-line-soft bg-mist px-4.5 py-2.5">
                  <Link href={`/trainee/bao-cao?session=${f.session_id}`} className="font-mono text-[14px] text-blue no-underline hover:underline">
                    Mở báo cáo phiên #{f.session_id} →
                  </Link>
                </div>
              )}
            </article>
          ))}
        </div>
      )}
      <PaginationBar page={page} totalPages={totalPages} total={entries.length} pageSize={12} onPageChange={setPage} />
    </PageShell>
  );
}
