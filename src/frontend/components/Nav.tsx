"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import Logo from "@/components/Logo";
import { NAV_ROUTES } from "@/lib/nav";

export default function Nav() {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    setOpen(false);
  }, [pathname]);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 12);
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    if (!open) return;
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => { document.body.style.overflow = prev; };
  }, [open]);

  return (
    <nav
      className={`sticky top-0 z-50 w-full transition-shadow duration-300 ${
        scrolled
          ? "bg-paper/95 backdrop-blur-md shadow-[0_1px_0_0_var(--dm-line)]"
          : "bg-transparent"
      }`}
    >
      <div className="wrap flex h-[72px] items-center justify-between">
        {/* Logo */}
        <Link
          href="/"
          className="flex shrink-0 items-center gap-2.5 font-display text-[18px] font-bold tracking-[-0.04em] no-underline"
        >
          <Logo className="h-9 w-auto" priority />
          <span className="text-blue">DealMind</span>
        </Link>

        {/* Pill nav — desktop — saasable navbar-10 style */}
        <div className="hidden min-[900px]:flex flex-1 justify-center px-8">
          <div className="flex items-center rounded-full bg-mist px-1 py-1 gap-0.5">
            {NAV_ROUTES.map((r) => {
              const active = pathname === r.href;
              return (
                <Link
                  key={r.href}
                  href={r.href}
                  aria-current={active ? "page" : undefined}
                  className={`rounded-full px-[18px] py-2 text-[14px] font-medium no-underline transition-all ${
                    active
                      ? "bg-paper text-ink shadow-sm"
                      : "text-ink hover:bg-blue/[0.04] hover:text-ink"
                  }`}
                >
                  {r.label}
                </Link>
              );
            })}
          </div>
        </div>

        {/* Actions */}
        <div className="flex items-center gap-2.5">
          {/* <Link
            href="/login"
            className="hidden min-[900px]:inline-flex items-center rounded-full border border-blue/30 px-5 py-2 text-[14px] font-semibold text-blue no-underline transition-all hover:border-blue hover:bg-blue-soft"
          >
            Đăng nhập
          </Link> */}
          <Link
            href="/login"
            className="hidden min-[900px]:inline-flex items-center rounded-full bg-blue px-5 py-2 text-[14px] font-semibold text-white no-underline transition-all hover:bg-blue-hi active:scale-[0.98]"
          >
            Đăng nhập
          </Link>

          {/* Mobile hamburger */}
          <button
            type="button"
            onClick={() => setOpen((v) => !v)}
            aria-expanded={open}
            aria-controls="menu-mobile"
            aria-label={open ? "Đóng menu" : "Mở menu"}
            className="grid h-9 w-9 shrink-0 place-items-center rounded-full border border-line text-muted transition-colors hover:border-blue-edge hover:text-blue min-[900px]:hidden"
          >
            <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.9" aria-hidden="true">
              {open ? (
                <path d="M6 6l12 12M18 6L6 18" strokeLinecap="round" />
              ) : (
                <path d="M4 7h16M4 12h16M4 17h16" strokeLinecap="round" />
              )}
            </svg>
          </button>
        </div>
      </div>

      {/* Mobile panel */}
      {open && (
        <div id="menu-mobile" className="border-t border-line bg-paper min-[900px]:hidden">
          <ul className="wrap flex list-none flex-col gap-0.5 py-3">
            {NAV_ROUTES.map((r) => {
              const active = pathname === r.href;
              return (
                <li key={r.href}>
                  <Link
                    href={r.href}
                    aria-current={active ? "page" : undefined}
                    className={`flex flex-col rounded-xl px-4 py-3 no-underline transition-colors ${
                      active ? "bg-mist" : "hover:bg-mist"
                    }`}
                  >
                    <span className="text-[14px] font-semibold text-ink">{r.label}</span>
                    <span className="text-sm leading-snug text-muted">{r.question}</span>
                  </Link>
                </li>
              );
            })}
            <li className="mt-2 flex gap-2 border-t border-line pt-3">
              {/* <Link
                href="/login"
                className="flex-1 flex items-center justify-center rounded-full border border-blue/30 px-4 py-2.5 text-[14px] font-semibold text-blue no-underline transition-all hover:bg-blue-soft"
              >
                Đăng nhập
              </Link> */}
              <Link
                href="/login"
                className="flex-1 flex items-center justify-center rounded-full bg-blue px-4 py-2.5 text-[14px] font-semibold text-white no-underline transition-all hover:bg-blue-hi"
              >
                Đăng nhập
              </Link>
            </li>
          </ul>
        </div>
      )}
    </nav>
  );
}
