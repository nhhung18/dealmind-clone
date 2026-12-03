import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { test } from "node:test";
import vm from "node:vm";
import ts from "typescript";

const require = createRequire(import.meta.url);
const compilerOptions = { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX };
const catalog = { projects: [{ id: "P1", name: "Dự án", scenarios: [{ id: "S1", name: "Bài luyện" }] }],
  personas: [{ id: "persona-1", name: "Khách", project_id: "P1", difficulty: 1, traits: {} }], assignments: [] };
function load(file, overrides) {
  const module = { exports: {} };
  vm.runInNewContext(ts.transpileModule(readFileSync(new URL(file, import.meta.url), "utf8"), { compilerOptions }).outputText,
    { module, exports: module.exports, URLSearchParams, require: name => name in overrides ? overrides[name] : require(name) });
  return module.exports;
}
const nodes = node => Array.isArray(node) ? node.flatMap(nodes) : node && typeof node === "object"
  ? [node, ...nodes(node.props?.children)] : [];
const text = node => Array.isArray(node) ? node.map(text).join(" ") : node && typeof node === "object"
  ? text(node.props?.children) : String(node ?? "");

for (const channel of ["voice", "chat"]) for (const mode of ["guided", "solo"]) test(`${channel} navigation preserves ${mode} and selection`, async () => {
  const state = []; let cursor = 0, destination;
  const react = {
    useState(initial) { const i = cursor++; state[i] ??= { value: typeof initial === "function" ? initial() : initial };
      return [state[i].value, value => { state[i].value = value; }]; },
    useRef(value) { return { current: value }; }, useMemo: fn => fn(), useEffect() {},
  };
  const room = load("../components/app/trainee/PracticeRoom.tsx", {
    react, "next/navigation": { useRouter: () => ({ push: url => { destination = url; } }),
      useSearchParams: () => new URLSearchParams("mode=setup") },
    "@/lib/quota": {}, "@/lib/admin": { DIFFICULTY: {} },
    "@/lib/demo/coach": { MODE_META: { guided: { label: "Có trợ giúp" }, solo: { label: "Tự lực" } } },
    "@/lib/practice-target": {}, "../kit": { Badge: "badge" },
    "../NotificationBell": { PageNotifications: "notification" }, "./CustomerFace": { TextCustomerFace: "face" },
    "./GoalsPopover": { default: "goals" }, "./PersonaPicker": { default: "personas" },
    "./TrainingChoice": { default: "training" }, "./CoachFeedback": { CoachFeedback: () => null },
  }).default;
  const render = () => { cursor = 0; return room({ catalog, initialTraining: "scenario:S1" }); };
  let tree = render();
  const radios = nodes(tree).filter(n => n.type === "input" && n.props.name === "practice-mode");
  radios[mode === "guided" ? 0 : 1].props.onChange(); tree = render();
  const click = label => { const button = nodes(tree).find(n => n.type === "button" && text(n).includes(label));
    assert.ok(button, label); button.props.onClick(); tree = render(); };
  click("Thiết lập"); click(channel === "voice" ? "Gọi thoại" : "Nhắn tin");
  assert.ok(destination, "selection must navigate to /trainee/phong-luyen");
  const [path, query] = destination.split("?");
  assert.equal(path, "/trainee/phong-luyen");
  const params = new URLSearchParams(query);
  assert.equal(params.get("mode"), channel);
  assert.equal(params.get("practice_mode"), mode);
  assert.equal(params.get("project"), "P1");
  assert.equal(params.get("persona"), "persona-1");
  assert.equal(params.get("scenario"), "S1");
  const page = load("../components/app/trainee/PracticePage.tsx", {
    "next/dynamic": { default: () => "room" }, "@/components/app/PageSkeleton": { default: "skeleton" },
    "@/lib/page-data.server": { pageGet: async () => ({ data: catalog }) },
    "@/lib/session.server": { getSession: async () => ({ name: "Sale" }) },
  }).default;
  const rendered = await page({ channel, searchParams: Promise.resolve(Object.fromEntries(params)) });
  assert.equal(rendered.props.initialPracticeMode, mode);
  assert.equal(rendered.props.initialTraining, "scenario:S1");
  assert.equal(rendered.props.initialProjectId, "P1");
  assert.equal(rendered.props.initialPersonaId, "persona-1");
});
