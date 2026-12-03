"use client";

import { useState, useTransition } from "react";
import { BTN_PRIMARY, BTN_SECONDARY, Feedback } from "../admin/form";
import { markDocumentRead } from "@/app/actions/trainee";
import type { ActionResult } from "@/lib/admin-users";

export default function MarkReadButton({ projectId, documentId, read }: { projectId: string; documentId: string; read: boolean }) {
  const [result, setResult] = useState<ActionResult | null>(null);
  const [pending, start] = useTransition();
  return (
    <span className="flex flex-col items-end gap-2">
      <button
        type="button"
        disabled={pending}
        onClick={() =>
          start(async () => {
            setResult(await markDocumentRead(projectId, documentId));
          })
        }
        className={read ? BTN_SECONDARY : BTN_PRIMARY}
      >
        {pending ? "Đang lưu…" : read ? "Đánh dấu đọc lại" : "Đánh dấu đã đọc"}
      </button>
      <Feedback result={result} />
    </span>
  );
}
