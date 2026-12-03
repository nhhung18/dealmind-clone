/* testimonial-10 masonry pattern */
const TESTIMONIALS = [
  {
    stars: 5,
    title: "Giảm đáng kể lỗi tư vấn sai",
    body: "Sau 3 tuần dùng DealMind, đội sale của chúng tôi hầu như không còn gặp trường hợp tư vấn sai tiến độ thanh toán nữa. AI gắn cờ ngay trong phiên luyện.",
    name: "Nguyễn Minh Tuấn",
    role: "Trưởng nhóm bán hàng · Công ty BĐS Phú Đông",
  },
  {
    stars: 5,
    title: "Tiết kiệm 80% thời gian kèm cặp",
    body: "Trước đây tôi phải ngồi nghe recording cả buổi. Bây giờ DealMind đánh dấu đúng đoạn có vấn đề, tôi chỉ cần duyệt 15 phút là xong.",
    name: "Trần Thị Lan",
    role: "Sales Manager · An Khang Realty",
  },
  {
    stars: 5,
    title: "Sale mới tự tin hơn hẳn",
    body: "Nhân viên mới của chúng tôi luyện được 2 tuần với DealMind trước khi ra hiện trường. Tỉ lệ chuyển đổi từ buổi gặp đầu tăng rõ.",
    name: "Lê Văn Hùng",
    role: "Giám đốc kinh doanh · Vinhomes Center Park",
  },
  {
    stars: 5,
    title: "Hệ thống fact-check rất chắc",
    body: "Chúng tôi có dự án pháp lý phức tạp. DealMind đối chiếu đúng với hồ sơ chúng tôi tải lên — không bịa ra thông tin.",
    name: "Phạm Quốc Bảo",
    role: "Quản trị hệ thống · Đất Xanh Group",
  },
  {
    stars: 5,
    title: "Đồng bộ chuẩn chấm với toàn đội",
    body: "Cùng một phiên tư vấn, AI chấm xấp xỉ điểm của tôi. Điều đó có nghĩa là chúng tôi có thể mở rộng kèm cặp mà không cần thêm người.",
    name: "Nguyễn Thúy Hằng",
    role: "Training Manager · Sun Property",
  },
  {
    stars: 4,
    title: "Giao diện trực quan, dễ dùng",
    body: "Nhân viên không cần hướng dẫn nhiều. Họ tự biết phải làm gì và kết quả hiện ra ngay sau phiên luyện.",
    name: "Cao Đức Minh",
    role: "Trưởng phòng đào tạo · Novaland",
  },
];

function Stars({ count }: { count: number }) {
  return (
    <div className="flex gap-1 text-base leading-none">
      {Array.from({ length: 5 }, (_, i) => (
        <svg
          key={i}
          viewBox="0 0 16 16"
          className={`h-4 w-4 ${i < count ? "text-blue" : "text-mist2"}`}
          fill="currentColor"
          aria-hidden="true"
        >
          <path d="M8 .25a.75.75 0 01.673.418l1.882 3.815 4.21.612a.75.75 0 01.416 1.279l-3.046 2.97.719 4.192a.75.75 0 01-1.088.791L8 12.347l-3.766 1.98a.75.75 0 01-1.088-.79l.72-4.194L.873 6.374a.75.75 0 01.416-1.28l4.21-.611L7.327.668A.75.75 0 018 .25z"/>
        </svg>
      ))}
    </div>
  );
}

export default function Testimonials() {
  return (
    <section className="section">
      <div className="wrap">
        <div className="flex flex-col gap-8 md:gap-10">
          {/* heading */}
          <div className="flex flex-col items-center text-center gap-2 sm:gap-3" data-animate>
            <span className="eyebrow">Phản hồi khách hàng</span>
            <h2 className="font-display font-bold text-[clamp(1.75rem,3vw,2.5rem)] leading-[1.1] tracking-[-0.03em] text-ink max-w-[560px]">
              Những gì đội bán hàng thực sự nói
            </h2>
            <p className="max-w-[52ch] text-[16px] text-ink2">
              Phản hồi từ trưởng nhóm, quản lý đào tạo và giám đốc kinh doanh sau triển khai thực tế.
            </p>
          </div>

          {/* lưới đều chiều cao thay cho masonry để đáy các hàng thẳng nhau */}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {TESTIMONIALS.map((t, i) => (
              <div
                key={t.name}
                className="rounded-[24px] md:rounded-[28px] bg-mist overflow-hidden"
                data-animate
                data-delay={String(Math.min(i % 3 + 1, 5))}
              >
                <div className="flex flex-col h-full gap-4 p-5 md:p-6">
                  <Stars count={t.stars} />
                  <div className="flex flex-col gap-2">
                    <h6 className="font-display font-semibold text-[15px] text-ink">{t.title}</h6>
                    <p className="text-[14px] leading-[1.65] text-ink2">{t.body}</p>
                  </div>
                  <div className="mt-auto flex flex-col gap-0.5">
                    <p className="text-[14px] font-semibold text-ink">{t.name}</p>
                    <p className="text-[12px] text-muted">{t.role}</p>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
