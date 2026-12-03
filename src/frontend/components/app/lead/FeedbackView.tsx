"use client";

import Link from "next/link";
import { useState, useTransition } from "react";
import PageShell from "../PageShell";
import { PaginationBar } from "../PaginationBar";
import { Avatar, Badge, Dot, EmptyState } from "../kit";
import { StatTile } from "../ui";
import { BTN_PRIMARY, Dialog, Feedback, Flash, LoadError, SelectField, TextAreaField } from "../admin/form";
import { sendFeedback } from "@/app/actions/lead";
import { formatDateTime } from "@/lib/admin";
import type { ActionResult } from "@/lib/admin-users";
import { AXIS_LABEL } from "@/lib/axes";
import type { LeadFeedback, LeadMember, SessionRow } from "@/lib/lead";
import { usePagination } from "@/lib/use-pagination";

const NO_SESSION = "";

function NewFeedbackDialog({
  members,
  sessions,
  onClose,
  onDone,
}: {
  members: LeadMember[];
  sessions: SessionRow[];
  onClose: () => void;
  onDone: (msg: string) => void;
}) {
  const [to, setTo] = useState(members[0]?.id ?? "");
  const [session, setSession] = useState(NO_SESSION);
  const [body, setBody] = useState("");
  const [result, setResult] = useState<ActionResult | null>(null);
  const [pending, start] = useTransition();
  const theirs = sessions.filter((s) => s.trainee_id === to);
  const name = members.find((m) => m.id === to)?.full_name ?? "";

  return (
    <Dialog title="Viết góp ý mới" onClose={onClose}>
      <form
        className="flex flex-col gap-4 p-5"
        onSubmit={(e) => {
          e.preventDefault();
          start(async () => {
            const r = await sendFeedback({ to_user: to, session_id: session ? Number(session) : null, body });
            setResult(r);
            if (r.ok) onDone(`Đã gửi góp ý cho ${name}.`);
          });
        }}
      >
        <SelectField
          label="Gửi cho"
          value={to}
          options={members.map((m) => ({ value: m.id, label: `${m.full_name} · ${m.team_name}` }))}
          onChange={(v) => {
            setTo(v);
            setSession(NO_SESSION);
          }}
        />
        <SelectField
          label="Về phiên (không bắt buộc)"
          value={session}
          options={[
            { value: NO_SESSION, label: "— Góp ý chung, không gắn phiên —" },
            ...theirs.map((s) => ({ value: String(s.id), label: `#${s.id} · ${s.scenario_name} · ${s.total ?? "—"} điểm` })),
          ]}
          onChange={setSession}
        />
        <TextAreaField
          label="Nội dung"
          required
          rows={5}
          maxLength={2000}
          value={body}
          onChange={(e) => setBody(e.target.value)}
          placeholder="Nhận xét cụ thể, kèm câu nên nói thử lần sau."
          hint="Sale đọc ở mục «Góp ý của trưởng nhóm». Muốn sửa điểm thì làm ở màn Thẩm định phiên."
        />
        <Feedback result={result} />
        <div className="flex justify-end">
          <button type="submit" disabled={pending || !to || !body.trim()} className={BTN_PRIMARY}>
            {pending ? "Đang gửi…" : "Gửi góp ý"}
          </button>
        </div>
      </form>
    </Dialog>
  );
}

