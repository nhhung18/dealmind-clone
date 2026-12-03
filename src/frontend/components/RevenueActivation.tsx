"use client";

import { useState } from "react";

interface StepData {
  number: number;
  title: string;
  description: string;
}

const dealmindSteps: StepData[] = [
  {
    number: 1,
    title: "Nhận diện khoảng trống",
    description: "Tài liệu dự án và rubric kỹ năng xác định chính xác phần kiến thức còn yếu của từng sale.",
  },
  {
    number: 2,
    title: "Luyện có mục tiêu",
    description: "Persona AI mô phỏng khách hàng thật. Sale thực hành tình huống bám sát điểm cần cải thiện.",
  },
  {
    number: 3,
    title: "Đối chiếu & chấm điểm",
    description: "Phát ngôn được so sánh với tài liệu gốc. Rubric cho điểm từng trục kèm trích dẫn.",
  },
  {
    number: 4,
    title: "Quản lý duyệt & lặp lại",
    description: "Trưởng nhóm xác nhận kết quả, hiệu chỉnh nếu cần. Chu trình tiếp tục với nội dung mới.",
  },
];

const traditionalSteps: StepData[] = [
  {
    number: 1,
    title: "Triển khai chương trình",
    description: "Một nội dung đào tạo, phát cho toàn bộ đội sale cùng lúc.",
  },
  {
    number: 2,
    title: "Học tập thụ động",
    description: "Sale xem video, đọc tài liệu. Không có tương tác thực chiến.",
  },
  {
    number: 3,
    title: "Đo lường bề mặt",
    description: "Chỉ biết ai hoàn thành khóa học, không biết ai thực sự hiểu.",
  },
  {
    number: 4,
    title: "Kết thúc",
    description: "Không có vòng lặp cải thiện. Quản lý tự xoay sở.",
  },
];

function Step({ step, isLast, isDealMind }: { step: StepData; isLast: boolean; isDealMind: boolean }) {
  return (
    <div className="relative flex gap-4">
      <div className="flex flex-col items-center">
        <div className={`z-10 flex h-8 w-8 shrink-0 items-center justify-center rounded-full border ${isDealMind ? "border-blue/30 bg-blue-soft" : "border-line bg-mist"} shadow-sm`}>
          <span className={`font-mono text-[12px] font-semibold ${isDealMind ? "text-blue" : "text-ink2"}`}>{step.number}</span>
        </div>
        {!isLast && <div className={`w-px flex-1 mt-1 md:hidden ${isDealMind ? "bg-blue/20" : "bg-line"}`} />}
      </div>
      <div className={isLast ? "pb-0" : "pb-7 md:pb-0"}>
        <p className="text-[15px] font-semibold text-ink">{step.title}</p>
        <p className="mt-1 text-[14px] leading-relaxed text-ink2">{step.description}</p>
      </div>
    </div>
  );
}

/* cta-5 tab pattern — two panels side by side with pill toggle */
export default function RevenueActivation() {
  const [activeTab, setActiveTab] = useState<"dealmind" | "traditional">("dealmind");
  const steps = activeTab === "dealmind" ? dealmindSteps : traditionalSteps;
  const isDealMind = activeTab === "dealmind";

  return (
    <section className="section">
      <div className="wrap">
        <div className="flex flex-col items-center text-center gap-4 mb-10" data-animate>
          <span className="eyebrow">Chu trình luyện tập</span>
          <h2 className="font-display font-bold text-[clamp(1.75rem,3.5vw,2.75rem)] leading-[1.1] tracking-[-0.03em] text-ink max-w-[600px]">
            Coaching liên tục.{" "}
            <br className="hidden md:block" />
            Cho đến khi luyện tập thành{" "}
            <em className="font-serif italic">năng lực</em>.
          </h2>
          <p className="max-w-[56ch] text-[16px] leading-[1.6] text-ink2">
            Tài liệu dự án xác định khoảng trống. Khoảng trống định hình bài luyện. Bài luyện cho kết quả đo được.
          </p>
        </div>

        {/* pill toggle — saasable */}
        <div className="flex justify-center mb-8">
          <div className="inline-flex rounded-full border border-line bg-mist p-1">
            <button
              type="button"
              onClick={() => setActiveTab("dealmind")}
              className={`flex items-center gap-2 whitespace-nowrap rounded-full px-4 sm:px-6 py-2.5 text-[14px] font-medium transition-all duration-200 ${
                isDealMind ? "bg-paper text-ink shadow-sm" : "text-muted hover:text-ink"
              }`}
            >
              Với DealMind
              {isDealMind && (
                <span className="hidden sm:inline rounded-full bg-blue-soft border border-blue/20 px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wider text-blue">
                  Liên tục
                </span>
              )}
            </button>
            <button
              type="button"
              onClick={() => setActiveTab("traditional")}
              className={`flex items-center gap-2 whitespace-nowrap rounded-full px-4 sm:px-6 py-2.5 text-[14px] font-medium transition-all duration-200 ${
                !isDealMind ? "bg-paper text-ink shadow-sm" : "text-muted hover:text-ink"
              }`}
            >
              Cách truyền thống
              {!isDealMind && (
                <span className="hidden sm:inline rounded-full bg-mist2 px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wider text-muted">
                  Một lần
                </span>
              )}
            </button>
          </div>
        </div>

        {/* steps panel — inside mist card */}
        <div className="mx-auto max-w-4xl">
          <div className="rounded-[24px] md:rounded-[32px] bg-mist p-6 md:p-8">
            <div key={activeTab}>
              <div className="grid md:grid-cols-2 md:gap-x-10 md:gap-y-7">
                {steps.map((step, i) => (
                  <Step
                    key={`${activeTab}-${step.number}`}
                    step={step}
                    isLast={i === steps.length - 1}
                    isDealMind={isDealMind}
                  />
                ))}
              </div>

              {isDealMind && (
                <div className="mt-6 flex justify-center">
                  <svg width="120" height="40" viewBox="0 0 120 40" fill="none" className="text-blue/40" aria-hidden="true">
                    <path
                      d="M100 4 C110 4 116 12 116 20 C116 28 110 36 100 36 L20 36 C10 36 4 28 4 20"
                      stroke="currentColor" strokeWidth="2" strokeDasharray="4 3" fill="none"
                    />
                    <polygon points="0,20 8,14 8,26" fill="currentColor" />
                  </svg>
                </div>
              )}

              {!isDealMind && (
                <div className="mt-6 rounded-xl border border-dashed border-line bg-paper/50 p-4 text-center">
                  <p className="text-[14px] text-muted">Không có vòng lặp cải thiện. Chương trình kết thúc ở đây.</p>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
