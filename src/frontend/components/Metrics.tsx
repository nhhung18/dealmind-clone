const METRICS = [
  {
    name: "Độ tương quan điểm số AI và Quản lý",
    how: "Đánh giá độc lập 30–50 phiên thực tế",
    goal: "κ ≥ 0.85",
    soft: false,
  },
  {
    name: "Độ chính xác của trích dẫn bằng chứng",
    how: "Kiểm tra mức độ chính xác của ngữ cảnh được trích",
    goal: "≥ 95%",
    soft: false,
  },
  {
    name: "Độ chính xác khi phát hiện thông tin sai",
    how: "Đo lường trên bộ kịch bản bẫy thông tin dự án",
    goal: "≥ 90%",
    soft: false,
  },
  {
    name: "Độ trễ phản hồi của Voice AI Role-play",
    how: "Tính tại bách phân vị 95% nhằm đảm bảo mạch thoại",
    goal: "≤ 1.5s",
    soft: false,
  },
  {
    name: "Tỷ lệ giảm thiểu lỗi tư vấn thông tin",
    how: "Theo dõi xu hướng cải thiện theo tuần của từng đội nhóm",
    goal: "Giảm rõ rệt",
    soft: true,
  },
  {
    name: "Thời gian Quản lý dành cho việc kèm cặp",
    how: "So sánh với phương pháp kèm 1-1 truyền thống",
    goal: "Giảm 80%",
    soft: true,
  },
];

/* SaasAble slab background — kept, tokens updated */
export default function Metrics() {
  return (
    <section className="relative overflow-hidden bg-slab py-16 md:py-20 text-slab-ink">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 bg-[radial-gradient(90%_120%_at_12%_0%,var(--dm-slab2),transparent_62%)]"
      />
      <div className="wrap relative">
        {/* heading area with pill badge */}
        <div className="mb-10 max-w-[70ch]">
          <div className="mb-4 inline-flex items-center gap-2">
            <span className="rounded-full border border-slab-line px-4 py-1.5 text-[12px] font-semibold text-slab-blue">
              Cam kết đo lường
            </span>
          </div>
          <h2 className="mb-4 font-display font-bold text-[clamp(27px,4vw,40px)] leading-[1.1] tracking-[-0.035em] text-slab-ink">
            Không tin vào lời hứa, tin vào số đo.
          </h2>
          <p className="max-w-[62ch] text-[17px] leading-[1.6] text-slab-muted">
            Đây là những chỉ số chúng tôi đo trong quá trình triển khai và công bố lại cho doanh nghiệp, kể cả khi con số chưa đẹp.
          </p>
        </div>

        {/* metrics table in mist-on-slab rounded card */}
        <div className="overflow-hidden rounded-[24px] md:rounded-[32px] border border-slab-line">
          {METRICS.map((m, i) => (
            <div
              key={m.name}
              className={`grid items-center gap-4 px-6 py-5 md:grid-cols-[minmax(0,1.6fr)_minmax(0,1.5fr)_auto] ${
                i < METRICS.length - 1 ? "border-b border-slab-line" : ""
              } ${i % 2 === 0 ? "bg-white/[0.017]" : ""}`}
            >
              <span className="text-[14px] leading-[1.4] font-semibold text-slab-ink">
                {m.name}
              </span>
              <span className="font-mono text-[13px] leading-[1.5] text-slab-muted">
                {m.how}
              </span>
              <span
                className={
                  m.soft
                    ? "font-mono text-[14px] font-medium tracking-[0.06em] text-slab-muted md:text-right"
                    : "font-display text-[20px] font-extrabold tracking-[-0.02em] whitespace-nowrap tabular-nums text-slab-blue md:text-right"
                }
              >
                {m.goal}
              </span>
            </div>
          ))}
        </div>

        <p className="mt-6 max-w-[72ch] text-[14px] leading-[1.6] text-slab-muted">
          <b className="font-semibold text-slab-ink">Và điều chúng tôi không hứa:</b> điểm luyện tập cao chưa đồng nghĩa doanh số cao. Mối liên hệ đó cần vài tháng dữ liệu bán hàng thật của chính doanh nghiệp bạn, nên chúng tôi đo cùng bạn thay vì đưa ra một con số nghe cho đẹp.
        </p>
      </div>
    </section>
  );
}
