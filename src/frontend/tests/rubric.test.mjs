import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { test } from "node:test";
import vm from "node:vm";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import ts from "typescript";

const require = createRequire(import.meta.url);
const compile = (path) =>
  ts.transpileModule(readFileSync(new URL(path, import.meta.url), "utf8"), {
    compilerOptions: {
      module: ts.ModuleKind.CommonJS,
      target: ts.ScriptTarget.ES2022,
      jsx: ts.JsxEmit.ReactJSX,
    },
  }).outputText;
function load(path, imports = {}, globals = {}) {
  const module = { exports: {} };
  vm.runInNewContext(compile(path), {
    module,
    exports: module.exports,
    structuredClone,
    ...globals,
    require: (name) => imports[name] ?? require(name),
  });
  return module.exports;
}
const admin = load("../lib/admin.ts");
const form = Object.fromEntries(
  [
    "TextField",
    "TextAreaField",
    "CheckField",
    "SelectField",
    "Dialog",
    "Feedback",
    "Flash",
    "LoadError",
  ].map((name) => [name, name.toLowerCase()]),
);
Object.assign(form, {
  BTN_PRIMARY: "",
  BTN_SECONDARY: "",
  HINT: "",
  LABEL: "",
  INPUT: "",
});
const imports = {
  "../PageShell": {
    default: ({ title, children, aside }) =>
      React.createElement(
        "main",
        {},
        React.createElement("h1", {}, title),
        aside,
        children,
      ),
  },
  "../kit": {
    Badge: ({ children }) => React.createElement("span", {}, children),
    EmptyState: ({ title, desc }) =>
      React.createElement("p", {}, title, " ", desc),
    Meter: () => null,
  },
  "./form": form,
  "@/lib/admin": admin,
  "@/lib/axes": load("../lib/axes.ts"),
  "@/app/actions/admin": {},
};
const views = "../components/app/admin/RubricView.tsx";
const nodes = (node) =>
  !node || typeof node !== "object"
    ? []
    : Array.isArray(node)
      ? node.flatMap(nodes)
      : [node, ...nodes(node.props?.children)];
const find = (tree, check) => nodes(tree).find(check);

test("rubric page separates drafts from the applied version and offers both input paths", () => {
  const View = load(views, imports).default;
  const version = {
    id: "v1",
    name: "Khung tư vấn B2B",
    version: 1,
    is_active: true,
    published_at: "2026-10-15T00:00:00Z",
    created_at: "2026-10-15T00:00:00Z",
    created_by_name: "Admin",
  };
  const state = {
    active: {
      ...version,
      ...admin.DEFAULT_RUBRIC,
      pass_mark: 8,
      total_scale: 10,
    },
    versions: [
      version,
      {
        ...version,
        id: "v2",
        version: 2,
        is_active: false,
        published_at: null,
      },
    ],
  };
  const html = renderToStaticMarkup(React.createElement(View, { state }));
  assert.match(html, /Tạo từ tài liệu/);
  assert.match(html, /accept="\.xlsx,\.pdf,\.txt,\.md,\.markdown"/);
  assert.match(html, /Excel \.xlsx/);
  assert.match(html, /Chỉnh rubric đang dùng/);
  assert.match(html, /Bản nháp/);
  assert.match(html, /Khung tư vấn B2B/);
  assert.match(html, /aria-label="Xoá phiên bản v2"/);
  assert.doesNotMatch(html, /aria-label="Xoá phiên bản v1"/);
  assert.match(html, /Áp dụng/);
  assert.match(html, /Phiên bản 1 · ngưỡng đạt 8\/10/);
  assert.match(html, /text-\[14px\]/);
});

test("current skill bar styling survives nullable rubric scores", () => {
  const { AxisBar } = load("../components/app/ui.tsx", {
    "next/link": { default: "a" },
    "@/lib/utils": { cn: (...values) => values.join(" ") },
  });
  const empty = renderToStaticMarkup(
    React.createElement(AxisBar, { label: "Lắng nghe", value: null }),
  );
  assert.match(empty, /Chưa đủ cơ sở/);
  assert.match(empty, /width:0%/);
  assert.doesNotMatch(empty, /role="meter"|bg-flag/);
  const assessed = renderToStaticMarkup(
    React.createElement(AxisBar, { label: "Lắng nghe", value: 70 }),
  );
  assert.match(assessed, /bg-blue/);
  assert.match(assessed, /text-\[14px\]/);
  assert.match(assessed, /aria-valuenow="70"/);
});

