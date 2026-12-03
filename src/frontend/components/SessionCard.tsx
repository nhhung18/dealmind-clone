/**
 * Trái tim của landing page: khoảnh khắc hệ thống bắt lỗi nói sai.
 * Sale nói "khoảng 6 tháng nữa là có sổ" — hệ thống đối chiếu
 * tài liệu dự án và gắn cờ ngay trong phiên.
 */

const SCORES = [
  { value: 72, label: "Khai thác\nnhu cầu", tone: "mid" },
  { value: 58, label: "Xử lý\nphản đối", tone: "low" },
  { value: 44, label: "Chốt /\nnext step", tone: "low" },
  { value: 80, label: "Thái độ\ntư vấn", tone: "hi" },
] as const;

const TONE: Record<string, string> = {
  low: "text-flag",
  mid: "text-ink",
  hi: "text-ok",
};

export default function SessionCard() {
  return (
    <div className="rounded-xl overflow-hidden border border-line bg-paper shadow-md">
      {/* Header bar styled like an active app cockpit */}
      <div className="flex flex-wrap items-center justify-between border-b border-line-soft bg-mist/80 px-4 py-2.5 backdrop-blur-sm">
        <div className="flex items-center gap-2">
          <span className="relative flex h-2 w-2">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-flag opacity-75" />
            <span className="relative inline-flex rounded-full h-2 w-2 bg-flag" />
          </span>
          <span className="font-mono text-[14px] font-bold tracking-wider uppercase text-flag">
            Live AI Simulation
          </span>
        </div>
        <div className="flex items-center gap-2">
          <span className="font-mono text-[14px] text-muted">07:12 / 15:00</span>
          <span className="inline-block h-1.5 w-1.5 rounded-full bg-ok" />
        </div>
      </div>

      {/* Context metadata tags */}
      <div className="flex flex-wrap items-center justify-between gap-2 px-4 pt-3 pb-2 bg-paper border-b border-line-soft/60">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="inline-flex items-center gap-1 rounded-md border border-blue/20 bg-blue-soft px-2.5 py-0.5 font-mono text-[13px] font-semibold text-blue">
            <span className="h-1.5 w-1.5 rounded-full bg-blue" />
            Sunrise Residence
          </span>
          <span className="rounded-md border border-line bg-mist px-2.5 py-0.5 text-[14px] font-medium text-muted">
            Khách đầu tư khó tính
          </span>
        </div>
        <span className="font-mono text-[14px] text-muted bg-mist px-2 py-0.5 rounded border border-line-soft">
          🎙️ Voice Call
        </span>
      </div>

      {/* Live Transcript area */}
      <div className="flex flex-col gap-3.5 p-4 bg-paper">
        {/* Customer bubble */}
        <div className="flex items-start gap-2.5">
          <div className="grid h-7 w-7 shrink-0 place-items-center rounded-full bg-slate-200 font-mono text-[14px] font-bold text-slate-700">
            AI
          </div>
          <div className="flex-1 rounded-xl rounded-tl-none bg-mist p-3 text-[14px] leading-relaxed text-ink">
            <span className="mb-1 block font-mono text-[11.5px] font-bold tracking-wider uppercase text-muted">
              Khách hàng AI Persona
            </span>
            "Tôi hỏi thật, bao giờ thì ra sổ hồng? Tiền tôi đổ vào đây không ít, tôi cần biết chắc chứ không nghe chung chung được."
          </div>
        </div>

        {/* Sale Trainee bubble with flagged statement */}
        <div className="flex items-start gap-2.5">
          <div className="grid h-7 w-7 shrink-0 place-items-center rounded-full bg-slab text-white font-mono text-[14px] font-bold">
            SALE
          </div>
          <div className="flex-1">
            <span className="mb-1 block font-mono text-[11.5px] font-bold tracking-wider uppercase text-muted">
              Minh · Sale Tập Sự
            </span>
            
            {/* Flagged statement highlight */}
            <div className="rounded-xl rounded-tl-none border-l-4 border-flag bg-flag-soft/60 p-3 text-[14px] leading-relaxed text-ink">
              <span className="font-semibold text-flag">"Dạ khoảng 6 tháng nữa là có sổ anh nhé, anh cứ yên tâm ạ."</span>
            </div>

            {/* Fact-check Alert Box */}
            <div className="mt-2.5 rounded-lg border border-flag-edge bg-flag-soft/80 p-3 shadow-xs">
              <div className="mb-1.5 flex items-center justify-between">
                <div className="flex items-center gap-1.5 font-mono text-[14px] font-bold uppercase text-flag">
                  <span className="grid h-4 w-4 place-items-center rounded bg-flag text-[14px] text-white">!</span>
                  Cảnh báo sai thông tin dự án
                </div>
                <span className="font-mono text-[14px] font-bold text-flag/80 uppercase">Mức độ: Cao</span>
              </div>
              
              <p className="text-[14px] leading-relaxed text-ink2">
                Tài liệu quy định: <strong className="text-ink">"Dự kiến Q4/2027, chưa cam kết thời điểm cụ thể"</strong>. Phát ngôn trên vi phạm cam kết pháp lý vượt thẩm quyền, rủi ro phát sinh tranh chấp.
              </p>
              
              <div className="mt-2 flex items-center gap-1.5 border-t border-dashed border-flag-edge/80 pt-2 font-mono text-[14px] font-semibold text-muted">
                <span>📄 Căn cứ:</span>
                <span className="text-ink underline decoration-dotted">bang-hang-sunrise-q3.pdf</span>
                <span>(Trang 14 · Mục Tiến độ)</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* 4-Axis Scorebar */}
      <div className="grid grid-cols-4 border-t border-line bg-mist/60 p-2 gap-1 text-center">
        {SCORES.map((s) => (
          <div key={s.label} className="rounded-md bg-paper p-1.5 border border-line-soft">
            <span className={`block font-display text-base font-black tabular-nums ${TONE[s.tone]}`}>
              {s.value}
            </span>
            <span className="block font-mono text-[11.5px] font-semibold text-muted leading-tight whitespace-pre-line">
              {s.label}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
