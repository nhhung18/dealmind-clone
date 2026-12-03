"use client";

import { useState, useTransition } from "react";
import { BTN_PRIMARY, BTN_SECONDARY, Feedback, TextAreaField } from "../admin/form";
import { appealSession } from "@/app/actions/trainee";
import type { ActionResult } from "@/lib/admin-users";

/** Khiếu nại điểm: mở form, gửi lý do; phiên vào hàng đợi duyệt của trưởng nhóm. */
export default function AppealBox({ sessionId, canAppeal, pending: inReview }: { sessionId: number; canAppeal: boolean; pending: boolean }) {
  const [open, setOpen] = useState(false);
  const [note, setNote] = useState("");
  const [result, setResult] = useState<ActionResult | null>(null);
  const [sending, start] = useTransition();

  if (inReview) {
    return (
      <p className="rounded-lg border border-blue-edge bg-blue-soft px-3.5 py-2.5 text-[14px] leading-[1.5] text-ink2">
        Khiếu nại của bạn đang chờ trưởng nhóm xem. Điểm sẽ cập nhật sau khi họ quyết định.
      </p>
    );
  }
  if (!canAppeal) return null;
  if (!open) {
    return (
      <button type="button" onClick={() => setOpen(true)} className={BTN_SECONDARY}>
        Khiếu nại điểm phiên này
      </button>
    );
  }
  return (
    <form
      className="flex flex-col gap-3 rounded-xl border border-line bg-paper p-4"
      onSubmit={(e) => {
        e.preventDefault();
        start(async () => {
          const r = await appealSession(sessionId, note);
          setResult(r);
          if (r.ok) setOpen(false);
        });
      }}
    >
      <TextAreaField
        label="Vì sao bạn thấy điểm chưa sát?"
        required
        minLength={10}
        maxLength={1000}
        value={note}
        onChange={(e) => setNote(e.target.value)}
        placeholder="Chỉ rõ lượt nào và vì sao — ví dụ: lượt 6 em đã dẫn đúng chính sách vay."
        hint="Trưởng nhóm đọc nguyên văn lý do này khi xem lại phiên."
      />
      <Feedback result={result} />
      <div className="flex justify-end gap-2">
        <button type="button" disabled={sending} onClick={() => setOpen(false)} className={BTN_SECONDARY}>
          Huỷ
        </button>
        <button type="submit" disabled={sending || note.trim().length < 10} className={BTN_PRIMARY}>
          {sending ? "Đang gửi…" : "Gửi khiếu nại"}
        </button>
      </div>
    </form>
  );
}
