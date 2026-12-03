/* integration-2 pattern — pill chips in mist card */
const INTEGRATIONS = [
  { icon: "💬", name: "Zalo OA", desc: "Gửi thông báo phiên luyện qua Zalo" },
  { icon: "📊", name: "Google Sheets", desc: "Xuất báo cáo năng lực tự động" },
  { icon: "🗂️", name: "Google Drive", desc: "Đồng bộ tài liệu dự án từ Drive" },
  { icon: "📋", name: "Notion", desc: "Kết nối kho tri thức nội bộ" },
  { icon: "📧", name: "Gmail", desc: "Gửi kết quả đánh giá qua email" },
  { icon: "🔗", name: "Webhook", desc: "Tích hợp bất kỳ hệ thống qua API" },
  { icon: "🏢", name: "CRM nội bộ", desc: "Đồng bộ thông tin lead và sale" },
  { icon: "📱", name: "Slack", desc: "Alert manager khi có phiên cần duyệt" },
  { icon: "📁", name: "SharePoint", desc: "Kết nối tài liệu từ Microsoft 365" },
];

export default function Integrations() {
  return (
    <section className="section">
      <div className="wrap">
        {/* integration-2 mist card */}
        <div className="rounded-[32px] md:rounded-[40px] bg-mist p-8 md:p-12 overflow-hidden" data-animate>
          <div className="flex flex-col items-center justify-center gap-8 md:gap-10">
            <div className="flex flex-col gap-2 sm:gap-3 text-center max-w-[560px]">
              <span className="eyebrow">Tích hợp</span>
              <h2 className="font-display font-bold text-[clamp(1.75rem,3vw,2.5rem)] leading-[1.1] tracking-[-0.03em] text-ink">
                Kết nối với hệ thống bạn đang dùng
              </h2>
              <p className="text-[16px] text-ink2">
                DealMind kết nối với các công cụ phổ biến trong doanh nghiệp Việt Nam — không cần thay đổi quy trình hiện tại.
              </p>
            </div>

            {/* pill chips — integration-2 style */}
            <div className="grid w-full max-w-[900px] gap-2 sm:grid-cols-2 lg:grid-cols-3">
              {INTEGRATIONS.map((item, i) => (
                <div
                  key={item.name}
                  className="group bg-paper rounded-full py-3 px-5 flex items-center gap-3 hover:shadow-[0_4px_16px_rgba(0,99,151,0.12)] hover:-translate-y-0.5 transition-all duration-300 cursor-default"
                  data-animate
                  data-delay={String(Math.min(i + 1, 5))}
                >
                  <span className="text-2xl leading-none">{item.icon}</span>
                  <div>
                    <p className="font-semibold text-[14px] text-ink leading-none mb-0.5">{item.name}</p>
                    <p className="text-[12px] text-muted leading-snug">{item.desc}</p>
                  </div>
                </div>
              ))}
            </div>

            <a
              href="/login"
              className="inline-flex items-center rounded-full bg-blue px-8 py-3.5 text-[14px] font-semibold text-white no-underline transition-all hover:bg-blue-hi active:scale-[0.98]"
            >
              Xem tất cả tích hợp
            </a>
          </div>
        </div>
      </div>
    </section>
  );
}
