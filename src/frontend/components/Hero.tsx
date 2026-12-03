import Link from "next/link";
import Image from "next/image";

const DEMO_PILLS = ["Tư vấn bán hàng", "Khách tiềm năng", "Xử lý phản đối"];

const CHAT_MESSAGES = [
  {
    role: "ai" as const,
    text: "Tôi hiểu sản phẩm của anh, nhưng giá cao hơn 20% so với đối thủ. Anh giải thích thế nào?",
  },
  {
    role: "user" as const,
    text: "Sự khác biệt nằm ở thời gian triển khai — theo tài liệu dự án, chúng tôi đảm bảo go-live trong 4 tuần.",
  },
];

function DemoCard() {
  return (
    <div className="relative w-full max-w-[440px] overflow-hidden rounded-2xl border border-line bg-paper shadow-[0_4px_24px_rgba(0,99,151,0.12),0_1px_3px_rgba(15,23,42,0.06)]">
      <div className="border-b border-line bg-mist px-5 py-4">
        <div className="flex items-center gap-3">
          <div className="relative h-10 w-10 overflow-hidden rounded-full bg-mist2 ring-2 ring-blue/15">
            <Image
              src="/images/investor_persona.jpg"
              alt="Persona AI khách hàng"
              fill
              sizes="40px"
              className="object-cover"
            />
          </div>
          <div>
            <p className="text-sm font-semibold text-ink">Trần Minh Đức</p>
            <p className="text-xs text-muted">Persona AI · Nhà đầu tư</p>
          </div>
          <div className="ml-auto flex flex-wrap gap-1.5">
            {DEMO_PILLS.map((pill) => (
              <span
                key={pill}
                className="rounded-full border border-line bg-paper px-2.5 py-0.5 text-[11px] font-medium text-ink2"
              >
                {pill}
              </span>
            ))}
          </div>
        </div>
      </div>

      <div className="flex flex-col gap-3 p-5">
        {CHAT_MESSAGES.map((msg, i) => (
          <div key={i} className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}>
            <div
              className={`max-w-[88%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed ${
                msg.role === "ai"
                  ? "rounded-tl-sm bg-mist text-ink"
                  : "rounded-tr-sm bg-blue text-white"
              }`}
            >
              {msg.text}
            </div>
          </div>
        ))}

        <div className="mt-1 rounded-xl border border-ok/20 bg-ok-soft px-4 py-3">
          <div className="flex items-start gap-2.5">
            <span className="mt-0.5 text-ok text-sm font-bold">✓</span>
            <div>
              <p className="text-xs font-semibold text-ok">Fact-check: Phát ngôn đã xác minh</p>
              <p className="mt-0.5 text-xs text-ink2">Khớp tài liệu dự án — Phụ lục B, mục 3.2</p>
            </div>
          </div>
        </div>
      </div>

      <div className="flex items-center justify-between border-t border-line px-5 py-3">
        <span className="font-mono text-xs tabular-nums text-muted">08:42</span>
        <span className="rounded-full bg-blue px-4 py-1.5 text-xs font-semibold text-white">
          Đang luyện
        </span>
      </div>
    </div>
  );
}

/* dot-grid background — saasable hero-17 pattern */
const DOT_BG =
  "bg-[length:35px_35px] bg-[url('data:image/svg+xml;utf8,<svg%20xmlns=%22http://www.w3.org/2000/svg%22%20viewBox=%220%200%2050%2060%22><text%20x=%220%22%20y=%2225%22%20fill=%22%23E6E8EE%22%20font-size=%2280px%22>.%3C/text%3E</svg>')]";

