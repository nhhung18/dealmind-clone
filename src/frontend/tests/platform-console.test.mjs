import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";
import vm from "node:vm";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import ts from "typescript";

const require = createRequire(import.meta.url);
const root = fileURLToPath(new URL("../", import.meta.url));

function harness({ states, write = async () => ({ ok: true }), now, globals = {} } = {}) {
  const cache = new Map(), transitions = [];
  let index = 0, refreshes = 0;
  const react = states ? { ...React,
    useState(initial) {
      const key = index++;
      if (!(key in states)) states[key] = initial;
      return [states[key], value => { states[key] = typeof value === "function" ? value(states[key]) : value; }];
    },
    useTransition: () => [false, callback => transitions.push(callback())],
  } : React;
  const DateClass = now ? class extends Date { constructor(...args) { super(...(args.length ? args : [now])); } } : Date;
  function load(relative) {
    const file = resolve(root, relative);
    if (cache.has(file)) return cache.get(file);
    const module = { exports: {} };
    vm.runInNewContext(ts.transpileModule(readFileSync(file, "utf8"), {
      compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX },
    }).outputText, { module, exports: module.exports, Date: DateClass, URLSearchParams, ...globals,
      FormData: class extends FormData { constructor(values) { super(); for (const [key, value] of Object.entries(values ?? {})) this.set(key, value); } },
      require(name) {
        if (name === "react") return react;
        if (name === "next/link") return { default: ({ children, ...props }) => React.createElement("a", props, children) };
        if (name === "next/navigation") return { useRouter: () => ({ refresh: () => refreshes++ }) };
        if (name === "@/app/actions/platform") return { platformWrite: write };
        if (name.startsWith("@/") || name.startsWith(".")) {
          const base = name.startsWith("@/") ? resolve(root, name.slice(2)) : resolve(dirname(file), name);
          const path = [base + ".ts", base + ".tsx", base + "/index.ts"].find(existsSync);
          return load(path);
        }
        return require(name);
      },
    });
    cache.set(file, module.exports);
    return module.exports;
  }
  return { load, render: (component, props) => { index = 0; return component(props); }, transitions, refreshes: () => refreshes };
}

function nodes(element) {
  if (!element || typeof element !== "object") return [];
  if (Array.isArray(element)) return element.flatMap(nodes);
  return [element, ...nodes(element.props?.children)];
}
const find = (element, predicate) => nodes(element).find(predicate);
const input = (element, name) => find(element, node => node.props?.name === name);
const views = "components/app/admin/PlatformViews.tsx";
const summary = { requests: 0, errors: 0, running: 0, stale: 0, unpriced: 0, estimated_cost_usd: "0", p95_ms: null, input_tokens: 0, output_tokens: 0, voice_seconds: 0 };
const usage = { since: "2026-10-11T17:00:00Z", until: "2026-10-12T16:59:59.999Z", summary, companies: [], services: [], daily: [], alerts: [] };

test("revenue displays real collections separately from test and unknown; pagination preserves filters", () => {
  const h = harness();
  const View = h.load("components/app/admin/RevenueView.tsx").default;
  const data = { since: "2026-10-01", until: "2026-10-13", mode: "all", total: 5, offset: 0, limit: 1,
    totals: [{ currency: "VND", source: "stripe_test", amount_minor: "8933358", transactions: 3 },
      { currency: "USD", source: "manual", amount_minor: "1999", transactions: 1 },
      { currency: "USD", source: "stripe_unknown", amount_minor: "500", transactions: 1 }],
    daily: [{ date: "2026-10-12", currency: "VND", source: "stripe_test", amount_minor: "6983997", transactions: 2 },
      { date: "2026-10-13", currency: "VND", source: "stripe_test", amount_minor: "1949361", transactions: 1 },
      { date: "2026-10-13", currency: "USD", source: "manual", amount_minor: "1999", transactions: 1 }],
    items: [{ id: "1", tenant_id: "A/B", company_name: "Company A", reference: "in_evidence", source: "stripe_test",
      amount_minor: "1949361", currency: "VND", paid_on: "2026-10-13", period_start: "2026-10-12", period_end: "2026-11-12", note: null,
      plan_code: "PLAN_STANDARD", plan_name: "Gói Tiêu Chuẩn" }] };
  const tree = h.render(View, { data, filters: { tenant_id: "A/B", since: data.since, until: data.until } });
  const html = renderToStaticMarkup(tree);
  assert.match(html, /0 ₫/);
  assert.match(html, /8\.933\.358 ₫/);
  assert.match(html, /Tiền thu theo ngày/);
  assert.match(html, /6\.983\.997 ₫/);
  assert.match(html, /Chưa xác minh/);
  assert.match(html, /in_evidence/);
  assert.match(html, /Gói dịch vụ/);
  assert.match(html, /Gói Tiêu Chuẩn/);
  assert.match(html, /PLAN_STANDARD/);
  assert.doesNotMatch(html, /Stripe test|Stripe thật/);
  assert.match(html, />Stripe<\/span>/);
  assert.match(html, /href="\/admin\/cong-ty\/A%2FB"/);
  assert.match(html, /revenue_tenant_id=A%2FB/);
  assert.match(html, /revenue_offset=1/);
  assert.match(html, /revenue_limit=1/);
  assert.match(html, /name="revenue_mode"/);
  assert.match(html, /action="\/admin#doanh-thu"/);
  const firstPage = h.render(View, { data, filters: { tenant_id: "A/B", offset: "0" } });
  assert.equal(find(firstPage, node => node.type === "details").props.open, true);
});

