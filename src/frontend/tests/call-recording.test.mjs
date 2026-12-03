import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { test } from "node:test";
import vm from "node:vm";
import ts from "typescript";
import { createElement as h } from "react";
import { renderToStaticMarkup } from "react-dom/server";

const require = createRequire(import.meta.url);
const source = path => readFileSync(new URL(path, import.meta.url), "utf8");
function load(path) {
  const module = { exports: {} };
  vm.runInNewContext(ts.transpileModule(source(path), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX },
  }).outputText, { module, exports: module.exports, require });
  return module.exports;
}

const CallRecording = load("../components/app/CallRecording.tsx").default;

test("chưa tải MP3 cho tới khi người dùng bấm nghe lại", () => {
  const html = renderToStaticMarkup(h(CallRecording, { sessionId: 7, className: "px-4" }));
  assert.match(html, /Ghi âm cuộc gọi/);
  assert.match(html, /Nghe lại cả cuộc gọi/);
  assert.doesNotMatch(html, /<audio|download=/);
});

test("proxy chỉ mở cho lead/sale và chuyển số lượt thiếu tiếng", () => {
  const route = source("../app/api/session-audio/[session]/recording/route.ts");
  assert.match(route, /session\.role === "lead" \? "lead" : session\.role === "trainee" \? "trainee" : null/);
  assert.match(route, /\/api\/v1\/\$\{area\}\/sessions\/\$\{sessionId\}\/recording/);
  assert.match(route, /X-Recording-Missing-Turns/);
});

test("trình phát chỉ hiện ở phiên gọi đã kết thúc trên trang lead và sale", () => {
  for (const page of ["lead/tham-dinh", "trainee/bao-cao", "trainee/lich-su"]) {
    assert.match(source(`../app/(app)/${page}/page.tsx`), /S\.channel === "voice" && S\.ended_at && \(\s*<CallRecording key=\{S\.id\} sessionId=\{S\.id\}/);
  }
});
