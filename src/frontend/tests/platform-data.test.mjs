import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { test } from "node:test";
import vm from "node:vm";
import ts from "typescript";
const require = createRequire(import.meta.url);
function load(path, imports = {}, globals = {}) {
  const module = { exports: {} };
  vm.runInNewContext(ts.transpileModule(readFileSync(new URL(path, import.meta.url), "utf8"), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX },
  }).outputText, { module, exports: module.exports, URL, Response, Request, AbortSignal, process: { env: { NODE_ENV: "production" } }, ...globals, require: name => imports[name] ?? require(name) });
  return module.exports;
}

const backendServer = load("../lib/backend.server.ts", { "next/headers": {}, "next/navigation": {} });

test("backend proxy forwards only the first client IP for per-IP AI limits", () => {
  const forwardedFor = (headers) => ({ ...backendServer.forwardedFor(headers) });
  assert.deepEqual(forwardedFor(new Headers({ "x-forwarded-for": "203.0.113.9, 10.0.0.2" })), { "X-Forwarded-For": "203.0.113.9" });
  assert.deepEqual(forwardedFor(new Headers({ "x-real-ip": "198.51.100.4" })), { "X-Forwarded-For": "198.51.100.4" });
  assert.deepEqual(forwardedFor(new Headers()), {});
});

test("voice production proxies require auth/origin, forward session and preserve request id without provider error bodies", async () => {
  for (const kind of ["tts", "transcribe"]) {
    const calls = [];
    let session = null;
    const { POST } = load(`../app/api/voice/${kind}/route.ts`, { "@/lib/session.server": { getSession: async () => session }, "@/lib/backend.server": backendServer }, {
      fetch: async (url, options) => { calls.push([url, options]); return Response.json({ detail: "private provider diagnostic" }, { status: 503, headers: { "X-Request-ID": "request-id" } }); },
    });
    const request = (origin = "http://localhost:3000") => new Request(`http://localhost:3000/api/voice/${kind}`, { method: "POST", headers: { Origin: origin, "X-Forwarded-For": "203.0.113.9", ...(kind === "tts" ? { "Content-Type": "application/json" } : {}) }, body: kind === "tts" ? JSON.stringify({ text: "Hi", session_id: 77 }) : new FormData() });
    assert.equal((await POST(request())).status, 401);
    session = { role: "trainee", token: "server-token" };
    assert.equal((await POST(request("https://foreign.test"))).status, 403);
    assert.equal(calls.length, 0);
    const response = await POST(request());
    assert.equal(response.status, 503);
    assert.equal(response.headers.get("x-request-id"), "request-id");
    assert.doesNotMatch(await response.text(), /private provider diagnostic|server-token/);
    assert.equal(calls[0][1].headers.Authorization, "Bearer server-token");
    assert.equal(calls[0][1].headers["X-Forwarded-For"], "203.0.113.9");
    if (kind === "tts") assert.equal(JSON.parse(calls[0][1].body).session_id, 77);
  }
});

test("voice readiness forwards the authenticated token in production", async () => {
  const calls = [];
  const { GET } = load("../app/api/voice/status/route.ts", {
    "@/lib/session.server": { getSession: async () => ({ role: "trainee", token: "server-token" }) },
    "@/lib/backend.server": { backendFetch: async (...args) => { calls.push(args); return Response.json({ state: "ready" }); } },
  });
  assert.equal((await GET()).status, 200);
  assert.equal(calls[0][0], "/api/voice/stt/status");
  assert.equal(calls[0][1].token, "server-token");
});

test("avatar tracking creates a receipt, sends heartbeat and closes once without claiming duration", async () => {
  const calls = [], timers = new Map();
  const { trackAvatar } = load("../lib/avatar-activity.ts", {}, {
    fetch: async (url, options) => { calls.push([url, options]); return Response.json(url === "/api/avatar-sessions" ? { id: "receipt-id" } : {}); },
    setInterval: (fn, ms) => { timers.set(1, { fn, ms }); return 1; }, clearInterval: id => timers.delete(id),
  });
  const end = await trackAvatar(77);
  assert.deepEqual(JSON.parse(calls[0][1].body), { session_id: 77 });
  assert.deepEqual(JSON.parse(calls[1][1].body), { status: "connected" });
  assert.equal(timers.get(1).ms, 30_000);
  timers.get(1).fn();
  end(); end();
  assert.equal(timers.size, 0);
  assert.equal(calls.filter(c => JSON.parse(c[1].body).status === "ended").length, 1);
  assert.ok(calls.every(c => !Object.hasOwn(JSON.parse(c[1].body), "observed_seconds")));
});
