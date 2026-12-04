import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import vm from "node:vm";
import ts from "typescript";

const source = ts.transpileModule(readFileSync(new URL("../lib/dh-live.ts", import.meta.url), "utf8"), {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
}).outputText;
const tick = () => new Promise(resolve => setImmediate(resolve));

function setup({ fetchAudio = async () => new Response("wav"), trackAvatar = async () => () => {} } = {}) {
  const listeners = new Set(), frames = [], updates = [], module = { exports: {} };
  const window = { location: { origin: "http://localhost:3000" },
    addEventListener(type, listener) { if (type === "message") listeners.add(listener); },
    removeEventListener(type, listener) { if (type === "message") listeners.delete(listener); },
  };
  const frame = { src: "about:blank", contentWindow: { postMessage(data, origin, transfer) { frames.push({ data, origin, transfer }); } } };
  const audio = { length: 4, duration: .001, sampleRate: 16_000, numberOfChannels: 2,
    getChannelData: channel => new Float32Array(channel ? [-2, 0, 1, 2] : [-2, -1, 0, 2]) };
  vm.runInNewContext(source, { module, exports: module.exports, require: () => ({ trackAvatar }), window, crypto: { randomUUID: () => "connection-id" },
    AbortController, AbortSignal, ArrayBuffer, Float32Array, DataView, setTimeout, clearTimeout,
    OfflineAudioContext: class { decodeAudioData() { return Promise.resolve(audio); } }, fetch: fetchAudio });
  const avatar = new module.exports.CustomerAvatar((...status) => updates.push(status));
  avatar.attach(frame);
  const message = (type, id, overrides = {}) => {
    const event = { source: frame.contentWindow, origin: window.location.origin,
      data: { channel: "connection-id", type, id }, ...overrides };
    for (const listener of [...listeners]) listener(event);
  };
  const start = async (female = false) => { const ready = avatar.start(42, female); message("ready"); assert.equal(await ready, true); };
  return { avatar, frame, frames, updates, listeners, message, start, wav: module.exports.avatarWav, audio };
}

test("avatar WAV preserves format, resamples contract, mixes stereo and clamps PCM16", () => {
  const ui = setup();
  const view = new DataView(ui.wav(ui.audio));
  assert.equal(new TextDecoder().decode(new Uint8Array(view.buffer, 0, 4)), "RIFF");
  assert.equal(view.getUint32(4, true), 44);
  assert.equal(view.getUint16(22, true), 1);
  assert.equal(view.getUint32(24, true), 16_000);
  assert.equal(view.getUint16(34, true), 16);
  assert.deepEqual([44, 46, 48, 50].map(i => view.getInt16(i, true)), [-32768, -16384, 16384, 32767]);
  assert.throws(() => ui.wav({ ...ui.audio, sampleRate: 24_000 }));
});

test("male/female startup checks origin, source and channel; interrupt cannot fake readiness", async () => {
  const ui = setup();
  const ready = ui.avatar.start(42, true);
  assert.match(ui.frame.src, /gender=female/);
  for (const overrides of [{ origin: "https://foreign.test" }, { source: {} }, { data: { type: "ready", channel: "wrong" } }]) {
    ui.message("ready", undefined, overrides);
    assert.equal(ui.avatar.state, "connecting");
  }
  ui.avatar.interrupt();
  assert.equal(ui.avatar.state, "connecting");
  ui.message("ready");
  assert.equal(await ready, true);
  ui.avatar.stop();
  assert.equal(ui.frame.src, "about:blank");
  assert.equal(ui.listeners.size, 0);
  await ui.start();
  assert.match(ui.frame.src, /gender=male/);
  ui.avatar.stop();
});

