import Link from "next/link";
import Logo from "@/components/Logo";
import { ROUTES } from "@/lib/nav";
import { CONTACT, PRODUCT } from "@/lib/site";

const COLUMNS = [
  {
    heading: "Sản phẩm",
    links: [
      { label: "Tổng quan", href: "/" },
      { label: "Cách hoạt động", href: "/cach-hoat-dong" },
    ],
  },
  {
    heading: "Vai trò",
    links: [
      { label: "Sale tập sự", href: "/login" },
      { label: "Trưởng nhóm", href: "/login" },
      { label: "Quản trị viên", href: "/login" },
    ],
  },
  {
    heading: "Nguyên tắc",
    links: [
      { label: "Mọi điểm đều có bằng chứng", href: "/bang-chung" },
      { label: "Quy trình đào tạo", href: "/cach-hoat-dong" },
      { label: "Về vấn đề bài toán", href: "/van-de" },
    ],
  },
];

export default function SiteFooter() {
  return (
    /* footer-7 pattern — clean columns layout */
    <footer className="w-full px-4 pt-10 pb-12 md:pt-12 md:pb-14">
      <div className="wrap">
        <div className="flex flex-col gap-10 lg:flex-row lg:gap-8">
          {/* brand + tagline — left 6/12 */}
          <div className="basis-full lg:basis-6/12 flex flex-col sm:flex-row lg:flex-col justify-between gap-6">
            <div className="flex flex-col items-start gap-4">
              <Link href="/" className="inline-flex items-center gap-2.5 no-underline">
                <Logo className="h-8 w-auto text-blue" />
                <span className="font-display text-xl font-bold tracking-tight text-ink">
                  {PRODUCT.name}
                </span>
              </Link>
              <p className="body2 max-w-[280px] text-ink2 leading-relaxed">
                {PRODUCT.fullName} — nền tảng huấn luyện và kiểm tra mức sẵn sàng của đội sale trước khi gặp khách hàng thật.
              </p>
            </div>

            <div className="flex flex-col gap-4">
              {CONTACT.email && (
                <div className="flex items-center gap-2 text-ink2">
                  <svg viewBox="0 0 24 24" className="h-5 w-5 shrink-0" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
                    <path d="M4 4h16c1.1 0 2 .9 2 2v12c0 1.1-.9 2-2 2H4c-1.1 0-2-.9-2-2V6c0-1.1.9-2 2-2z"/>
                    <polyline points="22,6 12,13 2,6"/>
                  </svg>
                  <a href={`mailto:${CONTACT.email}`} className="text-sm font-medium text-ink no-underline hover:underline">
                    {CONTACT.email}
                  </a>
                </div>
              )}
            </div>
          </div>

          {/* link columns — right 6/12 */}
          <div className="basis-full lg:basis-6/12">
            <div className="flex flex-row flex-wrap justify-between gap-6 md:gap-8">
              {COLUMNS.map((col) => (
                <div key={col.heading} className="flex flex-col gap-4 md:gap-6 items-start">
                  <h4 className="font-display font-semibold text-[15px] text-ink">{col.heading}</h4>
                  <ul className="flex flex-col gap-0.5 list-none">
                    {col.links.map((link) => (
                      <li key={link.label}>
                        <Link
                          href={link.href}
                          className="flex items-center min-h-9 py-1 text-[14px] text-ink2 no-underline hover:text-blue transition-colors duration-300"
                        >
                          {link.label}
                        </Link>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* bottom bar — footer-7 mist band */}
        <div className="mt-10 rounded-[20px] bg-mist">
          <div className="flex flex-col sm:flex-row items-center justify-between gap-3 px-6 py-4">
            <span className="text-[13px] text-ink2">
              © 2026 {PRODUCT.name}. Tình huống và số liệu chỉ mang tính minh họa.
            </span>
            <div className="flex flex-wrap items-center justify-center gap-1 leading-none">
              {ROUTES.slice(1).map((r) => (
                <Link
                  key={r.href}
                  href={r.href}
                  className="flex h-9 items-center rounded-xl px-3 text-[13px] font-medium text-ink2 no-underline hover:bg-mist2 hover:text-blue transition-all duration-300 whitespace-nowrap"
                >
                  {r.label}
                </Link>
              ))}
            </div>
          </div>
        </div>
      </div>
    </footer>
  );
}
