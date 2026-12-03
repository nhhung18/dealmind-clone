import { Badge } from "./kit";
import { AXIS_LABEL } from "@/lib/axes";
import type { TurnView } from "@/lib/lead";

function initials(name: string): string {
  const parts = name.trim().split(/\s+/);
  return parts.slice(-2).map((p) => p[0]?.toUpperCase() ?? "").join("");
}

type TurnTone = "good" | "bad" | "mid" | "none";

function getTurnTone(t: TurnView): TurnTone {
  const hasBadEvidence = t.evidence?.some((e) => e.verdict === "bad");
  const hasIncorrectFact = t.fact_checks?.some((c) => c.verdict === "INCORRECT");
  const hasGoodEvidence = t.evidence?.some((e) => e.verdict === "good");

  // Sai thông tin dự án luôn là lỗi nghiêm trọng -> ĐỎ
  if (hasIncorrectFact) {
    return "bad";
  }

  // Có cả điểm cộng VÀ điểm trừ -> TRUNG BÌNH (VÀNG)
  if (hasGoodEvidence && hasBadEvidence) {
    return "mid";
  }

  // Chỉ có điểm trừ HOẶC điểm thấp < 40 -> ĐỎ
  if (hasBadEvidence || (t.score !== null && t.score < 40)) {
    return "bad";
  }

  // Chỉ có điểm cộng HOẶC điểm cao >= 70 -> XANH
  if (hasGoodEvidence || (t.score !== null && t.score >= 70)) {
    return "good";
  }

  // Điểm ở khoảng giữa (40 - 69) -> VÀNG
  if (t.score !== null && t.score >= 40 && t.score < 70) {
    return "mid";
  }

  return "none";
}

const TURN_CARD_STYLE: Record<TurnTone, { card: string; chip: string; label: string }> = {
  good: {
    card: "border-ok-edge bg-ok-soft text-ink shadow-sm ring-1 ring-ok/20",
    chip: "bg-ok text-white",
    label: "Điểm cộng",
  },
  bad: {
    card: "border-flag-edge bg-flag-soft text-ink shadow-sm ring-1 ring-flag/30",
    chip: "bg-flag text-white",
    label: "Điểm trừ",
  },
  mid: {
    card: "border-gold-edge bg-gold-soft text-ink shadow-sm ring-1 ring-gold/30",
    chip: "bg-gold text-white",
    label: "Trung bình",
  },
  none: {
    card: "border-line bg-paper text-ink shadow-sm",
    chip: "bg-mist2 text-ink2",
    label: "Chưa chấm",
  },
};

function Legend() {
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 border-b border-line-soft bg-paper px-4.5 py-2.5">
      <span className="font-mono text-[11px] font-semibold tracking-[0.1em] uppercase text-muted">Đánh giá câu của sale:</span>
      <span className="flex items-center gap-1.5 text-[12.5px] text-ink2">
        <span aria-hidden="true" className="h-3 w-5 rounded-full border border-ok-edge bg-ok-soft" />
        Điểm cộng (Xanh)
      </span>
      <span className="flex items-center gap-1.5 text-[12.5px] text-ink2">
        <span aria-hidden="true" className="h-3 w-5 rounded-full border border-gold-edge bg-gold-soft" />
        Có cả cộng & trừ / Trung bình (Vàng)
      </span>
      <span className="flex items-center gap-1.5 text-[12.5px] text-ink2">
        <span aria-hidden="true" className="h-3 w-5 rounded-full border border-flag-edge bg-flag-soft" />
        Điểm trừ / Sai sót (Đỏ)
      </span>
      <span className="flex items-center gap-1.5 text-[12.5px] text-ink2">
        <span aria-hidden="true" className="h-3 w-5 rounded-full border border-line bg-paper" />
        Chưa chấm
      </span>
    </div>
  );
}