test("revenue exact minor-unit formatting handles amounts above JavaScript safe integers and empty results", () => {
  const h = harness();
  const { paymentAmount } = h.load("lib/platform.ts");
  assert.equal(paymentAmount("9007199254740993", "VND"), "9.007.199.254.740.993 ₫");
  assert.equal(paymentAmount("9007199254740993", "USD"), "90.071.992.547.409,93 USD");
  const View = h.load("components/app/admin/RevenueView.tsx").default;
  const html = renderToStaticMarkup(h.render(View, { data: { since: "2026-10-01", until: "2026-10-13", mode: "real", total: 0, offset: 0, limit: 50, totals: [], daily: [], items: [] } }));
  assert.match(html, /Chưa có giao dịch trong bộ lọc này/);
  assert.doesNotMatch(html, /Trang sau|Trang trước|NaN|Infinity/);
});

test("revenue chart keeps real, test and unknown separate, uses calendar spacing and switches currencies", () => {
  const h = harness({ states: {} });
  const Chart = h.load("components/app/admin/RevenueChart.tsx").default;
  const daily = [
    { date: "2026-10-01", currency: "VND", source: "manual", amount_minor: "300", transactions: 1 },
    { date: "2026-10-01", currency: "VND", source: "stripe_live", amount_minor: "200", transactions: 1 },
    { date: "2026-10-02", currency: "VND", source: "stripe_test", amount_minor: "900", transactions: 1 },
    { date: "2026-10-11", currency: "VND", source: "stripe_unknown", amount_minor: "100", transactions: 1 },
    { date: "2026-10-11", currency: "USD", source: "stripe_live", amount_minor: "1999", transactions: 1 },
  ];
  const data = { since: "2026-10-01", until: "2026-10-13", daily, totals: daily };
  let tree = h.render(Chart, { data });
  let html = renderToStaticMarkup(tree);
  assert.match(html, /2026-10-01 · Tiền thu thật: 500 ₫/);
  assert.match(html, /2026-10-02 · Thử nghiệm: 900 ₫/);
  assert.match(html, /2026-10-11 · Chưa xác minh: 100 ₫/);
  assert.match(html, /Thử nghiệm/);
  assert.doesNotMatch(html, /19,99 USD/);
  const bars = nodes(tree).filter(node => node.type === "rect");
  const realBars = bars.filter(node => node.props["aria-label"].includes("Tiền thu thật"));
  assert.ok(Math.abs((realBars[2].props.x - realBars[1].props.x) / (realBars[1].props.x - realBars[0].props.x) - 9) < 0.0001);
  find(tree, node => node.type === "select").props.onChange({ target: { value: "USD" } });
  tree = h.render(Chart, { data });
  html = renderToStaticMarkup(tree);
  assert.match(html, /19,99 USD/);
  assert.doesNotMatch(html, /500 ₫|900 ₫/);
});

