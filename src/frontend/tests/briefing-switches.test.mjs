import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import vm from "node:vm";
import ts from "typescript";

const options = { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX };
const jsx = (type, props) => ({ type, props });
const runtime = { jsx, jsxs: jsx, Fragment: "fragment" };

function load(path, require, extra = {}) {
  const module = { exports: {} };
  const source = readFileSync(new URL(path, import.meta.url), "utf8");
  vm.runInNewContext(ts.transpileModule(source, { compilerOptions: options }).outputText,
    { module, exports: module.exports, require, ...extra });
  return module.exports;
}
function expand(node) { return node && typeof node === "object" && typeof node.type === "function" ? expand(node.type(node.props)) : node; }
function nodes(node) {
  node = expand(node);
  if (Array.isArray(node)) return node.flatMap(nodes);
  if (!node || typeof node !== "object") return [];
  return [node, ...nodes(node.props?.children ?? null)];
}
function text(node) {
  node = expand(node);
  if (Array.isArray(node)) return node.map(text).join("");
  if (node && typeof node === "object") return text(node.props?.children ?? null);
  return typeof node === "string" || typeof node === "number" ? String(node) : "";
}

test("training choice tells the trainee whether the selected task has support documents", () => {
  const practiceTarget = load("../lib/practice-target.ts", () => ({}));
  const { default: TrainingChoice } = load("../components/app/trainee/TrainingChoice.tsx", (name) => {
    if (name === "react/jsx-runtime") return runtime;
    if (name === "@/lib/practice-target") return practiceTarget;
    throw new Error(name);
  });
  const catalog = {
    assignments: [{ id: "task-1", project_id: "P1", scenario_name: "Bài giao", done_sessions: 0, target_sessions: 2, due_on: "2026-10-20", support: "off" }],
    projects: [{ id: "P1", name: "Sunrise", scenarios: [
      { id: "s-on", name: "Có dữ kiện", version_id: "v1", support: "on" },
      { id: "s-old", name: "Bản cũ", version_id: "v2", support: "no_data" },
    ] }],
  };
  const shown = (value) => text(TrainingChoice({ catalog, projectId: "P1", value, onChange() {} }));
  assert.match(shown("scenario:s-on"), /Có tài liệu hỗ trợ/);
  assert.match(shown("scenario:s-old"), /Chưa có tài liệu hỗ trợ: kịch bản chưa kèm dữ kiện/);
  assert.match(shown("assignment:task-1"), /Không có tài liệu hỗ trợ: trưởng nhóm đã tắt/);
  const legacy = { ...catalog, assignments: [], projects: [{ id: "P1", name: "Sunrise", scenarios: [{ id: "s", name: "Cũ", version_id: "v" }] }] };
  assert.ok(!text(TrainingChoice({ catalog: legacy, projectId: "P1", value: "scenario:s", onChange() {} })).includes("tài liệu hỗ trợ"));
});

