const STEPS = [
  {
    n: "01",
    title: "Nạp tài liệu sản phẩm",
    body: "Tích hợp bảng hàng, chính sách chiết khấu, tiến độ thanh toán và hồ sơ pháp lý dự án làm cơ sở tri thức chuẩn để AI tiến hành đối chiếu và kiểm chứng thông tin.",
    owner: "Quản trị nội dung",
    time: "1–2 ngày / dự án",
  },
  {
    n: "02",
    title: "Chốt khung đánh giá 4 trục",
    body: "Cùng chuyên gia đào tạo và Quản lý xuất sắc định nghĩa tiêu chuẩn chấm điểm chi tiết cho Khai thác nhu cầu, Xử lý phản đối, Chốt deal và Thái độ tư vấn.",
    owner: "Quản lý kinh doanh",
    time: "01 buổi làm việc",
  },
  {
    n: "03",
    title: "Hiệu chỉnh cùng Quản lý",
    body: "Thực hiện chấm điểm song song 30–50 phiên thực tế giữa AI và Quản lý. Tinh chỉnh trọng số cho đến khi điểm AI đạt độ tương quan nhất quán với đánh giá nội bộ.",
    owner: "Quản lý & DealMind",
    time: "1–2 tuần",
  },
  {
    n: "04",
    title: "Chuẩn hóa quy trình chứng nhận",
    body: "Gắn kết chứng nhận năng lực dự án vào điều kiện bàn giao Hot Lead. Nhân viên đạt chuẩn qua các bài luyện DealMind mới chính thức tiếp cận khách hàng thật.",
    owner: "Ban Giám đốc",
    time: "Quyết định chính sách",
  },
];

export default function Rollout() {
  return (
    <section className="section">
      <div className="wrap">
        <div className="grid gap-3 md:grid-cols-2">
          {STEPS.map((s, i) => (
            <div
              key={s.n}
              className="flex flex-col rounded-[24px] md:rounded-[28px] bg-mist p-6"
              data-animate
              data-delay={String(i + 1)}
            >
              <div className="mb-1.5 flex flex-wrap items-baseline gap-2.5">
                <span className="font-mono text-xs font-bold tabular-nums text-blue">
                  {s.n}
                </span>
                <h3 className="font-display text-[18px] font-bold">{s.title}</h3>
              </div>
              <p className="mb-4 flex-1 text-sm leading-[1.6] text-ink2">
                {s.body}
              </p>
              <div className="flex flex-wrap gap-2">
                <span className="rounded-full border border-line bg-paper px-3 py-1 font-mono text-[12px] text-muted">
                  Ai làm: {s.owner}
                </span>
                <span className="rounded-full border border-line bg-paper px-3 py-1 font-mono text-[12px] text-muted">
                  {s.time}
                </span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
