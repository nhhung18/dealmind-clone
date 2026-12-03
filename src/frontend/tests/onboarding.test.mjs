import assert from "node:assert/strict";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { createRequire } from "node:module";
import { join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import vm from "node:vm";
import ts from "typescript";

const require = createRequire(import.meta.url);
const options = { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX };
function load(path, imports = {}, globals = {}) {
  const module = { exports: {} };
  vm.runInNewContext(ts.transpileModule(readFileSync(new URL(path, import.meta.url), "utf8"), { compilerOptions: options }).outputText,
    { module, exports: module.exports, require: name => imports[name] ?? require(name), ...globals });
  return module.exports;
}

function memoryStorage() {
  const data = new Map();
  return { getItem: k => data.get(k) ?? null, setItem: (k, v) => data.set(k, String(v)), removeItem: k => data.delete(k) };
}

function fakeWindow() {
  const listeners = {}, timers = new Map();
  let nextTimer = 1;
  return {
    innerWidth: 1440, innerHeight: 900, scrollY: 0, localStorage: memoryStorage(),
    addEventListener: (type, fn) => (listeners[type] ??= new Set()).add(fn),
    removeEventListener: (type, fn) => listeners[type]?.delete(fn),
    dispatchEvent: event => listeners[event.type]?.forEach(fn => fn(event)),
    setInterval: fn => { timers.set(nextTimer, fn); return nextTimer++; },
    clearInterval: id => timers.delete(id),
    scrollTo() {},
    tick: () => [...timers.values()].forEach(fn => fn()),
    listeners,
  };
}
class CustomEvent { constructor(type) { this.type = type; } }
const nav = load("../lib/app-nav.ts");

/** Mọi mốc `data-tour` có trong mã giao diện (cùng các mốc chung của PageShell và mục menu). */
function anchorsInSource() {
  const root = fileURLToPath(new URL("..", import.meta.url));
  const ids = new Set();
  const walk = dir => {
    for (const name of readdirSync(dir)) {
      if (["node_modules", ".next", ".next-dev", "tests", "public"].includes(name)) continue;
      const path = join(dir, name);
      if (statSync(path).isDirectory()) walk(path);
      else if (path.endsWith(".tsx")) {
        for (const m of readFileSync(path, "utf8").matchAll(/(?:data-tour|tour)="([^"]+)"/g)) ids.add(m[1]);
      }
    }
  };
  walk(join(root, "components"));
  walk(join(root, "app"));
  return ids;
}

test("every tour step points at an anchor that exists in the UI code or the role's menu", () => {
  const { TOURS, TOUR_INTRO } = load("../lib/onboarding.ts");
  const anchors = anchorsInSource();
  for (const id of ["page-title", "page-actions", "page-content", "practice-start", "queue-filters"]) assert.ok(anchors.has(id), id);
  for (const role of ["trainee", "lead", "company_admin"]) {
    const hrefs = new Set(nav.navItems(role).map(i => i.href));
    const sections = TOURS[role];
    assert.ok(sections.length >= 7 && TOUR_INTRO[role].title, role);
    assert.equal(new Set(sections.map(s => s.href)).size, sections.length, `${role}: trùng phần`);
    for (const s of sections) {
      assert.ok(hrefs.has(s.href), `${role}: ${s.href} không có trên menu`);
      assert.ok(s.summary && s.steps.length >= 2, `${role}/${s.title}: thiếu mô tả hoặc bước`);
      for (const step of s.steps) {
        assert.ok(step.title && step.body, `${role}/${s.title}: bước trống`);
        const usable = step.target.filter(id => hrefs.has(id) || anchors.has(id));
        assert.ok(usable.length, `${role}/${s.title}/${step.title}: không mốc nào có trong mã (${step.target})`);
        assert.deepEqual(usable, step.target, `${role}/${s.title}/${step.title}: mốc không tồn tại`);
      }
    }
  }
  assert.deepEqual([...TOURS.admin], []);  // đội vận hành nội bộ: không tự hiện
});

test("auto tour shows only the first time per account on a browser", () => {
  const win = fakeWindow();
  const lib = load("../lib/onboarding.ts", {}, { window: win, CustomEvent });
  assert.equal(lib.claimAutoTour("lead", "Lead@Corp.vn"), true);
  assert.equal(lib.claimAutoTour("lead", "lead@corp.vn"), false, "đã hiện lần đầu: không tự hiện nữa, kể cả tab mới");
  assert.equal(lib.claimAutoTour("trainee", "an@corp.vn"), true, "tài khoản khác vẫn thấy lần đầu");
  assert.equal(lib.claimAutoTour("admin", "ops@dealmind.vn"), false);
  assert.deepEqual([...lib.markSectionSeen("lead", "lead@corp.vn", "/lead")], ["/lead"]);
  assert.deepEqual([...lib.seenSections("lead", "LEAD@corp.vn")], ["/lead"]);
  const blocked = load("../lib/onboarding.ts", {}, { window: { get localStorage() { throw new Error("blocked"); } }, CustomEvent });
  assert.equal(blocked.claimAutoTour("trainee", "a@b.vn"), false, "trình duyệt chặn lưu trữ: không hiện mỗi lần tải trang");
});

function renderTour({ role = "lead", email = "lead@corp.vn", win = fakeWindow(), targets = {} } = {}) {
  const hooks = [], effects = [], pushed = [];
  let cursor = 0, tree = null, pathname = "/lead";
  const react = {
    useState(initial) {
      const i = cursor++; hooks[i] ??= { value: typeof initial === "function" ? initial() : initial };
      return [hooks[i].value, v => { hooks[i].value = typeof v === "function" ? v(hooks[i].value) : v; }];
    },
    useRef(initial) { const i = cursor++; hooks[i] ??= { current: initial }; return hooks[i]; },
    useCallback(fn) { cursor++; return fn; },
    useEffect(fn, deps) {
      const i = cursor++, prev = hooks[i];
      if (!prev || deps.some((d, j) => d !== prev.deps[j])) {
        prev?.cleanup?.();
        hooks[i] = { deps };
        effects.push(() => { hooks[i].cleanup = fn(); });
      }
    },
  };
  const jsx = (type, props) => ({ type, props });
  const element = (id, box) => ({
    getBoundingClientRect: () => ({ ...box, right: box.left + box.width, bottom: box.top + box.height }),
    parentElement: null, isConnected: true, scrollIntoView() {}, closest: () => (id.startsWith("/") ? {} : null),
  });
  const document = {
    querySelectorAll: sel => Object.entries(targets).filter(([id]) => sel === `[data-tour="${id}"]`).map(([id, box]) => element(id, box)),
  };
  const lib = load("../lib/onboarding.ts", {}, { window: win, CustomEvent });
  const Tour = load("../components/app/OnboardingTour.tsx", {
    react, "react/jsx-runtime": { jsx, jsxs: jsx, Fragment: "fragment" }, "@/lib/onboarding": lib, "@/lib/app-nav": nav,
    "next/navigation": { useRouter: () => ({ push: href => { pushed.push(href); pathname = href; } }), usePathname: () => pathname },
    "./Icon": { default: "icon" }, "lucide-react": { Check: "check", ChevronRight: "chevron", CircleHelp: "help", List: "list", X: "x" },
  }, { window: win, document, getComputedStyle: () => ({ overflowX: "visible" }) }).default;
  const render = () => {
    for (let n = 0; n < 8; n++) {
      cursor = 0; tree = Tour({ role, email });
      const pending = effects.splice(0);
      if (!pending.length) break;
      pending.forEach(fn => fn());
    }
  };
  const settle = (ticks = 30) => { render(); for (let i = 0; i < ticks; i++) { win.tick(); render(); } };
  const nodes = node => Array.isArray(node) ? node.flatMap(nodes)
    : node && typeof node === "object" ? [node, ...nodes(node.props?.children ?? null)] : [];
  const text = node => Array.isArray(node) ? node.map(text).join("")
    : node && typeof node === "object" ? text(node.props?.children ?? null) : typeof node === "string" || typeof node === "number" ? String(node) : "";
  const button = label => nodes(tree).find(n => n.type === "button" && text(n).includes(label));
  const click = label => { const b = button(label); assert.ok(b, `không thấy nút «${label}»`); b.props.onClick(); settle(); };
  settle();
  return { lib, win, pushed, get tree() { return tree; }, render, settle, nodes, text, button, click };
}

test("index lists clickable sections; a section opens its page and highlights the real controls step by step", () => {
  const menuBox = { top: 300, left: 8, width: 238, height: 36 };
  const t = renderTour({ targets: {
    "/lead/hang-doi": menuBox,
    "queue-filters": { top: 360, left: 280, width: 900, height: 44 },
    "page-content": { top: 200, left: 280, width: 1100, height: 1400 },
    "/lead/gop-y": { ...menuBox, top: 340 },
  } });
  const { TOURS, TOUR_INTRO } = t.lib;
  const sections = TOURS.lead;
  const ring = () => t.nodes(t.tree).find(n => n.props?.className?.includes("ring-blue"));
  const dialog = () => t.nodes(t.tree).find(n => n.props?.role === "dialog");
  // Lần đầu: mục lục tự hiện, mỗi phần là một nút bấm được
  assert.match(t.text(t.tree), new RegExp(TOUR_INTRO.lead.title));
  assert.match(t.text(t.tree), /Đã xem 0\/8 phần/);
  for (const s of sections) assert.ok(t.button(s.title), `mục lục thiếu «${s.title}»`);
  assert.match(t.text(t.tree), /Xem lại bất cứ lúc nào bằng nút «Hướng dẫn»/);
  assert.ok(!t.nodes(t.tree).some(n => n.type === "input"), "không còn ô «không tự hiện»: chỉ hiện lần đầu");
  assert.match(dialog().props.className, /\bfont-body\b/);
  assert.ok(!t.nodes(t.tree).some(n => /^h[1-6]$/.test(n.type)), "không dùng h1–h6 (CSS chung lấn font/giãn dòng)");

  // Bấm «Thẩm định luyện tập»: chuyển trang, làm sáng mục menu, khung đặt bên phải
  t.click("Thẩm định luyện tập");
  assert.deepEqual(t.pushed, ["/lead/hang-doi"]);
  assert.match(t.text(t.tree), /Phần 3\/8 · Bước 1\/4/);
  assert.deepEqual([ring().props.style.top, ring().props.style.left], [294, 2]);
  assert.equal(dialog().props.style.left, 8 + 238 + 14);

  // Bước 2: mốc «queue-stats» không có trên trang → dùng mốc sau (vùng nội dung), chỉ làm sáng phần đang hiện
  t.click("Tiếp");
  assert.match(t.text(t.tree), new RegExp(sections[2].steps[1].title));
  assert.equal(ring().props.style.top, 194);
  assert.ok(ring().props.style.height < 900, "vùng dài hơn màn hình chỉ làm sáng phần đang hiện");
  t.click("Tiếp");
  assert.deepEqual([ring().props.style.top, ring().props.style.left], [354, 274], "làm sáng bộ lọc thật");

  // «Bỏ qua phần này» → sang tính năng tiếp theo (chuyển trang); «Quay lại» → bước cuối phần trước
  t.click("Bỏ qua phần này");
  assert.equal(t.pushed.at(-1), "/lead/gop-y");
  assert.match(t.text(t.tree), /Phần 4\/8 · Bước 1\/3/);
  t.click("Quay lại");
  assert.equal(t.pushed.at(-1), "/lead/hang-doi");
  assert.match(t.text(t.tree), /Phần 3\/8 · Bước 4\/4/);
  assert.equal(t.button("Bỏ qua phần này"), undefined, "bước cuối: nút chính là «Phần tiếp theo»");
  assert.ok(t.button("Phần tiếp theo"));

  // «Mục lục»: phần vừa xem hết được đánh dấu
  t.click("Mục lục");
  assert.match(t.text(t.tree), /Đã xem 1\/8 phần/);
  assert.match(t.text(t.tree), /Đã xem/);
  t.click("Để sau");
  assert.equal(t.tree, null);
  // Nút «Hướng dẫn» mở lại mục lục bất cứ lúc nào
  t.lib.openTour(); t.settle();
  assert.match(t.text(t.tree), /Xem tiếp: Bảng điều khiển đội/);
});

test("missing anchors explain themselves, Escape closes, the tour does not auto-open twice", () => {
  const win = fakeWindow();
  const t = renderTour({ win });
  t.click("Bảng điều khiển đội");
  assert.match(t.text(t.tree), /Mục này chưa hiện trên màn hình của bạn/);
  assert.equal(t.nodes(t.tree).find(n => n.props?.role === "dialog").props.style.transform, "translate(-50%, -50%)");
  win.listeners.keydown.forEach(fn => fn({ key: "Escape" })); t.settle();
  assert.equal(t.tree, null);
  assert.equal(renderTour({ win }).tree, null, "đã hiện lần đầu: lần sau không tự hiện");
  assert.equal(renderTour({ role: "admin" }).tree, null);
  // Đi hết phần cuối thì «Hoàn tất» đóng hướng dẫn
  const last = renderTour({ role: "trainee", email: "an@corp.vn" });
  const sections = last.lib.TOURS.trainee;
  last.click(sections.at(-1).title);
  for (let i = 1; i < sections.at(-1).steps.length; i++) last.click("Tiếp");
  last.click("Hoàn tất");
  assert.equal(last.tree, null);
});

test("top bar shows a labelled «Hướng dẫn» button for roles that have a tour", async () => {
  const react = require("react");
  const { renderToStaticMarkup } = require("react-dom/server");
  const win = fakeWindow();
  const lib = load("../lib/onboarding.ts", {}, { window: win, CustomEvent });
  const { default: AppTopBar } = load("../components/app/AppTopBar.tsx", {
    "./NotificationBell": { PageNotifications: () => null }, "./SearchBar": { default: () => null },
    "next/navigation": { usePathname: () => "/lead" },
    "next/link": { default: ({ children, ...props }) => react.createElement("a", props, children) },
    "@/lib/app-nav": nav, "@/lib/roles": load("../lib/roles.ts"), "@/lib/onboarding": lib,
    "@/app/actions/auth": { logout() {} },
  });
  const html = role => renderToStaticMarkup(react.createElement(AppTopBar, { role, name: "A", email: "a@b.vn" }));
  assert.match(html("lead"), /aria-label="Hướng dẫn"[^>]*>.*Hướng dẫn<\/span>/s);
  assert.match(html("trainee"), /aria-label="Hướng dẫn"/);
  assert.doesNotMatch(html("admin"), /aria-label="Hướng dẫn"/);
  let opened = 0;
  win.addEventListener(lib.TOUR_EVENT, () => opened++);
  lib.openTour();
  assert.equal(opened, 1);
});
