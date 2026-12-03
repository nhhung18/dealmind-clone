import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { test } from "node:test";
import vm from "node:vm";
import ts from "typescript";

const require = createRequire(import.meta.url);
const source = readFileSync(new URL("../app/api/practice-chat/[...path]/route.ts", import.meta.url), "utf8");

function setup({
  session = { role: "trainee", email: "trainee@test", name: "Trainee", token: "trainee_token" },
  user = { role: "trainee", email: "trainee@test", full_name: "Real Trainee" },
  authStatus = 200,
  response = () => Response.json({ ok: true }),
  production = false,
  openAll = false,
  apiKey = "test-fact-check-secret-key",
} = {}) {
  const calls = [];
  let requestSignal;
  const module = { exports: {} };

  vm.runInNewContext(
    ts.transpileModule(source, {
      compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
    }).outputText,
    {
      exports: module.exports,
      module,
      Request,
      Response,
      Headers,
      AbortSignal,
      TextDecoder,
      URL,
      process: {
        env: {
          NODE_ENV: production ? "production" : "development",
          ...(openAll ? { DEALMIND_OPEN_ALL_FEATURES: "1" } : {}),
          ...(apiKey !== undefined ? { FACT_CHECK_API_KEY: apiKey } : {}),
        },
      },
      require(name) {
        if (name === "next/server") return require(name);
        if (name === "@/lib/session.server") return { getSession: async () => session };
        if (name === "@/lib/backend.server") {
          return {
            backendUrl: () => "http://backend",
            forwardedFor: () => ({}),
            backendFetch: async (path, options) => {
              assert.equal(path, "/api/v1/auth/me");
              assert.equal(options.token, session?.token);
              return authStatus === 0 ? null : Response.json(user, { status: authStatus });
            },
          };
        }
        throw new Error(`Unexpected import: ${name}`);
      },
      fetch: async (url, init) => {
        calls.push({ url, ...init });
        return response();
      },
    }
  );

  async function call(path = "", method = "POST", body, headers = {}) {
    const segments = path.split("?")[0].split("/").filter(Boolean);
    const request = new Request(`http://localhost:3000/api/practice-chat${path ? `/${path}` : ""}`, {
      method,
      body: body !== undefined ? (typeof body === "string" ? body : JSON.stringify(body)) : undefined,
      headers: {
        ...(method === "POST" ? { origin: "http://localhost:3000" } : {}),
        ...(body !== undefined ? { "content-type": "application/json" } : {}),
        ...headers,
      },
    });
    requestSignal = request.signal;
    const handler = module.exports[method];
    if (!handler) {
      return new Response(JSON.stringify({ error: "Method not allowed" }), { status: 405 });
    }
    return handler(request, { params: Promise.resolve({ path: segments }) });
  }

  return { calls, call };
}

test("rejects in production or with invalid origin", async () => {
  const prod = setup({ production: true });
  const rProd = await prod.call("start", "POST", {
    project_id: "p1",
    persona_id: "12345678-1234-1234-1234-123456789abc",
    mode: "guided",
    session_date: "2026-10-02",
  });
  assert.equal(rProd.status, 503);
  assert.equal(prod.calls.length, 0);

  const orig = setup();
  const rOrig = await orig.call(
    "start",
    "POST",
    {
      project_id: "p1",
      persona_id: "12345678-1234-1234-1234-123456789abc",
      mode: "guided",
      session_date: "2026-10-02",
    },
    { origin: "http://malicious.site" }
  );
  assert.equal(rOrig.status, 403);
  assert.equal(orig.calls.length, 0);
  assert.equal((await orig.call("start", "POST", {}, { origin: "" })).status, 403);
});

