const CAPABILITIES = [
  "Persona khách hàng",
  "Kịch bản tư vấn",
  "Tài liệu dự án",
  "Rubric kỹ năng",
  "Fact-check có trích dẫn",
  "Rà soát của quản lý",
];

/* clientele-1 style — pill tags scrolling marquee */
export default function CapabilityMarquee() {
  return (
    <section
      aria-label="Các thành phần trong quy trình DealMind"
      className="overflow-hidden bg-paper py-8 border-y border-line/40"
    >
      <p className="wrap text-center font-mono text-[12px] font-semibold uppercase tracking-[0.14em] text-muted mb-4">
        Một quy trình xoay quanh
      </p>
      {/* 4 bản sao, trượt -50% (= 2 bản) mỗi vòng: nửa dải luôn dài hơn màn hình nên không hở mép */}
      <div className="marquee-fade flex overflow-hidden">
        <div className="animate-logo-scroll flex min-w-max">
          {[0, 1, 2, 3].map((copy) => (
            <div key={copy} className="flex shrink-0 items-center gap-3 pr-3" aria-hidden={copy > 0 || undefined}>
              {CAPABILITIES.map((cap) => (
                <span
                  key={`${copy}-${cap}`}
                  className="inline-flex min-h-9 items-center rounded-full border border-line bg-mist px-5 text-[13px] font-medium text-ink2"
                >
                  {cap}
                </span>
              ))}
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