test("start and speech settle when leaving, no late playback after interrupted audio download", async () => {
  const leaving = setup();
  const ready = leaving.avatar.start(42);
  leaving.avatar.stop();
  assert.equal(await ready, false);
  let finish;
  const ui = setup({ fetchAudio: () => new Promise(resolve => { finish = resolve; }) });
  await ui.start();
  const speech = ui.avatar.speak("blob:tts", new AbortController().signal, () => assert.fail("late start"));
  ui.avatar.interrupt();
  finish(new Response("wav"));
  assert.equal(await speech, true);
  assert.equal(ui.frames.some(frame => frame.data.type === "speak"), false);
  ui.avatar.stop();
});

test("expression reload selects male expression, preserves female default and cancels readiness on stop", async () => {
  const ui = setup(); await ui.start();
  for (const expression of ["interested", "confused", "skeptical", "angry"]) {
    const ready = ui.avatar.start(42, false, expression);
    assert.ok(ui.frame.src.includes(`gender=male&expression=${expression}`));
    ui.message("ready"); assert.equal(await ready, true);
  }
  const neutral = ui.avatar.start(42, false, "neutral");
  assert.match(ui.frame.src, /expression=neutral/);
  ui.message("ready"); assert.equal(await neutral, true);
  const female = ui.avatar.start(42, true, "angry");
  assert.match(ui.frame.src, /gender=female&expression=neutral/);
  ui.avatar.stop(); ui.message("ready");
  assert.equal(await female, false);
  assert.equal(ui.avatar.state, "off");
});

test("expression message preserves the iframe and active speech, rejects female/off/invalid requests", async () => {
  const ui = setup();
  assert.equal(ui.avatar.setExpression("angry"), false);
  await ui.start();
  const src = ui.frame.src, listeners = ui.listeners.size;
  const speech = ui.avatar.speak("blob:tts", new AbortController().signal, () => {});
  await tick();
  const id = ui.frames.at(-1).data.id;
  for (const expression of ["interested", "confused", "skeptical", "angry", "neutral"]) {
    assert.equal(ui.avatar.setExpression(expression), true);
    assert.equal(ui.frames.at(-1).data.type, "expression");
    assert.equal(ui.frames.at(-1).data.expression, expression);
  }
  assert.equal(ui.frame.src, src);
  assert.equal(ui.avatar.state, "ready");
  assert.equal(ui.listeners.size, listeners + 1);
  assert.equal(ui.avatar.setExpression("bad"), false);
  ui.message("ended", id); assert.equal(await speech, true);
  await ui.start(true);
  assert.equal(ui.avatar.setExpression("angry"), false);
  ui.avatar.stop();
});

test("call startup waits for React to mount its iframe and can cancel before mount", async () => {
  const ui = setup(); ui.avatar.attach(null);
  const ready = ui.avatar.start(42);
  assert.equal(ui.avatar.state, "connecting");
  ui.avatar.attach(ui.frame);
  assert.match(ui.frame.src, /gender=male/);
  ui.message("ready"); assert.equal(await ready, true); ui.avatar.stop();
  ui.avatar.attach(null);
  const cancelled = ui.avatar.start(43);
  ui.avatar.stop(); ui.avatar.attach(ui.frame);
  assert.equal(await cancelled, false);
  assert.equal(ui.frame.src, "about:blank");
});

test("React Strict Mode ref detach/reattach during call startup does not stop the avatar", async () => {
  const ui = setup(); ui.avatar.attach(null);
  const ready = ui.avatar.start(42);
  ui.avatar.attach(ui.frame);
  ui.avatar.attach(null);
  ui.avatar.attach(ui.frame);
  ui.message("ready");
  assert.equal(await ready, true);
  assert.equal(ui.avatar.state, "ready");
  ui.avatar.stop();
});

