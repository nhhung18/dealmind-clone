import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { test } from "node:test";
import vm from "node:vm";
import ts from "typescript";

const require = createRequire(import.meta.url);
const source = readFileSync(new URL("../app/api/scenario-studio/[[...path]]/route.ts", import.meta.url), "utf8");

function setup({ session = { role: "lead", email: "lead@test", name: "Lead", token: "private" },
  user = { role: "lead", email: "lead@test", full_name: "Real Lead", tenant_id: "TENANT" }, authStatus = 200,
  response = () => Response.json({ ok: true, projects: [] }), production = false, openAll = false, projectSource = null } = {}) {
  const calls = [];
  let requestSignal;
  const module = { exports: {} };
  vm.runInNewContext(ts.transpileModule(source, {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  }).outputText, {
    exports: module.exports, module, Request, Response, Headers, AbortSignal, TextDecoder, URL, URLSearchParams,
    process: { env: { NODE_ENV: production ? "production" : "development", ...(openAll ? { DEALMIND_OPEN_ALL_FEATURES: "1" } : {}) } },
    require(name) {
      if (name === "next/server") return require(name);
      if (name === "node:crypto") return require(name);
      if (name === "@/lib/session.server") return { getSession: async () => session };
      if (name === "@/lib/backend.server") return {
        backendUrl: () => "http://backend",
        forwardedFor: () => ({}),
        backendFetch: async (path, options) => {
          assert.equal(options.token, session.token);
          if (path.startsWith("/api/v1/lead/documents/source/")) return projectSource ? Response.json(projectSource) : new Response(null, { status: 404 });
          assert.equal(path, "/api/v1/auth/me");
          return authStatus === 0 ? null : Response.json(user, { status: authStatus });
        },
      };
      throw new Error(name);
    },
    fetch: async (url, init) => {
      if (new URL(url).pathname !== "/scenario/") assert.equal(init.signal, requestSignal);
      calls.push({ url, ...init });
      return response();
    },
  });
  async function call(path = "", method = "GET", body, headers = {}) {
    const request = new Request(`http://localhost:3000/api/scenario-studio${path ? `/${path}` : ""}`, {
      method, body, headers: { ...(method === "POST" ? { origin: "http://localhost:3000" } : {}), ...headers },
    });
    requestSignal = request.signal;
    return module.exports[method](request, { params: Promise.resolve({ path: path.split("?")[0].split("/").filter(Boolean) }) });
  }
  return { calls, call };
}

test("studio routes build URLs through the authenticated proxy", async () => {
  const html = readFileSync(new URL("../../../web/scenario/index.html", import.meta.url), "utf8");
  const s = setup({ response: () => new Response(html, { headers: { "Content-Type": "text/html" } }) });
  const r = await s.call();
  const transformed = await r.text();
  assert.equal(r.status, 200);
  assert.equal(s.calls[0].url, "http://backend/scenario/");
  assert.ok(transformed.includes("/api/scenario-studio/scenario/build"));
  assert.ok(!transformed.includes("/api/voice/") && !transformed.includes("/coach/"));
  assert.ok(!transformed.includes("'/api/scenario/"));
  assert.ok(!transformed.includes("'/api/voice/"));
  assert.equal(r.headers.get("x-frame-options"), "SAMEORIGIN");
});