test("dashboard embeds revenue without a second page shell and reports revenue fetch failure honestly", () => {
  const h = harness();
  const Dashboard = h.load("components/app/admin/PlatformDashboardView.tsx").default;
  const revenue = { since: "2026-10-01", until: "2026-10-13", mode: "all", total: 0, offset: 0, limit: 50, totals: [], daily: [], items: [] };
  let html = renderToStaticMarkup(React.createElement(Dashboard, { dashboard: null, usage: null, revenue }));
  assert.equal((html.match(/<h1\b/g) ?? []).length, 1);
  assert.match(html, /id="doanh-thu"/);
  assert.match(html, /Tiền thu theo ngày/);
  html = renderToStaticMarkup(React.createElement(Dashboard, { dashboard: null, usage: null, revenue: null, revenueError: "Không tải được doanh thu" }));
  assert.match(html, /Không tải được doanh thu/);
  assert.doesNotMatch(html, /Tiền thu ghi nhận|0 ₫/);
  const { APP_NAV } = h.load("lib/app-nav.ts");
  assert.ok(APP_NAV.admin.every(group => group.items.every(item => item.href !== "/admin/doanh-thu")));
});

test("usage date inputs keep UTC+7 dates and tenant, quick ranges contain exactly 7 and 30 days", () => {
  const fields = { "usage-since": { value: "" }, "usage-until": { value: "" } };
  const h = harness({ states: {}, now: "2026-10-11T17:30:00Z", globals: { document: { getElementById: id => fields[id] } } });
  const { UsageView } = h.load(views);
  const tree = h.render(UsageView, { data: usage, filters: { tenant_id: "tenant-A" } });
  assert.equal(input(tree, "since").props.defaultValue, "2026-10-12");
  assert.equal(input(tree, "until").props.defaultValue, "2026-10-12");
  assert.equal(input(tree, "tenant_id").props.defaultValue, "tenant-A");
  for (const [label, since] of [["Hôm nay", "2026-10-12"], ["7 ngày", "2026-10-06"], ["30 ngày", "2026-09-13"]]) {
    find(tree, node => node.type === "button" && node.props.children === label).props.onClick();
    assert.equal(fields["usage-since"].value, since);
    assert.equal(fields["usage-until"].value, "2026-10-12");
  }
});

test("limit inputs show GB and minutes and preserve existing values when saved unchanged", () => {
  const h = harness();
  const { LimitFields, limitsOf } = h.load(views);
  const { LIMIT_MAX } = h.load("lib/platform.ts");
  for (const [bytes, seconds] of [[3221225472, 180000], [524288000, 59], [20971520, 1], [12345678901, 61],
                                [LIMIT_MAX.storage_bytes, LIMIT_MAX.voice_seconds_month]]) {
    const tree = h.render(LimitFields, { limits: { storage_bytes: bytes, voice_seconds_month: seconds, budget_usd: "105.00000000" } });
    const storage = input(tree, "storage_bytes").props;
    const voice = input(tree, "voice_seconds_month").props;
    assert.equal(storage.label, "Dung lượng (GB)");
    assert.equal(voice.label, "Nhận giọng nói (phút / tháng)");
    assert.equal(storage.defaultValue, bytes / 1024 ** 3);
    assert.equal(voice.defaultValue, seconds / 60);
    assert.equal(storage.max, LIMIT_MAX.storage_bytes / 1024 ** 3);
    assert.equal(voice.max, LIMIT_MAX.voice_seconds_month / 60);
    assert.equal(storage.step, "any");
    assert.equal(voice.step, "any");
    const form = new FormData();
    form.set("storage_bytes", storage.defaultValue);
    form.set("voice_seconds_month", voice.defaultValue);
    form.set("budget_usd", input(tree, "budget_usd").props.defaultValue);
    const saved = limitsOf(form);
    assert.equal(saved.storage_bytes, bytes);
    assert.equal(saved.voice_seconds_month, seconds);
    assert.equal(saved.budget_usd, "105.00000000");
  }
  const form = new FormData();
  form.set("storage_bytes", "0.5");
  form.set("voice_seconds_month", "1.5");
  assert.equal(limitsOf(form).storage_bytes, 536870912);
  assert.equal(limitsOf(form).voice_seconds_month, 90);
  form.set("extra_storage_bytes", "0");
  form.set("extra_voice_seconds_month", "0.25");
  assert.equal(limitsOf(form, "extra_").storage_bytes, 0);
  assert.equal(limitsOf(form, "extra_").voice_seconds_month, 15);
  assert.equal(limitsOf(new FormData()).storage_bytes, null);
  const empty = h.render(LimitFields, { limits: { storage_bytes: null, voice_seconds_month: 0 }, prefix: "extra_" });
  assert.equal(input(empty, "extra_storage_bytes").props.defaultValue, "");
  assert.equal(input(empty, "extra_voice_seconds_month").props.defaultValue, 0);
});

