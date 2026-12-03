"use client";

import { useId } from "react";

export function SearchBox({
  value,
  onChange,
  placeholder,
}: {
  value: string;
  onChange: (v: string) => void;
  placeholder: string;
}) {
  const id = useId();
  return (
    <div className="app-search relative min-w-0 flex-1 sm:max-w-72">
      <label htmlFor={id} className="sr-only">
        {placeholder}
      </label>
      <svg
        viewBox="0 0 24 24"
        className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-muted"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
        aria-hidden="true"
      >
        <circle cx="11" cy="11" r="6.5" />
        <path d="M16 16l5 5" strokeLinecap="round" />
      </svg>
      <input
        id={id}
        type="search"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        className="w-full rounded-lg border border-line bg-paper py-2 pr-3 pl-9 text-[14px] text-ink placeholder:text-muted/70 focus:border-blue focus:outline-none"
      />
    </div>
  );
}

export type Option = { value: string; label: string };

export function FilterChips({
  options,
  value,
  onChange,
  label,
}: {
  options: Option[];
  value: string;
  onChange: (v: string) => void;
  label: string;
}) {
  return (
    <div role="group" aria-label={label} className="app-filter-chips flex flex-wrap gap-1.5">
      {options.map((o) => {
        const active = o.value === value;
        return (
          <button
            key={o.value}
            type="button"
            onClick={() => onChange(o.value)}
            aria-pressed={active}
            className={`rounded-lg border px-2.5 py-1.5 text-[14px] font-medium transition-colors ${
              active
                ? "border-blue bg-blue text-white"
                : "border-line bg-paper text-ink2 hover:border-blue hover:text-blue"
            }`}
          >
            {o.label}
          </button>
        );
      })}
    </div>
  );
}

