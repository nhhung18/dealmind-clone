import Link from "next/link";
import { CONTACT } from "@/lib/site";

export default function CTA() {
  const hasBooking = CONTACT.bookingUrl.length > 0;

  return (
    <section className="section">
      <div className="wrap">
        {/* cta-4 style — large mist card with rounded-[40px] */}
        <div className="rounded-[32px] md:rounded-[40px] bg-mist overflow-hidden px-8 py-12 sm:px-12 md:px-16 md:py-16">
          <div className="grid md:grid-cols-[1fr_auto] gap-10 md:gap-6 items-end">
            <div className="flex flex-col gap-6" data-animate>
              {/* social proof pill — cta-4 pattern */}
              <div className="flex items-center gap-2">
                <span className="inline-flex items-center rounded-full border border-line/60 bg-paper px-4 py-1.5 text-xs font-semibold text-ink2">
                  Enterprise-ready
                </span>
                <span className="h-px w-12 bg-line" />
              </div>

              <h2 className="font-display text-[clamp(1.75rem,3.5vw,2.75rem)] font-bold leading-[1.1] tracking-[-0.035em] text-ink max-w-[580px]">
                Đội sale sẵn sàng hơn trước khi gặp khách.{" "}
                <span className="text-ink2 font-medium">Luyện tập thực chiến, đo được, lặp lại.</span>
              </h2>

              <div className="flex gap-6 flex-wrap text-sm text-ink2">
                {["Không cần cài đặt thêm", "Tích hợp tài liệu doanh nghiệp", "Quản lý duyệt kết quả"].map((item) => (
                  <div key={item} className="flex items-center gap-1.5">
                    <svg viewBox="0 0 20 20" className="h-5 w-5 shrink-0 text-blue" fill="currentColor" aria-hidden="true">
                      <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clipRule="evenodd"/>
                    </svg>
                    {item}
                  </div>
                ))}
              </div>
            </div>

            <div className="flex flex-col gap-3 md:items-end">
              {hasBooking ? (
                <a
                  href={CONTACT.bookingUrl}
                  className="inline-flex items-center justify-center rounded-full bg-blue px-8 py-3.5 text-[14px] font-semibold text-white no-underline transition-all hover:bg-blue-hi active:scale-[0.98] whitespace-nowrap"
                >
                  Đặt lịch Demo
                </a>
              ) : (
                <Link
                  href="/login"
                  className="inline-flex items-center justify-center rounded-full bg-blue px-8 py-3.5 text-[14px] font-semibold text-white no-underline transition-all hover:bg-blue-hi active:scale-[0.98] whitespace-nowrap"
                >
                  Đăng nhập dùng thử ngay
                </Link>
              )}
              <Link
                href="/cach-hoat-dong"
                className="inline-flex items-center justify-center rounded-full border border-line px-8 py-3.5 text-[14px] font-semibold text-ink no-underline transition-colors hover:bg-mist2 whitespace-nowrap"
              >
                Tìm hiểu thêm →
              </Link>
              <p className="text-[11px] text-muted text-center md:text-right max-w-[240px]">
                Tình huống và số liệu chỉ mang tính minh họa. Một số tính năng vẫn đang hoàn thiện.
              </p>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