test("plan submission converts GB and minutes before sending to the backend", async () => {
  const calls = [];
  const h = harness({ states: { 2: "new" }, write: async (...args) => { calls.push(args); return { ok: true }; } });
  const { PlansView } = h.load(views);
  const tree = h.render(PlansView, { plans: [], rates: [], access: "owner" });
  find(tree, node => node.type === "form").props.onSubmit({ preventDefault() {}, currentTarget: {
    code: "PLAN_CUSTOM", name: "Custom", currency: "VND", price_minor: "1000000", is_active: "on",
    storage_bytes: "3", voice_seconds_month: "3000", sessions_month: "800", budget_usd: "105",
  } });
  await Promise.all(h.transitions);
  assert.equal(calls[0][0], "/api/v1/platform/plans");
  assert.equal(calls[0][2].limits.storage_bytes, 3221225472);
  assert.equal(calls[0][2].limits.voice_seconds_month, 180000);
  assert.equal(calls[0][2].limits.sessions_month, 800);
});

test("profile submission preserves retention settings absent from the form and refreshes on success", async () => {
  const calls = [];
  const h = harness({ states: { 0: "profile" }, write: async (...args) => { calls.push(args); return { ok: true }; } });
  const Panel = h.load("components/app/admin/CompanyProfilePanel.tsx").default;
  const profile = { status: "active", access_state: "available", limits: {}, effective_limits: {}, extra_limits: {}, audio_retention_days: 30, data_retention_days: 90 };
  const tree = h.render(Panel, { company: { id: "A", name: "A" }, profile, plans: [], access: "owner" });
  find(tree, node => node.type === "form").props.onSubmit({ preventDefault() {}, currentTarget: { status: "active", contact_name: "Contact Name", reason: "Update contact" } });
  await Promise.all(h.transitions);
  assert.equal(calls[0][0], "/api/v1/platform/tenants/A/profile");
  assert.equal(calls[0][1], "PATCH");
  assert.equal(calls[0][2].contact_name, "Contact Name");
  assert.equal(Object.hasOwn(calls[0][2], "audio_retention_days"), false);
  assert.equal(Object.hasOwn(calls[0][2], "data_retention_days"), false);
  assert.equal(h.refreshes(), 1);
});

test("rate units recompute submitted USD, allow zero and use verified Gemini TTS token prices", () => {
  const h = harness({ states: { 3: "avatar", 4: "dealmind", 6: "seconds", 7: "0.15" } });
  const { PlansView } = h.load(views);
  let tree = h.render(PlansView, { plans: [], rates: [], access: "owner" });
  assert.equal(input(tree, "usd_per_unit").props.value, "0.000041666667");
  input(tree, "unit").props.onChange({ target: { value: "requests" } });
  tree = h.render(PlansView, { plans: [], rates: [], access: "owner" });
  assert.equal(input(tree, "usd_per_unit").props.value, "0.15");
  const preset = nodes(tree).find(node => node.type === "select" && !node.props.name);
  const gemini = nodes(preset).find(node => node.type === "option" && String(node.props.value).startsWith("Google Gemini TTS Output"));
  preset.props.onChange({ target: { value: gemini.props.value } });
  tree = h.render(PlansView, { plans: [], rates: [], access: "owner" });
  assert.equal(input(tree, "unit").props.value, "output_tokens");
  assert.equal(input(tree, "usd_per_unit").props.value, "0.00001");
  const inputPreset = nodes(preset).find(node => node.type === "option" && String(node.props.value).startsWith("Google Gemini TTS Input"));
  preset.props.onChange({ target: { value: inputPreset.props.value } });
  tree = h.render(PlansView, { plans: [], rates: [], access: "owner" });
  assert.equal(input(tree, "unit").props.value, "input_tokens");
  assert.equal(input(tree, "usd_per_unit").props.value, "0.0000005");
  const { ratePerUnit, rateUnits, LIMIT_MAX } = h.load("lib/platform.ts");
  assert.equal(ratePerUnit("0", "input_tokens"), "0");
  assert.equal(ratePerUnit("", "seconds"), "");
  assert.equal(ratePerUnit("0.40", "seconds"), "0.000111111111");
  assert.equal(ratePerUnit("0.00000001", "input_tokens"), "");
  assert.equal(ratePerUnit("1000001", "requests"), "");
  assert.deepEqual(Array.from(rateUnits("tts", "gemini")), ["input_tokens", "output_tokens"]);
  assert.ok(rateUnits("scenario", "openai").includes("cache_write_tokens"));
  assert.ok(!rateUnits("scenario", "gemini").includes("cache_write_tokens"));
  assert.equal(LIMIT_MAX.concurrent_jobs, 10000);
});

