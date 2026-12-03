"use client";

import { useState } from "react";
import { Target } from "lucide-react";

/**
 * Mục tiêu rèn luyện, thu gọn thành một nút nhỏ xổ popover. Đây là danh sách tham
 * khảo cố định (không phải checklist tự động tích) — hệ thống chưa có tín hiệu
 * thời gian thực để biết học viên đã đạt mục tiêu nào trong lúc đang luyện (điểm
 * và bằng chứng chỉ có sau khi phiên kết thúc và được chấm), nên không giả lập
 * dấu tích tự động ở đây.
 */
export default function GoalsPopover({ goals }: { goals: string[] }) {
  const [open, setOpen] = useState(false);

  return (
    <div className="relative">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        aria-haspopup="true"
        className="flex items-center gap-1.5 rounded-lg border border-line bg-paper px-3 py-1.5 text-[14px] font-semibold text-ink2 transition-colors hover:border-blue-edge hover:text-blue"
      >
        <Target className="h-3.5 w-3.5" aria-hidden="true" />
        Mục tiêu ({goals.length})
      </button>
      {open && (
        <>
          <button
            type="button"
            aria-label="Đóng mục tiêu"
            onClick={() => setOpen(false)}
            className="fixed inset-0 z-40 cursor-default"
          />
          <div className="absolute top-full left-0 z-50 mt-2 w-72 rounded-xl border border-line bg-paper p-3.5 shadow-lg">
            <p className="mb-2 font-mono text-[14px] font-bold tracking-[0.1em] uppercase text-muted">
              Mục tiêu phiên rèn luyện
            </p>
            <ul className="flex list-none flex-col gap-2">
              {goals.map((goal, idx) => (
                <li key={idx} className="flex items-start gap-2">
                  <span
                    aria-hidden="true"
                    className="mt-0.5 grid h-4 w-4 shrink-0 place-items-center rounded-[4px] border border-line bg-mist font-mono text-[14px] font-bold text-muted"
                  >
                    {idx + 1}
                  </span>
                  <span className="text-[14px] leading-[1.45] text-ink2">{goal}</span>
                </li>
              ))}
            </ul>
          </div>
        </>
      )}
    </div>
  );
}
