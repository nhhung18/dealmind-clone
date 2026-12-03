import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { test } from "node:test";
import vm from "node:vm";
import ts from "typescript";

const require = createRequire(import.meta.url);
function load(path, imports, globals = {}) {
  const module = { exports: {} };
  vm.runInNewContext(ts.transpileModule(readFileSync(new URL(path, import.meta.url), "utf8"), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX },
  }).outputText, { module, exports: module.exports, Response, URL, URLSearchParams, AbortController, ...globals,
    require: name => imports[name] ?? (name === "@/lib/utils" ? load("../lib/utils.ts", {})
      : name === "@/lib/notifications" ? load("../lib/notifications.ts", {})
      : name === "next/navigation" ? { useRouter: () => ({ push() {} }) } : require(name)) });
  return module.exports;
}

function route(session, response = Response.json([])) {
  const calls = [];
  const { GET, POST } = load("../app/api/notices/route.ts", {
    "@/lib/session.server": { getSession: async () => session },
    "@/lib/backend.server": { backendFetch: async (...args) => { calls.push(args); return response; } },
  });
  return { GET, POST, calls };
}

test("notice proxy requires a session and forwards only the server token for every role", async () => {
  const anonymous = route(null);
  assert.equal((await anonymous.GET()).status, 401);
  assert.equal(anonymous.calls.length, 0);
  for (const role of ["company_admin", "lead", "trainee", "admin"]) {
    const api = route({ role, token: "server-secret" }, Response.json([{ id: "scoped-notice" }]));
    const response = await api.GET();
    assert.equal(response.headers.get("Cache-Control"), "private, no-store");
    assert.deepEqual(await response.json(), [{ id: "scoped-notice" }]);
    assert.equal(api.calls[0][0], "/api/v1/auth/notices");
    assert.equal(api.calls[0][1].token, "server-secret");
    assert.equal(api.calls[0][1].tenant_id, undefined);
  }
});

test("notice proxy preserves expired-session errors and backend outages", async () => {
  for (const response of [null, Response.json({}, { status: 401 }), Response.json({}, { status: 403 })]) {
    const result = await route({ token: "stale-token" }, response).GET();
    assert.equal(result.status, response?.status ?? 503);
    assert.equal(result.headers.get("Cache-Control"), "private, no-store");
    assert.ok((await result.json()).error);
  }
});

function nodes(node) {
  if (Array.isArray(node)) return node.flatMap(nodes);
  return node && typeof node === "object" ? [node, ...nodes(node.props?.children)] : [];
}
function text(node) {
  if (Array.isArray(node)) return node.map(text).join(" ");
  return node && typeof node === "object" ? text(node.props?.children) : String(node ?? "");
}
const now = Date.now();
const notice = (id, level = "info", overrides = {}) => ({
  id, level, title: `Thông báo ${id}`, body: `Nội dung ${id}`, tenant_id: "TENANT-A", cancelled_at: null,
  starts_at: new Date(now - 60_000).toISOString(), expires_at: new Date(now + 86_400_000).toISOString(), ...overrides,
});

