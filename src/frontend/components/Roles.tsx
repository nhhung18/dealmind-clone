import Image from "next/image";

const ROLES = [
  {
    tag: "Người học · Trainee",
    name: "Sale Tập Sự O2O",
    image: "/images/hero_sales_coaching.jpg",
    persona: "Nhân viên mới cần môi trường rèn luyện thực chiến an toàn, không lo ngại sai sót trước mặt khách hàng.",
    badge: "Luyện tập 24/7",
    items: [
      { key: "Role-play đa dạng", text: "Thực hành với Persona AI (Khách đầu tư, Khách ở, Khách khó tính)" },
      { key: "Kênh linh hoạt", text: "Tương tác qua Chat tin nhắn hoặc cuộc gọi Voice Call trực tiếp" },
      { key: "Nhận diện điểm gãy", text: "Xác định chính xác thời điểm làm mất cảm tình của khách" },
      { key: "Gợi ý sửa câu", text: "Viết lại câu chưa chuẩn kèm trích dẫn tài liệu pháp lý" },
      { key: "Phản hồi 2 chiều", text: "Gửi khiếu nại nếu điểm số chưa phản ánh đúng ngữ cảnh" },
    ],
  },
  {
    tag: "Người kèm · Leader",
    name: "Trưởng Nhóm Bán Hàng",
    image: "/images/sales_lead_coach.jpg",
    persona: "Quản lý chịu trách nhiệm KPI doanh số toàn đội, cần theo sát và nâng cao năng lực cho từng nhân viên.",
    badge: "Tiết kiệm 80% thời gian",
    items: [
      { key: "Tối ưu thời gian", text: "Chỉ duyệt 10–15 phiên/tuần có cảnh báo sai lệch thông tin" },
      { key: "Hiệu chỉnh tri thức", text: "Sửa điểm kèm lý do chuyên môn để AI học thêm quy chuẩn đội" },
      { key: "Bản đồ 4 trục", text: "Theo dõi Khai thác nhu cầu, Phản đối, Chốt deal và Thái độ" },
      { key: "Lộ trình cá nhân", text: "Giao bài luyện bám sát điểm yếu và đo lường mức tiến bộ" },
      { key: "Cấp chứng nhận", text: "Xác nhận sale đủ năng lực trước khi bàn giao Hot Lead dự án" },
    ],
  },
  {
    tag: "Quản trị tri thức · Admin",
    name: "Quản Trị Viên Hệ Thống",
    image: "/images/investor_persona.jpg",
    persona: "Chuyên gia đào tạo giữ cho kho tri thức sản phẩm, bảng giá và kịch bản luôn chính xác 100%.",
    badge: "Chuẩn hóa 100% Data",
    items: [
      { key: "Nạp tài liệu dự án", text: "Đưa bảng hàng, chính sách chiết khấu và hồ sơ pháp lý vào AI" },
      { key: "Cấu hình Persona", text: "Thiết lập kịch bản và tùy chỉnh mức độ khó tính của AI" },
      { key: "Chuẩn hóa trọng số", text: "Điều chỉnh tiêu chí chấm theo phân khúc Căn hộ, Biệt thự, Shophouse" },
      { key: "Bảo mật thông tin", text: "Tự động làm sạch & ẩn danh dữ liệu trước khi đưa vào đào tạo" },
      { key: "Báo cáo tổng quan", text: "Theo dõi mức độ sử dụng và hiệu quả cải thiện năng lực toàn sàn" },
    ],
  },
];

/* feature-21 bento card + saasable rounded card style */
export default function Roles() {
  return (
    <section className="section">
      <div className="wrap">
        <div className="flex flex-col gap-8 md:gap-10">
          <div className="flex flex-col gap-2 sm:gap-3" data-animate>
            {/* pill badge — saasable */}
            <div className="inline-flex items-center gap-2">
              <span className="rounded-full border border-blue/20 bg-blue-soft px-4 py-1 text-[12px] font-semibold tracking-wider uppercase text-blue">
                Phân quyền &amp; Vai trò người dùng
              </span>
            </div>
            <h2 className="mb-2 font-display font-bold text-[clamp(22px,3.5vw,36px)] text-ink tracking-tight max-w-[560px]">
              Một nền tảng toàn diện, ba cách dùng chuyên biệt.
            </h2>
            <p className="max-w-[60ch] text-[16px] text-ink2 leading-relaxed">
              Người học cần môi trường rèn luyện an toàn, Trưởng nhóm cần tối ưu thời gian đào tạo, Quản trị viên cần đảm bảo dữ liệu luôn chính xác. DealMind đáp ứng trọn vẹn nhu cầu cả ba.
            </p>
          </div>

          <div className="grid gap-3 min-[960px]:grid-cols-3">
            {ROLES.map((r) => (
              <article
                key={r.name}
                className="group rounded-[28px] md:rounded-[32px] bg-mist overflow-hidden flex flex-col transition-all duration-300 hover:-translate-y-0.5 hover:shadow-[0_8px_32px_rgba(0,99,151,0.12)]"
              >
                {/* image header */}
                <div className="relative h-44 w-full overflow-hidden">
                  <Image
                    src={r.image}
                    alt={r.name}
                    fill
                    sizes="(min-width: 960px) 33vw, 100vw"
                    className="object-cover object-top transition-transform duration-500 group-hover:scale-105"
                  />
                  <div className="absolute inset-0 bg-gradient-to-t from-mist via-mist/40 to-transparent" />
                  <span className="absolute top-3 right-3 rounded-full bg-paper/90 backdrop-blur-md border border-line/60 px-3 py-1 font-mono text-[12px] font-semibold text-ink shadow-sm">
                    {r.badge}
                  </span>
                  <div className="absolute bottom-3 left-4 right-4">
                    <span className="mb-0.5 block font-mono text-[12px] font-semibold tracking-wider uppercase text-blue">
                      {r.tag}
                    </span>
                    <h3 className="font-display text-[18px] font-bold text-ink leading-snug">
                      {r.name}
                    </h3>
                  </div>
                </div>

                {/* persona description */}
                <div className="px-5 py-3 border-b border-line/40 bg-paper/30">
                  <p className="text-[13px] leading-relaxed text-muted">{r.persona}</p>
                </div>

                {/* feature bullets */}
                <ul className="flex list-none flex-col gap-2.5 p-5">
                  {r.items.map((it) => (
                    <li key={it.key} className="flex items-start gap-2.5">
                      <div className="mt-1.5 h-4 w-4 shrink-0 flex items-center justify-center rounded-full bg-blue-soft">
                        <span aria-hidden="true" className="h-1.5 w-1.5 rounded-full bg-blue block" />
                      </div>
                      <p className="text-[13px] leading-relaxed text-ink2">
                        <strong className="font-semibold text-ink">{it.key}:</strong> {it.text}
                      </p>
                    </li>
                  ))}
                </ul>
              </article>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
