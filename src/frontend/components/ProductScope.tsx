const ROADMAP = [
  {
    title: "Luyện bằng giọng nói",
    why: "Hoạt động bán hàng và tư vấn diễn ra nhiều qua điện thoại hoặc gặp mặt, nên đây là hướng phát triển gần nhất. Bản hiện tại làm hội thoại chữ để chốt cho chắc khung đánh giá trước, rồi ghép giọng nói lên trên.",
  },
  {
    title: "Phân tích ngôn ngữ cơ thể",
    why: "Mở camera trong phiên luyện để đo ánh mắt, nụ cười và khả năng giữ bình tĩnh khi khách dồn dập — những thứ quyết định kết quả gặp mặt trực tiếp.",
  },
  {
    title: "Tích hợp Zalo OA và CRM",
    why: "Đồng bộ lead và lịch sử tư vấn hai chiều, để phiên luyện bám sát đúng nhóm khách hàng mà sale đang theo.",
  },
  {
    title: "Khách hàng nhớ phiên trước",
    why: "Persona nhận ra sale đã gặp mình lần trước và tiếp tục câu chuyện cũ, mô phỏng đúng một thương vụ kéo dài nhiều lần chạm.",
  },
];

export default function ProductScope() {
  return (
    <section className="section bg-mist border-y border-line/40">
      <div className="wrap">
        <div className="mb-8 max-w-[62ch]">
          <span className="eyebrow">Sắp có</span>
          <h2 className="mb-3 font-display text-[clamp(24px,3.4vw,33px)] font-extrabold">
            Đang trên lộ trình phát triển.
          </h2>
          <p className="text-[14px] leading-[1.6] text-ink2">
            Những phần đã nằm trong kế hoạch nhưng chưa có ở bản hiện tại. Chúng tôi nói
            rõ để doanh nghiệp biết mình đang mua gì hôm nay và sẽ có thêm gì.
          </p>
        </div>

        <ul className="grid list-none gap-2.5 md:grid-cols-2">
          {ROADMAP.map((r) => (
            <li key={r.title} className="rounded-[20px] md:rounded-[24px] bg-paper flex flex-col gap-2 p-6 hover:-translate-y-0.5 transition-all duration-300 hover:shadow-[0_4px_16px_rgba(0,99,151,0.08)]">
              <h3 className="flex items-start gap-2 text-[14px] leading-[1.35] font-bold">
                <span aria-hidden="true" className="mt-px shrink-0 font-mono text-[14px] text-blue">
                  →
                </span>
                {r.title}
              </h3>
              <p className="text-[14px] leading-[1.55] text-muted">{r.why}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