function bell({ items = [], personal, unread = 0, hasMore = false, storage = new Map(), account = "tenant-a:user-a", error,
  reply = (options, url) => url.startsWith("/api/notifications") ? Response.json({ items: personal ?? [], unread_count: unread, has_more: hasMore }) : Response.json(items) } = {}) {
  const hooks = [], effects = [], timers = new Map(), windowEvents = new Map(), documentEvents = new Map(), requests = [];
  let cursor = 0, tree, hidden = false;
  const navigation = [];
  const same = (a, b) => a && b && a.length === b.length && a.every((v, i) => Object.is(v, b[i]));
  const react = {
    ...require("react"),
    useState(initial) {
      const i = cursor++; hooks[i] ??= { value: typeof initial === "function" ? initial() : initial };
      return [hooks[i].value, value => { hooks[i].value = typeof value === "function" ? value(hooks[i].value) : value; }];
    },
    useRef(initial) { const i = cursor++; hooks[i] ??= { current: initial }; return hooks[i]; },
    useId() { cursor++; return "bell-test"; },
    useCallback(fn, deps) { const i = cursor++; if (!same(hooks[i]?.deps, deps)) hooks[i] = { fn, deps }; return hooks[i].fn; },
    useEffect(fn, deps) {
      const i = cursor++;
      if (!same(hooks[i]?.deps, deps)) effects.push(() => { hooks[i]?.cleanup?.(); hooks[i] = { deps, cleanup: fn() }; });
    },
  };
  const { default: Bell } = load("../components/app/NotificationBell.tsx", {
    react,
    "next/navigation": { useRouter: () => ({ push: path => navigation.push(path) }) },
    "@/lib/utils": load("../lib/utils.ts", {}),
  }, {
    localStorage: { getItem: key => storage.get(key) ?? null, setItem: (key, value) => storage.set(key, value) },
    window: {
      setInterval: (fn, ms) => { const id = Symbol(); timers.set(id, { fn, ms }); return id; },
      clearInterval: id => timers.delete(id),
      addEventListener: (key, fn) => windowEvents.set(key, fn), removeEventListener: key => windowEvents.delete(key),
    },
    document: { get hidden() { return hidden; }, addEventListener: (key, fn) => documentEvents.set(key, fn), removeEventListener: key => documentEvents.delete(key) },
    fetch: async (url, options) => { requests.push({ url, ...options }); return reply(options, url); },
  });
  function render() {
    do { cursor = 0; tree = Bell({ initialNotices: items, initialPersonal: personal, initialUnread: unread,
      initialHasMore: hasMore, storageKey: account, initialError: error });
      if (!effects.length) break;
      for (const effect of effects.splice(0)) effect();
    } while (true);
    return tree;
  }
  const api = {
    render, storage, requests, timers, windowEvents, documentEvents, navigation,
    button(label) { return nodes(render()).find(n => n.type === "button" && (n.props["aria-label"] === label || text(n).trim() === label)); },
    trigger() { return nodes(render()).find(n => n.type === "button" && n.props["aria-haspopup"] === "dialog"); },
    async settle() { await new Promise(setImmediate); render(); },
    hide(value) { hidden = value; },
    destroy() { for (const hook of hooks) hook?.cleanup?.(); },
  };
  render();
  return api;
}

test("bell starts collapsed, shows an empty state on demand and closes with Escape", async () => {
  const ui = bell();
  assert.equal(nodes(ui.render()).some(n => n.props?.role === "dialog"), false);
  ui.trigger().props.onClick(); await ui.settle();
  assert.match(text(ui.render()), /Chưa có thông báo/);
  assert.equal(nodes(ui.render()).filter(n => n.props?.role === "dialog").length, 1);
  ui.documentEvents.get("keydown")({ key: "Escape" });
  assert.equal(ui.trigger().props["aria-expanded"], false);
  ui.destroy();
});

test("unread counts use server receipts and only change after a successful save", async () => {
  const items = [notice("info", "info", { read_at: new Date().toISOString() }), notice("warning", "warning"), notice("critical", "critical"),
    notice("expired", "info", { expires_at: new Date(now - 1).toISOString() }),
    notice("future", "info", { starts_at: new Date(now + 86_400_000).toISOString() })];
  let fail = true;
  const ui = bell({ items, reply: options => options?.method === "POST" ? new Response(null, { status: fail ? 503 : 204 }) : Response.json(items) });
  assert.equal(ui.trigger().props["aria-label"], "Thông báo, 2 chưa đọc");
  ui.trigger().props.onClick(); await ui.settle();
  ui.button("Đánh dấu tất cả đã đọc").props.onClick(); await ui.settle();
  assert.equal(ui.trigger().props["aria-label"], "Thông báo, 2 chưa đọc");
  assert.match(text(ui.render()), /Chưa lưu được/);
  fail = false;
  ui.button("Đánh dấu tất cả đã đọc").props.onClick(); await ui.settle();
  assert.equal(ui.trigger().props["aria-label"], "Thông báo");
  assert.deepEqual(JSON.parse(ui.requests.find(r => r.method === "POST").body), { all: true });
  ui.destroy();
  assert.equal(bell({ items }).trigger().props["aria-label"], "Thông báo, 2 chưa đọc");
});

