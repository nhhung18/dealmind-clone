import type { Metadata } from "next";
import Link from "next/link";
import PageHeader from "@/components/PageHeader";
import { CONTACT_HREF } from "@/lib/site";

export const metadata: Metadata = {
  title: "Bảng giá — DealMind",
  description: "Bốn gói theo quy mô đội sale: số tài khoản, số phiên luyện và phút gọi thoại mỗi tháng.",
};

/* pricing-9 pattern. Giá và hạn mức lấy theo catalog gói hiện tại (service_plans, VND/tháng);
   sửa catalog thì cập nhật cả trang này. */
const COMMON = [
  "Luyện chat với khách AI theo kịch bản dự án",
  "Chấm điểm theo khung đánh giá, kèm bằng chứng từng lượt",
  "Fact-check theo tài liệu dự án đã tải lên",
];

const PLANS = [
  {
    name: "Gói Trải Nghiệm",
    badge: null,
    price: "0 ₫",
    period: "miễn phí",
    desc: "Cho đội nhỏ muốn thử luyện tập với khách AI trước khi quyết định triển khai.",
    features: ["3 tài khoản", "30 phiên luyện mỗi tháng", "Lưu trữ tài liệu 20 MB", ...COMMON],
    missing: ["Luyện gọi thoại"],
    highlight: false,
  },
  {
    name: "Gói Tiêu Chuẩn",
    badge: "Đề xuất",
    price: "3.390.000 ₫",
    period: "mỗi tháng",
    desc: "Cho một đội sale cần luyện đều đặn và theo dõi năng lực từng người.",
    features: ["15 tài khoản", "250 phiên luyện mỗi tháng", "600 phút luyện gọi thoại", "Lưu trữ tài liệu 500 MB", ...COMMON],
    missing: [],
    highlight: true,
  },
  {
    name: "Gói Doanh Nghiệp",
    badge: null,
    price: "10.190.000 ₫",
    period: "mỗi tháng",
    desc: "Cho doanh nghiệp nhiều nhóm sale, nhiều dự án cùng mở bán.",
    features: ["45 tài khoản", "800 phiên luyện mỗi tháng", "3.000 phút luyện gọi thoại", "Lưu trữ tài liệu 3 GB", ...COMMON],
    missing: [],
    highlight: false,
  },
  {
    name: "Gói Quy Mô Lớn",
    badge: null,
    price: "29.490.000 ₫",
    period: "mỗi tháng",
    desc: "Cho hệ thống phân phối lớn cần đào tạo hàng trăm sale cùng lúc.",
    features: ["110 tài khoản", "2.500 phiên luyện mỗi tháng", "5.000 phút luyện gọi thoại", "Lưu trữ tài liệu 10 GB", ...COMMON],
    missing: [],
    highlight: false,
  },
];

const CHECK_ICON = (
  <svg viewBox="0 0 16 16" className="h-4 w-4 text-blue shrink-0 mt-0.5" fill="currentColor" aria-hidden="true">
    <path d="M13.78 4.22a.75.75 0 010 1.06l-7.25 7.25a.75.75 0 01-1.06 0L2.22 9.28a.75.75 0 011.06-1.06L6 10.94l6.72-6.72a.75.75 0 011.06 0z"/>
  </svg>
);

const X_ICON = (
  <svg viewBox="0 0 16 16" className="h-4 w-4 text-muted shrink-0 mt-0.5" fill="currentColor" aria-hidden="true">
    <path d="M3.72 3.72a.75.75 0 011.06 0L8 6.94l3.22-3.22a.75.75 0 111.06 1.06L9.06 8l3.22 3.22a.75.75 0 11-1.06 1.06L8 9.06l-3.22 3.22a.75.75 0 01-1.06-1.06L6.94 8 3.72 4.78a.75.75 0 010-1.06z"/>
  </svg>
);

