import assert from "node:assert/strict";
import { webcrypto } from "node:crypto";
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
  }).outputText, { module, exports: module.exports, URL, Response, AbortSignal,
    TextEncoder, TextDecoder, btoa, atob, crypto: webcrypto, ...globals, require: name => imports[name] ?? require(name) });
  return module.exports;
}
const roles = load("../lib/roles.ts");
function session(env) { return load("../lib/session.ts", { "./roles": roles }, { process: { env } }); }

test("production refuses absent, blank, short and public cookie keys; valid keys verify and reject tampering", async () => {
  for (const secret of [undefined, "", "short", "dealmind-dev-secret-doi-truoc-khi-len-production"]) {
    const api = session({ NODE_ENV: "production", AUTH_SECRET: secret });
    assert.throws(() => api.sessionSecret(), /AUTH_SECRET/);
  }
  const api = session({ NODE_ENV: "production", AUTH_SECRET: "private-test-key-".repeat(4) });
  const token = await api.createSessionToken({ email: "sale@test", name: "Sale", role: "trainee", token: "opaque-backend-token" });
  assert.equal((await api.readSessionToken(token)).role, "trainee");
  assert.equal(await api.readSessionToken(token + "x"), null);
  const expired = await api.createSessionToken({ email: "sale@test", name: "Sale", role: "trainee", token: "opaque" }, 1);
  assert.equal(await api.readSessionToken(expired), null);
});

test("page reads separate expired auth, forbidden, missing and invalid backend JSON", async () => {
  for (const status of [401, 403, 404, 500, 200]) {
    const api = load("../lib/page-data.server.ts", {
      "next/navigation": { redirect: path => { throw new Error(`redirect:${path}`); } },
      "./session.server": { getSession: async () => ({ token: "opaque" }) },
      "./backend.server": { backendFetch: async () => status === 200 ? new Response("bad-json") : new Response("", { status }) },
    });
    if (status === 401) await assert.rejects(api.pageGet("/data", "data"), /redirect:\/api\/auth\/expired/);
    else { const result = await api.pageGet("/data", "data"); assert.equal(result.data, null); assert.ok(result.error); }
  }
});

test("readiness cannot claim success when backend or database readiness fails", async () => {
  for (const ok of [true, false]) {
    const api = load("../app/api/ready/route.ts", { "@/lib/backend.server": { backendUrl: () => "http://backend" } }, {
      fetch: async () => Response.json({ status: ok ? "ready" : "not_ready" }, { status: ok ? 200 : 503 }),
    });
    assert.equal((await api.GET()).status, ok ? 200 : 503);
  }
});