test("read proxy enforces origin/auth and forwards a scoped id or read-all", async () => {
  const request = (body, origin = "http://localhost:3000") => new Request("http://localhost:3000/api/notices", { method: "POST", headers: { Origin: origin, "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const anonymous = route(null);
  assert.equal((await anonymous.POST(request({ all: true }))).status, 401);
  const api = route({ token: "server-token" }, new Response(null, { status: 204 }));
  assert.equal((await api.POST(request({ all: true }, "https://foreign.test"))).status, 403);
  assert.equal((await api.POST(request({ id: "invalid" }))).status, 422);
  assert.equal((await api.POST(request({ all: true }))).status, 204);
  assert.equal(api.calls[0][0], "/api/v1/auth/notices/read-all");
  assert.equal(api.calls[0][1].token, "server-token");
  const id = "00000000-0000-0000-0000-000000000001";
  assert.equal((await api.POST(request({ id }))).status, 204);
  assert.equal(api.calls[1][0], `/api/v1/auth/notices/${id}/read`);
});

test("load failure keeps an explicit error and retry recovers without a false empty success", async () => {
  let failing = true;
  const ui = bell({ error: "Không tải được thông báo", reply: () => failing ? Response.json({}, { status: 503 }) : Response.json([notice("new")]) });
  ui.trigger().props.onClick(); await ui.settle();
  assert.equal(nodes(ui.render()).some(n => n.props?.role === "alert"), true);
  assert.match(text(ui.render()), /Chưa tải được thông báo/);
  failing = false;
  ui.button("Tải lại thông báo").props.onClick(); await ui.settle();
  assert.equal(nodes(ui.render()).some(n => n.props?.role === "alert"), false);
  assert.match(text(ui.render()), /Thông báo new/);
  ui.destroy();
});

test("refresh uses the same-origin proxy, pauses hidden tabs, and cleans up requests and timers", async () => {
  const ui = bell();
  const timer = [...ui.timers.values()][0];
  assert.equal(timer.ms, 60_000);
  ui.hide(true); timer.fn(); await ui.settle();
  assert.equal(ui.requests.length, 0);
  ui.hide(false); ui.windowEvents.get("focus")(); await ui.settle();
  assert.equal(ui.requests[0].url, "/api/notices");
  assert.equal(ui.requests[0].headers, undefined);
  assert.equal(ui.requests[0].cache, "no-store");
  ui.destroy();
  assert.equal(ui.requests[0].signal.aborted, true);
  assert.equal(ui.timers.size, 0);
  assert.equal(ui.windowEvents.size, 0);
  assert.equal(ui.documentEvents.size, 0);
});

test("an expired session clears cached notices, while malformed data reports a load error", async () => {
  for (const response of [Response.json({}, { status: 401 }), Response.json({ unexpected: true })]) {
    const ui = bell({ items: [notice("cached")], reply: () => response });
    ui.trigger().props.onClick(); await ui.settle();
    assert.equal(nodes(ui.render()).some(n => n.props?.role === "alert"), true);
    if (response.status === 401) assert.doesNotMatch(text(ui.render()), /Thông báo cached/);
    ui.destroy();
  }
});


test("the app top bar owns the notification bell and PageShell renders the page action once", () => {
  const notifications = load("../components/app/NotificationBell.tsx", {});
  const { default: PageShell } = load("../components/app/PageShell.tsx", {});
  const { createElement } = require("react");
  const { renderToStaticMarkup } = require("react-dom/server");
  const { default: AppTopBar } = load("../components/app/AppTopBar.tsx", {
    "./NotificationBell": notifications, "./SearchBar": { default: () => null },
    "next/navigation": { usePathname: () => "/cong-ty" },
    "next/link": { default: ({ children, ...props }) => createElement("a", props, children) },
    "@/lib/app-nav": load("../lib/app-nav.ts", {}), "@/lib/roles": load("../lib/roles.ts", {}),
    "@/lib/onboarding": load("../lib/onboarding.ts", {}),
    "@/app/actions/auth": { logout() {} },
  });
  const html = renderToStaticMarkup(createElement(notifications.NotificationProvider, {
    value: { initialNotices: [], storageKey: "test-account" },
  }, createElement(AppTopBar, { role: "company_admin", name: "Quản trị", email: "admin@example.vn" }),
  createElement(PageShell, { title: "Operations", desc: "Services", aside: createElement("button", null, "Create") }, "Content")));
  const header = html.match(/<header[^>]*>(.*?)<\/header>/s)?.[1];
  assert.ok(header);
  assert.match(html, /<h1[^>]*>Operations<\/h1>/);
  assert.match(header, /aria-label="Tài khoản"/);
  assert.match(header, /aria-haspopup="dialog"/);
  assert.equal((html.match(/aria-haspopup="dialog"/g) ?? []).length, 1);
  assert.equal((html.match(/>Create</g) ?? []).length, 1);
  assert.doesNotMatch(html, /fixed right-4|lg:h-14/);
});

test("account security remains reachable from the top bar profile menu", () => {
  const react = require("react");
  const { default: AppTopBar } = load("../components/app/AppTopBar.tsx", {
    react: { ...react, useState: () => [true, () => {}] },
    "./NotificationBell": { PageNotifications: () => null }, "./SearchBar": { default: () => null },
    "next/navigation": { usePathname: () => "/cong-ty" },
    "next/link": { default: ({ children, ...props }) => react.createElement("a", props, children) },
    "@/lib/app-nav": load("../lib/app-nav.ts", {}), "@/lib/roles": load("../lib/roles.ts", {}),
    "@/lib/onboarding": load("../lib/onboarding.ts", {}),
    "@/app/actions/auth": { logout() {} },
  });
  const html = require("react-dom/server").renderToStaticMarkup(react.createElement(AppTopBar,
    { role: "company_admin", name: "Quản trị", email: "admin@example.vn" }));
  assert.match(html, /href="\/cong-ty\/bao-mat"/);
  assert.match(html, /Bảo mật tài khoản/);
  assert.match(html, /Đăng xuất/);
});

function personalRoute(session, reply = () => Response.json({ items: [], unread_count: 0 })) {
  const calls = [];
  const routes = load("../app/api/notifications/[[...path]]/route.ts", {
    "@/lib/session.server": { getSession: async () => session },
    "@/lib/backend.server": { backendFetch: async (...args) => { calls.push(args); return reply(); } },
  });
  return { calls, request(method = "GET", path = "", query = "", origin = "http://localhost:3000") {
    return routes[method](new Request(`http://localhost:3000/api/notifications${path ? `/${path}` : ""}${query}`, {
      method, headers: { Origin: origin },
    }), { params: Promise.resolve({ path: path ? path.split("/") : undefined }) });
  } };
}

test("personal proxy forwards paging and server identity, validates paths, and rejects foreign-origin writes", async () => {
  assert.equal((await personalRoute(null).request()).status, 401);
  for (const role of ["admin", "company_admin", "lead", "trainee"]) {
    const api = personalRoute({ role, token: "server-only" });
    const r = await api.request("GET", "", "?offset=20&limit=10&unread=true&tenant_id=FOREIGN&user_id=FOREIGN");
    assert.equal(r.status, 200);
    assert.equal(r.headers.get("Cache-Control"), "private, no-store");
    assert.equal(api.calls[0][0], "/api/v1/notifications?limit=10&offset=20&unread=true");
    assert.equal(api.calls[0][1].token, "server-only");
    assert.equal(api.calls[0][1].body, undefined);
  }
  const api = personalRoute({ token: "private" }, () => new Response(null, { status: 204 }));
  const id = "00000000-0000-0000-0000-000000000001";
  assert.equal((await api.request("PATCH", `${id}/read`, "", "https://foreign.test")).status, 403);
  assert.equal((await api.request("PATCH", "invalid/read")).status, 404);
  assert.equal((await api.request("POST", `${id}/read`)).status, 404);
  assert.equal(api.calls.length, 0);
  assert.equal((await api.request("PATCH", `${id}/read`)).status, 204);
  assert.equal(api.calls[0][1].method, "PATCH");
  assert.equal(api.calls[0][0], `/api/v1/notifications/${id}/read`);
  assert.equal((await api.request("POST", "mark-all-read")).status, 204);
  assert.equal(api.calls[1][0], "/api/v1/notifications/mark-all-read");
  assert.equal((await api.request("GET", "../auth/me")).status, 404);
});

test("personal proxy preserves unread count and backend error statuses", async () => {
  const api = personalRoute({ token: "t" }, () => Response.json({ unread_count: 51 }));
  const r = await api.request("GET", "unread-count");
  assert.deepEqual(await r.json(), { unread_count: 51 });
  assert.equal(api.calls[0][0], "/api/v1/notifications/unread-count");
  for (const status of [401, 403, 404, 422, 503]) {
    const r = await personalRoute({ token: "t" }, () => Response.json({}, { status })).request();
    assert.equal(r.status, status);
  }
  assert.equal((await personalRoute({ token: "t" }, () => null).request()).status, 503);
});

const personalNotice = (id, overrides = {}) => ({ id, title: `Kết quả ${id}`, body: `Điểm đã sẵn sàng ${id}`,
  category: "scoring", created_at: new Date(now - 120_000).toISOString(), is_read: false, read_at: null,
  action_url: "/trainee/bao-cao?session=2041", ...overrides });
const personalButton = (ui, title) => nodes(ui.render()).find(n => n.type === "button" && text(n).includes(title));

test("personal badges count beyond page size, and read failures prevent navigation and false success", async () => {
  const n = personalNotice("score");
  let failed = true;
  const ui = bell({ personal: [n], unread: 51, items: [notice("maintenance")], reply: (options, url) => {
    if (options?.method === "PATCH") return new Response(null, { status: failed ? 503 : 204 });
    return url === "/api/notices" ? Response.json([notice("maintenance")]) : Response.json({ items: [n], unread_count: 51 });
  } });
  assert.equal(ui.trigger().props["aria-label"], "Thông báo, 52 chưa đọc");
  ui.trigger().props.onClick(); await ui.settle();
  assert.equal(personalButton(ui, "Thông báo cá nhân").props["aria-pressed"], true);
  assert.match(text(ui.render()), /2 phút trước/);
  await personalButton(ui, "Kết quả score").props.onClick(); await ui.settle();
  assert.equal(ui.navigation.length, 0);
  assert.match(text(ui.render()), /Chưa lưu được/);
  assert.equal(ui.trigger().props["aria-label"], "Thông báo, 52 chưa đọc");
  failed = false;
  await personalButton(ui, "Kết quả score").props.onClick(); await ui.settle();
  assert.deepEqual(ui.navigation, ["/trainee/bao-cao?session=2041"]);
  assert.equal(ui.trigger().props["aria-label"], "Thông báo, 51 chưa đọc");
  assert.equal(ui.trigger().props["aria-expanded"], false);
  ui.destroy();
  assert.equal(ui.requests.filter(r => r.method === "PATCH").at(-1).signal.aborted, true);
});

test("personal mark-all-read keeps platform receipts and the system tab intact", async () => {
  const personal = [personalNotice("one"), personalNotice("two", { category: "feedback" })];
  const ui = bell({ personal, unread: 30, items: [notice("system")], reply: (options, url) => options?.method === "POST"
    ? new Response(null, { status: 204 }) : url === "/api/notices" ? Response.json([notice("system")])
    : Response.json({ items: personal, unread_count: 30 }) });
  ui.trigger().props.onClick(); await ui.settle();
  await ui.button("Đánh dấu tất cả đã đọc").props.onClick(); await ui.settle();
  assert.equal(ui.trigger().props["aria-label"], "Thông báo, 1 chưa đọc");
  assert.equal(ui.requests.find(r => r.method === "POST").url, "/api/notifications/mark-all-read");
  personalButton(ui, "Thông báo hệ thống").props.onClick(); await ui.settle();
  assert.match(text(ui.render()), /Thông báo system/);
  assert.equal(ui.button("Đánh dấu tất cả đã đọc").props.disabled, false);
  ui.destroy();
});

test("personal load-more appends pages, and a source failure leaves the other tab working", async () => {
  const first = personalNotice("first"), second = personalNotice("second");
  let fail = false;
  const ui = bell({ personal: [first], unread: 2, hasMore: true, items: [notice("system")], reply: (options, url) => {
    if (url === "/api/notices") return Response.json([notice("system")]);
    if (fail) return Response.json({}, { status: 503 });
    return Response.json({ items: url.includes("offset=") ? [second] : [first], unread_count: 2, has_more: !url.includes("offset=") });
  } });
  ui.trigger().props.onClick(); await ui.settle();
  ui.button("Xem thêm thông báo").props.onClick(); await ui.settle();
  assert.match(text(ui.render()), /Kết quả first/);
  assert.match(text(ui.render()), /Kết quả second/);
  assert.equal(ui.button("Xem thêm thông báo"), undefined);
  assert.ok(ui.requests.some(r => r.url === "/api/notifications?offset=1"));
  fail = true;
  ui.button("Tải lại thông báo").props.onClick(); await ui.settle();
  assert.match(text(ui.render()), /Chưa tải được thông báo cá nhân/);
  personalButton(ui, "Thông báo hệ thống").props.onClick(); await ui.settle();
  assert.match(text(ui.render()), /Thông báo system/);
  assert.equal(nodes(ui.render()).some(n => n.props?.role === "alert"), false);
  ui.destroy();
});

test("relative time is Vietnamese and navigation accepts only internal application pages", () => {
  const { relativeTime, notificationPath } = load("../lib/notifications.ts", {});
  const now = Date.parse("2026-10-13T10:00:00Z");
  for (const [elapsed, expected] of [[0, "Vừa xong"], [60_000, "1 phút trước"], [3_600_000, "1 giờ trước"], [86_400_000, "Hôm qua"], [172_800_000, "2 ngày trước"]])
    assert.equal(relativeTime(new Date(now - elapsed).toISOString(), now), expected);
  assert.equal(relativeTime("invalid", now), "");
  assert.equal(notificationPath("/trainee/bao-cao?session=2041"), "/trainee/bao-cao?session=2041");
  for (const unsafe of [null, "///[", "javascript:alert(1)", "//evil.test", "https://evil.test", "/\\evil.test", "/api/auth/expired", "/trainee/../../api/auth/logout", "/trainee/%2e%2e/api/auth/logout"])
    assert.equal(notificationPath(unsafe), null);
});

test("expired personal sessions clear cached inbox without discarding system notices", async () => {
  const ui = bell({ personal: [personalNotice("cached")], unread: 9, items: [notice("system")],
    reply: (options, url) => url === "/api/notices" ? Response.json([notice("system")]) : Response.json({}, { status: 401 }) });
  ui.trigger().props.onClick(); await ui.settle();
  assert.equal(ui.trigger().props["aria-label"], "Thông báo, 1 chưa đọc");
  assert.doesNotMatch(text(ui.render()), /Kết quả cached/);
  assert.ok(nodes(ui.render()).some(n => n.props?.role === "alert"));
  personalButton(ui, "Thông báo hệ thống").props.onClick(); await ui.settle();
  assert.match(text(ui.render()), /Thông báo system/);
  ui.destroy();
});

test("an aborted older response cannot clear the refreshed personal inbox", async () => {
  let release, personalCalls = 0;
  const old = new Promise(resolve => { release = resolve; });
  const fresh = personalNotice("fresh");
  const ui = bell({ personal: [], reply: (options, url) => {
    if (url === "/api/notices") return Response.json([]);
    if (++personalCalls === 1) return old;
    return Response.json({ items: [fresh], unread_count: 1, has_more: false });
  } });
  ui.trigger().props.onClick(); await ui.settle();
  assert.match(text(ui.render()), /Kết quả fresh/);
  release(Response.json({}, { status: 401 })); await ui.settle();
  assert.match(text(ui.render()), /Kết quả fresh/);
  assert.equal(ui.trigger().props["aria-label"], "Thông báo, 1 chưa đọc");
  ui.destroy();
});