function uploadHarness() {
  let cursor = 0, tree;
  const hooks = [], transitions = [], replies = [], calls = [];
  const react = {
    ...React,
    useState(initial) {
      const i = cursor++;
      hooks[i] ??= { value: typeof initial === "function" ? initial() : initial };
      return [hooks[i].value, (value) => { hooks[i].value = typeof value === "function" ? value(hooks[i].value) : value; }];
    },
    useRef(initial) { const i = cursor++; hooks[i] ??= { current: initial }; return hooks[i]; },
    useTransition: () => [false, (fn) => transitions.push(fn())],
  };
  const View = load(views, { ...imports, react }, {
    FormData,
    fetch: (url, init) => {
      calls.push([url, init]);
      return new Promise((resolve, reject) => replies.push({ resolve, reject }));
    },
  }).default;
  const render = () => { cursor = 0; tree = View({ state: { active: null, versions: [] } }); return tree; };
  render();
  return {
    render, calls,
    choose(file) { find(render(), (n) => n.type === "input" && n.props.type === "file").props.onChange({ target: { files: [file], value: "file" } }); },
    async reply(data, status = 200) {
      replies.shift().resolve(Response.json(data, { status }));
      await Promise.all(transitions);
      render();
    },
    async networkError() {
      replies.shift().reject(new Error("offline"));
      await Promise.all(transitions);
      render();
    },
  };
}

test("document import shows indeterminate progress until the server returns the draft", async () => {
  const h = uploadHarness();
  h.choose(new File(["Synthetic rubric"], "rubric.txt"));
  const waiting = renderToStaticMarkup(h.render());
  assert.match(waiting, /Tiến trình nhập tài liệu/);
  assert.match(waiting, /rubric.txt/);
  assert.match(waiting, /Đang đọc tài liệu và tạo bản đề xuất/);
  assert.match(waiting, /role="progressbar"/);
  assert.match(waiting, /bg-blue animate-loading-bar/);
  assert.match(waiting, /motion-reduce:!animate-none/);
  assert.doesNotMatch(waiting, /<progress[\s>]/);
  assert.doesNotMatch(waiting, /aria-valuenow|<progress[^>]*\svalue=/);
  assert.ok(find(h.render().props.aside, (n) => n.type === "button" && n.props.children === "Tạo từ tài liệu").props.disabled);
  await h.reply(admin.DEFAULT_RUBRIC);
  assert.equal(find(h.render(), (n) => n.type?.name === "ImportProgress"), undefined);
  assert.ok(find(h.render(), (n) => n.type?.name === "EditorDialog"));
});

test("Excel import waits for explicit sheet choice and sends only selected names", async () => {
  const h = uploadHarness();
  h.choose(new File(["XLSX fixture"], "sample.xlsx"));
  assert.equal(h.calls[0][0], "/api/admin-rubric/import/sheets");
  assert.match(renderToStaticMarkup(h.render()), /Đang tải tài liệu và đọc danh sách tab/);
  await h.reply([
    { name: "Khung rubric", rows: 15, columns: 10, formula_count: 0, hidden: false },
    { name: "Phiếu chấm mẫu", rows: 25, columns: 10, formula_count: 15, hidden: false },
    { name: "Cấu hình", rows: 4, columns: 2, formula_count: 0, hidden: false },
  ]);
  const run = () => find(h.render(), (n) => n.type === "button" && Array.isArray(n.props.children) && n.props.children[0] === "Đọc ");
  assert.ok(run().props.disabled);
  assert.equal(h.calls.length, 1);
  assert.match(renderToStaticMarkup(h.render()), /15 ô công thức/);
  for (const name of ["Khung rubric", "Cấu hình"]) {
    find(h.render(), (n) => n.type === "input" && n.props.value === name).props.onChange({ target: { checked: true } });
  }
  assert.equal(run().props.disabled, false);
  run().props.onClick();
  assert.equal(h.calls[1][0], "/api/admin-rubric/import");
  assert.deepEqual(h.calls[1][1].body.getAll("sheet_names"), ["Khung rubric", "Cấu hình"]);
  assert.ok(find(h.render(), (n) => n.type?.name === "ImportProgress"));
  await h.reply({ ...admin.DEFAULT_RUBRIC, source: { filename: "sample.xlsx", content: "Chosen sheets", warnings: [], excluded_metrics: [] } });
  assert.ok(find(h.render(), (n) => n.type?.name === "EditorDialog"));
  assert.equal(find(h.render(), (n) => n.props?.title === "Chọn tab Excel để tạo rubric"), undefined);
});

