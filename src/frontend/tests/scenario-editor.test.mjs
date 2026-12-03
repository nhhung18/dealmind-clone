import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";
import ts from "typescript";

function load(file, globals = {}) {
  const module = { exports: {} };
  const source = readFileSync(new URL(`../components/app/lead/scenario-editor/${file}`, import.meta.url), "utf8");
  vm.runInNewContext(ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX } }).outputText, { module, exports: module.exports, ...globals });
  return module.exports;
}
const { calculateTreeLayout, fillUtteranceTemplate } = load("utils.ts");

for (const outcome of ["failed", "succeeded"]) test(`building locks the tree, then releases it on ${outcome}`, async () => {
  const hooks = [], effects = [], timers = [];
  let cursor = 0;
  let job = { id: "job-1", status: "running" };
  const saved = { tree: { id: "tree-1", project_id: "u-p1", version: "v1", root: "N001", nodes: [{ id: "N001" }], edges: [], claims: [] }, report: null };
  const same = (a, b) => a && b && a.length === b.length && a.every((value, i) => Object.is(value, b[i]));
  const react = {
    useState(initial) {
      const i = cursor++;
      if (!(i in hooks)) hooks[i] = typeof initial === "function" ? initial() : initial;
      return [hooks[i], value => { hooks[i] = typeof value === "function" ? value(hooks[i]) : value; }];
    },
    useRef(initial) { const i = cursor++; return hooks[i] ||= { current: initial }; },
    useCallback(fn, deps) {
      const i = cursor++;
      if (!hooks[i] || !same(hooks[i].deps, deps)) hooks[i] = { value: fn, deps };
      return hooks[i].value;
    },
    useEffect(fn, deps) {
      const i = cursor++, previous = hooks[i];
      if (!previous || !same(previous.deps, deps)) {
        const entry = hooks[i] = { deps };
        effects.push(() => { previous?.cleanup?.(); entry.cleanup = fn(); });
      }
    },
  };
  const jsx = (type, props) => ({ type, props });
  const { ScenarioTreeStudio } = load("ScenarioTreeStudio.tsx", {
    AbortController, setTimeout: fn => timers.push(fn), clearTimeout() {},
    window: { addEventListener() {}, removeEventListener() {} },
    require(name) {
      if (name === "react") return react;
      if (name === "react/jsx-runtime") return { jsx, jsxs: jsx };
      if (name === "next/navigation") return { useRouter: () => ({ replace() {} }) };
      if (name === "lucide-react") return { Loader2: "Loader2" };
      if (name === "../../admin/form") return { Dialog: "Dialog", BTN_SECONDARY: "" };
      if (name === "./studio-api") return { studioRequest: async path => path.startsWith("/build/jobs/") ? { job } : path.includes("/trees/") ? saved : { trees: ["v1"], tree_summaries: [] } };
      const component = name.split("/").at(-1);
      return { [component]: component };
    },
  });
  const props = { catalog: { projects: [{ id: "P1", studio_id: "u-p1" }] }, initial: {} };
  const nodes = n => !n || typeof n !== "object" ? [] : Array.isArray(n) ? n.flatMap(nodes) : [n, ...nodes(n.props?.children)];
  let ui;
  const render = () => { cursor = 0; ui = ScenarioTreeStudio(props); effects.splice(0).forEach(fn => fn()); };
  const flush = () => new Promise(setImmediate);
  render(); await flush(); render(); await flush(); render();
  let all = nodes(ui);
  assert.equal(all.find(n => n.type === "main").props["aria-busy"], true);
  assert.ok(all.some(n => n.type === "Loader2" && n.props.className.includes("animate-spin")));
  assert.ok(all.some(n => n.props?.inert && n.props.className?.includes("blur-")));
  assert.equal(all.find(n => n.type === "TreeHeaderToolbar").props.tree.id, saved.tree.id);
  all.find(n => n.type === "TreeCanvas").props.onMoveNode("N001", { x: 100, y: 200 });
  render();
  assert.equal(nodes(ui).find(n => n.type === "TreeCanvas").props.tree.editor_positions, undefined);
  job = outcome === "failed" ? { id: "job-1", status: "failed", error: "Sinh cây thất bại" }
    : { id: "job-1", status: "succeeded", result: { ...saved, tree: { ...saved.tree, version: "v2" }, passed: true } };
  await timers.at(-1)(); render();
  all = nodes(ui);
  assert.equal(all.find(n => n.type === "main").props["aria-busy"], false);
  assert.ok(!all.some(n => n.type === "Loader2"));
  assert.ok(!all.some(n => n.props?.inert));
  assert.ok(all.some(n => n.type === "button" && n.props.children === "Mở kho cây"));
  assert.equal(all.find(n => n.type === "TreeHeaderToolbar").props.tree.version, outcome === "succeeded" ? "v2" : "v1");
  hooks.forEach(hook => hook?.cleanup?.());
});

