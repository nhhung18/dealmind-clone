import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { test } from "node:test";
import vm from "node:vm";
import ts from "typescript";

const source = readFileSync(new URL("../lib/practice-voice.ts", import.meta.url), "utf8");
function load(fetch = () => { throw new Error("Unexpected network call"); }) {
  const module = { exports: {} };
  vm.runInNewContext(ts.transpileModule(source, { compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022,
  } }).outputText, { exports: module.exports, module, FormData, fetch,
    require: name => { assert.equal(name, "./quota"); return { reportQuotaError() {} }; },
  });
  return module.exports;
}

test("never selects English or a region-only VN voice as Vietnamese fallback", () => {
  const { vietnameseVoice } = load();
  const english = { lang: "en-US" }, regionOnly = { lang: "en-VN" }, vietnamese = { lang: "vi-VN" };
  assert.equal(vietnameseVoice([english, regionOnly]), undefined);
  assert.equal(vietnameseVoice([english, vietnamese]), vietnamese);
});

test("TTS reads the whole response without exceeding its 800-character boundary", () => {
  const { speechChunks } = load();
  for (const text of ["", "Khách đang tìm căn hai phòng ngủ.", "Tôi muốn hỏi thêm. ".repeat(130), "a".repeat(1601)]) {
    const chunks = speechChunks(text);
    assert.ok(chunks.every((chunk) => chunk.length > 0 && chunk.length <= 800));
    assert.equal(chunks.join("").replace(/\s/g, ""), text.replace(/\s/g, ""));
  }
});

test("ASR uploads audio and returns a draft without sending a sale turn", async () => {
  const audio = new Blob(["audio"], { type: "audio/webm" });
  const signal = new AbortController().signal;
  let calls = 0;
  const { transcribePracticeAudio } = load(async (url, options) => {
    calls++;
    assert.equal(url, "/api/voice/transcribe");
    assert.equal(options.method, "POST");
    assert.equal(options.signal, signal);
    assert.equal(options.body.get("audio").size, audio.size);
    return Response.json({ text: "  Dạ em chào anh.  ", provider: "elevenlabs" });
  });
  assert.deepEqual({ ...await transcribePracticeAudio(audio, signal) }, { text: "Dạ em chào anh.", provider: "elevenlabs" });
  assert.equal(calls, 1);
});

test("unavailable, empty and oversized recognition all fail before a chat turn", async () => {
  for (const response of [Response.json({ detail: "private upstream error" }, { status: 503 }), Response.json({ text: " " }), Response.json({ text: "a".repeat(4001) })]) {
    const { transcribePracticeAudio } = load(async () => response);
    await assert.rejects(transcribePracticeAudio(new Blob(["audio"]), new AbortController().signal), /tiếng Việt|Không nghe|quá dài/);
  }
});

test("ASR shows the backend's actionable rejection reason", async () => {
  const { transcribePracticeAudio } = load(async () => Response.json({ error: "Không nghe thấy tiếng nói — kiểm tra mic." }, { status: 422 }));
  await assert.rejects(transcribePracticeAudio(new Blob(["audio"]), new AbortController().signal), /Không nghe thấy tiếng nói/);
});

test("the shared practice route selects the voice or chat room and forwards selection", async () => {
  const require = createRequire(import.meta.url);
  const module = { exports: {} };
  const pageSource = readFileSync(new URL("../app/(app)/trainee/phong-luyen/page.tsx", import.meta.url), "utf8");
  vm.runInNewContext(ts.transpileModule(pageSource, { compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX,
  } }).outputText, {
    exports: module.exports, module,
    require: name => name === "@/components/app/trainee/PracticePage" ? { default: "practice-page" } : require(name),
  });
  for (const mode of ["voice", "chat", "setup", undefined]) {
    const params = { mode, project: "AP RIVERSIDE", persona: "persona-1", scenario: "S1", practice_mode: "solo" };
    const tree = await module.exports.default({ searchParams: Promise.resolve(params) });
    assert.equal(tree.props.channel, mode === "voice" ? "voice" : "chat");
    assert.deepEqual(await tree.props.searchParams, params);
  }
});
