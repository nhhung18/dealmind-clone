import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { test } from "node:test";
import vm from "node:vm";
import ts from "typescript";

const require = createRequire(import.meta.url);
const source = readFileSync(new URL("../app/api/voice/vision/route.ts", import.meta.url), "utf8");
// Khung JPEG nhỏ chụp khi Sale nói — server phân tích sau cuộc gọi rồi xoá
const jpeg = (size = 12, type = "image/jpeg") => new File([new Uint8Array(size).fill(1, 3).fill(0xff, 0, 1).fill(0xd8, 1, 2).fill(0xff, 2, 3)], "0.jpg", { type });

function setup({ production = false, openAll = false, session = { role: "trainee", email: "sale@test", token: "test-token" },
  user = { role: "trainee", email: "sale@test" }, authStatus = 200, upstreamStatus = 200, offline = false } = {}) {
  const calls = [];
  const module = { exports: {} };
  const code = source;
  vm.runInNewContext(ts.transpileModule(code, { compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022,
  } }).outputText, {
    module, exports: module.exports, URL, FormData, AbortSignal, File,
    process: { env: { NODE_ENV: production ? "production" : "development", ...(openAll ? { DEALMIND_OPEN_ALL_FEATURES: "1" } : {}) } },
    require(name) {
      if (name === "next/server") return require(name);
      if (name === "@/lib/session.server") return { getSession: async () => session };
      if (name === "@/lib/backend.server") return {
        backendUrl: () => "http://backend",
        forwardedFor: () => ({}),
        backendFetch: async (path, options) => {
          assert.equal(path, "/api/v1/auth/me");
          assert.equal(options.token, session?.token);
          return authStatus ? Response.json(user, { status: authStatus }) : null;
        },
      };
      throw new Error(`Unexpected import ${name}`);
    },
    fetch: async (url, options) => {
      calls.push({ url, ...options });
      if (offline) throw new Error("private network diagnostics");
      return Response.json({ status: "queued", frames: 1, summary: "Đã gửi 1 khung hình; khuôn mặt được phân tích sau khi kết thúc cuộc gọi." }, { status: upstreamStatus });
    },
  });
  async function send({ origin = "http://localhost:3000", meta = JSON.stringify({ duration_ms: 1000, timestamps: [0] }), frames = [jpeg()], signal } = {}) {
    const form = new FormData();
    form.append("session_id", "101");
    form.append("turn_no", "2");
    if (meta !== null) form.append("meta", meta);
    for (const frame of frames) form.append("frames", frame);
    form.append("unexpected", "must not forward");
    const request = new Request("http://localhost:3000/api/voice/vision", { method: "POST", headers: { origin }, body: form, signal });
    return module.exports.POST(request);
  }
  return { calls, send };
}

test("transcribe proxy preserves the useful backend rejection reason without exposing the full response", async () => {
  const code = readFileSync(new URL("../app/api/voice/transcribe/route.ts", import.meta.url), "utf8");
  const module = { exports: {} };
  vm.runInNewContext(ts.transpileModule(code, { compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022,
  } }).outputText, {
    module, exports: module.exports, URL, AbortSignal, process: { env: { NODE_ENV: "development" } },
    require(name) {
      if (name === "next/server") return require(name);
      if (name === "@/lib/session.server") return { getSession: async () => ({ role: "trainee" }) };
      if (name === "@/lib/backend.server") return { forwardedFor: () => ({}) };
      throw new Error(name);
    },
    fetch: async () => Response.json({ detail: "Không nghe thấy tiếng nói — kiểm tra mic.", internal: "private diagnostic" }, { status: 422 }),
  });
  const form = new FormData(); form.append("audio", new Blob(["audio"]), "turn.webm");
  const response = await module.exports.POST(new Request("http://localhost:3000/api/voice/transcribe", { method: "POST", headers: { origin: "http://localhost:3000" }, body: form }));
  assert.equal(response.status, 422);
  const body = await response.json();
  assert.match(body.error, /Không nghe thấy tiếng nói/);
  assert.doesNotMatch(JSON.stringify(body), /private diagnostic/);
});