test("intent choices display Vietnamese while preserving standard and AI-generated identifiers", () => {
  let selected;
  const jsx = (type, props) => ({ type, props });
  const { IntentSelect } = load("IntentSelect.tsx", { require: () => ({ jsx, jsxs: jsx }) });
  const edges = [{ intent: "ai_custom_intent", condition: "Khách cần xem hồ sơ thực tế" }];
  const control = value => IntentSelect({ value, edges, onChange: value => { selected = value; } }).props.children.find(child => child.type === "select");
  const standard = control("thoi_diem");
  assert.equal(standard.props.value, "thoi_diem");
  assert.equal(standard.props.children.find(option => option.props.value === "thoi_diem").props.children, "Khách muốn chờ thêm");
  standard.props.onChange({ target: { value: "gia_cao" } });
  assert.equal(selected, "gia_cao");
  const custom = control("ai_custom_intent");
  assert.equal(custom.props.value, "ai_custom_intent");
  assert.equal(custom.props.children.find(option => option.props.value === "ai_custom_intent").props.children, edges[0].condition);
  assert.ok(control("legacy_intent").props.children.some(option => option.props.value === "legacy_intent"));
});
const tree = {
  root: "N001", nodes: ["N001", "N002", "N003", "N004"].map(id => ({ id })),
  edges: [{ id: "E001", source: "N001", target: "N002" }, { id: "E002", source: "N002", target: "N003" }, { id: "E003", source: "N003", target: "N001" }],
};

test("layout retains manual positions, includes them in bounds and handles cycles", () => {
  const result = calculateTreeLayout({ ...tree, editor_positions: { N002: { x: 3456, y: 2345 } } }, new Set());
  assert.equal(result.nodes.N002.x, 3456);
  assert.equal(result.nodes.N002.y, 2345);
  assert.ok(result.canvasWidth >= 3456 + result.nodes.N002.width);
  assert.ok(result.canvasHeight >= 2345 + result.nodes.N002.height);
  assert.deepEqual([...result.orphans], ["N004"]);
});

test("collapsed descendants are hidden without being relabeled as orphan nodes", () => {
  const result = calculateTreeLayout(tree, new Set(["N001"]));
  assert.equal(result.nodes.N002, undefined);
  assert.equal(result.nodes.N003, undefined);
  assert.ok(result.nodes.N001 && result.nodes.N004);
  assert.deepEqual([...result.orphans], ["N004"]);
});

test("expanded speech increases node bounds and retains the complete filled text", () => {
  const compact = calculateTreeLayout(tree, new Set());
  const expanded = calculateTreeLayout(tree, new Set(), new Set(["N001"]));
  assert.ok(expanded.nodes.N001.height > compact.nodes.N001.height);
  const longText = "Nội dung đầy đủ ".repeat(40);
  assert.equal(fillUtteranceTemplate("Dữ kiện {{C001}}", ["C001"], [{ id: "C001", text: longText }]), `Dữ kiện ${longText}`);
});

