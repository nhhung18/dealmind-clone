import { cn } from "@/lib/utils";
import { TrendingUp, TrendingDown, Info } from "lucide-react";
import type { ReactNode } from "react";

export type MetricTone = "default" | "teal" | "blue" | "warn" | "good";

export function MetricCard({
  label,
  value,
  unit,
  change,
  changeLabel,
  hint,
  icon,
  tone = "default",
  className,
}: {
  label: string;
  value: string;
  unit?: string;
  change?: number;
  changeLabel?: string;
  hint?: string;
  icon?: ReactNode;
  tone?: MetricTone;
  className?: string;
}) {
  const valueTone: Record<MetricTone, string> = {
    default: "text-ink",
    teal: "text-teal",
    blue: "text-blue",
    warn: "text-flag",
    good: "text-ok",
  };

  const isPositive = change !== undefined && change >= 0;

  return (
    <div
      className={cn(
        "rounded-2xl border border-line bg-paper p-5",
        "shadow-bento transition-all duration-200",
        "hover:shadow-bento-hover",
        className,
      )}
    >
      <div className="mb-3 flex items-center justify-between">
        <p className="text-[14px] font-medium text-muted">{label}</p>
        {icon ?? (
          <Info className="h-4 w-4 text-muted/50" />
        )}
      </div>

      <div className="flex items-baseline gap-2">
        <span
          className={cn(
            "font-display text-[29px] leading-none font-extrabold tracking-tight tabular-nums",
            valueTone[tone],
          )}
        >
          {value}
        </span>
        {unit && (
          <span className="text-[14px] font-medium text-muted">{unit}</span>
        )}
      </div>

      {(change !== undefined || hint) && (
        <div className="mt-2 flex items-center gap-2">
          {change !== undefined && (
            <span
              className={cn(
                "inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[14px] font-semibold",
                isPositive
                  ? "bg-ok-soft text-ok"
                  : "bg-flag-soft text-flag",
              )}
            >
              {isPositive ? (
                <TrendingUp className="h-3 w-3" />
              ) : (
                <TrendingDown className="h-3 w-3" />
              )}
              {isPositive ? "+" : ""}
              {change}%
            </span>
          )}
          {(changeLabel || hint) && (
            <span className="text-[14px] text-muted">
              {changeLabel || hint}
            </span>
          )}
        </div>
      )}
    </div>
  );
}