test("failed sheet import clears progress and preserves selection for retry", async () => {
  const h = uploadHarness();
  h.choose(new File(["fixture"], "sample.xlsx"));
  await h.reply([{ name: "Phiếu mẫu", rows: 10, columns: 8, formula_count: 1, hidden: false }]);
  find(h.render(), (n) => n.type === "input" && n.props.value === "Phiếu mẫu").props.onChange({ target: { checked: true } });
  find(h.render(), (n) => n.type === "button" && Array.isArray(n.props.children) && n.props.children[0] === "Đọc ").props.onClick();
  await h.reply({ detail: "Excel có công thức tại G11" }, 422);
  assert.equal(find(h.render(), (n) => n.type?.name === "ImportProgress"), undefined);
  assert.equal(find(h.render(), (n) => n.type?.name === "EditorDialog"), undefined);
  assert.ok(find(h.render(), (n) => n.type === "input" && n.props.value === "Phiếu mẫu").props.checked);
  assert.ok(find(h.render(), (n) => n.props?.result?.error === "Excel có công thức tại G11"));
});

test("failed sheet preview clears progress without opening an editor", async () => {
  const h = uploadHarness();
  h.choose(new File(["invalid"], "broken.xlsx"));
  await h.reply({ detail: "Không đọc được Excel" }, 422);
  assert.equal(find(h.render(), (n) => n.type?.name === "ImportProgress"), undefined);
  assert.equal(find(h.render(), (n) => n.type?.name === "EditorDialog"), undefined);
  assert.equal(find(h.render(), (n) => n.props?.title === "Chọn tab Excel để tạo rubric"), undefined);
  assert.ok(find(h.render(), (n) => n.props?.result?.error === "Không đọc được Excel"));
  assert.equal(find(h.render().props.aside, (n) => n.type === "button" && n.props.children === "Tạo từ tài liệu").props.disabled, false);
});

test("cancelled or oversized document never starts import", () => {
  const h = uploadHarness();
  h.choose(undefined);
  h.choose({ name: "too-big.xlsx", size: 10 * 1024 * 1024 + 1 });
  assert.equal(h.calls.length, 0);
  assert.equal(find(h.render(), (n) => n.type?.name === "ImportProgress"), undefined);
  assert.ok(find(h.render(), (n) => n.props?.result?.error === "File tối đa 10 MB."));
});

test("network failure clears progress and allows another document", async () => {
  const h = uploadHarness();
  h.choose(new File(["fixture"], "first.txt"));
  await h.networkError();
  assert.equal(find(h.render(), (n) => n.type?.name === "ImportProgress"), undefined);
  assert.ok(find(h.render(), (n) => n.props?.result?.error?.includes("Không kết nối được")));
  h.choose(new File(["fixture"], "second.txt"));
  await h.reply(admin.DEFAULT_RUBRIC);
  assert.ok(find(h.render(), (n) => n.type?.name === "EditorDialog"));
});

test("unrelated document rejection stops progress and does not open a rubric editor", async () => {
  const h = uploadHarness();
  h.choose(new File(["Công thức nấu ăn"], "recipe.txt"));
  await h.reply({ detail: "Không tìm thấy tiêu chí chấm hội thoại" }, 422);
  assert.equal(find(h.render(), (n) => n.type?.name === "ImportProgress"), undefined);
  assert.equal(find(h.render(), (n) => n.type?.name === "EditorDialog"), undefined);
  assert.ok(find(h.render(), (n) => n.props?.result?.status === 422));
});

