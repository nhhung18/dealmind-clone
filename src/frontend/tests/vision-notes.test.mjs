import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import vm from "node:vm";
import ts from "typescript";

const jsx = (type, props) => ({ type, props });
const module = { exports: {} };
vm.runInNewContext(ts.transpileModule(readFileSync(new URL("../components/app/VisionNotes.tsx", import.meta.url), "utf8"), {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX } }).outputText, {
  module, exports: module.exports,
  require(name) { if (name === "react/jsx-runtime") return { jsx, jsxs: jsx, Fragment: "fragment" }; throw new Error(name); },
});
const text = (node) => Array.isArray(node) ? node.map(text).join("") : node && typeof node === "object"
  ? text(node.props?.children ?? null) : typeof node === "string" || typeof node === "number" ? String(node) : "";

test("camera notes show per-turn Agent notes, are marked as not scored, and hide without camera data", () => {
  const VisionNotes = module.exports.default;
  assert.equal(VisionNotes({ review: null }), null);
  const shown = text(VisionNotes({ review: { status: "ok", generated_by: "llm", turns_analyzed: 3, overall: "Bạn giữ giao tiếp mắt tốt.",
    notes: [{ turn_no: 4, kind: "away", note: "Bạn nhìn ra ngoài 60% số khung hình khi khách hỏi về sổ.", advice: "Nhìn camera khi trả lời." }] } }));
  for (const part of ["Ghi chú từ camera", "3 lượt đã phân tích", "không tính điểm", "Agent viết", "Lượt 4", "Nhìn ra ngoài khung",
    "khi khách hỏi về sổ", "Gợi ý: Nhìn camera", "Ảnh đã được xoá sau khi phân tích"]) {
    assert.ok(shown.includes(part), part);
  }
  assert.match(text(VisionNotes({ review: { status: "ok", generated_by: "code", turns_analyzed: 1, overall: "", notes: [] } })), /hệ thống tự ghi/);
});
