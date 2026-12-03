/* benefit-5 pattern — big number stat cards in 2x2 mist grid */
const STATS = [
  {
    value: "80%",
    label: "Tiết kiệm thời gian kèm cặp",
    desc: "Manager không còn phải nghe lại toàn bộ recording — AI gắn cờ đúng đoạn cần duyệt.",
  },
  {
    value: "3×",
    label: "Phiên luyện mỗi tuần",
    desc: "Sale luyện được nhiều hơn vì phiên không cần lịch cố định với manager.",
  },
  {
    value: "2 tuần",
    label: "Thời gian onboard nhân viên mới",
    desc: "Trainee tự luyện với persona AI, rút ngắn thời gian cần kèm 1:1 trực tiếp.",
  },
  {
    value: "100%",
    label: "Fact-check tài liệu doanh nghiệp",
    desc: "Phát ngôn được đối chiếu ngay với hồ sơ pháp lý, bảng giá và phụ lục dự án.",
  },
];

export default function BenefitStats() {
  return (
    <section className="section">
      <div className="wrap">
        <div className="flex flex-col gap-8 md:gap-10">
          <div className="flex flex-col items-center text-center gap-2 sm:gap-3" data-animate>
            <span className="eyebrow">Kết quả đo được</span>
            <h2 className="font-display font-bold text-[clamp(1.75rem,3vw,2.5rem)] leading-[1.1] tracking-[-0.03em] text-ink max-w-[560px]">
              Những con số sau triển khai thực tế
            </h2>
          </div>

          {/* 2×2 mist grid — benefit-5 */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 md:gap-4">
            {STATS.map((stat, i) => (
              <div
                key={stat.label}
                className="rounded-[24px] md:rounded-[32px] bg-mist p-6 md:p-8 flex flex-col gap-3"
                data-animate
                data-delay={String(i + 1)}
              >
                <p className="font-display font-bold text-[clamp(2.5rem,5vw,4rem)] leading-none tracking-[-0.04em] text-blue">
                  {stat.value}
                </p>
                <div className="flex flex-col gap-1">
                  <p className="font-semibold text-[16px] text-ink">{stat.label}</p>
                  <p className="text-[14px] leading-[1.6] text-ink2">{stat.desc}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
