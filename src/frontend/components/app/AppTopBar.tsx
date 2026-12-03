"use client";

import { usePathname } from "next/navigation";
import Link from "next/link";
import { PageNotifications } from "./NotificationBell";
import SearchBar from "./SearchBar";
import { APP_NAV, isActive } from "@/lib/app-nav";
import { TOURS, openTour } from "@/lib/onboarding";
import type { Role } from "@/lib/roles";
import { ROLE_META } from "@/lib/roles";
import { logout } from "@/app/actions/auth";
import { Settings, LogOut, CircleHelp } from "lucide-react";
import { useState, useEffect, useRef } from "react";

function initialsOf(name: string) {
  return name
    .split(" ")
    .slice(-2)
    .map((w) => w[0])
    .join("")
    .toUpperCase();
}

function ProfileDropdown({
  name,
  email,
  role,
}: {
  name: string;
  email: string;
  role: Role;
}) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const meta = ROLE_META[role];

  useEffect(() => {
    function handleClick(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    }
    if (open) document.addEventListener("mousedown", handleClick);
    return () => document.removeEventListener("mousedown", handleClick);
  }, [open]);

  return (
    <div ref={ref} className="relative">
      <button
        onClick={() => setOpen((v) => !v)}
        aria-label="Tài khoản"
        aria-expanded={open}
        className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-blue-soft font-mono text-[12px] font-bold text-blue hover:ring-2 hover:ring-blue/30 transition-all"
      >
        {initialsOf(name)}
      </button>

      {open && (
        <div className="profile-popover absolute top-full right-0 mt-1.5 z-50 w-[220px] rounded-xl border border-line bg-paper shadow-[var(--dm-shadow-luxury)] overflow-hidden">
          {/* Identity block */}
          <div className="flex flex-col items-center gap-1.5 px-4 py-4 border-b border-line">
            <span className="grid h-10 w-10 place-items-center rounded-full bg-blue-soft font-mono text-[14px] font-bold text-blue">
              {initialsOf(name)}
            </span>
            <span className="text-[13.5px] font-semibold text-ink text-center leading-tight">{name}</span>
            <span className="font-mono text-[11.5px] text-muted text-center truncate w-full">{email}</span>
            <span className="mt-0.5 inline-block rounded-full border border-blue/20 bg-blue-soft px-2 py-0.5 font-mono text-[11px] font-medium text-blue">
              {meta.label}
            </span>
          </div>

          {/* Actions */}
          <div className="py-1.5">
            <Link
              href={`${meta.home}/bao-mat`}
              onClick={() => setOpen(false)}
              className="flex items-center gap-2.5 px-4 py-2 text-[13px] text-ink2 hover:bg-mist hover:text-ink no-underline transition-colors"
            >
              <Settings className="h-3.5 w-3.5 shrink-0" />
              Bảo mật tài khoản
            </Link>
          </div>

          <div className="border-t border-line p-2">
            <form action={logout}>
              <button
                type="submit"
                className="w-full flex items-center justify-center gap-2 rounded-lg border border-line px-3 py-1.5 text-[13px] font-medium text-ink2 hover:border-flag-edge hover:bg-mist hover:text-flag transition-colors"
              >
                <LogOut className="h-3.5 w-3.5 shrink-0" />
                Đăng xuất
              </button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

export default function AppTopBar({
  role,
  name,
  email,
  onMenuOpen,
  drawerOpen,
  onDrawerToggle,
}: {
  role: Role;
  name: string;
  email: string;
  onMenuOpen?: () => void;
  drawerOpen?: boolean;
  onDrawerToggle?: () => void;
}) {
  const pathname = usePathname();

  let activeLabel = "";
  let activeGroupTitle = "";
  let activeGroupFirstHref = "";
  // Use longest-prefix match so dynamic sub-routes (e.g. /admin/cong-ty/[id]) show breadcrumb
  let bestMatchLen = 0;
  for (const group of APP_NAV[role] ?? []) {
    const navGroup = group.items.filter((i) => i.placement !== "account");
    for (const item of navGroup) {
      const exact = isActive(item.href, pathname);
      const prefixMatch = !exact && pathname.startsWith(item.href + "/");
      if ((exact || prefixMatch) && item.href.length >= bestMatchLen) {
        activeLabel = item.label;
        activeGroupTitle = group.title;
        activeGroupFirstHref = navGroup[0]?.href ?? item.href;
        bestMatchLen = item.href.length;
      }
    }
  }

  return (
    <header className="app-topbar sticky top-0 z-40 flex h-[60px] shrink-0 items-center gap-3 border-b border-line bg-paper px-4 sm:px-6">
      {/* Hamburger — mobile only */}
      {onMenuOpen && (
        <button
          type="button"
          onClick={onMenuOpen}
          aria-label="Mở menu"
          className="lg:hidden grid h-8 w-8 shrink-0 place-items-center rounded-lg border border-line text-ink2 hover:border-blue/30 hover:text-ink transition-colors"
        >
          <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.9" aria-hidden="true">
            <path d="M4 7h16M4 12h16M4 17h16" strokeLinecap="round" />
          </svg>
        </button>
      )}

      {/* Desktop sidebar expand — shown when drawer is collapsed */}
      {onDrawerToggle && drawerOpen === false && (
        <button
          type="button"
          onClick={onDrawerToggle}
          aria-label="Mở rộng menu"
          className="hidden lg:grid h-8 w-8 shrink-0 place-items-center rounded-lg border border-line text-ink2 hover:border-blue/30 hover:bg-mist hover:text-ink transition-colors"
        >
          <svg viewBox="0 0 24 24" className="h-[18px] w-[18px]" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true">
            <rect x="3" y="3" width="18" height="18" rx="3" />
            <path d="M9 3v18" />
            <path d="M14 12l3-3M14 12l3 3" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </button>
      )}

      {/* Breadcrumb — desktop only, group is clickable */}
      <nav aria-label="Breadcrumb" className="hidden lg:flex flex-1 items-center gap-1 text-[13px]">
        {activeGroupTitle && (
          <>
            <Link
              href={activeGroupFirstHref}
              className="rounded px-1 py-0.5 text-muted transition-colors hover:text-ink"
            >
              {activeGroupTitle}
            </Link>
            <span className="select-none text-line" aria-hidden="true">/</span>
          </>
        )}
        {activeLabel && (
          <span className="px-1 font-medium text-ink">{activeLabel}</span>
        )}
      </nav>

      {/* Mobile spacer */}
      <div className="flex-1 lg:hidden" />

      {/* Right actions */}
      <div className="flex items-center gap-2">
        {TOURS[role].length > 0 && (
          <button
            type="button"
            onClick={openTour}
            aria-label="Hướng dẫn"
            title="Xem lại hướng dẫn sử dụng"
            className="flex h-8 shrink-0 items-center gap-1.5 rounded-lg border border-line px-2 text-[13px] font-medium text-ink2 transition-colors hover:border-blue/30 hover:bg-mist hover:text-ink sm:px-2.5"
          >
            <CircleHelp className="h-[18px] w-[18px]" aria-hidden="true" />
            <span className="hidden sm:inline">Hướng dẫn</span>
          </button>
        )}
        <SearchBar role={role} />
        <PageNotifications />
        <ProfileDropdown name={name} email={email} role={role} />
      </div>
    </header>
  );
}
