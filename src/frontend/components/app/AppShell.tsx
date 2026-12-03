"use client";

import { useState, useEffect } from "react";
import AppNav from "./AppNav";
import AppTopBar from "./AppTopBar";
import OnboardingTour from "./OnboardingTour";
import type { Role } from "@/lib/roles";

type Props = {
  role: Role;
  name: string;
  email: string;
  platformAccess?: string;
  consoleClass: string;
  children: React.ReactNode;
};

const DRAWER_WIDTH = 254;
const COLLAPSE_KEY = "dm-sidebar-collapsed";

function readCollapsed(): boolean {
  try { return window.localStorage.getItem(COLLAPSE_KEY) === "1"; } catch { return false; }
}
function writeCollapsed(v: boolean) {
  try { window.localStorage.setItem(COLLAPSE_KEY, v ? "1" : "0"); } catch { /* ok */ }
}

export default function AppShell({ role, name, email, platformAccess, consoleClass, children }: Props) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(true);
  const [hydrated, setHydrated] = useState(false);

  useEffect(() => {
    setDrawerOpen(!readCollapsed());
    setHydrated(true);
  }, []);

  const toggleDrawer = () => {
    setDrawerOpen((prev) => {
      const next = !prev;
      writeCollapsed(!next);
      return next;
    });
  };

  const desktopWidth = hydrated && drawerOpen ? `${DRAWER_WIDTH}px` : "0px";

  return (
    <>
      <AppNav
        role={role}
        name={name}
        email={email}
        platformAccess={platformAccess}
        mobileOpen={mobileOpen}
        onMobileClose={() => setMobileOpen(false)}
        drawerOpen={drawerOpen}
        onDrawerToggle={toggleDrawer}
        desktopWidth={desktopWidth}
        hydrated={hydrated}
      />
      <div className={`flex min-h-dvh min-w-0 flex-1 flex-col${consoleClass}`}>
        <AppTopBar
          role={role}
          name={name}
          email={email}
          onMenuOpen={() => setMobileOpen(true)}
          drawerOpen={drawerOpen}
          onDrawerToggle={toggleDrawer}
        />
        {children}
      </div>
      <OnboardingTour role={role} email={email} />
    </>
  );
}