function leadView(data, results) {
  const hooks = [], effects = [], calls = [], transitions = [];
  let cursor = 0, tree;
  const react = {
    useState(initial) {
      const i = cursor++; hooks[i] ??= { value: typeof initial === "function" ? initial() : initial };
      return [hooks[i].value, (value) => { hooks[i].value = typeof value === "function" ? value(hooks[i].value) : value; }];
    },
    useEffect(fn, deps) {
      const i = cursor++, previous = hooks[i];
      if (!previous || deps.some((value, j) => value !== previous.deps[j])) { hooks[i] = { deps }; effects.push(fn); }
    },
    useTransition() { cursor++; return [false, (fn) => transitions.push(fn())]; },
  };
  const action = (name) => async (...args) => { calls.push([name, ...args]); return results.shift() ?? { ok: true }; };
  const { default: ScenariosView } = load("../components/app/lead/ScenariosView.tsx", (name) => {
    if (name === "react") return react;
    if (name === "react/jsx-runtime") return runtime;
    if (name === "next/link") return { default: "a" };
    if (name === "../PageShell") return { default: ({ children }) => children };
    if (name === "../PaginationBar") return { PaginationBar: "nav" };
    if (name === "../kit") return { Badge: "span", EmptyState: "div", TableWrap: "table", Td: "td", Th: "th" };
    if (name === "../ui") return { StatTile: "div" };
    if (name === "../admin/form") return { BTN_PRIMARY: "", BTN_SECONDARY: "", Dialog: "dialog", Feedback: ({ result }) => result?.error ?? null,
      Flash: ({ message }) => message, LoadError: "div", SelectField: "select", TextField: "input" };
    if (name === "@/app/actions/lead") return { setProjectBriefing: action("project"), updateScenario: action("scenario"), archiveScenario: action("archive") };
    if (name === "@/lib/admin") return { formatDate: (d) => d };
    if (name === "@/lib/use-pagination") return { usePagination: (rows) => ({ page: 1, totalPages: 1, paged: rows, setPage() {}, reset() {} }) };
    throw new Error(name);
  });
  const render = () => { cursor = 0; tree = ScenariosView({ data }); effects.splice(0).forEach((fn) => fn()); return tree; };
  const settle = async () => { await Promise.all(transitions.splice(0)); render(); };
  render();
  return { calls, render, settle, text: () => text(tree), nodes: () => nodes(tree) };
}

const scenario = (extra) => ({ project_id: "SUNRISE", project_name: "Sunrise Residence", team_id: null, team_name: null,
  live_version: 1, latest_version: 1, latest_status: "approved", versions: 1, team_sessions: 0, open_assignments: 0,
  created_by_name: "Lan", created_at: "2026-10-01", archived_at: null, ...extra });

test("lead flips a project default for one team and overrides a scenario; success is shown only after saving", async () => {
  const data = {
    teams: [{ id: "team-lan", name: "Nhóm Lan" }],
    project_briefing: [{ team_id: "team-lan", team_name: "Nhóm Lan", project_id: "SUNRISE", project_name: "Sunrise Residence", enabled: true }],
    scenarios: [
      scenario({ id: "studio", name: "Cây có claim", editable: true, briefing_mode: "inherit", briefing_on: true, has_claims: false }),
      scenario({ id: "shared", name: "Cây dùng chung", editable: false, briefing_mode: "off", briefing_on: false, has_claims: true }),
    ],
  };
  const ui = leadView(data, [{ ok: false, error: "Không tìm thấy dự án này trong nhóm bạn phụ trách" }, { ok: true }, { ok: true }]);
  const shown = ui.text();
  assert.ok(shown.includes("Tài liệu hỗ trợ theo dự án") && shown.includes("Chỉ áp dụng cho nhóm bạn"));
  assert.ok(shown.includes("Bản đang dùng chưa kèm dữ kiện"));
  assert.ok(shown.includes("Sale nhóm bạn: không có tài liệu hỗ trợ"));
  const toggle = () => ui.nodes().find((n) => n.props?.role === "switch");
  assert.equal(toggle().props["aria-checked"], true);

  toggle().props.onClick();
  await ui.settle();
  assert.deepEqual(ui.calls[0], ["project", "team-lan", "SUNRISE", false]);
  assert.ok(!ui.text().includes("Đã tắt") && ui.text().includes("Không tìm thấy dự án này"));
  toggle().props.onClick();
  await ui.settle();
  assert.match(ui.text(), /Đã tắt tài liệu hỗ trợ cho dự án «Sunrise Residence» \(Nhóm Lan\)/);

  const selects = ui.nodes().filter((n) => n.type === "select" && String(n.props["aria-label"]).startsWith("Tài liệu hỗ trợ của"));
  assert.equal(selects.length, 1);  // cây dùng chung của người khác: chỉ xem, không sửa
  assert.equal(selects[0].props["aria-label"], "Tài liệu hỗ trợ của Cây có claim");
  selects[0].props.onChange({ target: { value: "on" } });
  await ui.settle();
  assert.equal(JSON.stringify(ui.calls[2]), JSON.stringify(["scenario", "studio", { briefing_mode: "on" }]));
  assert.match(ui.text(), /Tài liệu hỗ trợ của «Cây có claim»: bật/);
});
