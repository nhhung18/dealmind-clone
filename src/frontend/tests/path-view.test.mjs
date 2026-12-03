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

const calls = [];
const action = (name) => async (...args) => { calls.push([name, ...args]); return { ok: true }; };
const PathView = load("../components/app/admin/PathView.tsx", {
  "../PageShell": { default: ({ title, children, aside }) => h("main", {}, h("h1", {}, title), aside, children) },
  "../kit": {
    Badge: ({ children }) => h("span", {}, children),
    EmptyState: ({ title, desc }) => h("p", {}, title, " ", desc),
  },
  "./form": {
    BTN_PRIMARY: "", BTN_SECONDARY: "", HINT: "",
    ConfirmDelete: () => null, Dialog: ({ children }) => h("div", {}, children),
    Feedback: () => null, Flash: () => null, LoadError: ({ message }) => message ? h("p", { role: "alert" }, message) : null,
    SelectField: () => null, TextAreaField: () => null, TextField: () => null,
  },
  "@/app/actions/admin": Object.fromEntries(["createLesson", "createStage", "deleteLesson", "deleteStage",
    "moveLesson", "moveStage", "updateLesson", "updateStage"].map((n) => [n, action(n)])),
}).default;

const path = {
  scenarios: [{ id: "s1", name: "Khách hỏi giá", project_name: "Sunrise" }],
  documents: [{ project_id: "P1", id: "bang-hang", title: "Bảng hàng", project_name: "Sunrise" }],
  stages: [
    { id: "a", position: 1, code: "C1", name: "Nắm sản phẩm", goal: "Thuộc bảng hàng", practice_scenario_id: null,
      practice_scenario_name: null, required_sessions: 2, min_score: 65,
      lessons: [{ id: "l1", position: 1, title: "Đọc bảng hàng", project_id: "P1", document_id: "bang-hang", document_title: "Bảng hàng" },
                { id: "l2", position: 2, title: "Văn hoá công ty", project_id: null, document_id: null, document_title: null }] },
    { id: "b", position: 2, code: "C2", name: "Xử lý phản đối", goal: "Không né câu giá", practice_scenario_id: "s1",
      practice_scenario_name: "Khách hỏi giá", required_sessions: 3, min_score: 70, lessons: [] },
  ],
};

test("renders stages in order with lessons, document links and practice requirements", () => {
  const html = renderToStaticMarkup(h(PathView, { path }));
  assert.ok(html.indexOf("Nắm sản phẩm") < html.indexOf("Xử lý phản đối"));
  assert.match(html, /1\. Đọc bảng hàng/);
  assert.match(html, /Đọc tài liệu: Bảng hàng/);
  assert.match(html, /Sale tự đánh dấu xong/);
  assert.match(html, /Không yêu cầu luyện/);
  assert.match(html, /Khách hỏi giá<\/b>: đủ\s*(<!-- -->)?\s*<b[^>]*>3<\/b>/);
  assert.match(html, /Chưa có bài học/);
  // Chặng đầu không lên được, chặng cuối không xuống được.
  assert.match(html, /disabled=""[^>]*aria-label="Đưa chặng C1 lên"/);
  assert.match(html, /disabled=""[^>]*aria-label="Đưa chặng C2 xuống"/);
});

test("empty path and load errors are shown honestly", () => {
  assert.match(renderToStaticMarkup(h(PathView, { path: { ...path, stages: [] } })), /Chưa có chặng nào/);
  const failed = renderToStaticMarkup(h(PathView, { path: null, loadError: "Không tải được lộ trình huấn luyện." }));
  assert.match(failed, /role="alert"/);
  assert.doesNotMatch(failed, /Thêm chặng/);
});
