"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect } from "react";
import Logo from "@/components/Logo";
import Icon, { type IconName } from "./Icon";
import { APP_NAV, isActive, navItems } from "@/lib/app-nav";
import type { Role } from "@/lib/roles";

/* ── types ─────────────────────────────────────────────────────── */

type Props = {
  role: Role;
  name: string;
  email: string;
  platformAccess?: string;
  mobileOpen: boolean;
  onMobileClose: () => void;
  drawerOpen: boolean;
  onDrawerToggle: () => void;
  desktopWidth: string;
  hydrated: boolean;
};

/* ── constants ─────────────────────────────────────────────────── */

const DRAWER_WIDTH = 254;

/* ── Sidebar collapse/expand icon ──────────────────────────────── */

function SidebarToggleIcon({ open }: { open: boolean }) {
  return (
    <svg viewBox="0 0 24 24" className="h-[18px] w-[18px]" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true">
      {open ? (
        <>
          <rect x="3" y="3" width="18" height="18" rx="3" />
          <path d="M9 3v18" />
          <path d="M16 12l-3-3M16 12l-3 3" strokeLinecap="round" strokeLinejoin="round" />
        </>
      ) : (
        <>
          <rect x="3" y="3" width="18" height="18" rx="3" />
          <path d="M9 3v18" />
          <path d="M14 12l3-3M14 12l3 3" strokeLinecap="round" strokeLinejoin="round" />
        </>
      )}
    </svg>
  );
}

/* ── DrawerHeader ──────────────────────────────────────────────── */

function DrawerHeader({ open, onToggle }: { open: boolean; onToggle: () => void }) {
  return (
    <div className="flex items-center justify-between px-4 py-4" style={{ height: 56 }}>
      <div className={`overflow-hidden transition-[opacity,width] duration-200 ease-out ${open ? "w-auto opacity-100" : "w-0 opacity-0"}`}>
        <Link
          href="/"
          className="flex items-center gap-2 font-display text-[17px] font-bold tracking-[-0.02em] no-underline whitespace-nowrap"
        >
          <Logo className="h-8 w-auto" priority />
          <span className="text-blue">DealMind</span>
        </Link>
      </div>
      <button
        type="button"
        onClick={onToggle}
        aria-label={open ? "Thu gọn menu" : "Mở rộng menu"}
        className="grid h-8 w-8 shrink-0 place-items-center rounded-lg border border-line text-ink2 transition-colors hover:border-blue/30 hover:bg-mist hover:text-ink"
      >
        <SidebarToggleIcon open={open} />
      </button>
    </div>
  );
}

/* ── NavItem ───────────────────────────────────────────────────── */

function NavItemLink({
  href, icon, label, desc, active, onClick,
}: {
  href: string; icon: IconName; label: string; desc: string; active: boolean; onClick?: () => void;
}) {
  return (
    <Link
      href={href}
      aria-current={active ? "page" : undefined}
      title={desc}
      onClick={onClick}
      data-tour={href}
      className={`flex items-center gap-2.5 rounded-lg px-3 py-[9px] text-[14px] no-underline transition-all duration-150 ${
        active
          ? "bg-blue-soft font-semibold text-blue"
          : "font-medium text-ink hover:bg-mist"
      }`}
    >
      <Icon name={icon} className={`h-[18px] w-[18px] shrink-0 ${active ? "text-blue" : "text-ink2"}`} />
      <span className="min-w-0 flex-1 truncate">{label}</span>
    </Link>
  );
}

/* ── NavGroup ──────────────────────────────────────────────────── */

function NavGroup({ title, children, isFirst }: { title: string; children: React.ReactNode; isFirst: boolean }) {
  return (
    <div className={`py-1 ${!isFirst ? "border-t border-line mt-1 pt-2" : ""}`}>
      <p className="mb-1 px-3 text-[12px] font-medium text-muted">{title}</p>
      <div className="flex flex-col gap-0.5">{children}</div>
    </div>
  );
}

/* ── DrawerContent ─────────────────────────────────────────────── */