function editor({ save = async () => ({ ok: true }), trialReply } = {}) {
  let cursor = 0,
    tree;
  const hooks = [],
    transitions = [],
    effects = [],
    done = [],
    calls = [];
  const react = {
    ...React,
    useState(initial) {
      const i = cursor++;
      hooks[i] ??= {
        value: typeof initial === "function" ? initial() : initial,
      };
      return [
        hooks[i].value,
        (value) => {
          hooks[i].value =
            typeof value === "function" ? value(hooks[i].value) : value;
        },
      ];
    },
    useRef(initial) {
      const i = cursor++;
      hooks[i] ??= { current: { reportValidity: () => true } };
      return hooks[i];
    },
    useTransition: () => [false, (fn) => transitions.push(fn())],
    useEffect(fn) {
      const i = cursor++;
      if (!hooks[i]) {
        hooks[i] = {};
        effects.push(fn);
      }
    },
  };
  const initial = structuredClone(admin.DEFAULT_RUBRIC);
  initial.source = {
    filename: "rubric.md",
    content: "Sale hỏi ngân sách.",
    warnings: ["Trọng số đề xuất"],
    excluded_metrics: ["Doanh thu cần CRM"],
  };
  initial.axes[0].criteria = [
    {
      name: "Ngân sách",
      description: "Hỏi ngân sách trước tư vấn",
      source_quote: "Sale hỏi ngân sách.",
    },
  ];
  const View = load(
    views,
    { ...imports, react, "@/app/actions/admin": { saveRubric: save } },
    {
      fetch: async (url, init) => {
        calls.push([url, init]);
        return Response.json(
          url.endsWith("sessions")
            ? [{ id: 42, trainee_name: "Sale", started_at: "2026-10-15" }]
            : trialReply,
        );
      },
    },
  ).EditorDialog;
  const render = () => {
    cursor = 0;
    tree = View({
      initial,
      onClose() {},
      onDone: (message) => done.push(message),
    });
    return tree;
  };
  render();
  return {
    render,
    transitions,
    effects,
    done,
    calls,
    initial,
    get tree() {
      return tree;
    },
  };
}

test("saving a draft preserves criteria and source and never activates automatically", async () => {
  const saved = [];
  const h = editor({
    save: async (input) => {
      saved.push(input);
      return { ok: true };
    },
  });
  find(h.tree, (n) => n.type === "form").props.onSubmit({
    preventDefault() {},
  });
  await Promise.all(h.transitions);
  assert.equal(saved.length, 1);
  assert.equal(
    saved[0].axes[0].criteria[0].source_quote,
    "Sale hỏi ngân sách.",
  );
  assert.equal(saved[0].source.filename, "rubric.md");
  assert.equal(saved[0].name, "rubric");
  assert.equal(saved[0].penalties.length, 1);
  assert.match(h.done[0], /Rubric đang dùng chưa thay đổi/);
});

test("editor saves an edited rubric name", async () => {
  let payload;
  const h = editor({save: async (input) => { payload = input; return {ok: true}; }});
  const name = find(h.render(), (n) => n.props?.label === "Tên khung đánh giá");
  assert.equal(name.props.maxLength, 160);
  assert.equal(name.props.required, true);
  name.props.onChange({target: {value: "  Khung CSKH  "}});
  find(h.render(), (n) => n.type === "form").props.onSubmit({preventDefault() {}});
  await Promise.all(h.transitions);
  assert.equal(payload.name, "Khung CSKH");
});

