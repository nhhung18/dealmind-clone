"use client";

import { useState } from "react";
import Link from "next/link";

interface TabConfig {
  id: string;
  number: string;
  label: string;
  title: string;
  description: string;
  link: { text: string; href: string };
  visual: React.ReactNode;
}

function RoleplayVisual() {
  return (
    <div className="overflow-hidden rounded-[24px] md:rounded-[28px] bg-mist border border-line shadow-[0_4px_16px_rgba(0,99,151,0.08)]">
      <div className="p-6">
        <div className="flex items-start gap-4">
          <div className="grid h-14 w-14 shrink-0 place-items-center rounded-full bg-blue-soft font-mono text-lg font-bold text-blue">
            KH
          </div>
          <div className="flex-1">
            <h4 className="text-base font-semibold text-ink">Persona khách hàng</h4>
            <p className="text-sm text-ink2">Nhà đầu tư · Khó tính</p>
          </div>
        </div>

        <div className="mt-4 flex flex-wrap gap-2">
          {["Tìm hiểu nhu cầu", "Tiếng Việt", "Phản đối giá"].map((pill) => (
            <span
              key={pill}
              className="rounded-full border border-line bg-paper px-3 py-1 text-xs font-medium text-ink2"
            >
              {pill}
            </span>
          ))}
        </div>

        <div className="mt-5 w-full rounded-full bg-blue py-2.5 text-center text-sm font-semibold text-white">
          Bắt đầu luyện tập
        </div>
      </div>
    </div>
  );
}

function FactcheckVisual() {
  return (
    <div className="overflow-hidden rounded-[24px] md:rounded-[28px] bg-mist border border-line shadow-[0_4px_16px_rgba(0,99,151,0.08)]">
      <div className="p-5">
        <div className="flex items-center gap-3">
          <div className="flex h-8 w-8 items-center justify-center rounded-full bg-blue">
            <span className="font-mono text-xs font-bold text-white">FC</span>
          </div>
          <p className="text-sm font-semibold text-ink">Fact-check Engine</p>
        </div>

        <div className="mt-4 rounded-xl border border-line/50 bg-paper p-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="flex h-9 w-9 items-center justify-center rounded-full bg-ok/15 text-sm font-semibold text-ok">
                ✓
              </div>
              <div>
                <p className="text-sm font-medium text-ink">Đã xác minh</p>
                <p className="text-xs text-muted">3 trích dẫn khớp tài liệu</p>
              </div>
            </div>
            <span className="rounded-full bg-ok-soft border border-ok/20 px-2 py-0.5 text-[11px] font-semibold text-ok">
              Đã xác minh
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}

function ScoringVisual() {
  return (
    <div className="overflow-hidden rounded-[24px] md:rounded-[28px] bg-mist border border-line shadow-[0_4px_16px_rgba(0,99,151,0.08)]">
      <div className="p-5">
        <div className="space-y-4">
          <div className="flex justify-end">
            <div className="max-w-[85%] rounded-2xl rounded-br-md bg-slab px-4 py-3">
              <p className="text-sm leading-relaxed text-white">
                Sale cần cải thiện phần nào trong buổi tư vấn vừa rồi?
              </p>
            </div>
          </div>
          <div className="flex items-start gap-2.5">
            <div className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-blue font-mono text-[13px] font-bold text-white">
              AI
            </div>
            <div className="max-w-[85%] rounded-2xl rounded-bl-md bg-paper px-4 py-3 border border-line">
              <p className="text-sm leading-relaxed text-ink">
                Khai thác nhu cầu đạt 4/5. Tuy nhiên phần xử lý phản đối về giá chưa dẫn chứng được chính sách chiết khấu.
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

const tabs: TabConfig[] = [
  {
    id: "roleplay",
    number: "01",
    label: "Luyện tập",
    title: "Hội thoại mô phỏng",
    description: "Thực hành tư vấn với Persona AI được xây dựng từ kịch bản dự án, loại khách hàng và mức độ khó tính riêng.",
    link: { text: "Tìm hiểu thêm", href: "/cach-hoat-dong" },
    visual: <RoleplayVisual />,
  },
  {
    id: "factcheck",
    number: "02",
    label: "Kiểm chứng",
    title: "Fact-check có trích dẫn",
    description: "Mỗi phát ngôn được đối chiếu với tài liệu dự án đã truy xuất. Kết luận kèm trích dẫn nguồn, không chỉ nhận xét chung.",
    link: { text: "Xem bằng chứng", href: "/bang-chung" },
    visual: <FactcheckVisual />,
  },
  {
    id: "scoring",
    number: "03",
    label: "Đánh giá",
    title: "Rubric kỹ năng",
    description: "Chấm điểm theo bốn trục năng lực: Khai thác nhu cầu, Xử lý phản đối, Chốt deal và Thái độ. Quản lý duyệt kết quả cuối cùng.",
    link: { text: "Về rubric", href: "/bang-chung" },
    visual: <ScoringVisual />,
  },
];

/* feature-18 tab pattern */
export default function HowItWorks() {
  const [activeIndex, setActiveIndex] = useState(0);
  const active = tabs[activeIndex];

  return (
    <section className="section bg-mist/30">
      <div className="wrap">
        <div className="flex flex-col gap-8 md:gap-10">
          <div className="flex flex-col items-center text-center gap-2 sm:gap-3" data-animate>
            <span className="eyebrow">Cách hoạt động</span>
            <h2 className="font-display font-bold text-[clamp(1.75rem,3.5vw,2.75rem)] leading-[1.1] tracking-[-0.03em] text-ink max-w-[600px]">
              Ba năng lực cốt lõi, một quy trình.
            </h2>
          </div>

          {/* tab strip — saasable pill style */}
          <div className="flex justify-center">
            <div className="inline-flex rounded-full border border-line bg-paper p-1 gap-0.5">
              {tabs.map((tab, i) => (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setActiveIndex(i)}
                  className={`flex items-center gap-1.5 sm:gap-2 whitespace-nowrap rounded-full px-3 sm:px-5 py-2 text-[13px] sm:text-[14px] font-medium transition-all duration-200 ${
                    i === activeIndex
                      ? "bg-blue text-white shadow-sm"
                      : "text-muted hover:text-ink hover:bg-mist"
                  }`}
                >
                  <span className="font-mono text-[11px]">{tab.number}</span>
                  {tab.label}
                </button>
              ))}
            </div>
          </div>

          {/* content panel */}
          <div
            key={active.id}
            className="grid items-center gap-8 md:grid-cols-2 md:gap-12"
          >
            <div className="flex flex-col justify-center gap-4">
              <h3 className="font-display font-bold text-[clamp(20px,2.5vw,26px)] leading-[1.25] tracking-tight text-blue">
                {active.title}
              </h3>
              <p className="text-[16px] leading-[1.65] text-ink2">
                {active.description}
              </p>
              <div>
                <Link
                  href={active.link.href}
                  className="group inline-flex items-center gap-1.5 rounded-full border border-blue/30 px-5 py-2 text-[14px] font-semibold text-blue no-underline transition-all hover:bg-blue-soft hover:border-blue"
                >
                  {active.link.text}
                  <span className="inline-block transition-transform group-hover:translate-x-0.5">→</span>
                </Link>
              </div>
            </div>

            <div className="flex items-start justify-center md:justify-end">
              <div className="w-full max-w-md">{active.visual}</div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
