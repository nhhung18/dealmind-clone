import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export function BentoCard({
  title,
  subtitle,
  action,
  children,
  className,
  noPadding,
}: {
  title?: string;
  subtitle?: string;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
  noPadding?: boolean;
}) {
  return (
    <div
      className={cn(
        "rounded-2xl border border-line bg-paper",
        "shadow-bento transition-all duration-200",
        "hover:shadow-bento-hover",
        className,
      )}
    >
      {(title || action) && (
        <div className="flex items-center justify-between gap-3 border-b border-line-soft px-5 py-4">
          <div className="min-w-0">
            {title && (
              <h3 className="text-[14px] font-bold text-ink">{title}</h3>
            )}
            {subtitle && (
              <p className="mt-0.5 text-[14px] text-muted">{subtitle}</p>
            )}
          </div>
          {action}
        </div>
      )}
      <div className={noPadding ? "" : "p-5"}>{children}</div>
    </div>
  );
}

export function BentoGrid({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "grid gap-4",
        "grid-cols-1 md:grid-cols-2 xl:grid-cols-3",
        className,
      )}
    >
      {children}
    </div>
  );
}
