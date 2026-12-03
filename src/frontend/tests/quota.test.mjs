import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { test } from "node:test";
import vm from "node:vm";
import ts from "typescript";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";

const require = createRequire(import.meta.url);
function load(path, imports = {}, globals = {}) {
  const module = { exports: {} };
  vm.runInNewContext(ts.transpileModule(readFileSync(new URL(path, import.meta.url), "utf8"), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX },
  }).outputText, { module, exports: module.exports, Response, FormData,
    require: name => imports[name] ?? require(name), ...globals });
  return module.exports;
}
const messages = [
  "Đã hết hạn mức tài khoản hoạt động của công ty",
  "Đã hết dung lượng lưu trữ của công ty",
  "Đã hết hạn mức phiên luyện trong tháng của công ty Mã hỗ trợ: abc",
  "Đã hết hạn mức nhận dạng giọng nói trong tháng",
  "Đã hết hạn mức tổng hợp giọng nói trong tháng",
  "Đã hết hạn mức xử lý kịch bản trong tháng",
  "Đã hết hạn mức nạp tài liệu trong tháng",
];

test("all individual service limits open a popup; internal budget and operational errors do not sell an upgrade", () => {
  const events = [];
  const quota = load("../lib/quota.ts", {}, {
    window: { dispatchEvent: event => events.push(event) },
    CustomEvent: class { constructor(type, options) { this.type = type; this.detail = options.detail; } },
  });
  for (const message of messages) assert.equal(quota.reportQuotaError(429, message), true);
  assert.equal(events.length, 7);
  assert.ok(events.every(e => e.type === quota.QUOTA_EVENT));
  for (const message of ["Too many requests", "Công ty đã đạt số tác vụ AI đồng thời cho phép", "Có chi phí chưa định giá trong tháng", "Đã hết ngân sách AI của công ty trong tháng", undefined]) {
    assert.equal(quota.reportQuotaError(429, message), false);
  }
  assert.equal(quota.reportQuotaError(503, messages[0]), false);
  assert.equal(events.length, 7);
});

test("add/unlock preflight uses fresh own-tenant active quota and fails closed when unavailable", async () => {
  let metric = { used: 14, limit: 15, status: "available" }, role = "company_admin", calls = 0;
  const actions = load("../app/actions/admin-users.ts", {
    "next/cache": { revalidatePath() {} },
    "@/lib/session.server": { getSession: async () => ({ role, token: "private" }) },
    "@/lib/backend.server": { backendFetch: async (path, options) => {
      calls++;
      assert.equal(path, "/api/v1/auth/quota");
      assert.deepEqual({ ...options }, { token: "private" });
      return metric ? Response.json({ metrics: { active_users: metric } }) : null;
    } },
  });
  assert.equal((await actions.checkUserCapacity()).ok, true);
  metric = { used: 15, limit: 15, status: "exhausted" };
  const full = await actions.checkUserCapacity();
  assert.equal(full.status, 429);
  assert.match(full.error, /15\/15/);
  metric = { used: 16, limit: 15, status: "exhausted" };
  assert.equal((await actions.checkUserCapacity()).status, 429);
  metric = { used: 15, limit: null, status: "unlimited" };
  assert.equal((await actions.checkUserCapacity()).ok, true);
  metric = { used: 0, limit: 0, status: "exhausted" };
  assert.equal((await actions.checkUserCapacity()).status, 429);
  metric = null;
  assert.equal((await actions.checkUserCapacity()).ok, false);
  const count = calls;
  role = "lead";
  assert.equal((await actions.checkUserCapacity()).ok, false);
  assert.equal(calls, count);
});

test("race-time API rejections keep quota status and message for both creation and unlock", async () => {
  const actions = load("../app/actions/admin-users.ts", {
    "next/cache": { revalidatePath() { assert.fail("must not report success"); } },
    "@/lib/session.server": { getSession: async () => ({ role: "company_admin", token: "private" }) },
    "@/lib/backend.server": { backendFetch: async () => Response.json({ detail: messages[0] }, { status: 429 }) },
  });
  for (const result of [await actions.createUser({}), await actions.updateUser("00000000-0000-0000-0000-000000000001", { is_active: true })]) {
    assert.equal(result.ok, false);
    assert.equal(result.status, 429);
    assert.match(result.error, /hạn mức tài khoản/);
  }
});

test("only company admin gets the upgrade link; lead sees usage and sale contacts admin", () => {
  for (const role of ["company_admin", "lead", "trainee"]) {
    const { default: Dialog } = load("../components/app/QuotaDialog.tsx", {
      react: { useState: () => [messages[0], () => {}], useEffect() {} },
      "next/link": { default: "a" },
      "@/lib/quota": { QUOTA_EVENT: "test" },
      "./admin/form": { Dialog: ({ title, children }) => createElement("dialog", { "aria-label": title }, children) },
    });
    const html = renderToStaticMarkup(createElement(Dialog, { role }));
    assert.equal(html.includes('href="/cong-ty/goi-dich-vu"'), role === "company_admin");
    assert.equal(html.includes('href="/lead/goi-dich-vu"'), role === "lead");
    assert.ok(html.includes(messages[0]));
  }
});

test("recognition and recording storage failures notify the dialog and remain errors", async () => {
  const notified = [];
  const voice = load("../lib/practice-voice.ts", {
    "./quota": { reportQuotaError: (...args) => notified.push(args) },
  }, { fetch: async url => Response.json({ error: url.includes("transcribe") ? messages[3] : messages[1] }, { status: 429 }) });
  await assert.rejects(voice.transcribePracticeAudio(new Blob(["audio"]), new AbortController().signal), /hạn mức nhận dạng/);
  await assert.rejects(voice.uploadTurnAudio(1, 2, new Blob(["audio"])), /dung lượng/);
  assert.deepEqual(notified.map(args => [...args]), [[429, messages[3]], [429, messages[1]]]);
});

test("lead document preview and save notify quota errors without returning a success", async () => {
  const calls = [];
  const docs = load("../components/app/lead/ProjectDocuments.tsx", {
    "@/lib/quota": { reportQuotaError: (...args) => calls.push(args) },
    "@/lib/admin": {}, "../NotificationBell": {}, "../FileViewer": {}, "../admin/form": {}, "../trainee/DocText": {},
    "next/link": { default: "a" },
  }, { fetch: async () => Response.json({ detail: messages[1] }, { status: 429 }) });
  for (const path of ["/preview", ""]) await assert.rejects(docs.documentRequest(path, { method: "POST" }), /dung lượng/);
  assert.deepEqual(calls.map(args => [...args]), [[429, messages[1]], [429, messages[1]]]);
});

test("server-action feedback triggers the quota dialog while keeping its inline error", () => {
  const calls = [];
  const { Feedback } = load("../components/app/admin/form.tsx", {
    react: { useEffect: effect => effect() },
    "@/lib/quota": { reportQuotaError: (...args) => calls.push(args) },
  });
  const html = renderToStaticMarkup(createElement(Feedback, { result: { ok: false, status: 429, error: messages[0] } }));
  assert.ok(html.includes('role="alert"') && html.includes(messages[0]));
  assert.deepEqual(calls.map(args => [...args]), [[429, messages[0]]]);
});