test("build-only studio boots and renders tree details without practice DOM", async () => {
  const html = readFileSync(new URL("../../../web/scenario/index.html", import.meta.url), "utf8");
  const dropdown = html.split('<details class="card" id="diagnostics">')[1].split('</details>')[0];
  for (const id of ["claims", "log", "metrics"]) assert.ok(dropdown.includes(`id="${id}"`));
  assert.ok(!html.includes('id="diagnostics" open'));
  for (const removed of ["modePractice", "practiceControls", "chatForm", "btnGoto", "chkPath", "getUserMedia", "/coach/", "/api/voice/"]) {
    assert.ok(!html.includes(removed), removed);
  }
  const nodes = new Map();
  function discover(markup) {
    for (const [, id] of markup.matchAll(/\bid="([^"$]+)"/g)) {
      if (nodes.has(id)) continue;
      nodes.set(id, {
        textContent: "", checked: true, hidden: false, value: "",
        set innerHTML(value) { this.markup = value; this.queried = {}; discover(value); },
        get innerHTML() { return this.markup || ""; },
        querySelectorAll(selector) {
          if(id !== 'treeWrap') return [];
          const role = selector === '.nd' ? 'nd' : selector === '.edl' ? 'edl' : null;
          if(!role) return [];
          this.queried ??= {};
          if(this.queried[selector]) return this.queried[selector];
          return this.queried[selector] = [...this.innerHTML.matchAll(new RegExp(`<g class="${role}[^\"]*"([^>]*)>`, 'g'))].map(([, attrs]) => ({
            dataset: { id: attrs.match(/data-id="([^"]+)"/)?.[1], target: attrs.match(/data-target="([^"]+)"/)?.[1] },
            focus() {},
          }));
        }, addEventListener() {}, setAttribute() {}, focus() {},
        getBoundingClientRect: () => ({ width: 900, height: 600 }),
        classList: { toggle() {}, add() {}, remove() {} },
      });
    }
  }
  discover(html.split('<script type="module">')[0]);
  const calls = [];
  let latestJob = null, disconnected = false;
  const context = vm.createContext({
    window: { addEventListener() {} }, clearTimeout() {}, setTimeout: () => 1,
    document: { querySelector: selector => nodes.get(selector.slice(1)), querySelectorAll: () => [] },
    // A stored practice mode must not hide the build controls or trigger voice calls.
    localStorage: { getItem: () => "practice" },
    alert: message => assert.fail(message),
    fetch: async (url, init) => {
      calls.push(url);
      if (disconnected) throw new Error("Offline");
      if (init?.method === "POST") {
        assert.equal(url, "/api/scenario/build/jobs");
        latestJob = { id: "j1", status: "running" };
        return Response.json({ job: latestJob }, { status: 202 });
      }
      return Response.json(url.endsWith("/sample") ? { documents: { "sample.md": "Sample" }, taxonomy: [] } : url.includes("/build/jobs/") ? { job: latestJob } : { trees: [] });
    },
  });
  const script = html.split('<script type="module">')[1].split("</script>")[0];
  await new vm.Script(script).runInContext(context);
  assert.deepEqual(calls, ["/api/scenario/sample", "/api/scenario/store/projects/demo", "/api/scenario/build/jobs/demo"]);
  assert.equal(nodes.get("doc").value, "Sample");
  assert.equal(typeof nodes.get("btnExtract").onclick, "function");
  context.tree = {
    root: "root", claims: [], edges: [{ id: "e1", source: "root", target: "end", examples: ["Customer question"], condition: "question", intent: "ask" }],
    nodes: ["root", "end"].map((id, i) => ({ id, kind: i ? "close" : "root", title: id, tone: { label: "neutral", intensity: 1 },
      allowed_claims: [], guardrails: [], utterance_template: "Approved answer", is_terminal: !!i })),
  };
  vm.runInContext('setTree(tree, "v1", {ok: true}); selectNode("end");', context);
  assert.ok(nodes.get("treeWrap").innerHTML.includes("Customer question"));
  assert.ok(nodes.get("detail").innerHTML.includes("Approved answer"));
  assert.equal(nodes.get("treebar").hidden, false);
  const fullSale = "Để em tư vấn sát hơn, anh chị đang băn khoăn về mức giá hay dòng tiền thanh toán và phương án vay thế nào? Em sẽ giải thích rõ từng điều kiện áp dụng theo tài liệu.";
  context.tree.nodes[1].utterance_template = fullSale;
  context.tree.claims = [{ id: "C001", text: '<img src=x onerror=alert(1)> dữ kiện đầy đủ', source_span: "Source" }];
  context.tree.nodes[0].allowed_claims = ["C001"];
  context.tree.nodes[0].utterance_template = "Em xin giải thích chính sách {{C001}} và tất cả điều kiện áp dụng theo tài liệu đã được duyệt.";
  vm.runInContext('setTree(tree, "v1", {ok:true});', context);
  const oldHeight = vm.runInContext('state.layout.content.end.h', context);
  nodes.get("treeWrap").querySelectorAll('.nd').find(n => n.dataset.id === 'end').onclick();
  assert.ok(vm.runInContext('state.layout.content.end.h', context) > oldHeight);
  assert.equal(vm.runInContext('state.layout.content.end.answer.join(" ")', context), `“${fullSale}”`);
  assert.ok(nodes.get("treeWrap").innerHTML.includes('aria-expanded="true"'));
  nodes.get("treeWrap").querySelectorAll('.nd').find(n => n.dataset.id === 'end').onkeydown({key: 'Enter', preventDefault() {}});
  assert.equal(vm.runInContext('state.layout.content.end.h', context), oldHeight);
  vm.runInContext('selectNode("root");', context);
  assert.ok(nodes.get("treeWrap").innerHTML.includes('&lt;img'));
  assert.ok(!nodes.get("treeWrap").innerHTML.includes('<img src=x'));
  context.tree.edges[0].examples = ["Anh đang xem giá và khoản phải chuẩn bị ban đầu, cần biết đầy đủ điều kiện thanh toán."];
  vm.runInContext('drawTree();', context);
  nodes.get("treeWrap").querySelectorAll('.edl')[0].onclick();
  assert.ok(nodes.get("edgeDetail"));
  assert.ok(nodes.get("treeWrap").innerHTML.includes(context.tree.edges[0].examples[0]));
  nodes.get("closeEdgeDetail").onclick();
  assert.equal(nodes.get("edgeDetail").hidden, true);
  vm.runInContext('state.claims = [{id:"C1"}];', context);
  await context.buildTree();
  assert.equal(nodes.get("btnBuild").disabled, true);
  assert.ok(nodes.get("buildStatus").innerHTML.includes('class="spin"'));
  await context.buildTree();
  assert.equal(calls.filter(url => url === "/api/scenario/build/jobs").length, 1);
  // A new page instance discovers the running job without localStorage or the old request.
  const returning = vm.createContext({ document: context.document, window: context.window,
    fetch: context.fetch, alert: context.alert, setTimeout: context.setTimeout, clearTimeout: context.clearTimeout });
  await new vm.Script(script).runInContext(returning);
  assert.equal(vm.runInContext("state.buildBusy", returning), true);
  disconnected = true;
  await returning.refreshBuildJob();
  assert.equal(nodes.get("btnBuild").disabled, true);
  disconnected = false;
  latestJob = { id: "j1", status: "succeeded", result: { tree: context.tree, version: "v2", passed: true,
    verdict: "Passed", latency_ms: 50, report: { passed: true, verdict: "Passed", counts: { blocker: 0 }, metrics: [] } } };
  await returning.refreshBuildJob();
  assert.equal(vm.runInContext("state.version", returning), "v2");
  assert.equal(nodes.get("gateStat").textContent, "đạt");
  assert.ok(!nodes.get("buildStatus").innerHTML.includes('class="spin"'));
  vm.runInContext('state.appliedJob = null; state.runnable = {ok:true, why:"lead đã duyệt"};', returning);
  latestJob.result.passed = false;
  await returning.refreshBuildJob();
  assert.equal(vm.runInContext("state.runnable.ok", returning), true);
  assert.equal(vm.runInContext("state.runnable.why", returning), "lead đã duyệt");
  latestJob = { id: "j2", status: "failed", error: "Model unavailable" };
  await returning.refreshBuildJob();
  assert.ok(nodes.get("buildStatus").innerHTML.includes("Model unavailable"));
  assert.equal(vm.runInContext("state.buildBusy", returning), false);
});

