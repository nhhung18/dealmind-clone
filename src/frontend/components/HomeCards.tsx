import Link from "next/link";
import { ROUTES } from "@/lib/nav";

/* feature-21 bento grid pattern */
const CARDS = ROUTES.slice(1);

export default function HomeCards() {
  return (
    <section className="section">
      <div className="wrap">
        <div className="flex flex-col gap-8 md:gap-10">
          <div className="flex flex-col items-center text-center gap-2 sm:gap-3">
            <span className="eyebrow">Tìm hiểu chi tiết</span>
            <h2 className="font-display font-bold text-[clamp(22px,3vw,32px)] text-ink tracking-tight">
              Khám phá chiều sâu hệ thống
            </h2>
            <p className="max-w-[56ch] text-[16px] text-ink2">
              Tìm hiểu bài toán thực tế, quy trình vận hành, căn cứ đánh giá và lộ trình triển khai.
            </p>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            {CARDS.map((r, i) => (
              <Link
                key={r.href}
                href={r.href}
                className="group rounded-[28px] md:rounded-[32px] bg-mist overflow-hidden flex flex-col no-underline transition-all duration-300 hover:-translate-y-0.5 hover:shadow-[0_8px_32px_rgba(0,99,151,0.10)]"
              >
                {/* icon area — feature-21 style */}
                <div className="pt-8 px-8 pb-2">
                  <div className="w-12 h-12 rounded-full bg-paper border border-line flex items-center justify-center text-blue text-xl font-bold font-mono shadow-sm">
                    {String(i + 2).padStart(2, "0")}
                  </div>
                </div>

                <div className="p-8 pt-4 flex flex-col gap-2 grow">
                  <div className="flex items-center gap-2 mb-1">
                    <span className="font-mono text-[12px] tracking-[0.1em] uppercase text-muted">
                      {r.label}
                    </span>
                  </div>
                  <h3 className="font-display font-bold text-[18px] leading-[1.3] text-ink tracking-tight transition-colors group-hover:text-blue">
                    {r.question}
                  </h3>
                  <p className="text-[14px] leading-[1.6] text-ink2">{r.blurb}</p>
                  <span className="mt-3 inline-flex items-center gap-1.5 font-semibold text-[13px] text-blue">
                    Xem trang
                    <span aria-hidden="true" className="transition-transform duration-200 group-hover:translate-x-0.5">→</span>
                  </span>
                </div>
              </Link>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