test("production demo deploy opts in with DEALMIND_OPEN_ALL_FEATURES but keeps origin and session checks", async () => {
  const body = {
    project_id: "p1",
    persona_id: "12345678-1234-1234-1234-123456789abc",
    mode: "guided",
    session_date: "2026-10-02",
  };
  const open = setup({ production: true, openAll: true });
  assert.equal((await open.call("start", "POST", body)).status, 200);
  assert.equal(open.calls.length, 1);
  assert.equal((await open.call("start", "POST", body, { origin: "http://malicious.site" })).status, 403);
  const anonymous = setup({ production: true, openAll: true, session: null });
  assert.equal((await anonymous.call("start", "POST", body)).status, 401);
  assert.equal(anonymous.calls.length, 0);
});

test("enforces session trainee role and backend revocation", async () => {
  for (const [options, expectedStatus] of [
    [{ session: null }, 401],
    [{ session: { role: "lead", email: "lead@test", name: "Lead", token: "tok" } }, 401],
    [{ authStatus: 401 }, 401],
    [{ authStatus: 0 }, 503],
    [{ user: { role: "admin", email: "trainee@test" } }, 403],
  ]) {
    const s = setup(options);
    const r = await s.call("start", "POST", {
      project_id: "p1",
      persona_id: "12345678-1234-1234-1234-123456789abc",
      mode: "guided",
      session_date: "2026-10-02",
    });
    assert.equal(r.status, expectedStatus);
    assert.equal(s.calls.length, 0);
  }
});

test("only allows start, positive-id/turn, and positive-id/end paths", async () => {
  const s = setup();
  for (const invalidPath of [
    "",
    "unknown",
    "-1/turn",
    "0/turn",
    "abc/turn",
    "123/delete",
    "123/turn/extra",
    "../auth/me",
  ]) {
    const r = await s.call(invalidPath, "POST", {});
    assert.equal(r.status, 404, `Path ${invalidPath} should be 404`);
  }
  assert.equal(s.calls.length, 0);

  const getRes = await s.call("start", "GET");
  assert.equal(getRes.status, 405);
});

test("briefing forwards the start selector strictly without consent or opening a session", async () => {
  const s = setup({ response: () => Response.json({ customer_radar: { name: "Chị Hà" } }) });
  const persona = "0b6e8f8a-1111-4222-8333-444455556666", scenario = "6f1c2a7e-1111-4222-8333-444455556666";
  const valid = { project_id: " P1 ", persona_id: persona, session_date: "2026-10-15", scenario_id: scenario };
  const ok = await s.call("briefing", "POST", valid);
  assert.equal(ok.status, 200);
  assert.equal(s.calls[0].url, "http://backend/api/v1/trainee/practice-chat/briefing");
  assert.equal(s.calls[0].headers.Authorization, "Bearer trainee_token");
  assert.deepEqual(JSON.parse(s.calls[0].body), { scenario_id: scenario, project_id: "P1", persona_id: persona, session_date: "2026-10-15" });
  for (const bad of [
    { ...valid, mode: "guided" }, { ...valid, persona_id: "not-a-uuid" }, { ...valid, session_date: "15/10/2026" },
    { ...valid, assignment_id: persona }, { ...valid, scenario_id: "x" }, { ...valid, project_id: "" }, [valid],
  ]) {
    assert.equal((await s.call("briefing", "POST", bad)).status, 400, JSON.stringify(bad));
  }
  assert.equal((await s.call("briefing/extra", "POST", valid)).status, 404);
  assert.equal(s.calls.length, 1);
});

test("validates request bodies strictly", async () => {
  const s = setup();

  // Invalid start payloads
  for (const badStart of [
    {},
    { project_id: "", persona_id: "12345678-1234-1234-1234-123456789abc", mode: "guided", session_date: "2026-10-02" },
    { project_id: "p1", persona_id: "not-a-uuid", mode: "guided", session_date: "2026-10-02" },
    { project_id: "p1", persona_id: "12345678-1234-1234-1234-123456789abc", mode: "invalid", session_date: "2026-10-02" },
    { project_id: "p1", persona_id: "12345678-1234-1234-1234-123456789abc", mode: "guided", session_date: "02-10-2026" },
  ]) {
    const r = await s.call("start", "POST", badStart);
    assert.equal(r.status, 400);
  }

  // Invalid turn payloads
  for (const badTurn of [
    {},
    { expected_turn_no: 2, sale_text: "" },
    { expected_turn_no: 2, sale_text: "a".repeat(4001) },
    { expected_turn_no: 2, sale_text: "Chào anh", hint_level: 4 },
    { expected_turn_no: 2, sale_text: "Chào anh", hint_level: -1 },
    { expected_turn_no: 2, sale_text: "Chào anh", hint_level: 1.5 },
  ]) {
    const r = await s.call("10/turn", "POST", badTurn);
    assert.equal(r.status, 400);
  }

  assert.equal(s.calls.length, 0);
});

