import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { test } from "node:test";
import vm from "node:vm";
import ts from "typescript";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";

const require = createRequire(import.meta.url);
function load(path, imports) {
  const module = { exports: {} };
  vm.runInNewContext(ts.transpileModule(readFileSync(new URL(path, import.meta.url), "utf8"), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX },
  }).outputText, { module, exports: module.exports, Response, URL, require: name => imports[name] ?? require(name) });
  return module.exports;
}

function api(role = "company_admin", response = Response.json({ url: "https://checkout.stripe.com/test" })) {
  const calls = [];
  const route = load("../app/api/billing/[action]/route.ts", {
    "@/lib/session.server": { getSession: async () => role ? { role, token: "server-token" } : null },
    "@/lib/backend.server": { backendFetch: async (...args) => { calls.push(args); return response; } },
  });
  return { calls, call: (action = "checkout", body = { plan_code: "PLAN_STANDARD" }, origin = "http://localhost:3000") => route.POST(
    new Request(`http://localhost:3000/api/billing/${action}`, { method: "POST", headers: { origin, "Content-Type": "application/json" }, body: JSON.stringify(body) }),
    { params: Promise.resolve({ action }) }) };
}

test("billing proxy enforces origin, company-admin role, and allowed actions before calling backend", async () => {
  for (const [role, status] of [[null, 401], ["lead", 403], ["trainee", 403], ["admin", 403]]) {
    const route = api(role);
    assert.equal((await route.call()).status, status);
    assert.equal(route.calls.length, 0);
  }
  const route = api();
  assert.equal((await route.call("checkout", {}, "https://foreign.test")).status, 403);
  assert.equal((await route.call("webhook")).status, 404);
  assert.equal((await route.call("checkout", null)).status, 422);
  assert.equal(route.calls.length, 0);
});

test("billing proxy keeps backend token server-side and does not cache payment sessions", async () => {
  const route = api();
  const response = await route.call();
  assert.equal(response.status, 200);
  assert.equal(response.headers.get("Cache-Control"), "private, no-store");
  assert.equal((await response.json()).url, "https://checkout.stripe.com/test");
  assert.equal(route.calls[0][0], "/api/v1/billing/checkout");
  assert.equal(route.calls[0][1].token, "server-token");
  assert.equal(route.calls[0][1].body.plan_code, "PLAN_STANDARD");
});

test("Stripe failures remain errors instead of reporting a successful purchase", async () => {
  for (const response of [null, Response.json({ detail: "Thanh toán đang đối soát" }, { status: 409 }), Response.json({}, { status: 503 })]) {
    const result = await api("company_admin", response).call();
    assert.equal(result.status, response?.status ?? 503);
    assert.equal(typeof (await result.json()).error, "string");
  }
});

test("upgrade proxy requires company admin and forwards the selected plan with server credentials", async () => {
  const denied = api("lead");
  assert.equal((await denied.call("upgrade", { plan_code: "PLAN_ENTERPRISE" })).status, 403);
  assert.equal(denied.calls.length, 0);
  const route = api();
  assert.equal((await route.call("upgrade", { plan_code: "PLAN_ENTERPRISE" })).status, 200);
  assert.equal(route.calls[0][0], "/api/v1/billing/upgrade");
  assert.equal(route.calls[0][1].body.plan_code, "PLAN_ENTERPRISE");
  assert.equal(route.calls[0][1].token, "server-token");
});

test("Stripe return handler redirects only to the company billing page, without granting a plan", () => {
  const route = load("../app/api/payments/stripe/return/route.ts", {});
  for (const checkout of ["success", "cancel", "https://evil.test"]) {
    const response = route.GET(new Request(`http://localhost:3000/api/payments/stripe/return?checkout=${checkout}&next=https://evil.test`));
    const destination = new URL(response.headers.get("location"));
    assert.equal(destination.origin, "http://localhost:3000");
    assert.equal(destination.pathname, "/cong-ty/goi-dich-vu");
    assert.equal(destination.searchParams.get("checkout"), checkout === "cancel" ? "cancel" : "success");
  }
});