test("local audio starts once, ignores stale utterance IDs, completes and supports barge-in", async () => {
  const ui = setup(); await ui.start();
  let started = 0;
  const abort = new AbortController();
  const speech = ui.avatar.speak("blob:tts", abort.signal, () => started++);
  await tick();
  const frame = ui.frames.find(frame => frame.data.type === "speak");
  assert.equal(frame.origin, "http://localhost:3000");
  assert.equal(frame.transfer[0], frame.data.wav);
  ui.message("started", frame.data.id - 1);
  assert.equal(started, 0);
  ui.message("started", frame.data.id); ui.message("started", frame.data.id);
  assert.equal(started, 1);
  abort.abort();
  assert.equal(await speech, true);
  assert.equal(ui.frames.at(-1).data.type, "interrupt");
  const next = ui.avatar.speak("blob:tts", new AbortController().signal, () => {});
  await tick(); ui.message("ended", ui.frames.at(-1).data.id);
  assert.equal(await next, true);
  ui.avatar.stop();
});

test("renderer/audio errors fall back; network loss while fetching differs from intentional stop", async () => {
  for (const stop of [false, true]) {
    let finish;
    const ui = setup({ fetchAudio: () => new Promise(resolve => { finish = resolve; }) });
    await ui.start();
    const speech = ui.avatar.speak("blob:tts", new AbortController().signal, () => assert.fail("failed renderer"));
    if (stop) ui.avatar.stop(); else ui.message("error");
    finish(new Response("wav"));
    assert.equal(await speech, stop);
    assert.equal(ui.avatar.state, stop ? "off" : "error");
    assert.equal(ui.listeners.size, 0);
  }
  const ui = setup(); await ui.start();
  const speech = ui.avatar.speak("blob:tts", new AbortController().signal, () => {});
  await tick(); ui.message("error");
  assert.equal(await speech, false);
  assert.equal(ui.frame.src, "about:blank");
  assert.equal(ui.listeners.size, 0);
});

function renderer({ suspended = false, audioFailure = false, gender = "female", expression = "neutral" } = {}) {
  const config = { expressionFrames: { neutral: [0, 15], interested: [32, 54], confused: [72, 88], skeptical: [104, 129], angry: [145, 172] } };
  const messages = [], listeners = {}, sources = [], pointers = [];
  let resume;
  const button = { hidden: true, addEventListener(_event, fn) { this.click = fn; } };
  const parent = { postMessage: (message, origin) => messages.push({ ...message, origin }) };
  const clock = [];
  const context = { state: suspended ? "suspended" : "running", destination: {}, currentTime: 2, outputLatency: .05,
    resume: () => suspended ? new Promise(resolve => { resume = resolve; }) : Promise.resolve(),
    decodeAudioData: async () => ({}), close: async () => {},
    createBufferSource() { const source = { connect() {}, disconnect() {}, start(at) { this.started = true; this.at = at; }, stop() { this.stopped = true; } }; sources.push(source); return source; },
  };
  const model = { HEAPU8: new Uint8Array(1000), _clearAudio() {}, _malloc: () => 4,
    _free: pointer => pointers.push(pointer), _setAudioBuffer() { if (audioFailure) throw new Error("invalid WAV"); } };
  const expressions = [];
  vm.runInNewContext(readFileSync(new URL("../public/dh-live/bridge.js", import.meta.url), "utf8"), {
    URLSearchParams, ArrayBuffer, Uint8Array, console: { error() {} }, parent,
    location: { search: `?gender=${gender}&expression=${expression}&channel=test`, origin: "http://localhost:3000" },
    document: { getElementById: () => button }, window: { addEventListener: (type, fn) => { listeners[type] = fn; } },
    isSecureContext: true, gl: {}, CONFIG: config, isPaused: false,
    Module: model, createQtAppInstance: async () => {}, newVideoTask: async () => {}, videoProcessor: { pause() {}, setExpression: value => expressions.push(value) },
    AudioContext: class { constructor() { return context; } }, performance: { now: () => 1000 },
    speechStarted: fn => clock.push(fn), speechStopped: () => clock.push(null),
  });
  const send = (type, overrides = {}) => listeners.message({ source: parent, origin: "http://localhost:3000",
    data: { channel: "test", type, id: 1, wav: new ArrayBuffer(52) }, ...overrides });
  return { config, messages, sources, pointers, button, send, expressions, context, clock, resume: () => resume?.() };
}