export default function FeedbackView({
  feedback,
  members,
  sessions,
  loadError,
}: {
  feedback: LeadFeedback | null;
  members: LeadMember[];
  sessions: SessionRow[];
  loadError?: string;
}) {
  const [writing, setWriting] = useState(false);
  const [flash, setFlash] = useState<string | null>(null);
  const entries = feedback?.entries ?? [];
  const { page, totalPages, paged: pagedEntries, setPage } = usePagination(entries);
  const rate = feedback?.override_rate ?? null;

  return (
    <PageShell
      title="Góp ý & chỉnh điểm"
      desc="Những gì bạn đã viết lại cho nhân viên, và những điểm bạn đã sửa. Mỗi lý do sửa điểm đều được đưa vào dữ liệu hiệu chỉnh hệ thống."
      aside={
        <button type="button" onClick={() => setWriting(true)} disabled={!!loadError || members.length === 0} className={BTN_PRIMARY}>
          Viết góp ý mới
        </button>
      }
    >
      <LoadError message={loadError} />
      <Flash message={flash} />

      <div className="mb-5 grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
        <StatTile label="Góp ý 30 ngày" value={String(feedback?.feedback_30d ?? 0)} hint="Gửi trực tiếp tới nhân viên" tone="blue" />
        <StatTile label="Điểm đã sửa" value={String(feedback?.overrides_30d ?? 0)} hint="Kèm lý do, vào dữ liệu hiệu chỉnh" />
        <StatTile label="Chưa đọc" value={String(feedback?.unread ?? 0)} hint="Nhân viên chưa mở góp ý" tone={feedback?.unread ? "warn" : "plain"} />
        <StatTile
          label="Tỷ lệ bạn sửa điểm"
          value={rate === null ? "—" : `${rate}%`}
          hint={`Trên ${feedback?.reviewed_30d ?? 0} phiên bạn chốt trong 30 ngày`}
        />
      </div>

      <p className="mb-5 rounded-lg border border-line bg-mist px-4 py-2.5 text-[14px] leading-[1.55] text-ink2">
        Tỷ lệ sửa điểm <b className="font-semibold text-ink">quá cao</b> nghĩa là hệ thống chấm chưa sát và cần hiệu chỉnh lại.{" "}
        <b className="font-semibold text-ink">Quá thấp</b> thì thường là quản lý đang bấm duyệt cho xong.
      </p>

      {entries.length === 0 ? (
        <EmptyState
          title="Bạn chưa gửi góp ý nào"
          desc="Góp ý viết ở đây, hoặc kèm khi sửa điểm ở màn Thẩm định phiên, sẽ hiện trong danh sách này."
        />
      ) : (
        <div className="flex flex-col gap-3.5">
          {pagedEntries.map((e) => (
            <article key={e.id} className="card overflow-hidden">
              <div className="flex flex-wrap items-center gap-3 border-b border-line-soft px-4.5 py-3">
                <Avatar name={e.to_name} />
                <span className="min-w-0">
                  <span className="block text-[14px] font-semibold text-ink">{e.to_name}</span>
                  <span className="block font-mono text-[14px] text-muted">
                    {e.session_id ? (
                      <Link href={`/lead/tham-dinh?session=${e.session_id}`} className="text-muted">
                        Phiên #{e.session_id}
                      </Link>
                    ) : (
                      "Góp ý chung"
                    )}{" "}
                    · {formatDateTime(e.created_at)}
                  </span>
                </span>
                <span className="ml-auto flex items-center gap-2">
                  {e.override && (
                    <>
                      <Badge>{e.override.axis_label ?? AXIS_LABEL[e.override.axis_key] ?? e.override.axis_key}</Badge>
                      <Badge tone="blue">
                        {e.override.old_score} → {e.override.new_score}
                      </Badge>
                    </>
                  )}
                  <span className="flex items-center gap-1.5 font-mono text-[14px] whitespace-nowrap text-muted">
                    <Dot tone={e.read_at ? "good" : "warn"} />
                    {e.read_at ? "Đã đọc" : "Chưa đọc"}
                  </span>
                </span>
              </div>
              {e.override && (
                <div className="border-b border-line-soft bg-mist px-4.5 py-2.5">
                  <p className="mb-0.5 font-mono text-[11.5px] tracking-[0.12em] uppercase text-muted">Lý do sửa điểm</p>
                  <p className="text-[14px] leading-[1.55] text-ink2">{e.override.reason}</p>
                </div>
              )}
              <p className="px-4.5 py-3.5 text-[14px] leading-[1.65] whitespace-pre-line text-ink">{e.body}</p>
            </article>
          ))}
        </div>
      )}
      <PaginationBar page={page} totalPages={totalPages} total={entries.length} pageSize={10} onPageChange={setPage} />

      {writing && (
        <NewFeedbackDialog
          members={members}
          sessions={sessions}
          onClose={() => setWriting(false)}
          onDone={(msg) => {
            setFlash(msg);
            setWriting(false);
          }}
        />
      )}
    </PageShell>
  );
}