test("deletion waits for success and retains the dialog on failure or rejected action", async () => {
  for (const outcome of ["success", "failure", "rejected"]) {
    let result = null, calls = 0;
    const done = [], transitions = [];
    const react = {...React, useState: () => [result, (value) => { result = value; }],
      useTransition: () => [false, (fn) => transitions.push(fn())]};
    const Dialog = load(views, {...imports, react, "@/app/actions/admin": {
      deleteRubric: async (id) => {
        calls++; assert.equal(id, "draft-id"); assert.equal(done.length, 0);
        if (outcome === "rejected") throw new Error("offline");
        return outcome === "success" ? {ok: true} : {ok: false, error: "Không thể xoá"};
      },
    }}).DeleteRubricDialog;
    const props = {version: {id: "draft-id", version: 5, name: "NOX"}, onClose() {}, onDone: (value) => done.push(value)};
    let tree = Dialog(props);
    assert.equal(calls, 0);
    assert.match(renderToStaticMarkup(tree), /điểm và báo cáo/);
    find(tree, (n) => n.type === "button" && n.props.children === "Xoá phiên bản").props.onClick();
    await Promise.all(transitions);
    tree = Dialog(props);
    assert.equal(calls, 1);
    assert.equal(done.length, outcome === "success" ? 1 : 0);
    if (outcome !== "success") assert.ok(find(tree, (n) => n.props?.result?.ok === false));
  }
});

test("rubric delete server action validates ids and revalidates affected pages", async () => {
  const calls = [];
  const actions = load("../app/actions/admin.ts", {"@/lib/write.server": {
    NOT_FOUND: {ok: false}, backendWrite: async (...args) => {calls.push(args); return {ok: true};},
  }});
  assert.equal((await actions.deleteRubric("bad-id")).ok, false);
  assert.equal(calls.length, 0);
  const id = "12345678-1234-1234-1234-123456789abc";
  await actions.deleteRubric(id);
  assert.deepEqual(Array.from(calls[0].slice(0, 4)), ["company_admin", "DELETE", `/api/v1/admin/rubric/${id}`, undefined]);
  assert.ok(calls[0][4].includes("/cong-ty/khung-danh-gia"));
});

test("editor starts with compact source and criteria while keeping save in the footer", () => {
  const h = editor();
  assert.equal(h.tree.props.full, true);
  const source = find(h.tree, (n) => n.type?.name === "SourceNotes");
  const sourceTree = source.type(source.props);
  assert.equal(sourceTree.type, "details");
  assert.equal(sourceTree.props.open, undefined);
  assert.equal(find(sourceTree, (n) => n.type === "h3"), undefined);
  assert.ok(find(sourceTree, (n) => n.props?.title === "rubric.md"));
  const criteria = nodes(h.tree).filter((n) => n.type === "details" && nodes(n.props.children)
    .some((child) => child.type === "fieldset" && child.props["aria-label"]?.startsWith("Chi tiết tiêu chí")));
  assert.equal(criteria.length, 4);
  assert.ok(criteria.every((n) => n.props.open === undefined));
  const footer = find(h.tree, (n) => n.type === "footer");
  assert.ok(find(footer, (n) => n.type === "button" && n.props.children === "Lưu bản nháp mới"));
});

test("invalid fields expand their collapsed sections before browser focuses them", () => {
  const h = editor();
  const outer = { open: false, parentElement: null };
  const inner = { open: false, parentElement: { closest: () => outer } };
  find(h.tree, (n) => n.type === "form").props.onInvalidCapture({ target: { closest: () => inner } });
  assert.equal(inner.open, true);
  assert.equal(outer.open, true);
});

test("new criterion stays expanded when its label is entered", () => {
  const h = editor();
  find(h.tree, (n) => n.type === "button" && n.props.children === "Thêm tiêu chí chấm riêng").props.onClick();
  const node = { open: false };
  let detail = find(h.render(), (n) => n.type === "details" && n.key === "criterion_5");
  detail.props.ref(node);
  assert.equal(node.open, true);
  find(detail, (n) => n.type === "textfield" && n.props.label === "Tên tiêu chí chấm").props.onChange({ target: { value: "Tiêu chí mới" } });
  detail = find(h.render(), (n) => n.type === "details" && n.key === "criterion_5");
  detail.props.ref(node);
  assert.equal(node.open, true);
});