test("forwards start, turn, and end with auth token and server api key", async () => {
  const s = setup({
    response: () => Response.json({ session_id: 42, persona: { id: "p1" }, customer: { text: "Xin chào", turn_no: 1 }, done: false }),
  });

  // 1. Start call
  const startRes = await s.call("start", "POST", {
    project_id: "AP_RIVERSIDE",
    persona_id: "12345678-1234-1234-1234-123456789abc",
    mode: "guided",
    session_date: "2026-10-02",
  });
  assert.equal(startRes.status, 200);
  assert.equal(s.calls.length, 1);
  assert.equal(s.calls[0].url, "http://backend/api/v1/trainee/practice-chat/start");
  assert.equal(s.calls[0].headers["Authorization"], "Bearer trainee_token");
  assert.equal(s.calls[0].headers["X-API-Key"], undefined);
  const startPayload = JSON.parse(s.calls[0].body);
  assert.equal(startPayload.project_id, "AP_RIVERSIDE");
  assert.equal(startPayload.mode, "guided");

  // 2. Turn call
  const turnRes = await s.call("42/turn", "POST", {
    expected_turn_no: 2,
    sale_text: "Dự án có sổ đỏ từng căn anh nhé.",
    hint_level: 1,
  });
  assert.equal(turnRes.status, 200);
  assert.equal(s.calls.length, 2);
  assert.equal(s.calls[1].url, "http://backend/api/v1/trainee/practice-chat/42/turn");
  assert.equal(s.calls[1].headers["Authorization"], "Bearer trainee_token");
  assert.equal(s.calls[1].headers["X-API-Key"], undefined);
  const turnPayload = JSON.parse(s.calls[1].body);
  assert.equal(turnPayload.sale_text, "Dự án có sổ đỏ từng căn anh nhé.");
  assert.equal(turnPayload.hint_level, 1);

  // 3. End call
  const endSetup = setup({ response: () => new Response(null, { status: 204 }) });
  const endRes = await endSetup.call("42/end", "POST", {});
  assert.equal(endRes.status, 204);
  assert.equal(endSetup.calls.length, 1);
  assert.equal(endSetup.calls[0].url, "http://backend/api/v1/trainee/practice-chat/42/end");
  assert.equal(endSetup.calls[0].headers["Authorization"], "Bearer trainee_token");
  assert.equal(endSetup.calls[0].headers["X-API-Key"], undefined);
});

test("sanitizes upstream backend errors and keeps key secret", async () => {
  const s = setup({
    response: () => Response.json({ detail: "Invalid key: test-fact-check-secret-key" }, { status: 403 }),
  });
  const res = await s.call("start", "POST", {
    project_id: "AP_RIVERSIDE",
    persona_id: "12345678-1234-1234-1234-123456789abc",
    mode: "guided",
    session_date: "2026-10-02",
  });
  assert.equal(res.status, 403);
  const json = await res.json();
  assert.ok(!json.error.includes("test-fact-check-secret-key"));
  assert.ok(json.error.includes("xác thực") || json.error.includes("cấu hình"));
});