test("company billing shows individual service allowances and hides internal cost", () => {
  const platform = load("../lib/platform.ts", {});
  const BillingView = load("../components/app/BillingView.tsx", {
    "next/navigation": { useRouter: () => ({ refresh() {} }) },
    "./admin/form": { BTN_PRIMARY: "", BTN_SECONDARY: "" },
    "@/lib/platform": platform,
  }).default;
  const QuotaPanel = load("../components/app/QuotaPanel.tsx", { "@/lib/platform": platform }).default;
  const data = { subscription: null, checkout_enabled: true, plan_code: null, plans: [
    { code: "PLAN_STANDARD", name: "Standard", price_minor: 2490000, currency: "VND", limits: { sessions_month: 250, storage_bytes: 209715200, voice_seconds_month: 36000, concurrent_jobs: 5, budget_usd: "5" } },
  ] };
  for (const admin of [true, false]) {
    const html = renderToStaticMarkup(createElement(BillingView, { data, admin }));
    assert.doesNotMatch(html, /Ngân sách AI|Tác vụ AI đồng thời|Dung lượng \(byte\)/);
    assert.equal(html.includes("5 USD"), false);
    assert.equal(html.includes("200 MB"), admin);
    assert.equal(html.includes("10 giờ"), admin);
    assert.equal(html.includes("Standard"), admin);
    assert.equal(html.includes("ĐĂNG KÝ THEO THÁNG"), admin);
    assert.equal(html.includes("Cập nhật thanh toán"), admin);
    assert.equal(html.includes("Đăng ký qua Stripe"), admin);
    const subscribed = renderToStaticMarkup(createElement(BillingView, { data: { ...data,
      subscription: { status: "active", has_subscription: true, paid_until: null, cancel_at_period_end: false },
    }, admin }));
    assert.equal(subscribed.includes("Quản lý thanh toán"), admin);
    if (!admin) assert.doesNotMatch(subscribed, /<button/);
  }
  const quota = { plan: null, unpriced_events: 1, metrics: {
    sessions_month: { used: 1, limit: 250, remaining: 249, status: "available" },
    storage_bytes: { used: 10485760, limit: 209715200, remaining: 199229440, status: "available" },
    voice_seconds_month: { used: "3600", limit: 36000, remaining: "32400", status: "available" },
    concurrent_jobs: { used: 0, limit: 5, remaining: 5, status: "available" },
    budget_usd: { used: "1", limit: "5", remaining: "4", status: "unknown" },
  } };
  const customer = renderToStaticMarkup(createElement(QuotaPanel, { data: quota, showInternalLimits: false }));
  assert.doesNotMatch(customer, /Ngân sách AI|Tác vụ AI đồng thời|Dung lượng \(byte\)/);
  assert.doesNotMatch(customer, /Hạn mức AI dùng chung|chưa định giá|ngân sách/);
  assert.match(customer, /Còn lại: 249/);
  assert.match(customer, /10 MB \/ 200 MB/);
  assert.match(customer, /Còn lại: 190 MB/);
  assert.match(customer, /1 giờ \/ 10 giờ/);
  assert.match(customer, /Còn lại: 9 giờ/);
  assert.match(customer, /10% đã sử dụng/);
  assert.match(customer, /aria-valuenow="10"/);
  const internal = renderToStaticMarkup(createElement(QuotaPanel, { data: quota }));
  assert.match(internal, /Ngân sách AI/);
  assert.match(internal, /Tác vụ AI đồng thời/);
  assert.match(internal, /ngân sách còn lại chưa thể xác nhận/);
});

