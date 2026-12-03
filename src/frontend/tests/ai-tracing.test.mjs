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
const modules = new Map();
function load(file) {
  if (modules.has(file)) return modules.get(file);
  const module = { exports: {} };
  vm.runInNewContext(ts.transpileModule(readFileSync(file, "utf8"), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX },
  }).outputText, {
    module, exports: module.exports,
    require(name) {
      if (name === "next/link") return { default: ({ children, ...props }) => React.createElement("a", props, children) };
      if (name.startsWith("@/") || name.startsWith(".")) {
        const base = name.startsWith("@/") ? resolve(root, name.slice(2)) : resolve(dirname(file), name);
        return load([base + ".ts", base + ".tsx"].find(existsSync));
      }
      return require(name);
    },
  });
  modules.set(file, module.exports);
  return module.exports;
}
const { AiTracingView, AiTraceDetailView } = load(resolve(root, "components/app/admin/AiTracingView.tsx"));
const run = (id, parent_id = null, metadata = {}) => ({ id, trace_id: "root", parent_id, name: "customer", status: "success", started_at: "2026-10-10T00:00:00Z", latency_ms: 1234, metadata: { tenant_id: "A", session_id: "42", ...metadata } });

test("unconfigured tracing shows an honest empty state and usable filters", () => {
  const html = renderToStaticMarkup(React.createElement(AiTracingView, { filters: {}, data: {
    configuration: { enabled: false, configured: false, project: "test", environment: "test", last_error_at: null },
    connection: "not_configured", message: "Chưa cấu hình khóa Langfuse", items: [], limit: 50,
    since: "2026-10-03T00:00:00Z", until: "2026-10-10T00:00:00Z",
  } }));
  assert.match(html, /Chưa cấu hình khóa Langfuse/);
  assert.match(html, /Không tìm thấy vết thực thi AI nào/);
  assert.match(html, /method="get"/);
  assert.match(html, /name="session_id"/);
  assert.match(html, /name="status"/);
});

const Dashboard = load(resolve(root, "components/app/admin/PlatformDashboardView.tsx")).default;
const summary = { requests: 0, errors: 0, running: 0, stale: 0, unpriced: 0, estimated_cost_usd: "0", p95_ms: null, input_tokens: 0, output_tokens: 0, voice_seconds: 0 };
const usage = { since: "2026-10-01", until: "2026-10-11", summary, services: [], companies: [], daily: [], alerts: [] };
const dashboard = { tenant_count: 2, active_tenant_count: 1, user_count: 8, project_count: 3, document_count: 5, session_count: 12, review_pending_count: 2, tenants: [
  { id: "A", name: "Công ty A", is_active: true, session_count: 12, user_count: 8 },
] };

test("dashboard empty usage never invents revenue, service costs or requests", () => {
  const html = renderToStaticMarkup(React.createElement(Dashboard, { dashboard, usage }));
  assert.match(html, /Chưa có lượt sử dụng AI trong kỳ này/);
  assert.match(html, /Chưa có dữ liệu dịch vụ trong kỳ này/);
  assert.match(html, /Không có lượt sử dụng/);
  assert.doesNotMatch(html, /MRR|Margin|SLA|reqs|3\.42|99\.9/);
  assert.match(html, /aria-pressed="true"/);
});

test("dashboard load failure stays distinct from zero usage", () => {
  const html = renderToStaticMarkup(React.createElement(Dashboard, { dashboard: null, usage: null, error: "Mất kết nối" }));
  assert.match(html, /role="alert"/);
  assert.match(html, /Chưa tải được danh sách công ty/);
  assert.doesNotMatch(html, /\$0\.000|Chưa có công ty nào trong hệ thống|Không có lượt sử dụng/);
});

test("dashboard shows actual daily numbers, unpriced usage and a keyboard accessible table", () => {
  const html = renderToStaticMarkup(React.createElement(Dashboard, { dashboard, usage: {
    ...usage, summary: { ...summary, requests: 3, unpriced: 1, estimated_cost_usd: "0.125" },
    daily: [{ ...summary, date: "2026-10-10", requests: 3, input_tokens: 120, output_tokens: 30, estimated_cost_usd: "0.125" }],
    companies: [{ ...summary, tenant_id: "A", requests: 3, estimated_cost_usd: "0.125" }],
    services: [{ ...summary, service: "customer", requests: 3, estimated_cost_usd: "0.125" }],
  } }));
  assert.match(html, /\$0\.125/);
  assert.match(html, /1 lượt chưa định giá/);
  assert.match(html, /<summary[^>]*>Xem số liệu theo ngày/);
  assert.match(html, /<td[^>]*>150<\/td>/);
  assert.match(html, /scope="row"/);
  assert.match(html, /pathLength="1000"/);
});

test("trace detail renders parent levels, real usage, and bounded cyclic parents", () => {
  const runs = [run("root"), run("child", "root", { input_tokens: 10, output_tokens: 2, cost_usd: "0.001" }),
    run("grandchild", "child"), run("cycle-a", "cycle-b"), run("cycle-b", "cycle-a")];
  const html = renderToStaticMarkup(React.createElement(AiTraceDetailView, { data: { root: runs[0], runs, truncated: true } }));
  assert.match(html, /padding-left:24px/);
  assert.match(html, /padding-left:48px/);
  assert.match(html, /0.001 USD/);
  assert.match(html, /chỉ hiển thị tối đa 200 bước/);
  assert.doesNotMatch(html, /0 USD/);
  assert.match(html, /In <b class="text-ink">—<\/b>/);
});

test("trace detail never renders historical customer input or output", () => {
  const legacy = { ...run("root", null, { input_tokens: 124, output_tokens: 44 }),
    input: { messages: [{ content: "SECRET CUSTOMER DOCUMENT" }] },
    output: { transcript: "SECRET CUSTOMER RESPONSE" } };
  const html = renderToStaticMarkup(React.createElement(AiTraceDetailView, { data: { root: legacy, runs: [legacy], truncated: false } }));
  assert.doesNotMatch(html, /SECRET|Xem Prompt|Xem Phản hồi AI|Dữ liệu đầu vào|Dữ liệu đầu ra/);
  assert.match(html, /124/);
  assert.match(html, /44/);
});