test("draft API keeps backend errors visible and never reports a failed save as success", async () => {
  let calls = [];
  const { studioRequest } = load("studio-api.ts", {
    require: () => ({ reportQuotaError() {} }),
    fetch: async (url, init) => { calls.push({ url, init }); return Response.json({ detail: "Không lưu được" }, { status: 422 }); },
  });
  await assert.rejects(studioRequest("/store/projects/u-own/trees", { tree: {} }), /Không lưu được/);
  assert.equal(calls[0].init.method, "POST");
  assert.equal(calls[0].url, "/api/scenario-studio/scenario/store/projects/u-own/trees");
});

test("AI creation uses selected project documents, unique claim IDs and only reviewed claims", async () => {
  const hooks = []; let cursor = 0; let built;
  const sourceCalls = [], extractCalls = [];
  const source = { studio_id: "u-own-project", title: "Project", documents: { "one.txt": "First document", "two.txt": "Second document" }, taxonomy: ["ask"] };
  const jsx = (type, props) => ({ type, props });
  const { NewScenarioModal } = load("NewScenarioModal.tsx", { URLSearchParams, require(name) {
    if (name === "react/jsx-runtime") return { jsx, jsxs: jsx, Fragment: "fragment" };
    if (name === "react") return { useState(initial) { const index = cursor++; if (!(index in hooks)) hooks[index] = initial; return [hooks[index], value => { hooks[index] = typeof value === "function" ? value(hooks[index]) : value; }]; } };
    if (name === "../../admin/form") return { Dialog: "dialog", TextField: "TextField", TextAreaField: "textarea", SelectField: "select", BTN_PRIMARY: "", BTN_SECONDARY: "" };
    if (name === "../ProjectDocuments") return { documentRequest: async path => { sourceCalls.push(path); return source; } };
    if (name === "./utils") return { TONE_LABELS: { trung_tinh: "Trung tính" } };
    if (name === "./studio-api") return { studioRequest: async (path, body) => { extractCalls.push({ path, body }); return { claims: [{ id: "C001", project_id: source.studio_id, text: "Verified fact", source_span: body.document, source_doc: body.doc_name }] }; } };
    throw new Error(name);
  } });
  const props = { catalog: { projects: [{ id: "P1", name: "Project", studio_id: source.studio_id }], documents: ["d1", "d2"].map(id => ({ id, project_id: "P1", title: id, index_status: "ready", chunk_count: 1, effective_from: "2026-01-01", effective_to: "2026-12-31" })) }, projectId: "P1", initial: { documents: "d1,d2", on: "2026-10-17" }, onClose() {}, onCreate: () => assert.fail("must build via AI"), onBuild: async (...args) => { built = args; } };
  let ui;
  const render = () => { cursor = 0; ui = NewScenarioModal(props); };
  const nodes = (n) => !n || typeof n !== "object" ? [] : Array.isArray(n) ? n.flatMap(nodes) : [n, ...nodes(n.props?.children)];
  render();
  const extract = nodes(ui).find(n => n.type === "button" && n.props.children === "Trích dữ kiện từ tài liệu");
  await extract.props.onClick(); render();
  assert.ok(sourceCalls[0].includes("/source/P1?") && sourceCalls[0].includes("ids=d1%2Cd2"));
  assert.deepEqual(extractCalls.map(c => c.body.project_id), [source.studio_id, source.studio_id]);
  const checkboxes = nodes(ui).filter(n => n.type === "input" && n.props.type === "checkbox");
  assert.equal(checkboxes.length, 4);
  checkboxes[3].props.onChange({ target: { checked: false } }); render();
  await nodes(ui).find(n => n.type === "form").props.onSubmit({ preventDefault() {} });
  assert.equal(built[0].studio_id, source.studio_id);
  assert.equal(built[2].length, 1);
  assert.equal(built[2][0].id, "C001");
});