export default function GiaCaPage() {
  return (
    <>
      <PageHeader
        href="/gia-ca"
        title="Giá theo nhu cầu thực tế"
        lede="Gói nào cũng có khách AI, chấm điểm kèm bằng chứng và fact-check theo tài liệu của bạn. Khác nhau ở số tài khoản, số phiên và phút gọi thoại mỗi tháng."
      />

      <section className="section">
        <div className="wrap">
          {/* pricing-9: 3-column card grid in mist */}
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            {PLANS.map((plan, i) => (
              <div
                key={plan.name}
                className={`relative flex flex-col rounded-[28px] md:rounded-[32px] overflow-hidden ${
                  plan.highlight
                    ? "bg-blue text-white shadow-[0_8px_32px_rgba(0,99,151,0.25)]"
                    : "bg-mist"
                }`}
                data-animate
                data-delay={String(i + 1)}
              >
                {plan.badge && (
                  <div className="px-6 pt-5">
                    <span className="inline-flex items-center rounded-full bg-white/20 px-3 py-1 text-[12px] font-semibold text-white">
                      {plan.badge}
                    </span>
                  </div>
                )}

                <div className="flex flex-col flex-1 gap-5 p-6 md:p-7">
                  <div className="flex flex-col gap-1">
                    <h3 className={`font-display text-xl font-bold ${plan.highlight ? "text-white" : "text-ink"}`}>
                      {plan.name}
                    </h3>
                    <p className={`text-[13px] leading-[1.6] ${plan.highlight ? "text-white/80" : "text-ink2"}`}>
                      {plan.desc}
                    </p>
                  </div>

                  <div className="flex flex-col gap-0.5">
                    <p className={`font-display text-[clamp(1.5rem,2.5vw,2rem)] font-bold leading-none tracking-tight ${plan.highlight ? "text-white" : "text-ink"}`}>
                      {plan.price}
                    </p>
                    {plan.period && (
                      <p className={`text-[13px] ${plan.highlight ? "text-white/60" : "text-muted"}`}>{plan.period}</p>
                    )}
                  </div>

                  <Link
                    href={CONTACT_HREF || "/login"}
                    className={`inline-flex items-center justify-center rounded-full py-3 text-[14px] font-semibold transition-all no-underline ${
                      plan.highlight
                        ? "bg-white text-blue hover:bg-white/90"
                        : "bg-blue text-white hover:bg-blue-hi"
                    }`}
                  >
                    {CONTACT_HREF ? "Đặt lịch tư vấn" : "Đăng nhập dùng thử"}
                  </Link>

                  <div className="flex flex-col gap-2.5">
                    {plan.features.map((f) => (
                      <div key={f} className="flex items-start gap-2.5">
                        <span className={plan.highlight ? "[&>svg]:text-white" : ""}>{CHECK_ICON}</span>
                        <span className={`text-[14px] leading-[1.5] ${plan.highlight ? "text-white/90" : "text-ink2"}`}>{f}</span>
                      </div>
                    ))}
                    {plan.missing.map((f) => (
                      <div key={f} className="flex items-start gap-2.5 opacity-40">
                        {X_ICON}
                        <span className={`text-[14px] leading-[1.5] ${plan.highlight ? "text-white/60" : "text-ink2"}`}>{f}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            ))}
          </div>

          {/* FAQ strip */}
          <div className="mt-12 rounded-[24px] bg-mist p-8 md:p-10" data-animate>
            <div className="flex flex-col items-center text-center gap-3 max-w-[600px] mx-auto">
              <h3 className="font-display font-bold text-xl text-ink">Vẫn còn thắc mắc?</h3>
              <p className="text-[15px] text-ink2">
                Cần hạn mức riêng hoặc thêm phút gọi thoại tạm thời? Đội ngũ DealMind tư vấn gói phù hợp với quy mô của bạn — miễn phí.
              </p>
              <Link
                href={CONTACT_HREF || "/login"}
                className="inline-flex items-center rounded-full bg-blue px-8 py-3 text-[14px] font-semibold text-white no-underline transition-all hover:bg-blue-hi"
              >
                {CONTACT_HREF ? "Đặt lịch tư vấn miễn phí" : "Đăng nhập dùng thử"}
              </Link>
            </div>
          </div>
        </div>
      </section>
    </>
  );
}