test("both supplied customer avatars retain their backgrounds and version their asset pair together", async () => {
  for (const gender of ["male", "female"]) {
    const ui = renderer({ gender }); await tick();
    const assets = gender === "female" ? "assets2" : "assets";
    const version = gender === "male" ? "?v=expressions-4" : "?v=female-4ad66e78-1";
    assert.equal(ui.config.videoSrc, `${assets}/01.mp4${version}`);
    assert.equal(ui.config.dataSrc, `${assets}/combined_data.json.gz${version}`);
    assert.equal(ui.config.chromaKeyEnabled, false);
    assert.equal(ui.messages[0].type, "ready");
  }
});

test("male expressions share one asset pair and female avatar stays unchanged", async () => {
  for (const [gender, expression, assets] of [
    ...["neutral", "interested", "confused", "skeptical", "angry"].map(expression => ["male", expression, "assets"]),
    ["female", "angry", "assets2"], ["male", "../../bad", "assets"], ["male", "constructor", "assets"],
  ]) {
    const ui = renderer({ gender, expression }); await tick();
    const version = gender === "male" ? "?v=expressions-4" : "?v=female-4ad66e78-1";
    assert.equal(ui.config.videoSrc, `${assets}/01.mp4${version}`);
    assert.equal(ui.config.dataSrc, `${assets}/combined_data.json.gz${version}`);
    assert.equal(ui.config.chromaKeyEnabled, false);
    assert.deepEqual(ui.expressions, gender === "female" ? [] : [Object.hasOwn(ui.config.expressionFrames, expression) ? expression : "neutral"]);
    await ui.send("speak");
    assert.equal(ui.sources[0].started, true);
  }
});

test("renderer checks sender/expression and changes the target without stopping audio", async () => {
  const ui = renderer({ gender: "male" }); await tick();
  await ui.send("speak");
  const expression = { channel: "test", type: "expression", expression: "angry" };
  await ui.send("expression", { origin: "https://foreign.test", data: expression });
  await ui.send("expression", { source: {}, data: expression });
  await ui.send("expression", { data: { ...expression, expression: "bad" } });
  assert.deepEqual(ui.expressions, ["neutral"]);
  for (const state of ["interested", "confused", "skeptical", "angry", "neutral"]) {
    await ui.send("expression", { data: { ...expression, expression: state } });
  }
  assert.deepEqual(ui.expressions, ["neutral", "interested", "confused", "skeptical", "angry", "neutral"]);
  assert.equal(ui.sources[0].stopped, undefined);
  const female = renderer(); await tick();
  await female.send("expression", { data: expression });
  assert.deepEqual(female.expressions, []);
});

test("iframe validates sender and plays/frees model audio, then stops audio on interrupt", async () => {
  const ui = renderer(); await tick();
  assert.equal(ui.messages[0].type, "ready");
  await ui.send("speak", { origin: "https://foreign.test" });
  await ui.send("speak", { source: {} });
  await ui.send("speak", { data: { channel: "test", type: "speak", id: 1, wav: new ArrayBuffer(2) } });
  assert.equal(ui.sources.length, 0);
  await ui.send("speak");
  assert.equal(ui.sources[0].started, true);
  assert.deepEqual(ui.pointers, [4]);
  assert.equal(ui.messages.at(-1).type, "started");
  await ui.send("interrupt");
  assert.equal(ui.sources[0].stopped, true);
  assert.equal(ui.messages.at(-1).type, "ended");
});