test("anonymous, wrong role, revoked and unavailable auth never reach the studio", async () => {
  for (const [options, status] of [
    [{ session: null }, 401], [{ session: { role: "trainee" } }, 403],
    [{ authStatus: 401 }, 401], [{ user: { role: "admin", email: "lead@test" } }, 403],
    [{ authStatus: 0 }, 503], [{ production: true }, 503],
  ]) {
    const s = setup(options);
    assert.equal((await s.call("scenario/sample")).status, status);
    assert.equal((await s.call()).status, status);
    assert.equal(s.calls.length, 0);
  }
});

test("production demo deploy opens the studio with DEALMIND_OPEN_ALL_FEATURES but still requires a lead", async () => {
  const open = setup({ production: true, openAll: true });
  assert.equal((await open.call("scenario/sample")).status, 200);
  assert.equal(open.calls.length, 1);
  const trainee = setup({ production: true, openAll: true, session: { role: "trainee" } });
  assert.equal((await trainee.call("scenario/sample")).status, 403);
  assert.equal(trainee.calls.length, 0);
});

test("only the expected endpoints and same-origin writes are forwarded", async () => {
  const s = setup();
  for (const path of ["scenario/sample", "scenario/build/jobs/demo", "scenario/store/projects", "scenario/store/projects/demo",
    "scenario/store/projects/demo/trees/20261001-123000-abcd"]) {
    assert.equal((await s.call(path)).status, 200);
    assert.equal(s.calls.at(-1).url, `http://backend/api/${path}`);
  }
  for (const path of ["scenario/extract", "scenario/build", "scenario/build/jobs", "scenario/evaluate", "scenario/store/projects/demo/trees"]) {
    assert.equal((await s.call(path, "POST", "{}", { "content-type": "application/json" })).status, 200);
  }
  assert.equal(s.calls.at(-1).signal.aborted, false);
  const count = s.calls.length;
  assert.equal((await s.call("scenario/build", "POST", "{}", { origin: "http://other" })).status, 403);
  assert.equal((await s.call("scenario/../auth/me")).status, 404);
  assert.equal((await s.call("scenario/sample", "POST", "{}")).status, 404);
  assert.equal(s.calls.length, count);
});

