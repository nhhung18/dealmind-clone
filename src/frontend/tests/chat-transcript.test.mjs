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

const ChatTranscript = load("../components/app/ChatTranscript.tsx", {
  "./kit": { Badge: ({ children }) => h("span", {}, children) },
  "@/lib/axes": load("../lib/axes.ts"),
}).default;

const turns = [
  { turn_no: 1, speaker: "customer", text: "Căn 2 phòng ngủ giá bao nhiêu em?", score: null, evidence: [], fact_checks: [] },
  { turn_no: 2, speaker: "sale", text: "Dạ căn 2PN từ 3,2 tỷ ạ.", score: 80, has_audio: true,
    evidence: [{ axis_key: "attitude", verdict: "good", note: "Trả lời thẳng." }], fact_checks: [] },
];
const render = props => renderToStaticMarkup(h(ChatTranscript, {
  sessionId: 7, turns, saleName: "Nguyễn Văn A", customerName: "Chị Lan", ...props,
}));

test("hiển thị đủ hai phía hội thoại với tên khách theo persona", () => {
  const html = render();
  assert.match(html, /Chị Lan/);
  assert.match(html, /Căn 2 phòng ngủ giá bao nhiêu em\?/);
  assert.match(html, /Nguyễn Văn A/);
  assert.match(html, /80 điểm · Điểm cộng/);
  assert.doesNotMatch(html, /Khách hàng AI/);
});

test("không chèn lượt demo và không có nhận xét chỉ lưu trên trình duyệt", () => {
  const html = render();
  assert.doesNotMatch(html, /lượt 99/);
  assert.doesNotMatch(html, /Thêm nhận xét/);
  assert.equal((html.match(/<li/g) ?? []).length, 2);
});

test("trình phát ghi âm chỉ hiện khi được bật", () => {
  assert.match(render(), /\/api\/session-audio\/7\/2/);
  assert.doesNotMatch(render({ audio: false }), /<audio/);
});

test("phiên chưa có lượt nói hiển thị thông báo trống", () => {
  assert.match(render({ turns: [] }), /chưa có lượt nói nào/);
});