test("speech clock starts with the audio and follows what the speakers are playing", async () => {
  const ui = renderer(); await tick();
  await ui.send("speak");
  assert.equal(ui.sources[0].at, 2, "audio starts at the context time the mouth clock counts from");
  const speech = ui.clock.at(-1);
  assert.equal(typeof speech, "function");
  ui.context.currentTime = 2.5;
  assert.ok(Math.abs(speech() - .45) < 1e-9, "without an output timestamp, subtract the output latency");
  ui.context.getOutputTimestamp = () => ({ contextTime: 2.3, performanceTime: 900 });
  assert.ok(Math.abs(speech() - .4) < 1e-9, "extrapolate the device timestamp to now");
  await ui.send("interrupt");
  assert.equal(ui.clock.at(-1), null, "an interrupted voice releases the mouth back to idle");
});

test("iframe cancels pending autoplay; model failure signals error before completion", async () => {
  const waiting = renderer({ suspended: true }); await tick();
  const speech = waiting.send("speak");
  assert.equal(waiting.button.hidden, false);
  await waiting.send("interrupt"); waiting.resume(); await speech;
  assert.equal(waiting.sources.length, 0);
  assert.equal(waiting.button.hidden, true);
  const failed = renderer({ audioFailure: true }); await tick();
  await failed.send("speak");
  assert.deepEqual(failed.pointers, [4]);
  assert.deepEqual(failed.messages.map(message => message.type), ["ready", "error", "ended"]);
});

test("logo restoration keeps generated mouth pixels and only restores the source logo rectangle", async () => {
  const size = 184, bytes = size * size * 4;
  const pixels = new Uint8ClampedArray(bytes).fill(41);
  const context = { clearRect() {}, drawImage() {},
    getImageData(x, y, width, height) {
      const data = new Uint8ClampedArray(width * height * 4);
      for (let row = 0; row < height; row++) data.set(pixels.slice(((y + row) * size + x) * 4, ((y + row) * size + x + width) * 4), row * width * 4);
      return { data, width, height };
    },
    putImageData(image, x, y) {
      for (let row = 0; row < image.height; row++) pixels.set(image.data.subarray(row * image.width * 4, (row + 1) * image.width * 4), ((y + row) * size + x) * 4);
    },
  };
  const scope = { isPaused: false, model_size: size, resizedCtx: context, resizedCanvas: {}, canvas_video: {}, ctx_video: { drawImage() {} },
    dataSets: [{ rect: [0, 0, size, size], points: Array(16).fill(0) }], render() {},
    imageDataPtr: 64, imageDataGlPtr: bytes + 64, bsPtr: 0, pixels_fbo: new Uint8Array(bytes),
    Module: { HEAPU8: new Uint8Array(bytes * 2 + 64), _updateBlendShape() {}, _processImage(ptr) { this.HEAPU8.fill(200, ptr, ptr + bytes); } },
  };
  const code = readFileSync(new URL("../public/dh-live/js/MiniLive2.js", import.meta.url), "utf8");
  vm.runInNewContext(code.slice(code.indexOf("async function processDataSet(")), scope);
  await scope.processDataSet(0);
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    const restored = x >= 100 && x < 164 && y >= 138 && y < 156;
    assert.equal(pixels[(y * size + x) * 4], restored ? 41 : 200);
  }
});

test("mouth steps one WASM audio frame per 40 ms of audible speech, not one per rendered frame", () => {
  const code = readFileSync(new URL("../public/dh-live/js/MiniLive2.js", import.meta.url), "utf8");
  let calls = 0;
  const scope = { VIDEO_FPS: 25, bsPtr: 0, Module: { _updateBlendShape() { calls++; } } };
  vm.runInNewContext(code.slice(code.indexOf("let speechClock")), scope);
  const step = () => { calls = 0; scope.updateMouth(); return calls; };
  assert.equal(step(), 1, "idle face keeps its per-frame motion");
  let position = -.03;
  scope.speechStarted(() => position);
  assert.equal(step(), 0, "hold while the voice is still in the output buffer");
  position = 0; assert.equal(step(), 1);
  position = .5; assert.equal(step(), 12, "a slow frame catches up to 0.5 s of speech");
  assert.equal(step(), 0, "a fast frame never runs ahead of the voice");
  position = 30; assert.equal(step(), 50, "a long hidden tab catches up over several frames");
  scope.speechStopped();
  assert.equal(step(), 1);
});