test("approval uses the live account identity and preserves backend failures", async () => {
  const s = setup({ response: () => Response.json({ detail: "Không có cây" }, { status: 404 }) });
  const path = "scenario/store/projects/demo/trees/v1/approve";
  const r = await s.call(path, "POST", JSON.stringify({ approved_by: "spoofed", note: "accept warnings" }));
  assert.deepEqual(JSON.parse(s.calls[0].body), { approved_by: "Real Lead", note: "accept warnings" });
  assert.equal(r.status, 404);
  assert.deepEqual(await r.json(), { detail: "Không có cây" });
  assert.equal((await s.call(path, "POST", "not json")).status, 400);
  assert.equal((await s.call(path, "POST", "null")).status, 400);
  const longName = setup({ user: { role: "lead", email: "lead@test", full_name: "L".repeat(120) } });
  await longName.call(path, "POST", "{}");
  assert.equal(JSON.parse(longName.calls[0].body).approved_by.length, 80);
});

test("lead proxy no longer exposes coaching or voice endpoints", async () => {
  const s = setup();
  for (const path of ["scenario/coach/profiles", "scenario/coach/personas", "scenario/store/projects/demo/sessions/S123"]) {
    assert.equal((await s.call(path)).status, 404, path);
  }
  for (const path of ["scenario/coach/persona", "scenario/coach/start", "scenario/coach/turn", "scenario/coach/turn_audio", "scenario/coach/goto", "voice/tts"]) {
    assert.equal((await s.call(path, "POST", "{}")).status, 404, path);
  }
  assert.equal(s.calls.length, 0);
});

test("backend disconnect gives a visible failure instead of a success", async () => {
  const s = setup({ response: () => { throw new Error("offline"); } });
  assert.equal((await s.call("scenario/build", "POST", "{}")).status, 503);
  const page = await s.call();
  assert.equal(page.status, 503);
  assert.ok((await page.text()).includes("Thử lại"));
});