test("quota progress handles finite, exceeded, unlimited, zero and unknown limits", () => {
  const platform = load("../lib/platform.ts", {});
  const QuotaPanel = load("../components/app/QuotaPanel.tsx", { "@/lib/platform": platform }).default;
  function render(used, limit, status = "available") {
    return renderToStaticMarkup(createElement(QuotaPanel, { data: { plan: null, unpriced_events: 0,
      metrics: { sessions_month: { used, limit, remaining: limit === null || used === null ? null : Math.max(0, limit - used), status } },
    } }));
  }
  for (const [used, limit, percent, color] of [[0, 100, 0, "bg-teal"], [0.4, 100, 0, "bg-teal"], [0.99, 100, 0, "bg-teal"], [1, 100, 1, "bg-teal"], [1.9, 100, 1, "bg-teal"], [42, 100, 42, "bg-teal"], [85, 100, 85, "bg-warn"], [125, 100, 125, "bg-flag"]]) {
    const html = render(used, limit);
    assert.match(html, new RegExp(`${percent}% đã sử dụng`));
    assert.match(html, new RegExp(`aria-valuenow="${Math.min(100, percent)}"`));
    assert.match(html, new RegExp(`width:${Math.min(100, percent)}%`));
    assert.match(html, new RegExp(color));
  }
  for (const [used, limit, status, label] of [[0, 0, "exhausted", "Không bao gồm"], [null, 100, "unknown", "Chưa xác định"], [5, 100, "unknown", "Chưa xác định"], [null, null, "unknown", "Chưa xác định"]]) {
    const html = render(used, limit, status);
    assert.match(html, new RegExp(label));
    assert.doesNotMatch(html, /role="progressbar"|% đã sử dụng|NaN|Infinity/);
  }
  const unlimited = render(13, null);
  assert.equal((unlimited.match(/Không giới hạn/g) ?? []).length, 1);
  assert.match(unlimited, /0% đã sử dụng/);
  assert.doesNotMatch(unlimited, /Không tính|role="progressbar"/);
  assert.match(unlimited, /Đã sử dụng: 13 \/ Không giới hạn/);
  assert.doesNotMatch(unlimited, /Còn lại:/);
});

test("quota shares the monthly reset date once and preserves genuinely different reset dates", () => {
  const platform = load("../lib/platform.ts", {});
  const QuotaPanel = load("../components/app/QuotaPanel.tsx", { "@/lib/platform": platform }).default;
  const metrics = Object.fromEntries(["active_users", "storage_bytes", "sessions_month", "voice_seconds_month"].map(key => [key,
    { used: 1, limit: 100, remaining: 99, status: "available", resets_at: "2026-11-01T00:00:00Z" }]));
  const render = () => renderToStaticMarkup(createElement(QuotaPanel, { data: { plan: null, metrics, unpriced_events: 0 }, showInternalLimits: false }));
  assert.equal((render().match(/Kỳ mới:/g) ?? []).length, 1);
  assert.match(render(), /1\/11\/2026 UTC/);
  metrics.voice_seconds_month.resets_at = "2026-12-01T00:00:00Z";
  assert.match(render(), /1\/12\/2026 UTC/);
});

test("paid company admins can upgrade only eligible higher plans; leads have no payment actions", () => {
  const platform = load("../lib/platform.ts", {});
  const View = load("../components/app/BillingView.tsx", {
    "next/navigation": { useRouter: () => ({ refresh() {} }) },
    "./admin/form": { BTN_PRIMARY: "", BTN_SECONDARY: "" }, "@/lib/platform": platform,
  }).default;
  const data = { checkout_enabled: true, plan_code: "PLAN_STANDARD", upgrade_plan_codes: ["PLAN_ENTERPRISE"],
    subscription: { status: "active", has_subscription: true, cancel_at_period_end: false, paid_until: "2099-01-01T00:00:00Z" },
    plans: [["PLAN_FREE", 0], ["PLAN_STANDARD", 2490000], ["PLAN_ENTERPRISE", 6990000]].map(([code, price_minor]) =>
      ({ code, name: code, price_minor, currency: "VND", limits: {} })) };
  const render = (admin, upgrade_plan_codes = data.upgrade_plan_codes) => renderToStaticMarkup(createElement(View, { data: { ...data, upgrade_plan_codes }, admin }));
  const html = render(true);
  assert.match(html, /<button[^>]*disabled=""[^>]*>Đang sử dụng<\/button>/);
  assert.match(html, /<button[^>]*disabled=""[^>]*>Chưa thể đổi gói<\/button>/);
  assert.match(html, /<button(?![^>]*disabled)[^>]*>Nâng cấp gói<\/button>/);
  assert.doesNotMatch(render(true, []), />Nâng cấp gói<\/button>/);
  assert.doesNotMatch(render(false), /<button|Nâng cấp gói/);
});