test("renderer scheduler pauses hidden tabs and accounts for elapsed work", async () => {
  const rendererSource = readFileSync(new URL("../public/dh-live/js/MiniLive2.js", import.meta.url), "utf8");
  const code = rendererSource.slice(rendererSource.indexOf("async function processVideoFrames()"), rendererSource.indexOf("async function initMemory()"));
  for (const hidden of [true, false]) {
    const delays = [], scope = { document: { hidden }, isPaused: false, FRAME_INTERVAL: 40,
      videoProcessor: { lastFrameTime: 0, updateExpressionFrame: () => true }, setTimeout: (_fn, delay) => delays.push(delay),
      performance: { now: () => 10 },
    };
    vm.runInNewContext(code, scope);
    await scope.processVideoFrames();
    assert.deepEqual(delays, [hidden ? 500 : 40]);
    scope.isPaused = true; await scope.processVideoFrames();
    assert.equal(delays.length, 1);
  }
});

test("five expression holds skip unrelated poses, loop both bounds and crossfade after seeking", () => {
  const code = readFileSync(new URL("../public/dh-live/js/MiniLive2.js", import.meta.url), "utf8");
  const overlays = [], snapshots = [];
  let now = 100;
  const context = { globalAlpha: 1, save() {}, restore() { this.globalAlpha = 1; },
    drawImage(canvas) { overlays.push({ canvas, alpha: this.globalAlpha }); } };
  const scope = { canvas_video: { width: 720, height: 404 }, ctx_video: context,
    document: { createElement: () => ({ getContext: () => ({ drawImage: canvas => snapshots.push(canvas) }) }) },
    performance: { now: () => now },
  };
  vm.runInNewContext(code.slice(0, code.indexOf("function setupBackgroundVideo")) + "\nthis.Processor = VideoProcessor;", scope);
  const processor = new scope.Processor();
  const video = { currentTime: 0, readyState: 2, seeking: false };
  processor.video = video; processor.combinedData = { frame_num: 178 };
  const last = 355;
  const frame = () => Math.round(video.currentTime * 25);
  for (const [target, start, end] of [
    ["neutral", 0, 15], ["interested", 32, 54], ["confused", 72, 88], ["skeptical", 104, 129], ["angry", 145, 172],
  ]) {
    processor.setExpression(target);
    video.currentTime = 175 / 25;
    assert.equal(processor.updateExpressionFrame(), false);
    assert.equal(frame(), start, "select the target hold directly, without traversing other expressions");
    video.currentTime = (start + 2) / 25;
    assert.equal(processor.updateExpressionFrame(), true);
    processor.setExpression(target);
    assert.equal(processor.updateExpressionFrame(), true, "repeated replies must not restart the hold");
    video.currentTime = (end + .001) / 25;
    assert.equal(processor.updateExpressionFrame(), false);
    assert.equal(frame(), last - end, "upper bound turns to the identical reversed pose");
    video.currentTime = (last - start - 2) / 25;
    assert.equal(processor.updateExpressionFrame(), true);
    video.currentTime = (last - start + .001) / 25;
    assert.equal(processor.updateExpressionFrame(), false);
    assert.equal(frame(), start, "lower bound turns to the identical forward pose");
  }
  assert.equal(snapshots.length, 4, "no blank-canvas fade on initial startup");
  processor.drawExpressionTransition();
  assert.equal(overlays.at(-1).alpha, 1);
  now += 100; processor.drawExpressionTransition();
  assert.equal(overlays.at(-1).alpha, .5);
  assert.equal(context.globalAlpha, 1, "restore alpha before the next mouth render");
  now += 100; processor.drawExpressionTransition();
  assert.equal(processor.expressionTransition, null);
  const count = overlays.length; processor.drawExpressionTransition();
  assert.equal(overlays.length, count);
  processor.setExpression("constructor"); processor.setExpression("bad");
  assert.equal(processor.expression, "angry");
  video.seeking = true;
  processor.setExpression("interested"); processor.setExpression("confused");
  const time = video.currentTime;
  assert.equal(processor.updateExpressionFrame(), false);
  assert.equal(video.currentTime, time);
  video.seeking = false; video.readyState = 1;
  assert.equal(processor.updateExpressionFrame(), false);
  video.readyState = 2;
  assert.equal(processor.updateExpressionFrame(), false);
  assert.equal(frame(), 72, "the latest target wins when a prior seek is pending");
  processor.expression = null;
  assert.equal(processor.updateExpressionFrame(), true, "female/default playback stays unchanged");
});