test("selected project source is injected safely and forwarded with bearer auth", async () => {
  const html = readFileSync(new URL("../../../web/scenario/index.html", import.meta.url), "utf8");
  const projectSource = { studio_id: "u-private-project", title: "Actual project", documents: { "policy.md": "</script><img src=x onerror=alert(1)>" }, taxonomy: [] };
  const s = setup({ projectSource, response: () => new Response(html) });
  const r = await s.call("?project=P1&documents=d1&on=2026-10-02");
  assert.equal(r.status, 200);
  const output = await r.text();
  assert.ok(output.includes("globalThis.__PROJECT_SOURCE__="));
  assert.ok(output.includes("\\u003c/script>"));
  assert.ok(!output.includes(projectSource.documents["policy.md"]));
  assert.equal(s.calls[0].headers.get("Authorization"), "Bearer private");
  const missing = setup({ response: () => new Response(html) });
  assert.equal((await missing.call("?project=P2")).status, 404);
});

test("uploaded namespaces cannot be read or built by another tenant", async () => {
  const s = setup();
  assert.equal((await s.call("scenario/store/projects/u-foreign-project")).status, 404);
  assert.equal((await s.call("scenario/build/jobs", "POST", JSON.stringify({ project_id: "u-foreign-project" }))).status, 404);
  assert.equal((await s.call("scenario/build/jobs", "POST", JSON.stringify({ project_id: ".u-foreign-project" }))).status, 404);
  assert.equal(s.calls.length, 0);
});

test("studio boots with selected indexed text instead of fetching sample documents", async () => {
  const html = readFileSync(new URL("../../../web/scenario/index.html", import.meta.url), "utf8");
  const nodes = new Map();
  for (const [, id] of html.matchAll(/\bid="([^"$]+)"/g)) nodes.set(id, {
    value: "", textContent: "", innerHTML: "", classList: { toggle() {} }, querySelectorAll: () => [], addEventListener() {}, setAttribute() {},
    getBoundingClientRect: () => ({ width: 900, height: 600 }),
  });
  const calls = [];
  const context = vm.createContext({
    __PROJECT_SOURCE__: { studio_id: "u-own-P1", title: "My project", session_date: "2026-10-02", documents: { "policy.md": "Discount 8 percent" }, taxonomy: [] },
    window: { addEventListener() {} }, clearTimeout() {}, setTimeout: () => 1,
    document: { querySelector: s => nodes.get(s.slice(1)) },
    fetch: async (url, init) => {
      calls.push({ url, ...init });
      return Response.json(url.includes("/build/jobs/") ? { job: null } : { trees: [] });
    },
  });
  await new vm.Script(html.split('<script type="module">')[1].split("</script>")[0]).runInContext(context);
  assert.deepEqual(calls.map(c => c.url), ["/api/scenario/store/projects/u-own-P1", "/api/scenario/build/jobs/u-own-P1"]);
  assert.equal(nodes.get("doc").value, "Discount 8 percent");
  assert.equal(nodes.get("doc").hidden, true);
  assert.equal(nodes.get("docList").hidden, false);
  assert.equal(nodes.get("btnExtract").disabled, false);
  vm.runInContext('state.claims=[{id:"C1"}];', context);
  await context.buildTree();
  const body = JSON.parse(calls.at(-1).body);
  assert.equal(body.title, "My project");
  assert.equal(body.project_id, "u-own-P1");
  assert.equal(body.documents["policy.md"], "Discount 8 percent");
  // A completed old job must not restore claims from a different document selection.
  context.oldJob = { id: "old-job", status: "succeeded", result: {
    version: "old-v1", documents: { "old.md": "Discount 10 percent" }, passed: false, verdict: "old tree",
    tree: { root: "root", nodes: [{ id: "root", kind: "root", title: "Old tree", utterance_template: "Old policy", allowed_claims: [], guardrails: [], tone: { label: "neutral", intensity: 1 }, is_terminal: true }], edges: [], claims: [{ id: "OLD" }] },
    report: { metrics: [], counts: {} }, latency_ms: 1,
  } };
  vm.runInContext('state.claims=[]; applyBuildJob(oldJob);', context);
  assert.equal(vm.runInContext("state.claims.length", context), 0);
  assert.equal(nodes.get("btnBuild").disabled, true);
  assert.equal(nodes.get("doc").value, "Discount 8 percent");
});