test("vision proxy blocks production, foreign origin, missing or non-trainee sessions", async () => {
  for (const [options, expected] of [[{ production: true }, 503], [{ session: null }, 401], [{ session: { role: "lead" } }, 401]]) {
    const proxy = setup(options);
    assert.equal((await proxy.send()).status, expected);
    assert.equal(proxy.calls.length, 0);
  }
  const proxy = setup();
  assert.equal((await proxy.send({ origin: "http://foreign.test" })).status, 403);
  assert.equal(proxy.calls.length, 0);
});

test("production demo deploy opens vision only with DEALMIND_OPEN_ALL_FEATURES", async () => {
  const open = setup({ production: true, openAll: true });
  assert.equal((await open.send()).status, 200);
  assert.equal(open.calls.length, 1);
  assert.equal((await open.send({ origin: "http://foreign.test" })).status, 403);
  const anonymous = setup({ production: true, openAll: true, session: null });
  assert.equal((await anonymous.send()).status, 401);
  assert.equal(anonymous.calls.length, 0);
});

test("vision proxy checks backend revocation and current account role before forwarding frames", async () => {
  for (const [options, expected] of [[{ authStatus: 401 }, 401], [{ authStatus: 0 }, 503],
    [{ user: { role: "lead", email: "sale@test" } }, 403], [{ user: { role: "trainee", email: "other@test" } }, 403]]) {
    const proxy = setup(options);
    assert.equal((await proxy.send()).status, expected);
    assert.equal(proxy.calls.length, 0);
  }
});

test("vision proxy rejects missing, malformed, mismatched, non-JPEG or oversized frames", async () => {
  const proxy = setup();
  assert.equal((await proxy.send({ meta: null })).status, 422);
  assert.equal((await proxy.send({ meta: "{" })).status, 422);
  assert.equal((await proxy.send({ meta: "x".repeat(4001) })).status, 422);
  assert.equal((await proxy.send({ meta: JSON.stringify({ duration_ms: 1000, timestamps: [0, 500] }) })).status, 422);
  const many = Array.from({ length: 61 }, () => jpeg());
  assert.equal((await proxy.send({ meta: JSON.stringify({ duration_ms: 61000, timestamps: many.map((_, i) => i * 1000) }), frames: many })).status, 422);
  assert.equal((await proxy.send({ frames: [jpeg(12, "image/png")] })).status, 413);
  assert.equal((await proxy.send({ frames: [jpeg(80_001)] })).status, 413);
  assert.equal(proxy.calls.length, 0);
});

test("vision proxy forwards only frames and timing, and preserves the queued status", async () => {
  const proxy = setup();
  const controller = new AbortController();
  const response = await proxy.send({ signal: controller.signal });
  assert.equal(response.status, 200);
  assert.equal((await response.json()).status, "queued");
  const call = proxy.calls[0];
  assert.equal(call.url, "http://backend/api/voice/vision");
  assert.equal(call.body.has("video"), false);
  assert.equal(call.body.has("analysis"), false);
  assert.equal(call.body.getAll("frames").length, 1);
  assert.equal(JSON.parse(call.body.get("meta")).duration_ms, 1000);
  assert.equal(call.body.has("unexpected"), false);
  assert.equal(call.cache, "no-store");
  controller.abort();
  assert.equal(call.signal.aborted, true);
});

test("vision proxy reports service failure without exposing upstream diagnostics", async () => {
  for (const options of [{ upstreamStatus: 413 }, { offline: true }]) {
    const proxy = setup(options);
    const response = await proxy.send();
    assert.equal(response.status, options.offline ? 503 : 413);
    assert.doesNotMatch(JSON.stringify(await response.json()), /private|diagnostics/);
  }
});
