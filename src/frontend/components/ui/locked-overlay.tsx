import { cn } from "@/lib/utils";
import { Lock } from "lucide-react";

export function LockedOverlay({
  title = "Tính năng nâng cao",
  description = "Liên hệ quản trị viên để mở khóa.",
  ctaLabel,
  ctaHref,
  className,
}: {
  title?: string;
  description?: string;
  ctaLabel?: string;
  ctaHref?: string;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "absolute inset-0 z-10 flex flex-col items-center justify-center",
        "bg-paper/60 backdrop-blur-md",
        "rounded-2xl",
        className,
      )}
    >
      <div className="flex flex-col items-center gap-3 text-center px-6">
        <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-mist border border-line">
          <Lock className="h-5 w-5 text-muted" />
        </div>
        <h3 className="text-[14px] font-bold text-ink">{title}</h3>
        <p className="max-w-[32ch] text-[14px] text-muted">{description}</p>
        {ctaLabel && ctaHref && (
          <a
            href={ctaHref}
            className="mt-1 inline-flex items-center gap-2 rounded-xl bg-blue px-5 py-2.5 text-[14px] font-semibold text-white transition-colors hover:bg-blue-hi"
          >
            {ctaLabel}
          </a>
        )}
      </div>
    </div>
  );
}