test("verified GPT and STT presets submit the same prices as the FinOps catalog", () => {
  const h = harness({ states: {} });
  const { PlansView } = h.load(views);
  let tree = h.render(PlansView, { plans: [], rates: [], access: "owner" });
  const preset = nodes(tree).find(node => node.type === "select" && !node.props.name);
  for (const [prefix, value] of [
    ["OpenAI GPT-5.6 Terra Input", "0.000002"], ["OpenAI GPT-5.6 Terra Cache write", "0.0000025"],
    ["OpenAI GPT-5.6 Terra Output", "0.000012"], ["OpenAI GPT-4.1 Output", "0.000008"],
    ["OpenAI GPT-4.1-mini Input", "0.0000004"], ["OpenAI GPT-4.1-mini Cache", "0.0000001"],
    ["OpenAI GPT-4.1-mini Output", "0.0000016"], ["ElevenLabs Scribe STT", "0.000061111111"],
    ["Google Gemini 2.5 Flash Output", "0.0000025"],
  ]) {
    const option = nodes(preset).find(node => node.type === "option" && String(node.props.value).startsWith(prefix));
    assert.ok(option, prefix);
    preset.props.onChange({ target: { value: option.props.value } });
    tree = h.render(PlansView, { plans: [], rates: [], access: "owner" });
    assert.equal(input(tree, "usd_per_unit").props.value, value);
  }
});

test("future notices display scheduled and expired notices do not display active", () => {
  const h = harness({ now: "2026-10-12T00:00:00Z" });
  const { NoticesView } = h.load(views);
  const notice = { id: "a", title: "Scheduled", body: "Maintenance", tenant_id: null, level: "info", starts_at: "2026-10-13T00:00:00Z", expires_at: "2026-10-14T00:00:00Z", cancelled_at: null };
  const html = renderToStaticMarkup(React.createElement(NoticesView, { notices: [notice], access: "viewer" }));
  assert.match(html, /Đã lên lịch/);
  assert.doesNotMatch(html, /Đang phát sóng/);
  const expired = renderToStaticMarkup(React.createElement(NoticesView, { notices: [{ ...notice, starts_at: "2026-10-10T00:00:00Z", expires_at: "2026-10-12T00:00:00Z" }], access: "viewer" }));
  assert.match(expired, /Đã hết hạn/);
  assert.doesNotMatch(expired, /Đang phát sóng/);
});

test("reconciliation sends exact decimal and reason, closes only after success callback", () => {
  const event = { id: "event-id", tenant_id: "A", service: "tts", provider: "gemini", model: "tts", status: "success", cost_usd: null, expires_at: "2026-10-01T00:00:00Z" };
  const calls = [];
  const states = { 0: event };
  const h = harness({ states });
  const { UsageEvents } = h.load("components/app/admin/OperationsDetails.tsx");
  const feedback = React.createElement("p", { role: "alert" }, "Không thể lưu đối soát");
  const props = { events: [event], canReconcile: true, pending: false, feedback, onReconcile: (...args) => calls.push(args) };
  const tree = h.render(UsageEvents, props);
  assert.equal(find(find(tree, node => node.type === "form"), node => node.props?.role === "alert"), feedback);
  find(tree, node => node.type === "form").props.onSubmit({ preventDefault() {}, currentTarget: { cost_usd: "0.12345678", reason: " Provider invoice " } });
  assert.equal(calls[0][0], "event-id");
  assert.deepEqual(JSON.parse(JSON.stringify(calls[0][1])), { cost_usd: "0.12345678", reason: "Provider invoice" });
  assert.equal(states[0].id, "event-id");
  calls[0][2]();
  assert.equal(states[0], null);
  const viewerTree = h.render(UsageEvents, { ...props, canReconcile: false });
  assert.equal(find(viewerTree, node => node.type === "button").props.disabled, true);
});

