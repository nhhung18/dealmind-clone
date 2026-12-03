"use client";

import { useState } from "react";
import type { CoachGrade } from "@/lib/trainee";

const RESULT_META: Record<CoachGrade["result"], { label: string; badgeClass: string; barClass: string }> = {
  dat:             { label: "Đạt",                      badgeClass: "bg-ok text-white",          barClass: "bg-ok" },
  thieu_can_cu:    { label: "Đúng hướng, thiếu số liệu", badgeClass: "bg-gold text-white",        barClass: "bg-gold" },
  thieu_ghi_nhan:  { label: "Chưa ghi nhận khách",       badgeClass: "bg-gold text-white",        barClass: "bg-gold" },
  hua_qua:         { label: "Hứa vượt thẩm quyền",       badgeClass: "bg-flag text-white",        barClass: "bg-flag" },
  lech_huong:      { label: "Lệch hướng câu chuẩn",      badgeClass: "bg-flag text-white",        barClass: "bg-flag" },
};

export function CoachFeedback({ grade }: { grade: CoachGrade | undefined }) {
  const [expanded, setExpanded] = useState(false);

  if (!grade) return null;

  const meta = RESULT_META[grade.result] ?? RESULT_META.lech_huong;

  return (
    <div className="mt-2 rounded-xl border border-line bg-mist/60 p-3 text-[13.5px]">
      {/* Row 1: badge + score bar */}
      <div className="mb-2 flex items-center gap-2.5">
        <span className={`rounded-full px-2.5 py-0.5 font-semibold ${meta.badgeClass}`}>
          {meta.label}
        </span>
        <div className="flex flex-1 items-center gap-1.5">
          <div className="relative h-1.5 flex-1 overflow-hidden rounded-full bg-line">
            <div
              className={`absolute inset-y-0 left-0 rounded-full transition-all ${meta.barClass}`}
              style={{ width: `${grade.score}%` }}
            />
          </div>
          <span className="w-9 text-right font-mono font-semibold tabular-nums text-ink">
            {grade.score}
          </span>
        </div>
      </div>

      {/* Row 2: feedback items */}
      {grade.feedback.length > 0 && (
        <ul className="mb-2 space-y-0.5 text-ink2">
          {grade.feedback.map((f: string, i: number) => (
            <li key={i} className="flex items-start gap-1.5">
              <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-flag" aria-hidden="true" />
              {f}
            </li>
          ))}
        </ul>
      )}

      {/* Row 3: comment */}
      {grade.comment && (
        <p className="mb-2 text-ink2">{grade.comment}</p>
      )}

      {/* Row 4: collapsible expected text */}
      {grade.expected_text && (
        <div>
          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            className="text-blue hover:underline"
          >
            {expanded ? "Ẩn câu chuẩn" : "Xem câu chuẩn"}
          </button>
          {expanded && (
            <blockquote className="mt-1.5 rounded-lg border-l-2 border-ok-edge bg-ok-soft px-3 py-2 text-ink2 italic">
              {grade.expected_text}
            </blockquote>
          )}
        </div>
      )}
    </div>
  );
}
