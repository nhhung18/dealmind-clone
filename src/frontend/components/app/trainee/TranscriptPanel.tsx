"use client";

import { useState } from "react";
import { Copy, Download, Search } from "lucide-react";
import TurnAudioButton from "./TurnAudioButton";

type Turn = {
  turn_no: number;
  speaker: "customer" | "sale";
  text: string;
  score: number | null;
  has_audio?: boolean;
  vision?: { status?: string; summary?: string } | null;
};

/** Transcript của một phiên: tìm từ khoá, sao chép/tải về, bong bóng chat hai bên. */
export default function TranscriptPanel({
  sessionId,
  turns,
  repName,
  buyerName,
}: {
  sessionId: number;
  turns: Turn[];
  repName: string;
  buyerName: string;
}) {
  const [query, setQuery] = useState("");
  const q = query.trim().toLowerCase();
  const matchCount = q ? turns.filter((t) => t.text.toLowerCase().includes(q)).length : 0;

  const asText = () =>
    turns.map((t) => `${t.speaker === "sale" ? repName : buyerName} (lượt ${t.turn_no}): ${t.text}`).join("\n");

  const copyAll = async () => {
    try {
      await navigator.clipboard.writeText(asText());
    } catch {
      // Trình duyệt chặn clipboard (quyền/riêng tư) — không có cách báo lỗi hữu ích hơn ở đây.
    }
  };

  const download = () => {
    const blob = new Blob([asText()], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `phien-${sessionId}.txt`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const highlight = (text: string) => {
    if (!q) return text;
    const idx = text.toLowerCase().indexOf(q);
    if (idx === -1) return text;
    return (
      <>
        {text.slice(0, idx)}
        <mark className="rounded bg-blue-soft px-0.5 text-ink">{text.slice(idx, idx + q.length)}</mark>
        {text.slice(idx + q.length)}
      </>
    );
  };

  return (
    <div>
      <div className="mb-3 flex items-center gap-2">
        <div className="relative flex-1">
          <Search aria-hidden="true" className="pointer-events-none absolute top-1/2 left-2.5 h-3.5 w-3.5 -translate-y-1/2 text-muted" />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Tìm trong hội thoại…"
            aria-label="Tìm trong hội thoại"
            className="w-full rounded-lg border border-line bg-paper py-1.5 pr-2.5 pl-8 text-[14px] text-ink outline-none focus:border-blue"
          />
        </div>
        <button
          type="button"
          onClick={copyAll}
          title="Sao chép toàn bộ"
          aria-label="Sao chép toàn bộ hội thoại"
          className="grid h-8 w-8 shrink-0 place-items-center rounded-lg border border-line text-ink2 transition-colors hover:border-blue hover:text-blue"
        >
          <Copy className="h-3.5 w-3.5" />
        </button>
        <button
          type="button"
          onClick={download}
          title="Tải về .txt"
          aria-label="Tải về hội thoại dạng văn bản"
          className="grid h-8 w-8 shrink-0 place-items-center rounded-lg border border-line text-ink2 transition-colors hover:border-blue hover:text-blue"
        >
          <Download className="h-3.5 w-3.5" />
        </button>
      </div>
      {q && (
        <p className="mb-2 font-mono text-[14px] text-muted">
          {matchCount} lượt khớp &quot;{query}&quot;
        </p>
      )}
      <div className="max-h-[620px] overflow-y-auto pr-1">
        <ol className="flex list-none flex-col gap-3">
          {turns.map((t) => {
            const dim = q && !t.text.toLowerCase().includes(q);
            const isSale = t.speaker === "sale";
            return (
              <li key={t.turn_no} className={`flex ${isSale ? "justify-end" : "justify-start"} ${dim ? "opacity-40" : ""}`}>
                <div className={`max-w-[85%] rounded-xl border px-3.5 py-2.5 ${isSale ? "border-blue-edge bg-blue-soft" : "border-line bg-mist"}`}>
                  <p className="mb-1 flex flex-wrap items-center gap-1.5 font-mono text-[14px] text-muted">
                    <span className="font-semibold text-ink2">{isSale ? repName : buyerName}</span>
                    <span>· lượt {t.turn_no}</span>
                    {t.score !== null && <span>· {t.score} điểm</span>}
                    {isSale && t.has_audio && <TurnAudioButton sessionId={sessionId} turnNo={t.turn_no} />}
                  </p>
                  <p className="text-[14px] leading-[1.55] text-ink">{highlight(t.text)}</p>
                  {t.vision && <p className="mt-2 border-t border-line pt-2 text-sm text-muted">Phân tích khuôn mặt (không tính điểm): {t.vision.summary || "Chưa có kết quả."}</p>}
                </div>
              </li>
            );
          })}
        </ol>
      </div>
    </div>
  );
}
