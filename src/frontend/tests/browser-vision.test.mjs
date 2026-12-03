import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import vm from "node:vm";
import ts from "typescript";

// Trình duyệt chỉ chụp khung JPEG nhỏ khi Sale nói; không chạy model, không có worker. Server phân tích sau cuộc gọi.
function setup({ delayedEncode = false } = {}) {
  let now = 0;
  const timers = new Map(), encodes = [], draws = [];
  const video = { muted: false, playsInline: false, srcObject: null, readyState: 2,
    videoWidth: 640, videoHeight: 480, play: async () => {}, pause() { this.paused = true; } };
  const canvas = {
    width: 0, height: 0,
    getContext: () => ({ drawImage: (source, x, y, w, h) => draws.push([source, w, h]) }),
    toBlob(callback, type, quality) {
      encodes.push({ type, quality, width: this.width, height: this.height });
      const done = () => callback(new Blob(["jpeg"], { type }));
      if (delayedEncode) this.pending = done; else done();
    },
  };
  const module = { exports: {} };
  const source = readFileSync(new URL("../lib/browser-vision.ts", import.meta.url), "utf8");
  vm.runInNewContext(ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS } }).outputText, {
    module, exports: module.exports, Blob,
    document: { createElement: (tag) => (tag === "video" ? video : canvas) },
    performance: { now: () => now },
    setInterval(fn, ms) { const id = Symbol(); timers.set(id, { fn, at: now + ms, repeat: ms }); return id; },
    clearInterval(id) { timers.delete(id); },
  });
  const instance = module.exports.createBrowserVision({});
  return { instance, video, canvas, timers, encodes, draws,
    advance(ms = 100) {
      now += ms;
      for (const [, timer] of [...timers]) {
        if (now < timer.at) continue;
        timer.at = now + timer.repeat;
        timer.fn();
      }
    } };
}

test("a speaking turn yields small JPEG frames about twice a second, never raw video", async () => {
  const ui = setup();
  const turn = ui.instance.start();
  for (let i = 0; i < 20; i++) ui.advance();  // 2 giây
  const result = await turn.finish();
  assert.ok(result.frames.length >= 4 && result.frames.length <= 5, String(result.frames.length));
  assert.ok(result.frames.every((frame, i) => frame.blob.type === "image/jpeg" && frame.timestamp_ms <= result.duration_ms
    && (!i || frame.timestamp_ms - result.frames[i - 1].timestamp_ms >= 500)));
  assert.deepEqual([ui.encodes[0].width, ui.encodes[0].height, ui.encodes[0].quality], [320, 240, 0.7]);
  assert.equal(result.reason, null);
  assert.equal("video" in result, false);
  ui.instance.close();
  assert.equal(ui.video.srcObject, null); assert.equal(ui.timers.size, 0);
});

test("long turns stay within 60 frames by spacing shots out instead of growing the upload", async () => {
  const ui = setup();
  const turn = ui.instance.start();
  for (let i = 0; i < 1200; i++) ui.advance();  // 120 giây
  const result = await turn.finish();
  assert.ok(result.frames.length > 10 && result.frames.length <= 60, String(result.frames.length));
  assert.ok(result.frames.every((frame, i) => !i || frame.timestamp_ms > result.frames[i - 1].timestamp_ms));
  assert.ok(result.duration_ms <= 120_000);
  ui.instance.close();
});

test("cancelled turns send nothing and a slow encode never delays finishing the turn", async () => {
  const ui = setup({ delayedEncode: true });
  const turn = ui.instance.start();
  ui.advance();
  let finished = false;
  const done = turn.finish().then((result) => { finished = true; return result; });
  await Promise.resolve(); await Promise.resolve();
  assert.equal(finished, true, "the voice pipeline must not wait for an image encode");
  ui.canvas.pending?.();  // khung mã hoá xong muộn không được lọt vào lượt đã gửi
  assert.equal((await done).frames.length, 0);
  const cancelled = ui.instance.start();
  ui.advance(600);
  cancelled.cancel();
  const result = await cancelled.finish();
  assert.equal(result.frames.length, 0); assert.equal(result.reason, "camera_unavailable");
  ui.instance.close(); assert.equal(ui.timers.size, 0);
});

test("no frames are taken before the camera has a picture", async () => {
  const ui = setup();
  ui.video.readyState = 1;
  const turn = ui.instance.start();
  for (let i = 0; i < 10; i++) ui.advance();
  assert.equal((await turn.finish()).frames.length, 0);
  assert.equal(ui.encodes.length, 0);
  ui.instance.close();
});
