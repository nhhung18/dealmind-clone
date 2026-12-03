import { ROUTES, routeIndex } from "@/lib/nav";

/* dot-grid bg — saasable hero-17 pattern, reused for inner page headers */
const DOT_BG =
  "bg-[length:35px_35px] bg-[url('data:image/svg+xml;utf8,<svg%20xmlns=%22http://www.w3.org/2000/svg%22%20viewBox=%220%200%2050%2060%22><text%20x=%220%22%20y=%2225%22%20fill=%22%23E6E8EE%22%20font-size=%2280px%22>.%3C/text%3E</svg>')]";

export default function PageHeader({
  href,
  title,
  lede,
}: {
  href: string;
  title: string;
  lede: string;
}) {
  const i = routeIndex(href);
  const route = ROUTES[i];

  return (
    <header className={`relative overflow-hidden rounded-b-[28px] md:rounded-b-[40px] bg-mist py-14 md:py-16 ${DOT_BG}`}>
      <div className="wrap relative z-10">
        {/* breadcrumb pill — saasable small-hero-3 style */}
        <div className="mb-5 inline-flex items-center gap-2">
          <span className="rounded-full border border-blue/20 bg-paper px-4 py-1.5 text-[12px] font-semibold text-blue">
            {route?.label}
          </span>
          <span aria-hidden="true" className="h-px w-8 bg-line" />
          <span className="font-mono text-[13px] tabular-nums text-muted">
            {String(i + 1).padStart(2, "0")} / {String(ROUTES.length).padStart(2, "0")}
          </span>
        </div>

        <h1 className="mb-4 max-w-[22ch] font-display font-bold text-[clamp(30px,4.6vw,46px)] leading-[1.1] tracking-[-0.04em] text-ink">
          {title}
        </h1>
        <p className="max-w-[60ch] text-[18px] leading-[1.6] text-ink2">{lede}</p>
      </div>
    </header>
  );
}
