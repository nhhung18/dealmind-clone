import type { VisionReview } from "@/lib/lead";

const KIND_LABEL: Record<string, string> = {
  absent: "Mặt ra khỏi khung", away: "Nhìn ra ngoài khung", frown: "Hạ chân mày", smile: "Điểm sáng",
};

/** Ghi chú camera sau cuộc gọi (backend/services/vision_review.py): số đo MediaPipe trên CPU server → Agent
 * chọn khoảnh khắc đáng chú ý. Chỉ mô tả cử động khuôn mặt, không tính điểm. */
export default function VisionNotes({ review, className = "" }: { review?: VisionReview | null; className?: string }) {
  if (!review) return null;
  return (
    <section aria-labelledby="vision-notes-title" className={`border-b border-line-soft bg-paper px-4.5 py-3 ${className}`}>
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 id="vision-notes-title" className="text-[14px] font-bold text-ink">Ghi chú từ camera</h3>
        <span className="font-mono text-[11.5px] text-muted">
          {review.turns_analyzed} lượt đã phân tích · không tính điểm · {review.generated_by === "llm" ? "Agent viết" : "hệ thống tự ghi"}
        </span>
      </div>
      {review.overall && <p className="mt-1.5 text-[13px] leading-[1.55] text-ink2">{review.overall}</p>}
      {review.notes.length > 0 && (
        <ul className="mt-2 flex flex-col gap-2">
          {review.notes.map((n) => (
            <li key={`${n.turn_no}:${n.kind}`} className="rounded-lg border border-line bg-mist px-3 py-2 text-[13px] leading-[1.5]">
              <span className="mr-1.5 font-mono text-[11.5px] font-semibold text-ink">Lượt {n.turn_no}</span>
              <span className="mr-1.5 rounded border border-line bg-paper px-1.5 py-px text-[11.5px] text-ink2">{KIND_LABEL[n.kind] ?? n.kind}</span>
              <span className="text-ink">{n.note}</span>
              {n.advice && <span className="mt-0.5 block text-ink2">Gợi ý: {n.advice}</span>}
            </li>
          ))}
        </ul>
      )}
      <p className="mt-2 text-[11.5px] leading-[1.5] text-muted">
        Số đo cử động khuôn mặt và hướng nhìn từ khung hình camera; không kết luận cảm xúc hay mức tự tin. Ảnh đã được xoá sau khi phân tích.
      </p>
    </section>
  );
}