function DrawerContent({
  role, platformAccess, closeMobile,
}: {
  role: Role; platformAccess?: string; closeMobile?: () => void;
}) {
  const pathname = usePathname();

  const accountItems = navItems(role).filter((item) => item.placement === "account");

  return (
    <div className="flex h-full flex-col">
      <nav aria-label="Chức năng" className="flex-1 overflow-y-auto overscroll-contain px-2 py-1" style={{ transition: "all 0.3s ease-in-out" }}>
        {APP_NAV[role].map((group, gi) => (
          <NavGroup key={group.title} title={group.title} isFirst={gi === 0}>
            {group.items
              .filter(
                (item) =>
                  item.placement !== "account" &&
                  (item.href !== "/admin/quan-tri-vien" || platformAccess === "owner") &&
                  (item.href !== "/admin/ai-tracing" || ["owner", "support"].includes(platformAccess ?? "")),
              )
              .map((item) => (
                <NavItemLink
                  key={item.href}
                  href={item.href}
                  icon={item.icon}
                  label={item.label}
                  desc={item.desc}
                  active={isActive(item.href, pathname)}
                  onClick={closeMobile}
                />
              ))}
          </NavGroup>
        ))}
      </nav>

      {/* Account items (e.g. billing) — no user info, kept minimal */}
      {accountItems.length > 0 && (
        <div className="border-t border-line px-2 py-2">
          {accountItems.map((item) => (
            <NavItemLink
              key={item.href}
              href={item.href}
              icon={item.icon}
              label={item.label}
              desc={item.desc}
              active={isActive(item.href, pathname)}
              onClick={closeMobile}
            />
          ))}
        </div>
      )}
    </div>
  );
}

/* ── Main AppNav ───────────────────────────────────────────────── */

export default function AppNav(props: Props) {
  const { mobileOpen, onMobileClose, drawerOpen, onDrawerToggle, desktopWidth, hydrated } = props;
  const pathname = usePathname();

  // Close mobile drawer on navigate
  useEffect(() => {
    onMobileClose();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pathname]);

  // Lock body scroll when mobile drawer open
  useEffect(() => {
    if (!mobileOpen) return;
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onMobileClose(); };
    window.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = prev;
      window.removeEventListener("keydown", onKey);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mobileOpen]);

  const openWidth = `${DRAWER_WIDTH}px`;

  return (
    <>
      {/* ─── Desktop: Permanent sidebar ─────────────────────────── */}
      <aside
        aria-label="Sidebar"
        className="hidden lg:block sticky top-0 h-dvh shrink-0"
        style={{
          width: desktopWidth,
          transition: drawerOpen
            ? "width 225ms cubic-bezier(0.4, 0, 0.6, 1)"
            : "width 195ms cubic-bezier(0.4, 0, 0.6, 1)",
          overflow: "hidden",
          whiteSpace: "nowrap" as const,
        }}
      >
        <div
          className="flex h-full flex-col border-r border-line bg-paper"
          style={{ width: openWidth, minWidth: openWidth }}
        >
          <DrawerHeader open={drawerOpen} onToggle={onDrawerToggle} />
          <div className="mx-4 border-t border-line" />
          <DrawerContent
            role={props.role}
            platformAccess={props.platformAccess}
          />
        </div>
      </aside>

      {/* ─── Mobile: Temporary overlay drawer ───────────────────── */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden" role="dialog" aria-modal="true">
          <div
            className="absolute inset-0 bg-ink/40"
            style={{ animation: "dm-fade-in 200ms ease-out both" }}
            onClick={onMobileClose}
            aria-label="Đóng menu"
          />
          <div
            className="absolute inset-y-0 left-0 flex w-64 max-w-[85vw] flex-col border-r border-line bg-paper shadow-xl"
            style={{ animation: "dm-slide-in-left 250ms cubic-bezier(0.4, 0, 0.2, 1) both" }}
          >
            <DrawerHeader open onToggle={onMobileClose} />
            <div className="mx-4 border-t border-line" />
            <DrawerContent
              role={props.role}
              platformAccess={props.platformAccess}
              closeMobile={onMobileClose}
            />
          </div>
        </div>
      )}
    </>
  );
}
