"use client";

import { useState } from "react";

const FAQS = [
  {
    question: "DealMind được thiết kế cho ai?",
    answer:
      "DealMind được thiết kế dạng Multi-tenant cho mọi loại doanh nghiệp (B2B, bán lẻ, dịch vụ, tài chính, công nghệ, bất động sản...): nhân viên cần luyện tư vấn theo sản phẩm/dịch vụ của công ty, trưởng nhóm cần theo dõi năng lực và quản trị cần chuẩn hóa kiến thức bán hàng.",
  },
  {
    question: "Fact-check dựa trên nguồn nào?",
    answer:
      "Kết luận được đối chiếu với các đoạn tài liệu sản phẩm hoặc dự án do doanh nghiệp tải lên. Khi có bằng chứng, kết quả dẫn lại đúng nội dung nguồn thay vì chỉ đưa ra nhận xét chung.",
  },
  {
    question: "Điểm AI đã là kết quả đánh giá chính thức chưa?",
    answer:
      "Chưa. Pipeline kết thúc phiên, chấm rubric và quản lý duyệt end-to-end vẫn đang được phát triển; bản demo hiện tại không nên được dùng làm căn cứ đánh giá nhân sự.",
  },
  {
    question: "Phòng luyện giọng nói đã sẵn sàng chưa?",
    answer:
      "Đã có tích hợp thử nghiệm nhận dạng và tổng hợp giọng nói khi dịch vụ được cấu hình, nhưng phiên gọi chưa được lưu trữ và trải nghiệm voice chưa được xác nhận đầy đủ trên trình duyệt.",
  },
];

export default function FAQSection() {
  const [openIndex, setOpenIndex] = useState<number | null>(null);

  function toggle(index: number) {
    setOpenIndex((prev) => (prev === index ? null : index));
  }

  return (
    /* faq-6 pattern — card accordion, heading + CTA row */
    <section className="section">
      <div className="wrap">
        {/* heading row + CTA — faq-6 */}
        <div className="flex flex-col sm:flex-row items-start sm:items-end justify-between gap-6 mb-8">
          <div className="flex flex-col gap-2 sm:gap-3 max-w-[600px]">
            <h2 className="font-display font-bold text-[clamp(1.75rem,3vw,2.5rem)] leading-[1.1] tracking-[-0.03em] text-ink">
              Câu hỏi thường gặp
            </h2>
            <p className="text-[16px] text-ink2">Giải đáp các thắc mắc phổ biến về DealMind.</p>
          </div>
          <a
            href="/login"
            className="shrink-0 inline-flex items-center rounded-full bg-blue px-7 py-3 text-[14px] font-semibold text-white no-underline transition-all hover:bg-blue-hi active:scale-[0.98]"
          >
            Liên hệ chúng tôi
          </a>
        </div>

        {/* accordion cards — faq-6 style */}
        <div className="flex flex-col gap-3">
          {FAQS.map((item, index) => {
            const open = openIndex === index;
            return (
              <div
                key={item.question}
                className="rounded-2xl md:rounded-3xl bg-mist overflow-hidden"
              >
                <button
                  type="button"
                  onClick={() => toggle(index)}
                  className="group flex w-full flex-row items-center gap-3 px-5 md:px-6 py-4 md:py-5 text-left"
                  aria-expanded={open}
                >
                  <div className="grow">
                    <h4 className={`text-[16px] md:text-[17px] font-semibold transition-colors duration-150 ${open ? "text-blue" : "text-ink group-hover:text-blue"}`}>
                      {item.question}
                    </h4>
                  </div>
                  <div className="shrink-0 leading-none">
                    {open ? (
                      <svg viewBox="0 0 24 24" className="h-5 w-5 text-blue" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                        <path d="M5 12h14" strokeLinecap="round"/>
                      </svg>
                    ) : (
                      <svg viewBox="0 0 24 24" className={`h-5 w-5 transition-colors duration-150 ${open ? "text-blue" : "text-ink group-hover:text-blue"}`} fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                        <path d="M12 5v14M5 12h14" strokeLinecap="round"/>
                      </svg>
                    )}
                  </div>
                </button>
                <div
                  className={`grid transition-[grid-template-rows] duration-300 ease-in-out ${
                    open ? "grid-rows-[1fr]" : "grid-rows-[0fr]"
                  }`}
                >
                  <div className="overflow-hidden">
                    <p className="px-5 md:px-6 pb-5 md:pb-6 text-[15px] leading-[1.65] text-ink2">
                      {item.answer}
                    </p>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
