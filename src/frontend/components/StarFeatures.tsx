import type { ReactNode } from "react";

type Feature = {
  tag: string;
  title: string;
  body: string;
  why: string;
  icon: ReactNode;
};

const FEATURES: Feature[] = [
  {
    tag: "Bằng chứng",
    title: "Chấm điểm kèm bằng chứng",
    body: "Không nhận xét chung chung. DealMind trích dẫn chính xác câu nói của sale, phân tích tác động đến tâm lý khách hàng và gợi ý cách diễn đạt tối ưu.",
    why: "Sale biết chính xác điểm cần sửa; Quản lý nắm rõ căn cứ đánh giá.",
    icon: (
      <>
        <path d="M4 5h16M4 10h10M4 15h7" />
        <path d="M14 17l2.5 2.5L21 15" />
      </>
    ),
  },
  {
    tag: "An toàn",
    title: "Cảnh báo rủi ro thông tin",
    body: "Đối chiếu từng câu phát ngôn với bảng hàng, tiến độ thanh toán và hồ sơ pháp lý. Cảnh báo ngay khi sale đưa thông tin chưa chuẩn xác.",
    why: "Triệt tiêu nguy cơ hoàn cọc và tranh chấp từ các cam kết sai lệch.",
    icon: (
      <>
        <path d="M12 3l7 3v6c0 4.2-2.9 7.6-7 9-4.1-1.4-7-4.8-7-9V6l7-3z" />
        <path d="M9 12l2 2 4-4" />
      </>
    ),
  },
  {
    tag: "Tin cậy",
    title: "Hiệu chỉnh theo chuẩn Quản lý",
    body: "Hệ thống chấm song song với Quản lý trong giai đoạn đầu, liên tục hiệu chỉnh mô hình đến khi khớp hoàn toàn với tiêu chuẩn nội bộ.",
    why: "Điểm số phản ánh đúng văn hóa và tiêu chuẩn tư vấn của riêng doanh nghiệp.",
    icon: (
      <>
        <path d="M4 19V5M4 19h16" />
        <path d="M8 15l3.5-4.5L15 13l4-6" />
      </>
    ),
  },
];

/* feature-20 pattern — icon in circle + dividing grid */
export default function StarFeatures() {
  return (
    <section className="section">
      <div className="wrap">
        <div className="flex flex-col gap-8 md:gap-10">
          <div className="flex flex-col gap-2 sm:gap-3 max-w-[500px]" data-animate>
            <span className="eyebrow">Trụ cột công nghệ</span>
            <h2 className="font-display font-bold text-[clamp(22px,3vw,32px)] tracking-tight text-ink">
              3 nền tảng đảm bảo điểm số minh bạch
            </h2>
          </div>

          {/* feature-20 bento card */}
          <div className="rounded-[28px] md:rounded-[40px] bg-mist p-2 sm:p-6 md:p-8">
            <div className="flex flex-row flex-wrap items-stretch divide-x divide-y divide-line/50 relative -m-px">
              {FEATURES.map((f, idx) => (
                <div
                  key={f.title}
                  className={`basis-full sm:basis-6/12 md:basis-4/12 relative ${idx === FEATURES.length - 1 ? "md:basis-4/12" : ""}`}
                >
                  <div className="px-4 py-6 sm:px-6 sm:py-8 flex flex-col items-start h-full gap-5 sm:gap-6">
                    <div className="w-[60px] h-[60px] bg-paper rounded-full flex items-center justify-center border border-line shadow-sm">
                      <svg
                        viewBox="0 0 24 24"
                        className="h-6 w-6 text-blue"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="1.8"
                        aria-hidden="true"
                      >
                        {f.icon}
                      </svg>
                    </div>
                    <div className="flex flex-col gap-2 grow">
                      <div className="inline-flex">
                        <span className="rounded-full border border-blue/20 bg-blue-soft px-2.5 py-0.5 text-[11px] font-semibold tracking-wider uppercase text-blue">
                          {f.tag}
                        </span>
                      </div>
                      <h4 className="font-display font-bold text-[17px] leading-[1.3] text-ink">{f.title}</h4>
                      <p className="text-[14px] leading-[1.6] text-ink2">{f.body}</p>
                    </div>
                    <p className="text-[13px] leading-[1.5] text-muted font-medium border-t border-line/50 pt-4 w-full">
                      {f.why}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