export default function ChatTranscript({
  sessionId,
  turns,
  saleName,
  customerName,
  audio = true,
  axisLabels,
}: {
  sessionId: number;
  turns: TurnView[];
  saleName: string;
  customerName: string;
  /** Hiện trình phát ghi âm lượt sale qua /api/session-audio (lead: phiên trong nhóm, sale: phiên của mình). */
  audio?: boolean;
  axisLabels?: Record<string, string>;
}) {
  if (turns.length === 0) {
    return <p className="flex-1 p-4.5 text-[13px] text-muted">Phiên này chưa có lượt nói nào.</p>;
  }
  return (
    <>
      <Legend />
      <ol className="flex min-h-0 flex-1 list-none flex-col gap-3.5 overflow-y-auto bg-mist/40 p-4.5">
        {turns.map((t) => {
          const sale = t.speaker === "sale";
          const tone = sale ? getTurnTone(t) : "none";
          const style = TURN_CARD_STYLE[tone];

          if (!sale) {
            return (
              <li key={t.turn_no} className="flex items-end gap-2.5">
                <span
                  aria-hidden="true"
                  className="grid h-8 w-8 shrink-0 place-items-center rounded-full border border-line bg-mist2 font-mono text-[11px] font-bold text-ink2"
                >
                  AI
                </span>
                <div className="flex max-w-[82%] min-w-0 flex-col items-start">
                  <span className="mb-1 px-1 font-mono text-[11px] font-semibold text-muted">
                    {customerName}
                  </span>
                  <div className="rounded-2xl rounded-tl-sm border border-line bg-paper px-4 py-3 shadow-sm">
                    <p className="text-[14px] leading-[1.6] whitespace-pre-line text-ink">{t.text}</p>
                  </div>
                </div>
              </li>
            );
          }

          return (
            <li key={t.turn_no} className={`rounded-xl border p-4 ${style.card}`}>
              <div className="mb-2 flex items-center justify-between gap-2 border-b border-black/5 pb-2">
                <span className="text-[14px] font-semibold text-ink">{saleName}</span>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-[11px] text-muted">lượt {t.turn_no}</span>
                  {t.score !== null ? (
                    <span className={`rounded-full px-2.5 py-0.5 font-mono text-[11.5px] font-bold tabular-nums ${style.chip}`}>
                      {t.score} điểm · {style.label}
                    </span>
                  ) : (
                    <span className={`rounded-full px-2.5 py-0.5 font-mono text-[11.5px] font-bold ${style.chip}`}>
                      {style.label}
                    </span>
                  )}
                  <span
                    aria-hidden="true"
                    className="grid h-7 w-7 shrink-0 place-items-center rounded-full bg-blue font-mono text-[11px] font-bold text-white"
                  >
                    {initials(saleName)}
                  </span>
                </div>
              </div>

              <p className="mb-2.5 text-[14px] leading-[1.6] whitespace-pre-line text-ink">{t.text}</p>
              {audio && t.has_audio && (
                <audio controls preload="none" src={`/api/session-audio/${sessionId}/${t.turn_no}`} className="mb-2.5 h-9 w-full max-w-sm">
                  Trình duyệt không phát được ghi âm.
                </audio>
              )}

              {t.fact_checks.map((c, i) => (
                <div
                  key={i}
                  className={`mb-1.5 rounded-lg border p-2.5 ${
                    c.verdict === "INCORRECT"
                      ? "border-flag-edge bg-paper/90"
                      : "border-line bg-paper/90"
                  }`}
                >
                  <p
                    className={`mb-1 font-mono text-[11px] font-bold tracking-[0.08em] uppercase ${
                      c.verdict === "INCORRECT" ? "text-flag" : "text-muted"
                    }`}
                  >
                    {c.verdict === "INCORRECT"
                      ? "Sai thông tin dự án"
                      : c.verdict === "CORRECT"
                        ? "Đúng tài liệu"
                        : "Chưa kiểm chứng được"}
                  </p>
                  <p className="text-[12.5px] leading-[1.5] text-ink">{c.explanation}</p>
                  {c.evidence_quote && (
                    <p className="mt-1 text-[12.5px] leading-[1.5] text-ink">
                      Tài liệu ghi: <q className="font-medium text-ink not-italic">{c.evidence_quote}</q>
                    </p>
                  )}
                  {c.source_path && (
                    <p className="mt-1 font-mono text-[12px] text-muted">
                      ◈ {c.source_path}
                      {c.source_line ? ` · dòng ${c.source_line}` : ""}
                    </p>
                  )}
                </div>
              ))}

              {t.vision && <div className="mb-2 rounded-lg border border-line bg-mist p-3 text-sm text-ink2">
                <p className="font-semibold">Phân tích khuôn mặt · không tính vào điểm</p>
                <p>{t.vision.summary || (t.vision.status === "no_face_detected" ? "Không thấy rõ khuôn mặt." : "Chưa có kết quả phân tích.")}</p>
              </div>}
              {t.evidence.map((e, i) => (
                <div
                  key={i}
                  className={`mb-1.5 rounded-lg border px-2.5 py-2 ${
                    e.verdict === "good"
                      ? "border-ok-edge bg-paper/90"
                      : "border-flag-edge bg-paper/90"
                  }`}
                >
                  <p className="mb-0.5 flex items-center gap-2">
                    <span
                      className={`font-mono text-[12px] font-bold tracking-[0.1em] uppercase ${
                        e.verdict === "good" ? "text-ok" : "text-flag"
                      }`}
                    >
                      {e.verdict === "good" ? "Điểm cộng" : "Điểm trừ"}
                    </span>
                    <Badge tone={e.verdict === "good" ? "good" : "warn"}>{axisLabels?.[e.axis_key] ?? AXIS_LABEL[e.axis_key] ?? e.axis_key}</Badge>
                  </p>
                  <p className="text-[12.5px] leading-[1.5] text-ink">{e.note}</p>
                </div>
              ))}
            </li>
          );
        })}
      </ol>
    </>
  );
}
