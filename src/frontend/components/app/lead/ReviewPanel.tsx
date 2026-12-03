"use client";

import Link from "next/link";
import { useState, useTransition } from "react";
import { BTN_PRIMARY, BTN_SECONDARY, Feedback, HINT, INPUT, LABEL, TextAreaField } from "../admin/form";
import { reviewSession } from "@/app/actions/lead";
import type { ActionResult } from "@/lib/admin-users";
import type { AxisKey } from "@/lib/axes";
import type { SessionDetail } from "@/lib/lead";

/** Khối «Quyết định của bạn»: giữ điểm máy, hoặc sửa điểm từng trục kèm lý do và góp ý. */
export default function ReviewPanel({ session }: { session: SessionDetail }) {
  const current = (a: SessionDetail["axes"][number]) => a.final_score ?? a.machine_score;
  const [editing, setEditing] = useState(false);
  const [scores, setScores] = useState<Record<string, string>>(
    Object.fromEntries(session.axes.map((a) => [a.axis_key, String(current(a))])),
  );
  const [reason, setReason] = useState("");
  const [feedback, setFeedback] = useState("");
  const [result, setResult] = useState<ActionResult | null>(null);
  const [done, setDone] = useState<string | null>(null);
  const [pending, start] = useTransition();

  const changes = Object.fromEntries(
    session.axes
      .filter((a) => a.machine_score !== null && scores[a.axis_key] !== "" && Number(scores[a.axis_key]) !== current(a))
      .map((a) => [a.axis_key, Number(scores[a.axis_key])]),
  ) as Partial<Record<AxisKey, number>>;
  const changed = Object.keys(changes).length;
  const final = session.score?.status === "final";
  const firstName = session.trainee_name.split(" ").slice(-1)[0];

  const submit = (withChanges: boolean) =>
    start(async () => {
      const r = await reviewSession(session.id, { scores: withChanges ? changes : {}, reason, feedback });
      setResult(r);
      if (r.ok) {
        setDone(
          withChanges && changed
            ? `Đã lưu ${changed} trục điểm sửa và chốt điểm phiên #${session.id}.`
            : `Đã chốt điểm phiên #${session.id}.`,
        );
        setEditing(false);
        setReason("");
        setFeedback("");
      }
    });

  return (
    <section className="card overflow-hidden">
      <div className="border-b border-line-soft px-4.5 py-3">
        <h2 className="mb-1 text-[16.5px] font-bold text-ink">Quyết định của bạn</h2>
        <p className="text-[14px] leading-[1.55] text-muted">
          {final
            ? `Điểm đã chốt${session.score?.finalized_by_name ? ` bởi ${session.score.finalized_by_name}` : " tự động (quá hạn duyệt, giữ điểm máy)"}. Bạn vẫn sửa được nếu thấy chấm sai — mỗi lần sửa đều ghi nhật ký.`
            : "Điểm chỉ thành chính thức sau khi bạn xác nhận. Sửa điểm thì phải kèm lý do — lý do đó đi vào dữ liệu hiệu chỉnh máy chấm."}
        </p>
      </div>

      <div className="flex flex-col gap-3 p-4.5">
        {done && (
          <p role="status" className="rounded-lg border border-ok-edge bg-ok-soft px-3.5 py-2.5 text-[14px] text-ink2">
            <b className="font-semibold text-ok">Xong.</b> {done}
          </p>
        )}

        {!editing ? (
          <>
            {!final && (
              <button type="button" disabled={pending} onClick={() => submit(false)} className={BTN_PRIMARY}>
                {pending ? "Đang chốt…" : "Duyệt điểm này"}
              </button>
            )}
            <button type="button" disabled={pending} onClick={() => setEditing(true)} className={BTN_SECONDARY}>
              Sửa điểm kèm lý do
            </button>
            <Link
              href={`/lead/giao-bai?trainee=${session.trainee_id}`}
              className="rounded-lg border border-line px-3.5 py-2 text-center text-[14px] font-medium text-ink2 no-underline transition-colors hover:border-blue-edge hover:text-blue"
            >
              Giao luyện lại cho {firstName}
            </Link>
          </>
        ) : (
          <form
            className="flex flex-col gap-3"
            onSubmit={(e) => {
              e.preventDefault();
              submit(true);
            }}
          >
            <div className="grid grid-cols-2 gap-3">
              {session.axes.map((a) => (
                <div key={a.axis_key}>
                  <label htmlFor={`axis-${a.axis_key}`} className={LABEL}>
                    {a.label}
                  </label>
                  {a.machine_score === null ? <p className={HINT}>Chưa đủ cơ sở: {a.not_assessed_reason}</p> : <><input
                    id={`axis-${a.axis_key}`}
                    type="number"
                    min={a.scale_min ?? 0}
                    max={a.scale_max ?? 100}
                    required
                    value={scores[a.axis_key]}
                    onChange={(e) => setScores((s) => ({ ...s, [a.axis_key]: e.target.value }))}
                    className={`${INPUT} font-mono tabular-nums`}
                  />
                  <span className={HINT}>Thang {a.scale_min ?? 0}–{a.scale_max ?? 100}{a.scale_kind === "binary" ? " (0 Không đạt, 1 Đạt)" : ""} · máy chấm {a.machine_score}</span></>}
                </div>
              ))}
            </div>
            <TextAreaField
              label={changed ? `Lý do sửa ${changed} trục (bắt buộc)` : "Lý do sửa điểm"}
              required={changed > 0}
              maxLength={1000}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="Ví dụ: sale đã chốt lịch xem nhà cụ thể, máy chấm thấp vì khách trả lời ngắn."
            />
            <TextAreaField
              label={`Góp ý gửi ${firstName} (không bắt buộc)`}
              maxLength={2000}
              value={feedback}
              onChange={(e) => setFeedback(e.target.value)}
              placeholder="Nhận xét hiện ở mục «Góp ý của trưởng nhóm» của sale."
            />
            <div className="flex flex-wrap justify-end gap-2">
              <button type="button" disabled={pending} onClick={() => setEditing(false)} className={BTN_SECONDARY}>
                Huỷ
              </button>
              <button type="submit" disabled={pending || (changed > 0 && !reason.trim())} className={BTN_PRIMARY}>
                {pending ? "Đang lưu…" : changed ? `Lưu ${changed} trục và chốt điểm` : "Chốt điểm"}
              </button>
            </div>
          </form>
        )}
        <Feedback result={result} />
      </div>
    </section>
  );
}
