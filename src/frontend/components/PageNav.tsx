import Link from "next/link";
import { neighbours } from "@/lib/nav";

/* saasable card style prev/next nav */
export default function PageNav({ current }: { current: string }) {
  const { prev, next } = neighbours(current);
  if (!prev && !next) return null;

  return (
    <nav aria-label="Điều hướng trang" className="section bg-mist/40 border-t border-line/40">
      <div className="wrap grid gap-3 sm:grid-cols-2">
        {prev ? (
          <Link
            href={prev.href}
            className="group rounded-[20px] md:rounded-[24px] bg-mist flex flex-col gap-1 p-6 no-underline transition-all hover:-translate-y-0.5 hover:shadow-[0_4px_16px_rgba(0,99,151,0.10)]"
          >
            <span className="font-mono text-[12px] tracking-[0.1em] uppercase text-muted">
              ← Trước đó
            </span>
            <span className="font-display text-[16px] font-bold text-ink transition-colors group-hover:text-blue">
              {prev.label}
            </span>
            <span className="text-[13px] leading-snug text-muted">{prev.question}</span>
          </Link>
        ) : (
          <span className="hidden sm:block" />
        )}

        {next && (
          <Link
            href={next.href}
            className="group rounded-[20px] md:rounded-[24px] bg-mist flex flex-col gap-1 p-6 text-right no-underline transition-all hover:-translate-y-0.5 hover:shadow-[0_4px_16px_rgba(0,99,151,0.10)] sm:col-start-2"
          >
            <span className="font-mono text-[12px] tracking-[0.1em] uppercase text-muted">
              Tiếp theo →
            </span>
            <span className="font-display text-[16px] font-bold text-ink transition-colors group-hover:text-blue">
              {next.label}
            </span>
            <span className="text-[13px] leading-snug text-muted">{next.question}</span>
          </Link>
        )}
      </div>
    </nav>
  );
}
