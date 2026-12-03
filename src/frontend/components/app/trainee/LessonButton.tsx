"use client";

import { useState, useTransition } from "react";
import { completeLesson } from "@/app/actions/trainee";

/** Nút nhỏ «Xong» cạnh bài học chưa hoàn thành. */
export default function LessonButton({ lessonId }: { lessonId: string }) {
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();
  return (
    <span className="ml-auto flex shrink-0 flex-col items-end">
      <button
        type="button"
        disabled={pending}
        onClick={() =>
          start(async () => {
            const r = await completeLesson(lessonId);
            setError(r.ok ? null : r.error);
          })
        }
        className="rounded-md border border-line bg-paper px-2 py-0.5 text-[14px] font-medium text-ink2 transition-colors hover:border-blue-edge hover:text-blue disabled:opacity-50"
      >
        {pending ? "…" : "Xong"}
      </button>
      {error && <span className="mt-1 text-[14px] text-flag">{error}</span>}
    </span>
  );
}