test("the proxy accepts sale opening turn one and preserves a null customer on start", async () => {
  const s = setup({ response: () => Response.json({ session_id: 42, customer: null, next_turn_no: 1, done: false }) });
  const body = { project_id: "p1", persona_id: "12345678-1234-1234-1234-123456789abc", mode: "solo", session_date: "2026-10-02" };
  const start = await s.call("start", "POST", body);
  assert.equal(start.status, 200);
  assert.equal((await start.json()).customer, null);
  assert.equal((await s.call("42/turn", "POST", { sale_text: "Em chào anh", expected_turn_no: 1 })).status, 200);
  assert.equal(JSON.parse(s.calls.at(-1).body).expected_turn_no, 1);
  assert.equal((await s.call("42/turn", "POST", { sale_text: "Em chào anh", expected_turn_no: 0 })).status, 400);
});

test("forwards valid request IDs and includes them in safe support errors", async () => {
  const id = "11111111-1111-4111-8111-111111111111";
  for (const status of [200, 503]) {
    const s = setup({ response: () => Response.json({ detail: "Service unavailable" }, { status, headers: { "X-Request-ID": id } }) });
    const res = await s.call("42/turn", "POST", { sale_text: "Xin chào", expected_turn_no: 2 });
    assert.equal(res.status, status);
    assert.equal(res.headers.get("x-request-id"), id);
    if (status === 503) assert.ok((await res.json()).error.includes(id));
  }
});

test("rejects malformed upstream request IDs", async () => {
  const s = setup({ response: () => Response.json({ detail: "Service unavailable" }, { status: 503, headers: { "X-Request-ID": "------------------------------------" } }) });
  const res = await s.call("42/turn", "POST", { sale_text: "Xin chào", expected_turn_no: 2 });
  assert.equal(res.headers.get("x-request-id"), null);
  assert.ok(!(await res.json()).error.includes("Mã hỗ trợ"));
});

test("voice sessions use the same authenticated chat pipeline; invalid channels are rejected", async () => {
  const s = setup();
  const body = { project_id: "p1", persona_id: "12345678-1234-1234-1234-123456789abc", mode: "solo", session_date: "2026-10-02" };
  assert.equal((await s.call("start", "POST", { ...body, channel: "voice", audio_consent: true })).status, 200);
  assert.equal(JSON.parse(s.calls[0].body).channel, "voice");
  assert.equal((await s.call("start", "POST", body)).status, 200);
  assert.equal(JSON.parse(s.calls[1].body).channel, "chat");
  assert.equal((await s.call("start", "POST", { ...body, channel: "english" })).status, 400);
  assert.equal((await s.call("start", "POST", { ...body, channel: null })).status, 400);
  assert.equal(s.calls.length, 2);
});

test("monthly limit stays actionable through the practice proxy for chat and voice", async () => {
  const message = "Đã hết hạn mức phiên luyện trong tháng của công ty";
  for (const channel of ["chat", "voice"]) {
    const s = setup({ response: () => Response.json({ detail: message }, { status: 429 }) });
    const response = await s.call("start", "POST", { project_id: "p1",
      persona_id: "12345678-1234-1234-1234-123456789abc", mode: "solo", session_date: "2026-10-13", audio_consent: channel === "voice", channel });
    assert.equal(response.status, 429);
    assert.equal((await response.json()).error, message);
  }
});


test("new company practice uses authenticated scope and preserves the explicitly assigned task", async () => {
  const s = setup({ apiKey: "" });
  const assignment = "11111111-1111-1111-1111-111111111111";
  const body = { project_id: "SECOND_CO_PROJECT", persona_id: "12345678-1234-1234-1234-123456789abc", mode: "guided", session_date: "2026-10-03", assignment_id: assignment };
  assert.equal((await s.call("start", "POST", body)).status, 200);
  assert.equal(JSON.parse(s.calls[0].body).assignment_id, assignment);
  assert.equal(s.calls[0].headers["X-API-Key"], undefined);
  assert.equal(s.calls[0].headers.Authorization, "Bearer trainee_token");
  assert.equal((await s.call("start", "POST", { ...body, tenant_id: "OTHER" })).status, 400);
  assert.equal((await s.call("start", "POST", { ...body, scenario_id: assignment })).status, 400);
  assert.equal((await s.call("start", "POST", { ...body, assignment_id: "not-an-id" })).status, 400);
});
