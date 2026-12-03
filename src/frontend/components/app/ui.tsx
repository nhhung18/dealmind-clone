import Link from "next/link";
import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export function StatTile({
  label,
  value,
  unit,
  hint,
  tone = "plain",
  delta,
}: {
  label: string;
  value: string;
  unit?: string;
  hint: string;
  tone?: "plain" | "teal" | "blue" | "warn" | "good";
  /** Optional trend chip — e.g. { value: "12.5%", positive: true } */
  delta?: { value: string; positive: boolean };
}) {
  const valueTone =
    tone === "teal" || tone === "blue"
      ? "text-blue"
      : tone === "warn"
        ? "text-flag"
        : tone === "good"
          ? "text-ok"
          : "text-ink";

  return (
    <div className="rounded-[28px] border border-line bg-paper p-5 shadow-bento transition-shadow hover:shadow-bento-hover">
      <div className="mb-3 flex items-center justify-between gap-2">
        <p className="text-[14px] font-medium text-muted">{label}</p>
        {delta && (
          <span
            className={cn(
              "inline-flex items-center gap-1 rounded-full border px-2 py-0.5 font-mono text-[12px] font-semibold",
              delta.positive
                ? "border-ok-edge bg-ok-soft text-ok"
                : "border-flag-edge bg-flag-soft text-flag",
            )}
          >
            <svg viewBox="0 0 10 10" className="h-2.5 w-2.5" fill="currentColor" aria-hidden="true">
              {delta.positive
                ? <path d="M5 2L9 8H1L5 2Z"/>
                : <path d="M5 8L1 2H9L5 8Z"/>}
            </svg>
            {delta.value}
          </span>
        )}
      </div>
      <p className="mb-1.5 flex items-baseline gap-1.5">
        <span
          className={cn(
            "font-display text-[31px] leading-none font-extrabold tracking-tight tabular-nums",
            valueTone,
          )}
        >
          {value}
        </span>
        {unit && <span className="text-[14px] font-medium text-muted">{unit}</span>}
      </p>
      <p className="text-[14px] leading-relaxed text-muted">{hint}</p>
    </div>
  );
}

/** Connected stat tiles sharing dividers — admin template AnalyticsOverviewCard border-with-radius pattern. */
export function StatsGrid({
  children,
  cols = 4,
}: {
  children: ReactNode;
  cols?: 2 | 3 | 4;
}) {
  const gridCols =
    cols === 2
      ? "sm:grid-cols-2"
      : cols === 3
        ? "sm:grid-cols-3"
        : "sm:grid-cols-2 lg:grid-cols-4";

  return (
    <div
      className={cn(
        "mb-5 grid gap-3.5",
        gridCols,
      )}
    >
      {children}
    </div>
  );
}

/**
 * Admin-template–style connected stat grid: one rounded container, inner dividers.
 * Each child StatCell gets a right+bottom border; the outer wrapper clips corners.
 */
export function ConnectedStatGrid({
  children,
  cols = 4,
}: {
  children: ReactNode;
  cols?: 2 | 3 | 4;
}) {
  const gridCols =
    cols === 2
      ? "grid-cols-2"
      : cols === 3
        ? "grid-cols-2 lg:grid-cols-3"
        : "grid-cols-2 lg:grid-cols-4";

  return (
    <div
      className={cn(
        "overflow-hidden rounded-[28px] border border-line shadow-section grid",
        gridCols,
      )}
    >
      {children}
    </div>
  );
}

/** A single tile inside ConnectedStatGrid — no individual border/shadow/rounded. */
export function StatCell({
  label,
  value,
  unit,
  hint,
  tone = "plain",
  delta,
}: {
  label: string;
  value: string;
  unit?: string;
  hint: string;
  tone?: "plain" | "teal" | "blue" | "warn" | "good";
  delta?: { value: string; positive: boolean };
}) {
  const valueTone =
    tone === "teal" || tone === "blue"
      ? "text-blue"
      : tone === "warn"
        ? "text-flag"
        : tone === "good"
          ? "text-ok"
          : "text-ink";

  return (
    <div className="border-r border-b border-line bg-paper p-5 last-of-type:border-r-0 [&:nth-last-of-type(-n+2)]:lg:border-b-0 [&:nth-last-of-type(-n+1)]:border-b-0">
      <div className="mb-3 flex items-center justify-between gap-2">
        <p className="text-[13.5px] font-medium text-muted">{label}</p>
        {delta && (
          <span
            className={cn(
              "inline-flex items-center gap-1 rounded-full border px-2 py-0.5 font-mono text-[11.5px] font-semibold",
              delta.positive
                ? "border-ok-edge bg-ok-soft text-ok"
                : "border-flag-edge bg-flag-soft text-flag",
            )}
          >
            <svg viewBox="0 0 10 10" className="h-2.5 w-2.5" fill="currentColor" aria-hidden="true">
              {delta.positive
                ? <path d="M5 2L9 8H1L5 2Z"/>
                : <path d="M5 8L1 2H9L5 8Z"/>}
            </svg>
            {delta.value}
          </span>
        )}
      </div>
      <p className="mb-1.5 flex items-baseline gap-1.5">
        <span className={cn("font-display text-[31px] leading-none font-extrabold tracking-tight tabular-nums", valueTone)}>
          {value}
        </span>
        {unit && <span className="text-[13.5px] font-medium text-muted">{unit}</span>}
      </p>
      <p className="text-[13.5px] leading-relaxed text-muted">{hint}</p>
    </div>
  );
}

