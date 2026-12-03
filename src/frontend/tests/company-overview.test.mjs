import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { test } from "node:test";
import vm from "node:vm";
import ts from "typescript";
import { createElement as h } from "react";
import { renderToStaticMarkup } from "react-dom/server";

const require = createRequire(import.meta.url);
function load(path, imports = {}) {
  const module = { exports: {} };
  vm.runInNewContext(ts.transpileModule(readFileSync(new URL(path, import.meta.url), "utf8"), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX },
  }).outputText, { module, exports: module.exports, require: name => imports[name] ?? require(name) });
  return module.exports;
}
const link = { default: ({ href, children, ...props }) => h("a", { href, ...props }, children) };
const platform = load("../lib/platform.ts");
const nav = load("../lib/app-nav.ts");
const QuotaPanel = load("../components/app/QuotaPanel.tsx", { "@/lib/platform": platform }).default;
const ColumnChart = load("../components/app/ColumnChart.tsx").default;
const Overview = load("../components/app/admin/CompanyOverview.tsx", {
  "next/link": link,
  "../PageShell": { default: ({ title, children, aside }) => h("main", {}, h("h1", {}, title), aside, children) },
  "../ColumnChart": { default: ColumnChart }, "../QuotaPanel": { default: QuotaPanel },
  "../kit": { Badge: ({ children }) => h("span", {}, children) },
  "./form": { LoadError: ({ message }) => message ? h("p", { role: "alert" }, message) : null },
}).default;
const company = { name: "Công ty thử nghiệm", is_active: true, user_count: 14, admin_count: 1, project_count: 5, document_count: 6, session_count: 10 };
const analytics = { session_count: 10, scored_count: 8, finalized_count: 6, review_pending_count: 2,
  average_machine_score: 72.5, daily_sessions: [{ date: "2026-10-11", sessions: 0 }, { date: "2026-10-12", sessions: 3 }] };

test("company overview renders real activity and scoring charts without the old function hub", () => {
  const html = renderToStaticMarkup(h(Overview, { company, analytics, quota: null }));
  assert.match(html, /Nhịp luyện tập/);
  assert.match(html, /12: 3 · 2026-10-12 · UTC\+7/);
  assert.match(html, /11\/10 – 12\/10/);
  assert.match(html, /60% phiên đã chốt điểm/);
  assert.match(html, /Đã chốt điểm: 6 phiên/);
  assert.match(html, /Điểm tạm: 2 phiên/);
  assert.match(html, /Chưa có điểm: 2 phiên/);
  assert.doesNotMatch(html, /Chức năng quản trị|Đăng ký theo tháng|goi-dich-vu|NaN|Infinity/);
});

test("overview has honest empty and failed states, and preserves remaining service quota", () => {
  const empty = renderToStaticMarkup(h(Overview, { company: { ...company, session_count: 0 }, analytics: {
    ...analytics, session_count: 0, scored_count: 0, finalized_count: 0, daily_sessions: [], average_machine_score: null,
  }, quota: null }));
  assert.match(empty, /Chưa có phiên luyện trong 14 ngày gần nhất/);
  assert.match(empty, /aria-label="Chưa có phiên luyện"/);
  assert.doesNotMatch(empty, /NaN|Infinity|100%/);
  const failed = renderToStaticMarkup(h(Overview, { company: null, analytics: null, quota: null, error: "Chưa tải được số liệu", quotaError: "Chưa tải được hạn mức" }));
  assert.match(failed, /role="alert"/);
  assert.doesNotMatch(failed, /Nhịp luyện tập|Đang hoạt động/);
  const quota = { plan: { name: "Standard" }, unpriced_events: 0, metrics: {
    sessions_month: { used: 50, limit: 250, remaining: 200, status: "available" },
  } };
  const html = renderToStaticMarkup(h(Overview, { company, analytics, quota }));
  assert.match(html, /20% đã sử dụng/);
  assert.match(html, /Còn lại: 200/);
});

test("company billing remains reachable in the new sidebar footer, outside primary navigation", () => {
  const AppNav = load("../components/app/AppNav.tsx", {
    "next/link": link, "next/navigation": { usePathname: () => "/cong-ty" },
    "@/components/Logo": { default: () => null }, "./Icon": { default: () => null },
    "@/app/actions/auth": { logout() {} }, "@/lib/app-nav": nav, "@/lib/roles": load("../lib/roles.ts"),
  }).default;
  const html = renderToStaticMarkup(h(AppNav, { role: "company_admin", name: "Quản trị", email: "admin@example.vn",
    drawerOpen: true, mobileOpen: false, onMobileClose() {}, onDrawerToggle() {}, desktopWidth: "254px", hydrated: true }));
  const primary = html.match(/<nav\b[\s\S]*?<\/nav>/)[0];
  const account = html.slice(html.indexOf("</nav>"));
  assert.doesNotMatch(primary, /goi-dich-vu/);
  assert.match(primary, /Tổng quan công ty/);
  assert.match(account, /href="\/cong-ty\/goi-dich-vu"/);
  assert.match(html, /aria-label="Thu gọn menu"/);
  assert.doesNotMatch(html, /Công ty thử nghiệm/);
  assert.equal(nav.findNavItem("company_admin", "/cong-ty/goi-dich-vu").placement, "account");
});

test("company workspace theme is limited to company admins and keeps the shared authenticated layout", async () => {
  let role = "company_admin";
  const AppShell = load("../components/app/AppShell.tsx", {
    "./AppNav": { default: () => h("nav", {}, "Điều hướng") },
    "./AppTopBar": { default: () => h("header", {}, "Thanh công cụ") },
    "./OnboardingTour": { default: () => null },
  }).default;
  const AppLayout = load("../app/(app)/layout.tsx", {
    "next/navigation": { redirect: () => { throw new Error("unexpected redirect"); } },
    "next/headers": { headers: async () => new Map() },
    "@/lib/roles": load("../lib/roles.ts"),
    "@/lib/session.server": { getSession: async () => ({ role, name: "Quản trị", email: "admin@example.vn", token: "server-token" }) },
    "@/lib/backend.server": { backendFetch: async path => ({ ok: true, json: async () => path.endsWith("/me")
      ? { role, email: "admin@example.vn", tenant_id: "COMPANY" } : [] }) },
    "@/components/app/AppShell": { default: AppShell },
    "@/components/app/QuotaDialog": { default: () => null },
    "@/components/app/NotificationBell": { NotificationProvider: ({ children }) => children },
  }).default;
  for (const expectedRole of ["company_admin", "lead", "trainee", "admin"]) {
    role = expectedRole;
    const html = renderToStaticMarkup(await AppLayout({ children: h("p", {}, "Nội dung riêng") }));
    assert.equal(html.includes("company-console"), role === "company_admin");
    assert.equal(html.includes("platform-console"), role === "admin");
    assert.doesNotMatch(html.match(/^<div\b[^>]*>/)[0], /company-console|platform-console/);
    if (role === "company_admin") assert.match(html, /<nav>Điều hướng<\/nav><div class="[^"]*company-console/);
    if (role === "admin") assert.match(html, /<nav>Điều hướng<\/nav><div class="[^"]*platform-console/);
    assert.match(html, /<main[^>]*><p>Nội dung riêng<\/p><\/main>/);
  }
});