test("audit shows field diffs only for actual profile/admin pairs, not a list of changed field names", () => {
  const states = { 0: { id: "audit-id", action: "company.profile", changes: { contact_name: ["Old contact", "New contact"], request_id: "request-id" } } };
  const h = harness({ states });
  const { AuditView } = h.load(views);
  const data = { items: [], offset: 0, limit: 50, total: 0 };
  let html = renderToStaticMarkup(h.render(AuditView, { data }));
  assert.match(html, /Trước thay đổi/);
  assert.match(html, /Old contact/);
  assert.match(html, /New contact/);
  states[0] = { id: "audit-id", action: "tenant.users.updated", changes: { fields: ["email", "full_name"] } };
  html = renderToStaticMarkup(h.render(AuditView, { data }));
  assert.match(html, /không có snapshot trước\/sau/);
  assert.doesNotMatch(html, /Trước thay đổi/);
  states[0] = { id: "audit-id", action: "operator.update", changes: { before: { access: "viewer" }, after: { access: "support" }, request_id: "request-id" } };
  html = renderToStaticMarkup(h.render(AuditView, { data }));
  assert.match(html, /Trước thay đổi/);
  assert.match(html, /Sau thay đổi/);
  assert.match(html, /request-id/);
});

test("trace filters and cloud link use configured host and UTC+7 dates", () => {
  const h = harness();
  const { AiTracingView } = h.load("components/app/admin/AiTracingView.tsx");
  const html = renderToStaticMarkup(React.createElement(AiTracingView, { filters: {}, data: {
    configuration: { configured: true, enabled: true, host: "https://us.cloud.langfuse.com", environment: "test" },
    items: [], since: usage.since, until: usage.until, limit: 50,
  } }));
  assert.match(html, /href="https:\/\/us.cloud.langfuse.com"/);
  assert.match(html, /name="since"[^>]*value="2026-10-12"/);
});

test("usage bars preserve exact small costs, zero values and unpriced warnings when switching metric", () => {
  const h = harness({ states: {} });
  const Chart = h.load("components/app/admin/UsageChart.tsx").default;
  const data = { ...usage, companies: [
    { ...summary, tenant_id: "DEMO", estimated_cost_usd: "0.015247", requests: 17, unpriced: 8 },
    { ...summary, tenant_id: "ZERO", estimated_cost_usd: "0", requests: 34 },
  ] };
  let tree = h.render(Chart, { data, group: "companies" });
  let html = renderToStaticMarkup(tree);
  assert.match(html, /\$0,015247/);
  assert.match(html, /8 lượt chưa định giá/);
  assert.match(html, /width:100%/);
  assert.match(html, /width:0%/);
  assert.match(html, /href="\/admin\/cong-ty\/DEMO"/);
  find(tree, node => node.type === "button" && node.props.children === "Lượt gọi").props.onClick();
  tree = h.render(Chart, { data, group: "companies" });
  html = renderToStaticMarkup(tree);
  assert.match(html, /DEMO: 17/);
  assert.match(html, /width:50%/);
  assert.ok(html.indexOf("ZERO") < html.indexOf("DEMO"));
  assert.equal(data.companies[0].tenant_id, "DEMO");
});

test("daily usage columns keep actual date spacing and remain valid for a single zero point", () => {
  const h = harness({ states: {} });
  const Chart = h.load("components/app/admin/UsageChart.tsx").default;
  const data = { ...usage, daily: ["2026-10-01", "2026-10-02", "2026-10-11"].map(date => ({ ...summary, date, estimated_cost_usd: "0.01", requests: 1 })) };
  const tree = h.render(Chart, { data, group: "daily" });
  const bars = nodes(tree).filter(node => node.type === "rect");
  const firstGap = bars[1].props.x - bars[0].props.x;
  const secondGap = bars[2].props.x - bars[1].props.x;
  assert.ok(Math.abs(secondGap / firstGap - 9) < 0.0001);
  const html = renderToStaticMarkup(h.render(Chart, { data: { ...usage, daily: [{ ...summary, date: "2026-10-01" }] }, group: "daily" }));
  assert.doesNotMatch(html, /NaN|Infinity/);
  assert.match(html, /ngày UTC/);
  assert.match(html, /height="0"/);
  const empty = renderToStaticMarkup(h.render(Chart, { data: usage, group: "daily" }));
  assert.match(empty, /Chưa có dữ liệu sử dụng/);
  assert.doesNotMatch(empty, /<rect/);
});