test("failed draft save stays open and never claims success", async () => {
  const h = editor({
    save: async () => ({ ok: false, error: "DB unavailable" }),
  });
  find(h.tree, (n) => n.type === "form").props.onSubmit({
    preventDefault() {},
  });
  await Promise.all(h.transitions);
  assert.equal(h.done.length, 0);
  assert.equal(
    find(h.render(), (n) => n.type === "feedback").props.result.error,
    "DB unavailable",
  );
});

test("a rejected save action preserves the editor and asks to check persisted history", async () => {
  const h = editor({ save: async () => { throw new Error("connection lost"); } });
  find(h.tree, (n) => n.type === "form").props.onSubmit({ preventDefault() {} });
  await Promise.all(h.transitions);
  assert.equal(h.done.length, 0);
  assert.match(find(h.render(), (n) => n.type === "feedback").props.result.error, /Tải lại lịch sử/);
});

test("editor adds and removes scored criteria and preserves custom native scales", async () => {
  const saved = [];
  const h = editor({
    save: async (input) => {
      saved.push(input);
      return { ok: true };
    },
  });
  find(
    h.tree,
    (n) =>
      n.type === "button" && n.props.children === "Thêm tiêu chí chấm riêng",
  ).props.onClick();
  h.render();
  assert.equal(
    nodes(h.tree).filter(
      (n) => n.type === "textfield" && n.props.label === "Tên tiêu chí chấm",
    ).length,
    5,
  );
  for (let i = 0; i < 4; i++) {
    find(
      h.tree,
      (n) => n.type === "button" && n.props.children === "Bỏ tiêu chí chấm này",
    ).props.onClick();
    h.render();
  }
  for (const [label, value] of [
    ["Tên tiêu chí chấm", "Lắng nghe"],
    ["Trọng số %", "100"],
    ["Điểm nhỏ nhất", "1"],
    ["Điểm lớn nhất", "5"],
    ["Tổng điểm tối đa", "10"],
    ["Ngưỡng đạt", "8"],
  ]) {
    find(
      h.tree,
      (n) => n.type === "textfield" && n.props.label === label,
    ).props.onChange({ target: { value } });
    h.render();
  }
  find(h.tree, (n) => n.type === "form").props.onSubmit({
    preventDefault() {},
  });
  await Promise.all(h.transitions);
  assert.equal(saved[0].axes.length, 1);
  assert.equal(saved[0].axes[0].axis_key, "criterion_5");
  assert.equal(saved[0].axes[0].scale_min, 1);
  assert.equal(saved[0].axes[0].scale_max, 5);
  assert.equal(saved[0].total_scale, 10);
  assert.equal(saved[0].pass_mark, 8);
});

test("native score labels and aggregates accept company-defined criteria", () => {
  const a = load("../lib/axes.ts");
  assert.equal(a.scoreText(1, { scale_kind: "binary", scale_max: 1 }), "Đạt");
  assert.equal(
    a.scoreText(0, { scale_kind: "binary", scale_max: 1 }),
    "Không đạt",
  );
  assert.equal(a.scoreText(4, { scale_min: 1, scale_max: 5 }), "4/5");
  assert.equal(a.axisPercent(4, { scale_min: 1, scale_max: 5 }), 75);
  const avg = a.averageAxes([
    { listening: 75, compliance: null },
    { listening: 100, compliance: 0 },
  ]);
  assert.equal(avg.listening, 88);
  assert.equal(avg.compliance, 0);
  assert.equal(a.weakestAxis(avg), "compliance");
});

test("score colors respect high, fractional and zero company pass marks", () => {
  const { toneFor } = load("../lib/axes.ts");
  assert.equal(toneFor(80, 90), "warn");
  assert.equal(toneFor(75, 75.5), "warn");
  assert.equal(toneFor(90, 90), "good");
  assert.equal(toneFor(60, 50), "blue");
  assert.equal(toneFor(0, 0), "blue");
  assert.equal(toneFor(null, 90), "muted");
});

