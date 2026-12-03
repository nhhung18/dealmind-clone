import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export type Tone = "plain" | "blue" | "good" | "warn" | "gold" | "muted" | "teal";

const TONE_CLASS: Record<Tone, string> = {
  plain: "border-line bg-mist text-ink",
  blue: "border-blue/20 bg-mist text-blue",
  teal: "border-teal-edge bg-teal-soft text-teal",
  good: "border-ok-edge bg-ok-soft text-ok",
  warn: "border-flag-edge bg-flag-soft text-flag",
  gold: "border-warn-edge bg-warn-soft text-warn",
  muted: "border-line-soft bg-mist text-muted",
};

type BadgeVariant = "default" | "pill";

export function Badge({
  children,
  tone = "plain",
  variant = "default",
  className,
}: {
  children: ReactNode;
  tone?: Tone;
  /** "pill" → SaasAble pill badge (rounded-full, border mảnh). Default: "default" (rounded-lg) */
  variant?: BadgeVariant;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center border px-2.5 py-1 font-mono text-[14px] font-semibold whitespace-nowrap",
        variant === "pill" ? "rounded-full" : "rounded-lg",
        TONE_CLASS[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}

export function Dot({ tone }: { tone: Tone }) {
  const c =
    tone === "good"
      ? "bg-ok"
      : tone === "warn"
        ? "bg-flag"
        : tone === "blue" || tone === "teal"
          ? "bg-blue"
          : "bg-muted";
  return <span aria-hidden="true" className={cn("h-2 w-2 shrink-0 rounded-full", c)} />;
}

export function Avatar({ name, size = "md" }: { name: string; size?: "sm" | "md" | "lg" }) {
  const initials = name
    .split(" ")
    .slice(-2)
    .map((w) => w[0])
    .join("")
    .toUpperCase();

  const sizeClass = size === "sm" ? "h-7 w-7 text-[14px]" : size === "lg" ? "h-10 w-10 text-[14px]" : "h-8 w-8 text-[14px]";

  return (
    <span
      aria-hidden="true"
      className={cn(
        "grid shrink-0 place-items-center rounded-full border border-line bg-gradient-to-br from-mist to-mist2 font-mono font-bold text-ink2",
        sizeClass,
      )}
    >
      {initials}
    </span>
  );
}

/** `tour`: mốc cho hướng dẫn sử dụng chỉ vào (components/app/OnboardingTour.tsx). */
export function Toolbar({ children, tour }: { children: ReactNode; tour?: string }) {
  return (
    <div className="mb-5 flex flex-wrap items-center gap-3" data-tour={tour}>{children}</div>
  );
}

export function TableWrap({ children, tour }: { children: ReactNode; tour?: string }) {
  return (
    <div className="overflow-x-auto rounded-2xl border border-line shadow-bento" data-tour={tour}>
      <table className="w-full border-collapse text-left text-sm">{children}</table>
    </div>
  );
}

export function Th({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <th
      scope="col"
      className={cn(
        "border-b border-line bg-mist px-4 py-3 font-mono text-[14px] font-semibold tracking-[0.06em] whitespace-nowrap uppercase text-muted",
        className,
      )}
    >
      {children}
    </th>
  );
}

export function Td({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <td className={cn("border-b border-line-soft px-4 py-3 align-middle", className)}>
      {children}
    </td>
  );
}

export function EmptyState({ title, desc }: { title: string; desc: string }) {
  return (
    <div className="rounded-2xl border border-dashed border-line bg-mist/50 px-6 py-14 text-center">
      <p className="mb-2 font-display text-[18px] font-bold text-ink">{title}</p>
      <p className="mx-auto max-w-[48ch] text-[14px] leading-relaxed text-muted">
        {desc}
      </p>
    </div>
  );
}

export function SettingRow({
  label,
  desc,
  value,
  unit,
}: {
  label: string;
  desc: string;
  value: string;
  unit?: string;
}) {
  return (
    <div className="flex flex-col gap-2 border-b border-line-soft px-5 py-4 last:border-b-0 sm:flex-row sm:items-center sm:gap-6">
      <div className="min-w-0 flex-1">
        <p className="text-[14px] font-semibold text-ink">{label}</p>
        <p className="text-[14px] leading-relaxed text-muted">{desc}</p>
      </div>
      <p className="shrink-0 font-mono text-[14px] font-semibold tabular-nums text-teal sm:w-40 sm:text-right">
        {value}
        {unit && <span className="ml-1 text-[14px] font-normal text-muted">{unit}</span>}
      </p>
    </div>
  );
}

export function Meter({
  value,
  max = 100,
  tone = "teal",
}: {
  value: number;
  max?: number;
  tone?: "teal" | "blue" | "good" | "warn";
}) {
  const pct = Math.max(0, Math.min(100, (value / max) * 100));
  const c = tone === "good" ? "bg-ok" : tone === "warn" ? "bg-flag" : "bg-blue";
  return (
    <span className="block h-2 w-full overflow-hidden rounded-full bg-mist2">
      <span className={cn("block h-full rounded-full transition-all duration-300", c)} style={{ width: `${pct}%` }} />
    </span>
  );
}