test("quota formatting uses MB/GB and readable voice durations at unit boundaries", () => {
  const { formatQuotaValue } = load("../lib/platform.ts", {});
  for (const [value, label] of [[0, "0 MB"], [1, "< 0,01 MB"], [20971520, "20 MB"], [1073741824, "1 GB"], [1610612736, "1,5 GB"]]) {
    assert.equal(formatQuotaValue("storage_bytes", value), label);
  }
  for (const [value, label] of [[0, "0 giây"], [59, "59 giây"], [60, "1 phút"], [3661, "1 giờ 1 phút 1 giây"], [180000, "50 giờ"]]) {
    assert.equal(formatQuotaValue("voice_seconds_month", String(value)), label);
  }
  assert.equal(formatQuotaValue("sessions_month", 250), "250");
});

test("catalog offers Scale checkout or upgrade and keeps the signed renewal price", () => {
  const platform = load("../lib/platform.ts", {});
  const View = load("../components/app/BillingView.tsx", {
    "next/navigation": { useRouter: () => ({ refresh() {} }) },
    "./admin/form": { BTN_PRIMARY: "", BTN_SECONDARY: "" }, "@/lib/platform": platform,
  }).default;
  const plans = [["Standard", 3390000, "35", true], ["Enterprise", 10190000, "105", true], ["Scale", 29490000, "305", true]]
    .map(([name, price_minor, budget_usd, self_service]) => ({ code: name, name, price_minor, self_service,
      currency: "VND", limits: { active_users: 15, budget_usd, sessions_month: 250, voice_seconds_month: 36000,
        scenario_runs_month: 20, tts_characters_month: 50000, ingestion_tokens_month: 250000 } }));
  const data = { plans, plan_code: "Standard", checkout_enabled: true, upgrade_plan_codes: ["Enterprise", "Scale"],
    subscription: { status: "active", has_subscription: true, paid_until: "2099-01-01T00:00:00Z",
      price_minor: 2490000, currency: "VND" } };
  const html = renderToStaticMarkup(createElement(View, { data, admin: true }));
  for (const value of ["2.490.000", "3.390.000", "10.190.000", "29.490.000", "50.000", "250.000"]) assert.ok(html.includes(value));
  assert.match(html, /Giá gia hạn theo đăng ký hiện tại/);
  assert.doesNotMatch(html, /THEO HỢP ĐỒNG|Liên hệ quản trị nền tảng/);
  assert.doesNotMatch(html, /USD|Ngân sách AI|Hạn mức AI dùng chung/);
  assert.match(html, /Phiên luyện \/ tháng|Nhận giọng nói \/ tháng/);
  const scaleCard = html.slice(html.lastIndexOf('<section'));
  assert.match(scaleCard, />Scale</);
  assert.match(scaleCard, /<button(?![^>]*disabled)[^>]*>Nâng cấp gói<\/button>/);
  const checkoutHtml = renderToStaticMarkup(createElement(View, { data: { ...data, subscription: null }, admin: true }));
  const scaleCheckoutCard = checkoutHtml.slice(checkoutHtml.lastIndexOf('<section'));
  assert.match(scaleCheckoutCard, /<button(?![^>]*disabled)[^>]*>Đăng ký qua Stripe<\/button>/);
  const Panel = load("../components/app/QuotaPanel.tsx", { "@/lib/platform": platform }).default;
  const panel = renderToStaticMarkup(createElement(Panel, { showInternalLimits: false, data: {
    plan: { name: "Standard" }, unpriced_events: 0, metrics: {
      sessions_month: { used: 25, limit: 250, remaining: 225, status: "available" },
      voice_seconds_month: { used: 3600, limit: 36000, remaining: 32400, status: "available" },
      budget_usd: { used: "3", limit: "30", remaining: "27", status: "available" },
    },
  } }));
  assert.doesNotMatch(panel, /USD|Ngân sách AI|Hạn mức AI dùng chung/);
  assert.match(panel, /10% đã sử dụng/);
  assert.match(panel, /Phiên luyện \/ tháng|Nhận giọng nói \/ tháng/);
});