export default function Hero() {
  return (
    <section className="relative overflow-hidden">
      {/* mist slab with dot-grid — hero-17 */}
      <div
        className={`absolute inset-x-0 top-0 bottom-[160px] z-0 rounded-b-[32px] lg:rounded-b-[40px] overflow-hidden bg-mist ${DOT_BG}`}
      />

      <div className="relative z-10 px-4 pt-16 pb-0 lg:px-8 lg:pt-20">
        <div className="wrap">
          {/* pill badge — hero-17 style */}
          <div className="flex justify-center mb-6">
            <div className="inline-flex items-center rounded-full border border-line bg-paper px-1 py-1 gap-1 shadow-sm">
              <span className="px-3 text-[12px] font-semibold text-ink2">Dành cho doanh nghiệp</span>
              <div className="inline-flex items-center rounded-full bg-blue px-3 py-1 gap-1">
                <svg viewBox="0 0 16 16" className="h-3.5 w-3.5 text-white" fill="currentColor" aria-hidden="true">
                  <path d="M8 1.5a6.5 6.5 0 100 13 6.5 6.5 0 000-13zM0 8a8 8 0 1116 0A8 8 0 010 8z"/>
                  <path d="M8 4a.75.75 0 01.75.75v3.5h2a.75.75 0 010 1.5h-2.75A.75.75 0 017.25 9V4.75A.75.75 0 018 4z"/>
                </svg>
                <span className="text-white font-semibold text-xs leading-none">Multi-tenant</span>
              </div>
            </div>
          </div>

          {/* headline + wave */}
          <div className="flex flex-col items-center text-center mb-8" data-animate>
            <h1 className="font-display font-bold leading-[1.05] tracking-[-0.04em] text-ink text-[clamp(2.4rem,4.6vw,4rem)] max-w-[800px]">
              Luyện tư vấn bằng sự thấu hiểu khách hàng.
            </h1>
            {/* wave decoration — saasable accent */}
            <div className="mt-3 mb-4 text-blue">
              <svg viewBox="0 0 122 18" className="w-[92px] md:w-[122px] h-auto" fill="none" aria-hidden="true">
                <path d="M2 9c10-7 20 7 30 0s20-7 30 0 20 7 30 0 20-7 28 0" stroke="currentColor" strokeWidth="3" strokeLinecap="round"/>
              </svg>
            </div>
            <p className="max-w-[600px] text-[1.05rem] leading-[1.6] text-ink2">
              Mô phỏng hội thoại với Persona AI, đối chiếu phát ngôn với tài liệu sản phẩm của doanh nghiệp, làm rõ căn cứ phía sau từng nhận xét. Để đội sale có nơi luyện trước khi gặp khách thật.
            </p>
          </div>

          {/* CTA buttons */}
          <div className="flex flex-col items-center gap-4 mb-10" data-animate data-delay="1">
            <div className="flex flex-wrap items-center justify-center gap-3">
              <Link
                href="/login"
                className="inline-flex items-center gap-2 rounded-full bg-blue px-7 py-3 text-[14px] font-semibold text-white no-underline transition-all hover:bg-blue-hi active:scale-[0.98]"
              >
                <svg viewBox="0 0 16 16" className="h-4 w-4" fill="currentColor" aria-hidden="true">
                  <path d="M8 1.5a6.5 6.5 0 100 13A6.5 6.5 0 008 1.5zM6.5 6.75a1.5 1.5 0 113 0 1.5 1.5 0 01-3 0zM5 10.5a3 3 0 016 0H5z"/>
                </svg>
                Trải nghiệm DealMind
              </Link>
              <Link
                href="/cach-hoat-dong"
                className="inline-flex items-center gap-1.5 rounded-full border border-line px-7 py-3 text-[14px] font-semibold text-ink no-underline transition-colors hover:bg-mist hover:border-line active:scale-[0.98]"
              >
                Cách hoạt động
                <span aria-hidden="true">→</span>
              </Link>
            </div>
            <p className="text-[12px] leading-relaxed text-muted text-center">
              Nền tảng đa doanh nghiệp (Multi-tenant). Kịch bản mẫu dựa trên tình huống tư vấn thực tế.
            </p>
          </div>

          {/* Demo card — below buttons, bleeding into next section */}
          <div className="flex justify-center pb-0" data-animate data-delay="2">
            <div className="w-full max-w-[480px]">
              <DemoCard />
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
