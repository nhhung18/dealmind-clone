"use client";

import { cn } from "@/lib/utils";
import { Search } from "lucide-react";

export function FilterToolbar({
  children,
  className,
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "mb-5 flex flex-wrap items-center gap-3",
        className,
      )}
    >
      {children}
    </div>
  );
}

export function SearchInput({
  value,
  onChange,
  placeholder = "Tìm kiếm...",
  className,
}: {
  value: string;
  onChange: (v: string) => void;
  placeholder?: string;
  className?: string;
}) {
  return (
    <div className={cn("relative", className)}>
      <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
      <input
        type="text"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        className={cn(
          "h-9 rounded-xl border border-line bg-paper pl-9 pr-3",
          "text-[14px] text-ink placeholder:text-muted/60",
          "transition-colors focus:border-blue focus:outline-none focus:ring-2 focus:ring-blue/20",
        )}
      />
    </div>
  );
}

export function ChipFilter({
  options,
  value,
  onChange,
}: {
  options: { label: string; value: string }[];
  value: string;
  onChange: (v: string) => void;
}) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {options.map((opt) => (
        <button
          key={opt.value}
          type="button"
          onClick={() => onChange(opt.value)}
          className={cn(
            "rounded-lg border px-3 py-1.5 text-[13px] font-medium transition-colors",
            value === opt.value
              ? "border-blue bg-blue text-white"
              : "border-line bg-paper text-ink hover:border-blue/40 hover:bg-mist",
          )}
        >
          {opt.label}
        </button>
      ))}
    </div>
  );
}

export function TimeRangeFilter({
  options,
  value,
  onChange,
}: {
  options: string[];
  value: string;
  onChange: (v: string) => void;
}) {
  return (
    <div className="flex items-center rounded-xl border border-line bg-paper p-0.5">
      {options.map((opt) => (
        <button
          key={opt}
          type="button"
          onClick={() => onChange(opt)}
          className={cn(
            "rounded-lg px-3 py-1.5 text-[13px] font-semibold transition-colors",
            value === opt
              ? "bg-blue text-white shadow-sm"
              : "text-muted hover:text-ink",
          )}
        >
          {opt}
        </button>
      ))}
    </div>
  );
}