export function Panel({
  title,
  action,
  footer,
  children,
}: {
  title: string;
  action?: { href: string; label: string };
  /** Optional footer row — e.g. totals or pagination count */
  footer?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className="rounded-[28px] border border-line bg-paper shadow-bento overflow-hidden transition-shadow hover:shadow-bento-hover">
      <div className="flex items-center justify-between gap-3 border-b border-line-soft px-5 py-4">
        <h2 className="text-[17px] font-bold text-ink">{title}</h2>
        {action && (
          <Link
            href={action.href}
            className="shrink-0 text-[14px] font-semibold text-blue no-underline hover:underline"
          >
            {action.label} →
          </Link>
        )}
      </div>
      {children}
      {footer && (
        <div className="border-t border-line-soft px-5 py-3 text-[13px] text-muted">
          {footer}
        </div>
      )}
    </section>
  );
}

export function AxisBar({
  label,
  value,
  max = 100,
}: {
  label: string;
  value: number | null;
  max?: number;
}) {
  const pct = value === null ? 0 : Math.max(0, Math.min(100, (value / max) * 100));
  const tone = value === null ? "bg-mist2" : value >= 75 ? "bg-ok" : value >= 60 ? "bg-blue" : value >= 40 ? "bg-gold" : "bg-flag";

  return (
    <div>
      <div className="mb-2 flex items-baseline justify-between gap-3">
        <span className="text-[14px] font-medium text-ink2">{label}</span>
        <span className="font-mono text-[14px] font-bold tabular-nums text-ink">
          {value ?? "Chưa đủ cơ sở"}
        </span>
      </div>
      <div
        role={value === null ? undefined : "meter"}
        aria-valuenow={value ?? undefined}
        aria-valuemin={0}
        aria-valuemax={max}
        aria-label={label}
        className="h-2 w-full overflow-hidden rounded-full bg-mist2"
      >
        <div className={cn("h-full rounded-full transition-all duration-500", tone)} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

export function Row({
  primary,
  secondary,
  meta,
  badge,
  href,
  leading,
}: {
  primary: string;
  secondary: string;
  meta?: string;
  badge?: { text: string; tone: "warn" | "good" | "plain" | "blue" | "teal" };
  href?: string;
  /** Optional leading slot — e.g. an Avatar or icon */
  leading?: ReactNode;
}) {
  const badgeTone =
    badge?.tone === "warn"
      ? "border-flag-edge bg-flag-soft text-flag"
      : badge?.tone === "good"
        ? "border-ok-edge bg-ok-soft text-ok"
        : badge?.tone === "blue" || badge?.tone === "teal"
          ? "border-blue/20 bg-mist text-blue"
          : "border-line bg-mist text-muted";

  const body = (
    <>
      {leading && <span className="shrink-0">{leading}</span>}
      <span className="min-w-0 flex-1">
        <span className="block truncate text-[14px] font-semibold text-ink">
          {primary}
        </span>
        <span className="block truncate text-[14px] text-muted">{secondary}</span>
      </span>
      {meta && (
        <span className="shrink-0 font-mono text-[14px] tabular-nums text-muted">
          {meta}
        </span>
      )}
      {badge && (
        <span
          className={cn(
            "shrink-0 rounded-lg border px-2.5 py-1 font-mono text-[14px] font-semibold whitespace-nowrap",
            badgeTone,
          )}
        >
          {badge.text}
        </span>
      )}
    </>
  );

  const cls =
    "flex items-center gap-3 border-b border-line-soft px-5 py-3.5 last:border-b-0 transition-colors";

  return href ? (
    <Link href={href} className={cn(cls, "no-underline hover:bg-mist/50")}>
      {body}
    </Link>
  ) : (
    <div className={cls}>{body}</div>
  );
}

/** Inline metric chip used inside Panel headers or data rows — e.g. "▲ 12%" */
export function DeltaChip({ value, positive }: { value: string; positive: boolean }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-0.5 rounded-full border px-2 py-0.5 font-mono text-[12px] font-semibold",
        positive ? "border-ok-edge bg-ok-soft text-ok" : "border-flag-edge bg-flag-soft text-flag",
      )}
    >
      <svg viewBox="0 0 10 10" className="h-2.5 w-2.5" fill="currentColor" aria-hidden="true">
        {positive ? <path d="M5 2L9 8H1L5 2Z"/> : <path d="M5 8L1 2H9L5 8Z"/>}
      </svg>
      {value}
    </span>
  );
}

/** Section card with larger radius — matches admin template MainCard (borderRadius: 4 → ~32px). */
export function SectionCard({
  title,
  desc,
  children,
  className,
}: {
  title?: string;
  desc?: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("rounded-[24px] border border-line bg-paper shadow-bento p-6 md:p-7", className)}>
      {(title || desc) && (
        <div className="mb-5">
          {title && <h3 className="font-display text-[17px] font-bold text-ink">{title}</h3>}
          {desc && <p className="mt-1 text-[14px] text-muted">{desc}</p>}
        </div>
      )}
      {children}
    </div>
  );
}