function traineePage(path, report, rows) {
  const Empty = () => null;
  const shell = ({ children }) => React.createElement("main", {}, children);
  const cell = (tag) => ({ children, ...props }) => React.createElement(tag, props, children);
  return load(path, {
    "next/link": { default: cell("a") },
    "@/components/app/PageShell": { default: shell },
    "@/components/app/kit": {
      Avatar: Empty, Meter: Empty,
      Dot: ({ tone }) => React.createElement("i", { "data-tone": tone }),
      Badge: ({ tone, children }) => React.createElement("span", { "data-tone": tone }, children),
      EmptyState: ({ title, desc }) => React.createElement("p", {}, title, desc),
      TableWrap: cell("table"), Td: cell("td"), Th: cell("th"),
    },
    "@/components/app/admin/form": { HINT: "", LoadError: Empty },
    "@/components/ui/locked-overlay": { LockedOverlay: Empty },
    ...Object.fromEntries([
      "CallRecording", "VisionNotes", "trainee/AppealBox", "trainee/RetryScoring",
      "trainee/ScoringPending", "trainee/TranscriptPanel",
    ].map((name) => [`@/components/app/${name}`, { default: Empty }])),
    "@/lib/admin": {
      formatDateTime: (v) => v, formatDurationShort: () => "1 phút", formatRelative: () => "vừa xong",
    },
    "@/lib/axes": load("../lib/axes.ts"),
    "@/lib/lead": { CHANNEL_LABEL: { chat: "Chat" } },
    "@/lib/session.server": { getSession: async () => ({ name: "Sale tổng hợp" }) },
    "@/lib/page-data.server": { pageGet: async (url) => ({
      data: url === "/api/v1/trainee/sessions" ? rows : report,
    }) },
  }).default;
}

test("trainee report renders custom native scores and evidence without a legacy objection key", async () => {
  const report = {
    id: 42, pass_mark: 8, total_scale: 10, rubric_version: 2,
    score: { total_machine: 7.5, total_final: null },
    channel: "chat", started_at: "2026-10-16", trainee_name: "Sale tổng hợp", overrides: [],
    axes: [
      { axis_key: "xu_ly_phan_doi", label: "Giải quyết băn khoăn", machine_score: 4,
        final_score: null, weight: 60, scale_min: 1, scale_max: 5 },
      { axis_key: "compliance", label: "Tuân thủ", machine_score: 0,
        final_score: null, weight: 40, scale_min: 0, scale_max: 1, scale_kind: "binary" },
      { axis_key: "closing", label: "Hẹn bước tiếp", machine_score: null,
        final_score: null, weight: 0, not_assessed_reason: "Khách chưa có cơ hội hẹn" },
    ],
    turns: [{ turn_no: 2, speaker: "sale", text: "Anh đang băn khoăn điều gì?", fact_checks: [],
      evidence: [{ axis_key: "xu_ly_phan_doi", verdict: "good", note: "Làm rõ băn khoăn trước khi trả lời" }] }],
  };
  const Page = traineePage("../app/(app)/trainee/bao-cao/page.tsx", report, [
    { id: 42 }, { id: 43, total: 75.1, scenario_name: "Phiên khác", started_at: "2026-10-17" },
  ]);
  const feedback = renderToStaticMarkup(await Page({ searchParams: Promise.resolve({ session: "42" }) }));
  assert.match(feedback, /7.5\/10/);
  assert.match(feedback, /75.1\/100/);
  assert.match(feedback, /4\/5/);
  assert.match(feedback, /Không đạt/);
  assert.match(feedback, /Khách chưa có cơ hội hẹn/);
  assert.match(feedback, /data-tone="warn"/);
  const evidence = renderToStaticMarkup(await Page({ searchParams: Promise.resolve({ session: "42", tab: "objections" }) }));
  assert.match(evidence, /Theo tiêu chí/);
  assert.match(evidence, /Giải quyết băn khoăn/);
  assert.match(evidence, /Làm rõ băn khoăn trước khi trả lời/);
  assert.match(evidence, /Khách chưa có cơ hội hẹn/);
});

