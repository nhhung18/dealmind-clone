/* SaasAble tone — benefit-5 style: centered quote with wave accent */
export default function PullQuote() {
  return (
    <section className="section">
      <div className="wrap">
        <div className="flex flex-col items-center text-center gap-4 max-w-[700px] mx-auto">
          {/* wave decoration */}
          <div className="text-blue">
            <svg viewBox="0 0 122 18" className="w-[80px] md:w-[100px] h-auto" fill="none" aria-hidden="true">
              <path d="M2 9c10-7 20 7 30 0s20-7 30 0 20 7 30 0 20-7 28 0" stroke="currentColor" strokeWidth="3" strokeLinecap="round"/>
            </svg>
          </div>

          <blockquote className="m-0 p-0">
            <p className="font-display font-bold text-[clamp(20px,3vw,28px)] leading-[1.32] tracking-[-0.02em] text-ink">
              Trượt 20 lần ở đây còn hơn trượt một lần với khách thật — và không ai trong nhóm biết bạn đã trượt.
            </p>
            <cite className="mt-4 block font-mono text-[13px] tracking-[0.06em] uppercase text-muted not-italic">
              Thông điệp dành cho sale · cách luyện hiện tại thất bại vì sĩ diện, không vì thiếu công cụ
            </cite>
          </blockquote>
        </div>
      </div>
    </section>
  );
}
