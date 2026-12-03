"use client";

import { useEffect, useRef, useState } from "react";
import { Search } from "lucide-react";
import { APP_NAV, navItems } from "@/lib/app-nav";
import type { Role } from "@/lib/roles";
import Link from "next/link";

type Props = { role: Role };

export default function SearchBar({ role }: Props) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);
  const wrapperRef = useRef<HTMLDivElement>(null);

  const allItems = navItems(role);
  const results = query.trim()
    ? allItems.filter(
        (item) =>
          item.label.toLowerCase().includes(query.toLowerCase()) ||
          item.desc?.toLowerCase().includes(query.toLowerCase()),
      )
    : [];

  useEffect(() => {
    function handleKey(e: KeyboardEvent) {
      if ((e.ctrlKey || e.metaKey) && e.key === "k") {
        e.preventDefault();
        setOpen(true);
        setTimeout(() => inputRef.current?.focus(), 0);
      }
      if (e.key === "Escape") {
        setOpen(false);
        setQuery("");
      }
    }
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, []);

  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (wrapperRef.current && !wrapperRef.current.contains(e.target as Node)) {
        setOpen(false);
        setQuery("");
      }
    }
    if (open) document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, [open]);

  return (
    <div ref={wrapperRef} className="relative">
      {/* Desktop input */}
      <div className="hidden sm:flex items-center gap-2 h-8 rounded-lg border border-line bg-mist px-3 text-[13px] text-muted cursor-text min-w-[170px] sm:min-w-[240px]"
        onClick={() => { setOpen(true); setTimeout(() => inputRef.current?.focus(), 0); }}>
        <Search className="h-3.5 w-3.5 shrink-0" />
        <input
          ref={inputRef}
          value={query}
          onChange={(e) => { setQuery(e.target.value); setOpen(true); }}
          onFocus={() => setOpen(true)}
          placeholder="Tìm kiếm..."
          className="bg-transparent outline-none flex-1 text-ink placeholder:text-muted text-[13px]"
          aria-label="Tìm kiếm chức năng"
        />
        <span className="hidden sm:flex items-center gap-0.5 font-mono text-[11px] text-muted opacity-70">
          <kbd className="rounded px-1 bg-paper border border-line">⌘</kbd>
          <span>K</span>
        </span>
      </div>

      {/* Mobile icon button */}
      <button
        className="sm:hidden h-8 w-8 grid place-items-center rounded-lg border border-line text-muted hover:bg-mist hover:text-ink transition-colors"
        onClick={() => { setOpen(true); setTimeout(() => inputRef.current?.focus(), 0); }}
        aria-label="Tìm kiếm"
      >
        <Search className="h-4 w-4" />
      </button>

      {/* Popover */}
      {open && (
        <div className="search-popover absolute top-full mt-1.5 right-0 z-50 w-[320px] sm:w-[360px] rounded-xl border border-line bg-paper shadow-[var(--dm-shadow-luxury)] overflow-hidden">
          {/* Mobile: show input inside popover */}
          <div className="sm:hidden flex items-center gap-2 px-3 py-2 border-b border-line">
            <Search className="h-3.5 w-3.5 shrink-0 text-muted" />
            <input
              ref={inputRef}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Tìm kiếm..."
              autoFocus
              className="bg-transparent outline-none flex-1 text-[13px] text-ink placeholder:text-muted"
            />
          </div>

          {results.length > 0 ? (
            <ul className="py-1.5">
              {results.map((item) => (
                <li key={item.href}>
                  <Link
                    href={item.href}
                    onClick={() => { setOpen(false); setQuery(""); }}
                    className="flex items-center gap-3 px-3 py-2 text-[13.5px] text-ink hover:bg-mist no-underline transition-colors"
                  >
                    <span className="font-medium">{item.label}</span>
                    {item.desc && <span className="text-muted text-[12px] truncate">{item.desc}</span>}
                  </Link>
                </li>
              ))}
            </ul>
          ) : (
            <div className="px-4 py-5 text-center text-[13px] text-muted">
              {query.trim() ? `Không tìm thấy "${query}"` : "Nhập từ khoá để tìm kiếm chức năng..."}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