test("trainee history uses each session's pinned threshold instead of the active rubric", async () => {
  const rows = [
    { id: 1, total: 80, pass_mark: 90, rubric_version: 1, channel: "chat" },
    { id: 2, total: 60, pass_mark: 50, rubric_version: 2, channel: "chat" },
    { id: 3, total: 85, pass_mark: null, rubric_version: null, channel: "chat" },
  ];
  const Page = traineePage("../app/(app)/trainee/tien-bo/page.tsx", null, rows);
  const html = renderToStaticMarkup(await Page());
  assert.match(html, /data-tone="warn">80\/100/);
  assert.match(html, /data-tone="blue">60\/100/);
  assert.match(html, /data-tone="muted">85\/100/);
  assert.match(html, /v1 · đạt 90\/100/);
  assert.match(html, /v2 · đạt 50\/100/);
});

test("trial sends unsaved rubric with selected session and changes clear stale results", async () => {
  const h = editor({
    trialReply: { session_id: 42, total: 80, axes: [], flags: [] },
  });
  h.effects.forEach((fn) => fn());
  await new Promise((resolve) => setImmediate(resolve));
  const run = find(
    h.render(),
    (n) => n.type === "button" && n.props.children === "Chấm thử cấu hình này",
  );
  run.props.onClick();
  await Promise.all(h.transitions);
  const trialCall = h.calls.find(([url]) => url.endsWith("trial"));
  assert.equal(JSON.parse(trialCall[1].body).session_id, 42);
  assert.equal(
    JSON.parse(trialCall[1].body).axes[0].criteria[0].name,
    "Ngân sách",
  );
  assert.ok(
    find(
      h.render(),
      (n) => typeof n.type === "function" && n.type.name === "TrialResult",
    ),
  );
  find(
    h.tree,
    (n) => n.type === "button" && n.props.children === "Thêm tiêu chí",
  ).props.onClick();
  assert.equal(
    find(
      h.render(),
      (n) => typeof n.type === "function" && n.type.name === "TrialResult",
    ),
    undefined,
  );
});

test("unassessed skills stay empty in averages and cannot become weakest at zero", () => {
  const axes = load("../lib/axes.ts");
  const result = axes.averageAxes([
    { need: 80, objection: null, close: 60, attitude: 90 },
    { need: 60, objection: 75, close: null, attitude: 80 },
  ]);
  assert.equal(result.need, 70);
  assert.equal(result.objection, 75);
  assert.equal(result.close, 60);
  assert.equal(
    axes.weakestAxis({ need: 80, objection: null, close: 60, attitude: 90 }),
    "close",
  );
  assert.equal(
    axes.weakestAxis({
      need: null,
      objection: null,
      close: null,
      attitude: null,
    }),
    null,
  );
});

test("rubric proxy blocks wrong roles, paths and cross-origin writes before forwarding", async () => {
  let session = null,
    forwards = 0;
  const route = load(
    "../app/api/admin-rubric/[[...path]]/route.ts",
    {
      "@/lib/session.server": { getSession: async () => session },
      "@/lib/document-proxy.server": {
        forwardDocumentRequest: async () => {
          forwards++;
          return Response.json({ ok: true });
        },
      },
    },
    { Response, URL },
  );
  const context = (path) => ({ params: Promise.resolve({ path: [path] }) });
  const req = (origin = "http://localhost:3000") =>
    new Request("http://localhost:3000/api/admin-rubric/trial", {
      method: "POST",
      headers: { origin },
    });
  assert.equal((await route.POST(req(), context("activate"))).status, 404);
  assert.equal(
    (await route.POST(req("https://evil.example"), context("trial"))).status,
    403,
  );
  assert.equal((await route.POST(req(), context("trial"))).status, 401);
  session = { role: "lead", token: "test" };
  assert.equal((await route.POST(req(), context("trial"))).status, 403);
  assert.equal(forwards, 0);
  session.role = "company_admin";
  assert.equal((await route.POST(req(), context("trial"))).status, 200);
  assert.equal(forwards, 1);
  assert.equal((await route.POST(req(), context("import/sheets"))).status, 200);
  assert.equal(forwards, 2);
  assert.equal((await route.POST(req("https://evil.example"), context("import/sheets"))).status, 403);
  assert.equal((await route.POST(req(), context("import/other"))).status, 404);
});