test("turning the camera off mid-call unmounts the renderer; speech falls back to plain audio at once", async () => {
  const ui = setup(); await ui.start();
  const speech = ui.avatar.speak("blob:tts", new AbortController().signal, () => {});
  await tick();
  ui.avatar.attach(null);
  const stalled = new Promise(resolve => setTimeout(resolve, 1000, "stalled"));
  assert.equal(await Promise.race([speech, stalled]), false, "the caller replays this chunk without the face instead of waiting 45 s");
  assert.equal(ui.avatar.state, "error");
  assert.equal(await ui.avatar.speak("blob:tts", new AbortController().signal, () => {}), false);
  assert.equal(ui.listeners.size, 0);
  const strict = setup(); await strict.start();
  strict.avatar.attach(null); strict.avatar.attach(strict.frame);
  await new Promise(resolve => setTimeout(resolve));
  assert.equal(strict.avatar.state, "ready", "Strict Mode ref detach/reattach keeps the face");
  strict.avatar.stop();
});

test("prefetch warms exactly the renderer's own asset URLs once per gender and retries failures", async () => {
  for (const [female, gender] of [[false, "male"], [true, "female"]]) {
    const ui = renderer({ gender }); await tick();
    const requested = [];
    let fail = true;
    const module = { exports: {} };
    vm.runInNewContext(source, { module, exports: module.exports, require: () => ({ trackAvatar: async () => () => {} }),
      fetch: async url => { requested.push(url); if (fail) throw new Error("offline"); return { arrayBuffer: async () => new ArrayBuffer(1) }; } });
    const avatar = new module.exports.CustomerAvatar(() => {});
    avatar.prefetch(female); await tick();
    const html = readFileSync(new URL("../public/dh-live/index.html", import.meta.url), "utf8");
    assert.deepEqual(requested, ["/dh-live/DHLiveMini.wasm", "/dh-live/js/DHLiveMini.js",
      `/dh-live/${ui.config.videoSrc}`, `/dh-live/${ui.config.dataSrc}`]);
    assert.match(html, /src="js\/DHLiveMini\.js"/);
    fail = false; avatar.prefetch(female); avatar.prefetch(female); await tick();
    assert.equal(requested.length, 8, "a failed prefetch is retried, a successful one is not repeated");
  }
});

test("avatar stays ready when telemetry fails and closes a late receipt after stop", async () => {
  const failed = setup({ trackAvatar: async () => { throw new Error("telemetry offline"); } });
  await failed.start(); await tick();
  assert.equal(failed.avatar.state, "ready");
  failed.avatar.stop();
  let finish, ended = 0;
  const late = setup({ trackAvatar: () => new Promise(resolve => { finish = resolve; }) });
  await late.start();
  late.avatar.stop();
  finish(() => { ended++; }); await tick();
  assert.equal(ended, 1);
  assert.equal(late.avatar.state, "off");
});
