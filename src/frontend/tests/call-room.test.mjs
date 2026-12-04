import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { test } from "node:test";
import vm from "node:vm";
import ts from "typescript";

const require = createRequire(import.meta.url);
const source = readFileSync(new URL("../components/app/trainee/CallRoom.tsx", import.meta.url), "utf8");
const compilerOptions = { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX };

// Execute real component handlers with fake devices/network; no audio or LLM egress.
function setup({ microphoneReady = true, requestMicrophone, onLeave, startHint = null, turnHints = [], initialPracticeMode = "guided", customerHangup = null, saleFirst = false, consentAccepted = true, storedCamera = false, transcriptTexts = [], turnExpressions = [], avatarReady = false, avatarStartup, initialTraining = "", assignmentId = null, scenarioIds = [], failScore = 0, failASR = 0, failTurn = 0, failEnd = 0, micAvailable = true, voices = [{ lang: "vi-VN" }], personaXungHo = "anh – em", voiceState = { state: "san_sang", label: "Sẵn sàng" }, statusFailure = false, cameraFailure = false, openCamera, visionReply, visionFinish, speechStarts = true, avatarStarts = true, audioStarts = true, ttsReply, videoFailure = false, rubric = null } = {}) {
  const hooks = [], effects = [], timers = new Map(), listeners = new Map(), calls = [], speech = [];
  const navigations = [];
  const router = { push: (href) => navigations.push(href) };
  let cursor = 0, tree, recordingCount = 0, cameraRequests = 0, micStops = 0, briefingStatus = "loading";
  const avatarCalls = [], audios = [], prefetches = [];
  let finishAvatar, startAvatar;
  const avatar = {
    state: "off",
    prefetch(female) { prefetches.push(female); },
    async start(id, female, ...args) { avatarCalls.push(["start", id, female, ...args]); if (avatarStartup) { this.state = "connecting"; await avatarStartup(); } this.state = avatarReady ? "ready" : "off"; return avatarReady; },
    setExpression(value) { avatarCalls.push(["expression", value]); return this.state === "ready"; },
    interrupt() { avatarCalls.push(["interrupt"]); finishAvatar?.(); finishAvatar = null; },
    stop() { avatarCalls.push(["stop"]); this.state = "off"; finishAvatar?.(); finishAvatar = null; },
    async speak(url, signal, onStart) {
      if (this.state !== "ready") return false;
      avatarCalls.push(["speak", url]); startAvatar = onStart; if (avatarStarts) onStart();
      return new Promise((resolve) => { finishAvatar = () => resolve(true); });
    },
  };
  const same = (a, b) => a && b && a.length === b.length && a.every((value, i) => Object.is(value, b[i]));
  const react = {
    useState(initial) {
      const i = cursor++;
      hooks[i] ??= { value: typeof initial === "function" ? initial() : initial };
      return [hooks[i].value, (value) => { hooks[i].value = typeof value === "function" ? value(hooks[i].value) : value; }];
    },
    useRef(value) { const i = cursor++; hooks[i] ??= { current: value }; return hooks[i]; },
    useCallback(fn, deps) {
      const i = cursor++;
      if (!same(hooks[i]?.deps, deps)) hooks[i] = { fn, deps };
      return hooks[i].fn;
    },
    useEffect(fn, deps) {
      const i = cursor++;
      if (!same(hooks[i]?.deps, deps)) effects.push(() => {
        hooks[i]?.cleanup?.(); hooks[i] = { deps, cleanup: fn() };
      });
    },
  };
  class Recorder {
    static isTypeSupported() { return true; }
    state = "inactive"; mimeType = "audio/webm";
    constructor(stream, options = {}) {
      this.mimeType = options.mimeType ?? this.mimeType;
      if (this.mimeType.startsWith("video")) {
        if (videoFailure) throw new Error("Video recording unsupported");
        videoRecorders.push(this);
      }
    }
    start() { this.state = "recording"; recordingCount++; }
    stop() {
      assert.equal(this.state, "recording"); this.state = "inactive";
      this.ondataavailable?.({ data: new Blob(["real-test-audio"]) });
      queueMicrotask(() => this.onstop?.());
    }
  }
  class Audio {
    play() { audios.push(this); if (audioStarts) this.onplaying?.(); return Promise.resolve(); } pause() {}
  }
  const stream = {};
  const videoRecorders = [];
  const cameraTrack = { readyState: "live", stops: 0, stop() { this.stops++; this.readyState = "ended"; } };
  const cameraStream = { getTracks: () => [cameraTrack], getVideoTracks: () => [cameraTrack] };
  const navigator = { mediaDevices: { async getUserMedia(constraints) {
    cameraRequests++;
    assert.equal(constraints.audio, false);
    if (cameraFailure) throw new Error("Permission denied");
    if (openCamera) await openCamera();
    cameraTrack.readyState = "live";
    return cameraStream;
  } } };
  let micStarts = 0, micGranted = micAvailable && microphoneReady;
  const mic = { state: microphoneReady ? "ok" : "idle", level: 0.3, bands: [], muted: false, start: async () => { micStarts++; mic.state = "asking"; await requestMicrophone?.(); micGranted = micAvailable; mic.state = micGranted ? "ok" : "denied"; }, stop() { micStops++; }, reset() { mic.state = "idle"; }, toggleMute() {}, getStream: () => micGranted ? stream : null };
  const fetch = async (path, options) => {
    if (path === "/api/voice/status") return statusFailure ? Response.json({}, { status: 503 }) : Response.json(voiceState);
    calls.push({ path, body: options.body, signal: options.signal });
    if (path === "/api/voice/vision") return visionReply ? visionReply() : Response.json({ status: "ok", provider: "browser", processing_ms: 2300, summary: "Có biểu hiện cười 80%." });
    if (path === "/api/voice/tts") return ttsReply ? ttsReply() : avatarReady ? new Response("RIFFfake") : Response.json({}, { status: 503 });
    if (path === "/api/practice-chat/start") return Response.json({ session_id: 101, hint: startHint, next_turn_no: saleFirst ? 1 : 2, customer: saleFirst ? null : { text: "Chào em, chị muốn tìm hiểu dự án.", turn_no: 1 }, done: false });
    if (path === "/api/voice/transcribe") {
      if (failASR-- > 0) return Response.json({}, { status: 503 });
      return Response.json({ text: transcriptTexts.shift() ?? "Thanh toán sớm được giảm 10%.", provider: "elevenlabs" });
    }
    if (path === "/api/practice-chat/101/turn") {
      if (failTurn-- > 0) return Response.json({ error: "AI tạm lỗi" }, { status: 503 });
      const number = JSON.parse(options.body).expected_turn_no;
      return Response.json({ sale_turn_no: number, hint: turnHints.shift() ?? null, customer: { text: "Tôi thấy tài liệu ghi giảm 20% mà sao em nói 10%?", turn_no: number + 1, expression: turnExpressions.shift() }, done: !!customerHangup, customer_hangup_reason: customerHangup });
    }
    if (/^\/api\/practice-chat\/101\/turns\/\d+\/audio$/.test(path)) return new Response(null, { status: 204 });
    if (path === "/api/practice-chat/101/end") {
      if (failEnd-- > 0) return Response.json({ error: "Chưa lưu được" }, { status: 503 });
      return Response.json({ session_id: 101, status: "completed", scoring_status: failScore-- > 0 ? "error" : "pending" });
    }
    throw new Error(`Unexpected request ${path}`);
  };
  const window = {
    localStorage: { getItem: key => key === "dealmind.call.camera" && storedCamera ? "1" : null, setItem() {} },
    setInterval(fn, ms) { const id = Symbol(); timers.set(id, { fn, ms }); return id; },
    clearInterval(id) { timers.delete(id); },
    addEventListener(name, fn) { listeners.set(name, fn); }, removeEventListener(name) { listeners.delete(name); },
    speechSynthesis: { getVoices: () => voices, speak(u) { speech.push(u); if (speechStarts) u.onstart?.(); }, cancel() {} },
  };
  const module = { exports: {} };
  const loader = (name) => {
    if (name === "react") return react;
    if (name === "next/link") return { default: "a" };
    if (name === "next/navigation") return { useRouter: () => router };
    if (name === "./TrainingChoice") return { default: "select-training" };
    if (name === "./PracticeTabs") return { default: "nav" };
    if (name === "./CustomerFace") return { default: "customer-face" };
    if (name === "./PreCallBriefing") return { default: "pre-call-briefing", useBriefing: () => ({ status: briefingStatus }) };
    if (name === "./CoachFeedback") return { CoachFeedback: () => null, default: () => null };
    if (name === "@/lib/use-dh-live") {
      const face = { avatar, get state() { return avatar.state; }, error: "" };
      return { useDHLive: () => face };
    }
    if (name === "./PersonaPicker") {
      const nested = { exports: {} };
      const text = readFileSync(new URL("../components/app/trainee/PersonaPicker.tsx", import.meta.url), "utf8");
      vm.runInNewContext(ts.transpileModule(text, { compilerOptions }).outputText,
        { module: nested, exports: nested.exports, require: loader });
      return nested.exports;
    }
    if (name === "../kit") return { Badge: "span" };
    if (name === "../ui") return { ConnectedStatGrid: "stat-grid", StatCell: "stat-cell" };
    if (name === "@/lib/browser-vision") return { createBrowserVision() {
      if (videoFailure) throw new Error("Worker unsupported");
      return { close() {}, discard() {}, start() {
        return { cancel() {}, async finish() { if (visionFinish) return visionFinish(); return { duration_ms: 1000, reason: null,
          frames: [{ timestamp_ms: 0, blob: new Blob(["jpeg"], { type: "image/jpeg" }) }] }; } };
      } };
    } };
    if (name === "@/lib/use-mic") return { useMic: () => ({ ...mic }), BAND_COUNT: 15 };
    if (name === "./quota") return loader("@/lib/quota");
    if (name.startsWith("@/lib/")) {
      const nested = { exports: {} };
      const text = readFileSync(new URL(`../lib/${name.slice(6)}.ts`, import.meta.url), "utf8");
      vm.runInNewContext(ts.transpileModule(text, { compilerOptions }).outputText,
        { module: nested, exports: nested.exports, require: loader, FormData, fetch });
      return nested.exports;
    }
    return require(name);
  };
  vm.runInNewContext(ts.transpileModule(source, { compilerOptions }).outputText, {
    module, exports: module.exports, require: loader, window, navigator, MediaRecorder: Recorder, Audio, Blob, AbortController, URL,
    SpeechSynthesisUtterance: class { constructor(text) { this.text = text; } }, HTMLElement: class {},
    setInterval: window.setInterval, clearInterval: window.clearInterval, fetch,
    setTimeout: window.setInterval, clearTimeout: window.clearInterval,
    process: { env: { NODE_ENV: "development" } },
  });
  const props = {
    initialTraining, initialPracticeMode, onLeave,
    catalog: {
      projects: [{ id: "P1", name: "Dự án thật", scenarios: scenarioIds.map((id) => ({ id, title: id })) }],
      personas: [{ id: "persona-1", name: "Khách phân tích", project_id: "P1", difficulty: 3, attempts: 0, best: null, traits: { xung_ho: personaXungHo } }],
      assignments: assignmentId ? [{ id: assignmentId, project_id: "P1", scenario_title: "Bài tập" }] : [],
      rubric,
    },
  };
  function render() { cursor = 0; tree = module.exports.default(props); effects.splice(0).forEach((fn) => fn()); return tree; }
  function nodes(node) {
    if (Array.isArray(node)) return node.flatMap((item) => nodes(item));
    if (!node || typeof node !== "object") return [];
    if (typeof node.type === "function") return nodes(node.type(node.props));
    return [node, ...nodes(node.props?.children)];
  }
  function text(node) {
    if (Array.isArray(node)) return node.map((item) => text(item)).join(" ");
    if (!node || typeof node !== "object") return String(node ?? "");
    return typeof node.type === "function" ? text(node.type(node.props)) : text(node.props?.children);
  }
  const button = (label) => { const found = nodes(tree).find((n) => n.type === "button" && (text(n).includes(label) || n.props?.["aria-label"] === label)); assert.ok(found, `Missing button ${label}`); return found; };
  async function settle() { for (let i = 0; i < 5; i++) { await new Promise(setImmediate); render(); } }
  async function click(label) { await settle(); button(label).props.onClick?.(); await settle(); }
  function tick(n = 10) { for (let i = 0; i < n; i++) for (const timer of timers.values()) if (timer.ms === 100) timer.fn(); render(); }
  async function say() {
    speech.at(-1)?.onend?.(); await settle();
    button("Giữ để nói").props.onPointerDown({ currentTarget: { setPointerCapture() {} }, pointerId: 1 }); render();
    tick(); button("Thả ra").props.onPointerUp(); await settle();
  }
  async function camera(checked) {
    const label = nodes(tree).find((n) => n.type === "label" && text(n).includes("Bật camera"));
    if (label) nodes(label).find((n) => n.type === "input").props.onChange({ target: { checked } });
    else button(checked ? "Bật camera" : "Tắt camera").props.onClick();
    await settle();
  }
  render();
  if (consentAccepted) {
    nodes(tree).find(n => n.props?.id === "consent-audio").props.onChange({ target: { checked: true } });
    nodes(tree).find(n => n.props?.id === "consent-image").props.onChange({ target: { checked: true } });
    const consentBtn = nodes(tree).find(n => n.type === "button" && text(n).includes("Đồng ý và tiếp tục"));
    consentBtn?.props.onClick();
    render();
  }
  return { navigations, cameraRequests: () => cameraRequests,
    async consent(checked) {
      const audioNode = nodes(tree).find(n => n.props?.id === "consent-audio");
      const imageNode = nodes(tree).find(n => n.props?.id === "consent-image");
      if (audioNode) audioNode.props.onChange({ target: { checked } });
      if (imageNode) imageNode.props.onChange({ target: { checked } });
      if (!checked) {
        // Simulate withdrawing camera consent via the camera panel checkbox
        const cameraLabel = nodes(tree).find(n => n.type === "label" && nodes(n).some(c => c.props?.id === "call-camera-toggle" || (c.type === "input" && c.props?.checked !== undefined)));
        if (cameraLabel) nodes(cameraLabel).find(c => c.type === "input").props?.onChange?.({ target: { checked: false } });
      }
      await settle();
    }, micStarts: () => micStarts, micStops: () => micStops, avatarCalls, prefetches, audios, calls, speech, render, text: () => text(tree), nodes: () => nodes(tree), button, click, tick, say, settle, camera, cameraTrack, videoRecorders, recordingCount: () => recordingCount,
    setBriefingStatus(value) { briefingStatus = value; },
    keydown(event) { listeners.get("keydown")?.(event); },
    async startAvatarSpeech() { startAvatar?.(); await settle(); },
    async finishAvatarSpeech() { finishAvatar?.(); finishAvatar = null; await settle(); },
    async voiceStatus(value) { voiceState = value; for (const timer of timers.values()) if (timer.ms === 10000) await timer.fn(); await settle(); },
    close() { hooks.forEach((hook) => hook.cleanup?.()); } };
}

const rootHint = { version_id: "pinned-v1", node_key: "N001", for_turn_no: 1, level: 3,
  title: "Chào hỏi", text: "Em chào anh, anh quan tâm điều gì?" };
const nextHint = { ...rootHint, node_key: "N010", for_turn_no: 3,
  title: "Khai thác tài chính", text: "Anh dự kiến ngân sách thế nào ạ?" };
const hasHint = ui => ui.nodes().some(n => n.props?.["aria-label"] === "Gợi ý cho Sale");

test("microphone updates cannot restart a delayed launch; a cold avatar cannot block the sale's first turn", async () => {
  let release;
  const ui = setup({ saleFirst: true, avatarStartup: () => new Promise(resolve => { release = resolve; }) });
  try {
    await ui.click("Gọi thường");
    assert.equal(ui.calls.filter(c => c.path.endsWith("/start")).length, 1);
    assert.equal(ui.button("Giữ để nói").props.disabled, false);
    await ui.say();
    assert.equal(ui.calls.filter(c => c.path.endsWith("/turn")).length, 1);
    release(); await ui.settle();
    assert.equal(ui.calls.filter(c => c.path.endsWith("/start")).length, 1);
  } finally { ui.close(); }
});

test("back confirms ending the call and never records Space behind the dialog", async () => {
  const ui = setup({ saleFirst: true });
  try {
    await ui.click("Gọi thường");
    await ui.click("Rời phòng gọi");
    assert.ok(ui.nodes().some(n => n.props?.role === "dialog"));
    ui.keydown({ code: "Space", preventDefault() {}, target: null });
    assert.equal(ui.recordingCount(), 0);
    await ui.click("Tiếp tục gọi");
    assert.equal(ui.calls.filter(c => c.path.endsWith("/end")).length, 0);
    await ui.click("Rời phòng gọi");
    await ui.click("Kết thúc và lưu phiên");
    assert.equal(ui.calls.filter(c => c.path.endsWith("/end")).length, 1);
    assert.deepEqual(ui.navigations, ["/trainee/bao-cao?session=101"]);
  } finally { ui.close(); }
});

test("consent requests microphone once and starts exactly one call directly after permission", async () => {
  let grant;
  const ui = setup({ consentAccepted: false, microphoneReady: false, saleFirst: true,
    requestMicrophone: () => new Promise(resolve => { grant = resolve; }) });
  try {
    await ui.settle();
    assert.equal(ui.micStarts(), 0);
    await ui.click("Gọi thường"); assert.equal(ui.micStarts(), 0);
    await ui.consent(true);
    await ui.click("Gọi thường");
    assert.equal(ui.micStarts(), 1);
    assert.equal(ui.calls.length, 0);
    await ui.click("Đang mở cuộc gọi…");
    assert.equal(ui.micStarts(), 1);
    grant(); await ui.settle();
    assert.equal(ui.calls.filter(c => c.path.endsWith("/start")).length, 1);
    assert.ok(ui.nodes().some(n => n.props?.["data-call-phase"] === "live"));
    assert.ok(!ui.nodes().some(n => n.type === "dialog"));
  } finally { ui.close(); }
});

test("denied microphone stays in setup without creating a session and explains how to retry", async () => {
  const ui = setup({ microphoneReady: false, micAvailable: false });
  try {
    await ui.click("Gọi thường");
    assert.equal(ui.micStarts(), 1);
    assert.equal(ui.calls.length, 0);
    assert.ok(ui.nodes().some(n => n.props?.["aria-labelledby"] === "call-entry-title"));
    assert.match(ui.text(), /Trình duyệt đang chặn micro/);
    assert.equal(ui.button("Gọi thường").props.disabled, false);
    await ui.click("Gọi thường");
    assert.equal(ui.micStarts(), 2);
    assert.equal(ui.calls.length, 0);
  } finally { ui.close(); }
});

test("cancel and Escape leave consent without opening a microphone or creating a session", async () => {
  let cancelled = 0;
  const ui = setup({ consentAccepted: false, microphoneReady: false, onLeave: () => { cancelled++; } });
  try {
    await ui.click("Hủy"); assert.equal(cancelled, 1);
    let prevented = false;
    ui.keydown({ key: "Escape", preventDefault() { prevented = true; } });
    assert.equal(prevented, true); assert.equal(cancelled, 2);
    assert.equal(ui.micStarts(), 0); assert.equal(ui.calls.length, 0);
  } finally { ui.close(); }
});

test("guided silence shows the pinned hint after four seconds and records help even on retry", async () => {
  const ui = setup({ saleFirst: true, startHint: rootHint, turnHints: [nextHint], failTurn: 1 });
  try {
    await ui.click("Gọi thường");
    assert.equal(JSON.parse(ui.calls.find(c => c.path.endsWith("/start")).body).mode, "guided");
    ui.tick(39); assert.equal(hasHint(ui), false);
    ui.tick(1); assert.equal(hasHint(ui), true);
    assert.ok(ui.text().includes(rootHint.text));
    await ui.click("Ẩn transcript"); assert.equal(hasHint(ui), true);
    await ui.say(); assert.equal(hasHint(ui), false);
    ui.tick(100); assert.equal(hasHint(ui), false); // pending retry isn't Sale silence
    await ui.click("Thử lại lượt nói");
    const turns = ui.calls.filter(c => c.path.endsWith("/turn")).map(c => JSON.parse(c.body));
    assert.equal(turns.length, 2);
    assert.deepEqual(turns[0], turns[1]);
    assert.equal(turns[0].hint_level, 3);
    ui.tick(100); assert.equal(hasHint(ui), false); // customer still speaking
    ui.speech.at(-1)?.onend?.(); await ui.settle();
    ui.tick(39); assert.equal(hasHint(ui), false);
    ui.tick(1); assert.equal(hasHint(ui), true);
    assert.ok(ui.text().includes(nextHint.text));
    assert.ok(!ui.text().includes(rootHint.text));
    await ui.say();
    assert.equal(hasHint(ui), false);
  } finally { ui.close(); }
});

test("solo mode is sent to backend and never displays hints even if response contains one", async () => {
  const ui = setup({ saleFirst: true, initialPracticeMode: "solo", startHint: rootHint });
  try {
    await ui.click("Gọi thường"); ui.tick(200);
    assert.equal(JSON.parse(ui.calls.find(c => c.path.endsWith("/start")).body).mode, "solo");
    assert.equal(hasHint(ui), false);
    await ui.say();
    assert.equal(JSON.parse(ui.calls.find(c => c.path.endsWith("/turn")).body).hint_level, 0);
  } finally { ui.close(); }
});

test("hint for another turn cannot appear, and prompt replies do not count as helped", async () => {
  const ui = setup({ saleFirst: true, startHint: nextHint });
  try {
    await ui.click("Gọi thường"); ui.tick(100);
    assert.equal(hasHint(ui), false);
    await ui.say();
    assert.equal(JSON.parse(ui.calls.find(c => c.path.endsWith("/turn")).body).hint_level, 0);
  } finally { ui.close(); }
});

test("a sale-first tree waits silently and records the opening as sale turn one", async () => {
  const ui = setup({ saleFirst: true, avatarReady: true });
  try {
    await ui.click("Gọi thường");
    assert.match(ui.text(), /Bạn hãy chào và mở đầu/);
    assert.equal(ui.speech.length, 0);
    assert.equal(ui.avatarCalls.filter(c => c[0] === "speak").length, 0);
    assert.equal(ui.calls.filter(c => c.path === "/api/voice/tts").length, 0);
    await ui.say();
    assert.equal(JSON.parse(ui.calls.find(c => c.path.endsWith("/turn")).body).expected_turn_no, 1);
    assert.ok(ui.calls.some(c => c.path.endsWith("/turns/1/audio")));
    assert.ok(ui.avatarCalls.some(c => c[0] === "speak"));
  } finally { ui.close(); }
});

test("entry is a full setup page, then the call fills the window with transcript beside video", async () => {
  const ui = setup({ saleFirst: true });
  try {
    assert.ok(ui.nodes().some(n => n.props?.["aria-labelledby"] === "call-entry-title"));
    assert.ok(!ui.nodes().some(n => n.props?.["aria-label"] === "Phòng gọi toàn màn hình"));
    assert.ok(!ui.nodes().some(n => ["select-project", "select-date"].includes(n.props?.id)));
    await ui.click("Gọi thường");
    assert.ok(!ui.nodes().some(n => n.props?.["aria-labelledby"] === "call-entry-title"));
    assert.ok(ui.nodes().some(n => n.props?.["aria-label"] === "Phòng gọi toàn màn hình"));
    const panel = () => ui.nodes().find(n => n.props?.["aria-label"] === "Transcript bên phải");
    assert.equal(panel().props.hidden, false);
    await ui.say();
    assert.ok(ui.text().includes("Tôi thấy tài liệu ghi giảm 20%"));
    await ui.click("Ẩn transcript");
    assert.equal(panel().props.hidden, true);
    await ui.click("Hiện transcript");
    assert.equal(panel().props.hidden, false);
    assert.ok(ui.text().includes("Tôi thấy tài liệu ghi giảm 20%"));
  } finally { ui.close(); }
});

for (const reason of ["abuse", "dissatisfied"]) test(`customer hangup (${reason}) releases devices and preserves the last turn without another end request`, async () => {
  const ui = setup({ saleFirst: true, customerHangup: reason, startHint: rootHint });
  try {
    await ui.camera(true);
    await ui.click("Gọi video");
    ui.tick(40); assert.equal(hasHint(ui), true);
    await ui.say();
    assert.ok(ui.micStops() > 0);
    assert.equal(ui.cameraTrack.readyState, "ended");
    assert.ok(ui.avatarCalls.some(c => c[0] === "stop"));
    assert.ok(ui.calls.some(c => c.path.endsWith("/turns/1/audio")));
    assert.ok(!ui.calls.some(c => c.path.endsWith("/end")));
    assert.deepEqual(ui.navigations, ["/trainee/bao-cao?session=101"]);
  } finally { ui.close(); }
});

test("media consents start unchecked and block calling and a remembered camera preference", async () => {
  const ui = setup({ consentAccepted: false, storedCamera: true });
  try {
    await ui.settle();
    assert.equal(ui.nodes().find(n => n.props?.id === "consent-image").props.checked, false);
    assert.equal(ui.button("Gọi thường").props.disabled, true);
    assert.equal(ui.cameraRequests(), 0);
    await ui.click("Gọi thường");
    await ui.camera(true);
    assert.equal(ui.calls.length, 0, "even direct handler invocation must not bypass consent");
    assert.equal(ui.cameraRequests(), 0);
    await ui.consent(true);
    assert.equal(ui.cameraRequests(), 1);
    assert.equal(ui.button("Gọi thường").props.disabled, false);
    await ui.consent(false);
    assert.equal(ui.cameraTrack.readyState, "ended");
    assert.equal(ui.button("Gọi thường").props.disabled, true);
  } finally { ui.close(); }
});

test("audio consent allows calling without image consent or camera", async () => {
  const ui = setup({ consentAccepted: false });
  try {
    ui.nodes().find(n => n.props?.id === "consent-audio").props.onChange({ target: { checked: true } });
    ui.button("Đồng ý và tiếp tục").props.onClick();
    await ui.settle();
    await ui.click("Gọi thường");
    assert.equal(ui.calls[0].path, "/api/practice-chat/start");
    assert.equal(JSON.parse(ui.calls[0].body).channel, "voice");
    assert.equal(JSON.parse(ui.calls[0].body).audio_consent, true);
    assert.equal(JSON.parse(ui.calls[0].body).image_consent, false);
    assert.equal(ui.cameraRequests(), 0);
  } finally { ui.close(); }
});

test("withdrawing consent releases a camera stream granted after withdrawal", async () => {
  let grant;
  const ui = setup({ openCamera: () => new Promise(resolve => { grant = resolve; }) });
  try {
    await ui.camera(true);
    // Turning camera off stops the stream (simulates user disabling camera)
    await ui.camera(false);
    grant(); await ui.settle();
    assert.equal(ui.cameraTrack.readyState, "ended");
    assert.equal(ui.button("Gọi thường").props.disabled, false);
  } finally { ui.close(); }
});

test("browser vision works when speech recognition has no vision health endpoint", async () => {
  const ui = setup({ voiceState: { state: "san_sang", provider: "elevenlabs", label: "Sẵn sàng" } });
  try {
    await ui.camera(true); await ui.click("Gọi video"); await ui.say();
    const body = ui.calls.find(call => call.path === "/api/voice/vision").body;
    assert.equal(body.has("video"), false);
    assert.equal(body.getAll("frames").length, JSON.parse(body.get("meta")).timestamps.length);
    assert.equal(body.getAll("frames").length, 1);
    assert.doesNotMatch(ui.text(), /Cần chạy notebook/);
  } finally { ui.close(); }
});

test("camera uploads each speaking turn in the background and keeps late results in the ended transcript", async () => {
  let resolveVision;
  const ui = setup({ visionReply: () => new Promise((resolve) => { resolveVision = resolve; }) });
  try {
    await ui.camera(true);
    assert.ok(ui.nodes().some((node) => node.type === "video" && node.props.muted && node.props.playsInline));
    await ui.click("Gọi video");
    await ui.say();
    assert.equal(ui.calls.filter((c) => c.path === "/api/voice/vision").length, 1);
    assert.equal(ui.calls.find((c) => c.path === "/api/voice/vision").body.has("video"), false);
    assert.equal(ui.calls.find((c) => c.path === "/api/voice/vision").body.getAll("frames").length, 1);
    assert.equal(ui.calls.find((c) => c.path === "/api/voice/vision").body.get("session_id"), "101");
    assert.equal(ui.calls.find((c) => c.path === "/api/voice/vision").body.get("turn_no"), "2");
    assert.ok(ui.calls.some((c) => c.path.endsWith("/turn")), "Vision must not delay the customer reply");
    assert.match(ui.text(), /Khuôn mặt · lượt\s+1/);
    assert.match(ui.text(), /Đang gửi khung hình camera/);
    await ui.click("Kết thúc");
    assert.equal(ui.cameraTrack.readyState, "ended");
    resolveVision(Response.json({ status: "queued", summary: "Đã gửi 1 khung hình; khuôn mặt được phân tích sau khi kết thúc cuộc gọi.", provider: "server_cpu", processing_ms: 2300 }));
    await ui.settle();
    assert.deepEqual(ui.navigations, ["/trainee/bao-cao?session=101"]);
    assert.match(ui.text(), /Khuôn mặt · lượt\s+1\s+· Máy chủ · 2.3s/);
    assert.match(ui.text(), /phân tích sau khi kết thúc cuộc gọi/);
  } finally { ui.close(); }
});

test("live call shows customer and sale video tiles side by side, ringing whoever is speaking", async () => {
  const ui = setup();
  try {
    await ui.click("Gọi thường");
    assert.deepEqual(ui.prefetches, [], "voice-only call never shows the face, so it downloads nothing");
    const tiles = () => ui.nodes().filter((n) => n.type === "figure");
    assert.equal(tiles().length, 2);
    assert.equal(ui.nodes().filter((n) => n.type === "video").length, 0);
    ui.speech.at(-1)?.onend?.(); await ui.settle();
    ui.button("Giữ để nói").props.onPointerDown({ currentTarget: { setPointerCapture() {} }, pointerId: 1 }); ui.render();
    assert.match(tiles()[1].props.className, /ring-blue/);
    assert.match(tiles()[0].props.className, /ring-transparent/);
  } finally { ui.close(); }
  const cam = setup();
  try {
    await cam.camera(true);
    await cam.click("Gọi video");
    const videos = cam.nodes().filter((n) => n.type === "video");
    assert.equal(videos.length, 1, "camera renders once, inside the sale tile");
    assert.ok(nodesOf(cam.nodes().filter((n) => n.type === "figure")[1]).includes(videos[0]));
    assert.deepEqual(cam.prefetches, [false], "video call warms the male face while devices are checked");
  } finally { cam.close(); }
});

function nodesOf(node) {
  if (Array.isArray(node)) return node.flatMap((item) => nodesOf(item));
  if (!node || typeof node !== "object") return [];
  if (typeof node.type === "function") return nodesOf(node.type(node.props));
  return [node, ...nodesOf(node.props?.children)];
}

test("session goals come from the active rubric and respect the hidden-rubric setting", async () => {
  const none = setup();
  try { await none.click("Gọi thường"); assert.match(none.text(), /Công ty chưa có khung đánh giá đang dùng/); } finally { none.close(); }
  const axes = [{ axis_key: "need", label: "Khai thác nhu cầu", description: "Hỏi mục đích mua trước", weight: 40 }];
  const shown = setup({ rubric: { pass_mark: 70, hidden: false, axes } });
  try {
    await shown.click("Gọi thường");
    assert.match(shown.text(), /Khai thác nhu cầu/);
    assert.match(shown.text(), /Hỏi mục đích mua trước/);
    assert.match(shown.text(), /40\s*%/);
    assert.match(shown.text(), /Đạt từ\s*70\s*\/100/);
    assert.doesNotMatch(shown.text(), /Lần ra ngân sách của khách/);  // bỏ mục tiêu demo cố định
  } finally { shown.close(); }
  const hidden = setup({ rubric: { pass_mark: 70, hidden: true, axes: [{ ...axes[0], description: null, weight: null }] } });
  try {
    await hidden.click("Gọi thường");
    assert.match(hidden.text(), /Khai thác nhu cầu/);
    assert.doesNotMatch(hidden.text(), /Hỏi mục đích mua trước|40\s*%/);
  } finally { hidden.close(); }
  const native = setup({ rubric: { pass_mark: 8, total_scale: 10, hidden: false,
    axes: [{ axis_key: "listening", label: "Lắng nghe riêng", description: "Xác nhận nhu cầu", weight: 100 }] } });
  try {
    await native.click("Gọi thường");
    assert.match(native.text(), /Đạt từ\s*8\s*\/10/);
    assert.match(native.text(), /Lắng nghe riêng/);
    assert.doesNotMatch(native.text(), /Đạt từ\s*8\s*\/100/);
  } finally { native.close(); }
});

test("camera denied or browser worker unsupported never breaks the voice turn", async () => {
  for (const options of [{ cameraFailure: true }, { videoFailure: true }]) {
    const ui = setup(options);
    try {
      await ui.camera(true);
      await ui.click("Gọi video");
      await ui.say();
      assert.match(ui.text(), /Không mở được camera|Không khởi động được chụp khung hình/);
      assert.ok(ui.calls.some((c) => c.path.endsWith("/turn")));
      assert.equal(ui.calls.some((c) => c.path === "/api/voice/vision"), false);
    } finally { ui.close(); }
  }
});

test("tiny discarded turns do not submit expression measurements; numbering includes turns with the camera off", async () => {
  const ui = setup();
  try {
    await ui.camera(true);
    await ui.click("Gọi video");
    await ui.say(); // First sale turn with camera.
    ui.speech.at(-1).onend(); await ui.settle();
    ui.button("Giữ để nói").props.onPointerDown({ currentTarget: { setPointerCapture() {} }, pointerId: 1 });
    ui.render(); ui.tick(1);
    ui.button("Thả ra").props.onPointerUp(); await ui.settle();
    assert.equal(ui.calls.filter((c) => c.path === "/api/voice/vision").length, 1);
    await ui.say();
    assert.match(ui.text(), /Khuôn mặt · lượt\s+2/);
    await ui.camera(false);
    assert.equal(ui.cameraTrack.readyState, "ended");
  } finally { ui.close(); }
});

test("leaving an ended call aborts pending analysis and a new call starts with fresh results", async () => {
  let resolveVision;
  const ui = setup({ visionReply: () => new Promise((resolve) => { resolveVision = resolve; }) });
  try {
    await ui.camera(true);
    await ui.click("Gọi video"); await ui.say();
    const signal = ui.calls.find((c) => c.path === "/api/voice/vision").signal;
    await ui.click("Kết thúc");
    assert.deepEqual(ui.navigations, ["/trainee/bao-cao?session=101"]);
    ui.close();
    assert.equal(signal.aborted, true);
    resolveVision(Response.json({ status: "ok", summary: "Kết quả cũ phải bị bỏ qua." }));
    await ui.settle();
    assert.doesNotMatch(ui.text(), /Kết quả cũ/);
    const next = setup({ visionReply: () => new Promise(() => {}) });
    try {
      await next.click("Gọi video");
      assert.doesNotMatch(next.text(), /Kết quả cũ|Khuôn mặt · lượt/);
      await next.say();
      assert.match(next.text(), /Khuôn mặt · lượt\s+1/);
      next.close();
      assert.equal(next.calls.find(c => c.path === "/api/voice/vision").signal.aborted, true);
    } finally { next.close(); }
  } finally { ui.close(); }
});

test("turn analysis failure and no face result are visible without preventing further conversation", async () => {
  for (const visionReply of [
    () => Response.json({}, { status: 503 }),
    () => Response.json({ status: "no_face_detected", summary: "Không thấy rõ mặt sale." }),
    () => Response.json({ status: "vision_skipped", summary: "Bỏ qua phân tích: model_unavailable." }),
  ]) {
    const ui = setup({ visionReply });
    try {
      await ui.camera(true); await ui.click("Gọi video"); await ui.say();
      assert.match(ui.text(), /Chưa gửi được khung hình camera|Không thấy rõ mặt|Bỏ qua phân tích/);
      await ui.say();
      assert.equal(ui.calls.filter((c) => c.path.endsWith("/turn")).length, 2);
    } finally { ui.close(); }
  }
});

test("switching camera off while permission is pending releases the late stream", async () => {
  let resolveCamera;
  const ui = setup({ openCamera: () => new Promise((resolve) => { resolveCamera = resolve; }) });
  try {
    await ui.camera(true);
    assert.match(ui.text(), /Đang mở camera/);
    await ui.camera(false);
    resolveCamera(); await ui.settle();
    assert.equal(ui.cameraTrack.readyState, "ended");
    assert.equal(ui.nodes().some((node) => node.type === "video"), false);
  } finally { ui.close(); }
});

test("consent leads directly to customer face; release sends ASR → customer LLM and records the real reply", async () => {
  const ui = setup();
  try {
    assert.match(ui.text(), /Tham gia cuộc gọi/); assert.doesNotMatch(ui.text(), /Kịch bản cuộc gọi|Kiểm tra micro|Giọng Bắc|Mức cắt lời/);
    await ui.click("Gọi thường");
    assert.equal(JSON.parse(ui.calls[0].body).channel, "voice");
    ui.tick(); assert.match(ui.text(), /Khách đang nói/); // Timer must not turn active audio into idle.
    await ui.say();
    assert.deepEqual(ui.calls.map((call) => call.path), ["/api/practice-chat/start", "/api/voice/transcribe", "/api/practice-chat/101/turn", "/api/practice-chat/101/turns/2/audio"]);
    assert.match(ui.text(), /Tôi thấy tài liệu ghi giảm 20%/); assert.doesNotMatch(ui.text(), /Mâu thuẫn tài liệu/);
    assert.equal(ui.speech.at(-1).lang, "vi-VN");
    await ui.click("Kết thúc");
    assert.deepEqual(ui.navigations, ["/trainee/bao-cao?session=101"]);
  } finally { ui.close(); }
});

test("missing ElevenLabs config and offline status block opening a call before ASR or LLM", async () => {
  for (const options of [
    { voiceState: { state: "chua_cau_hinh", label: "Chưa cấu hình", message: "Thiếu ELEVENLABS_API_KEY" } },
    { voiceState: { state: "tat", label: "Đã tắt", message: "Không kiểm tra được dịch vụ nhận giọng nói." } },
    { statusFailure: true },
  ]) {
    const ui = setup(options);
    try {
      assert.equal(ui.button("Gọi thường").props.disabled, true);
      await ui.settle();
      assert.equal(ui.button("Gọi thường").props.disabled, true);
      assert.match(ui.text(), /Chưa cấu hình|Chưa kết nối backend|Đã tắt/);
      const button = ui.button("Gọi thường");
      const reason = ui.nodes().find((node) => node.props?.id === button.props["aria-describedby"]);
      assert.ok(reason, "Blocked button must identify its nearby explanation");
      assert.equal(reason.props.role, "status");
      await ui.click("Gọi thường"); // Even invoking a disabled handler cannot bypass preflight.
      assert.equal(ui.calls.length, 0);
      assert.equal(ui.recordingCount(), 0);
    } finally { ui.close(); }
  }
});

test("backend san_sang state enables calling after a pending service becomes ready", async () => {
  const ui = setup({ voiceState: { state: "chua_cau_hinh", label: "Chưa cấu hình" } });
  try {
    await ui.settle();
    assert.equal(ui.button("Gọi thường").props.disabled, true);
    await ui.voiceStatus({ state: "san_sang", label: "Sẵn sàng", provider: "elevenlabs", provider_label: "ElevenLabs Scribe" });
    assert.equal(ui.button("Gọi thường").props.disabled, false);
    assert.equal(ui.nodes().some((node) => node.props?.id === "call-start-blocked"), false);
    await ui.click("Gọi thường");
    assert.equal(ui.calls[0].path, "/api/practice-chat/start");
    await ui.say();
  } finally { ui.close(); }
});

test("during the call only ASR and one customer turn run; document checks and scoring happen after hang-up", async () => {
  const ui = setup();
  try {
    await ui.click("Gọi thường"); await ui.say();
    assert.deepEqual(ui.calls.map((call) => call.path), ["/api/practice-chat/start", "/api/voice/transcribe", "/api/practice-chat/101/turn", "/api/practice-chat/101/turns/2/audio"]);
    assert.match(ui.text(), /Tôi thấy tài liệu ghi giảm 20%/);
    assert.doesNotMatch(ui.text(), /Mâu thuẫn tài liệu|Đoạn tài liệu đối chiếu|Tra nhanh dự án|Nhắc trực tiếp/);
    assert.match(ui.text(), /Đối chiếu tài liệu và chấm điểm sau cuộc gọi/);
    await ui.click("Kết thúc");
    assert.deepEqual(ui.navigations, ["/trainee/bao-cao?session=101"]);
  } finally { ui.close(); }
});

test("ElevenLabs is ready without a service launch and labels each transcript with its provider", async () => {
  const ui = setup({ voiceState: { state: "san_sang", label: "Sẵn sàng", provider: "elevenlabs", provider_label: "ElevenLabs Scribe" } });
  try {
    await ui.settle();
    assert.equal(ui.button("Gọi thường").props.disabled, false);
    assert.doesNotMatch(ui.text(), /Khởi động dịch vụ/);
    await ui.click("Gọi thường"); await ui.say();
    assert.equal(ui.calls.filter((call) => call.path === "/api/voice/transcribe").length, 1);
    assert.match(ui.text(), /Thanh toán sớm được giảm 10%/);
  } finally { ui.close(); }
  const unset = setup({ voiceState: { state: "chua_cau_hinh", label: "Chưa cấu hình", provider: "elevenlabs", provider_label: "ElevenLabs Scribe",
    missing: ["ELEVENLABS_API_KEY"], message: "Chưa đặt ELEVENLABS_API_KEY trong .env" } });
  try {
    await unset.settle();
    assert.equal(unset.button("Gọi thường").props.disabled, true);
    assert.match(unset.text(), /ELEVENLABS_API_KEY/);
    assert.doesNotMatch(unset.text(), /Khởi động dịch vụ/);
  } finally { unset.close(); }
});

test("model retry keeps transcript and expected turn, without repeating ASR or allowing a new recording", async () => {
  const ui = setup({ failTurn: 1 });
  try {
    await ui.camera(true);
    await ui.click("Gọi video"); await ui.say();
    assert.equal(ui.calls.some(call => call.path === "/api/voice/vision"), false);
    const before = ui.recordingCount();
    ui.button("Giữ để nói").props.onPointerDown({ currentTarget: { setPointerCapture() {} }, pointerId: 1 });
    assert.equal(ui.recordingCount(), before);
    await ui.click("Thử lại lượt nói");
    assert.equal(ui.calls.filter((call) => call.path.includes("transcribe")).length, 1);
    const turns = ui.calls.filter((call) => call.path.endsWith("/turn"));
    assert.equal(turns.length, 2); assert.equal(turns[0].body, turns[1].body);
    assert.equal(ui.calls.filter(call => call.path === "/api/voice/vision").length, 1);
    assert.equal(ui.calls.find(call => call.path === "/api/voice/vision").body.get("turn_no"), "2");
  } finally { ui.close(); }
});

test("ASR failure never calls the customer model until recognition succeeds", async () => {
  const ui = setup({ failASR: 1 });
  try {
    await ui.click("Gọi thường"); await ui.say();
    assert.equal(ui.calls.filter((call) => call.path.endsWith("/turn")).length, 0);
    await ui.click("Nhận dạng lại bản thu");
    assert.equal(ui.calls.filter((call) => call.path.endsWith("/turn")).length, 1);
  } finally { ui.close(); }
});

test("no speech retry waits for a fresh recording and never resends the failed audio on click", async () => {
  const ui = setup({ saleFirst: true, transcriptTexts: ["", "Em chào anh, anh đang quan tâm căn nào?"] });
  try {
    await ui.click("Gọi thường"); await ui.say();
    const recordings = ui.recordingCount();
    assert.equal(ui.calls.filter(c => c.path.includes("transcribe")).length, 1);
    assert.equal(ui.calls.filter(c => c.path.endsWith("/turn")).length, 0);
    assert.equal(ui.button("Giữ để nói").props.disabled, true);
    await ui.click("Nói lại câu này");
    assert.equal(ui.recordingCount(), recordings);
    assert.equal(ui.calls.filter(c => c.path.includes("transcribe")).length, 1);
    assert.equal(ui.button("Giữ để nói").props.disabled, false);
    assert.match(ui.text(), /Sẵn sàng thu câu mới/);
    ui.button("Giữ để nói").props.onPointerDown({ currentTarget: { setPointerCapture() {} }, pointerId: 1 });
    ui.render(); ui.tick();
    assert.equal(ui.recordingCount(), recordings + 1);
    assert.equal(ui.calls.filter(c => c.path.includes("transcribe")).length, 1);
    assert.equal(ui.calls.filter(c => c.path.endsWith("/turn")).length, 0);
    ui.button("Thả ra").props.onPointerUp(); await ui.settle();
    assert.equal(ui.calls.filter(c => c.path.includes("transcribe")).length, 2);
    const turns = ui.calls.filter(c => c.path.endsWith("/turn"));
    assert.equal(turns.length, 1);
    assert.equal(JSON.parse(turns[0].body).sale_text, "Em chào anh, anh đang quan tâm căn nào?");
    assert.equal(JSON.parse(turns[0].body).expected_turn_no, 1);
  } finally { ui.close(); }
});

test("failed end stays in the live stage and retries the same session", async () => {
  const ui = setup({ failEnd: 1 });
  try {
    await ui.click("Gọi thường"); await ui.click("Kết thúc");
    assert.doesNotMatch(ui.text(), /Phiên luyện tập hoàn tất/);
    assert.deepEqual(ui.navigations, []);
    await ui.click("Kết thúc");
    assert.equal(ui.calls.filter((call) => call.path === "/api/practice-chat/101/end").length, 2);
    assert.deepEqual(ui.navigations, ["/trainee/bao-cao?session=101"]);
  } finally { ui.close(); }
});

test("missing microphone cannot create a session or fabricate a customer reply", async () => {
  const ui = setup({ micAvailable: false });
  try { await ui.click("Gọi thường"); assert.equal(ui.calls.length, 0); assert.match(ui.text(), /Cho phép dùng micro/); }
  finally { ui.close(); }
});

test("hang-up during recording saves the last turn before ending and does not play a new reply", async () => {
  const ui = setup();
  try {
    await ui.click("Gọi thường");
    ui.speech.at(-1).onend(); await ui.settle();
    ui.button("Giữ để nói").props.onPointerDown({ currentTarget: { setPointerCapture() {} }, pointerId: 1 }); ui.render(); ui.tick();
    await ui.click("Kết thúc");
    assert.deepEqual(ui.calls.map((call) => call.path), ["/api/practice-chat/start", "/api/voice/transcribe", "/api/practice-chat/101/turn", "/api/practice-chat/101/turns/2/audio", "/api/practice-chat/101/end"]);
    assert.ok(ui.calls.find((call) => call.path.endsWith("/audio")).body.get("audio") instanceof Blob, "turn audio is uploaded for lead review");
    assert.equal(ui.speech.length, 1);
    assert.deepEqual(ui.navigations, ["/trainee/bao-cao?session=101"]);
  } finally { ui.close(); }
});

test("recording is not cut at 12 seconds; only the 60-second limit ends it and sends the real turn", async () => {
  const ui = setup();
  try {
    await ui.click("Gọi thường"); ui.speech.at(-1).onend(); await ui.settle();
    ui.button("Giữ để nói").props.onPointerDown({ currentTarget: { setPointerCapture() {} }, pointerId: 1 }); ui.render();
    ui.tick(200); await ui.settle();
    assert.equal(ui.calls.filter((call) => call.path.endsWith("/turn")).length, 0);
    assert.match(ui.text(), /Bạn đang nói/);
    ui.tick(400); await ui.settle();
    assert.equal(ui.calls.filter((call) => call.path.endsWith("/turn")).length, 1);
    assert.doesNotMatch(ui.text(), /khách chen ngang|Bị chen ngang/);
    assert.match(ui.speech.at(-1).text, /tài liệu ghi giảm 20%/);
  } finally { ui.close(); }
});

test("English-only browser voices cannot read Vietnamese through a default voice", async () => {
  const ui = setup({ voices: [{ lang: "en-US" }] });
  try {
    await ui.click("Gọi thường");
    assert.equal(ui.speech.length, 0);
    assert.equal(ui.calls.filter((call) => call.path === "/api/voice/tts").length, 1);
    assert.match(ui.text(), /Chưa phát được giọng Việt/);
  } finally { ui.close(); }
});

test("TTS uses the selected persona's address instead of the removed voice presets", async () => {
  for (const [personaXungHo, expected] of [["anh – em", "anh"], ["chị – em", "chị"], ["bà – cháu", "chị"]]) {
    const ui = setup({ voices: [], personaXungHo });
    try {
      await ui.click("Gọi thường");
      const tts = ui.calls.find((call) => call.path === "/api/voice/tts");
      assert.ok(tts);
      assert.equal(JSON.parse(tts.body).xung_ho, expected);
    } finally { ui.close(); }
  }
});

test("DH_live receives the real greeting and reply, selects female avatar, interrupts and stops on hang-up", async () => {
  const ui = setup({ avatarReady: true, personaXungHo: "chị – em" });
  try {
    await ui.click("Gọi thường");
    assert.deepEqual(ui.avatarCalls.find(call => call[0] === "start"), ["start", 101, true]);
    assert.equal(ui.speech.length, 0);
    assert.equal(ui.avatarCalls.filter(call => call[0] === "speak").length, 1);
    assert.equal(JSON.parse(ui.calls.find(call => call.path === "/api/voice/tts").body).xung_ho, "chị");
    assert.match(ui.text(), /Khách đang nói/);
    const interrupts = ui.avatarCalls.filter(call => call[0] === "interrupt").length;
    await ui.say();
    assert.ok(ui.avatarCalls.filter(call => call[0] === "interrupt").length > interrupts);
    assert.equal(ui.avatarCalls.filter(call => call[0] === "speak").length, 2);
    assert.equal(ui.speech.length, 0);
    await ui.click("Kết thúc");
    assert.ok(ui.avatarCalls.some(call => call[0] === "stop"));
    assert.deepEqual(ui.navigations, ["/trainee/bao-cao?session=101"]);
  } finally { ui.close(); }
});


test("an assigned call sends the chosen assignment instead of silently choosing a scenario", async () => {
  const ui = setup({ assignmentId: "task-1", initialTraining: "assignment:task-1", scenarioIds: ["scenario-1", "scenario-2"] });
  await ui.click("Gọi thường");
  const body = JSON.parse(ui.calls.find(c => c.path === "/api/practice-chat/start").body);
  assert.equal(body.assignment_id, "task-1");
  assert.equal(body.scenario_id, undefined);
  ui.close();
});

test("a saved call with scoring failure still navigates to the report", async () => {
  const ui = setup({ failScore: 1 });
  await ui.click("Gọi thường");
  await ui.say();
  await ui.click("Kết thúc");
  assert.deepEqual(ui.navigations, ["/trainee/bao-cao?session=101"]);
  assert.equal(ui.calls.filter(c => c.path === "/api/practice-chat/101/end").length, 1);
  ui.close();
});

test("female customer keeps her current avatar and has no male expression controls", async () => {
  const ui = setup({ avatarReady: true, personaXungHo: "chị – em" });
  try {
    await ui.click("Gọi thường");
    assert.doesNotMatch(ui.text(), /Xem thử biểu cảm/);
    assert.deepEqual(ui.avatarCalls.find(call => call[0] === "start"), ["start", 101, true]);
  } finally { ui.close(); }
});

test("customer expression follows the AI reply before speech; apology can calm him, old API defaults neutral", async () => {
  const ui = setup({ avatarReady: true, transcriptTexts: ["Cam kết lãi chắc chắn.", "Phí tính tuỳ điều kiện.",
    "Căn này đáp ứng nhu cầu của anh.", "Anh ngu quá.", "Em xin lỗi anh.", "Giá thế nào?"],
    turnExpressions: ["skeptical", "confused", "interested", "angry", "neutral"] });
  try {
    await ui.click("Gọi thường"); await ui.finishAvatarSpeech();
    for (const expression of ["skeptical", "confused", "interested", "angry", "neutral", "neutral"]) {
      const offset = ui.avatarCalls.length;
      await ui.say();
      const calls = ui.avatarCalls.slice(offset);
      assert.deepEqual(calls.find(call => call[0] === "expression"), ["expression", expression]);
      assert.ok(calls.findIndex(call => call[0] === "expression") < calls.findIndex(call => call[0] === "speak"));
      assert.doesNotMatch(ui.text(), /Xem thử biểu cảm|Bình thường|Tức giận/);
      await ui.finishAvatarSpeech();
    }
    assert.equal(ui.avatarCalls.filter(call => call[0] === "start").length, 1);
    await ui.click("Kết thúc");
    assert.deepEqual(ui.navigations, ["/trainee/bao-cao?session=101"]);
    assert.ok(ui.avatarCalls.some(call => call[0] === "stop"));
    assert.doesNotMatch(ui.text(), /Xem thử biểu cảm|Bình thường|Tức giận/);
  } finally { ui.close(); }
});

test("automatic expression leaves the female avatar alone", async () => {
  const ui = setup({ avatarReady: true, personaXungHo: "chị", turnExpressions: ["angry"] });
  try {
    await ui.click("Gọi thường"); await ui.finishAvatarSpeech(); await ui.say();
    assert.equal(ui.avatarCalls.some(call => call[0] === "expression"), false);
    assert.equal(ui.avatarCalls.filter(call => call[0] === "speak").length, 2);
  } finally { ui.close(); }
});


test("browser speech transcript appears at onstart, never while queued or after a cancelled generation", async () => {
  const ui = setup({ speechStarts: false });
  try {
    await ui.click("Gọi thường");
    const greeting = ui.speech.at(-1);
    assert.doesNotMatch(ui.text(), /Chào em, chị muốn tìm hiểu dự án/);
    ui.tick(10); greeting.onstart(); await ui.settle();
    assert.match(ui.text(), /Chào em, chị muốn tìm hiểu dự án/);
    const customerRows = () => ui.nodes().filter(node => node.type === "button" && node.props.title === "Nghe lại câu này").length;
    const before = customerRows(); greeting.onstart(); await ui.settle();
    assert.equal(customerRows(), before);
    await ui.say();
    const reply = ui.speech.at(-1);
    assert.doesNotMatch(ui.text(), /Tôi thấy tài liệu ghi giảm 20%/);
    reply.onstart(); await ui.settle();
    assert.match(ui.text(), /Tôi thấy tài liệu ghi giảm 20%/);
  } finally { ui.close(); }
  const cancelled = setup({ speechStarts: false });
  try {
    await cancelled.click("Gọi thường");
    const late = cancelled.speech.at(-1);
    await cancelled.click("Kết thúc");
    late.onstart(); await cancelled.settle();
    assert.doesNotMatch(cancelled.text(), /Chào em, chị muốn tìm hiểu dự án/);
  } finally { cancelled.close(); }
});

test("avatar transcript waits for started, including TTS download, and replay never duplicates it", async () => {
  let resolveTTS;
  const ui = setup({ avatarReady: true, avatarStarts: false,
    ttsReply: () => new Promise(resolve => { resolveTTS = resolve; }) });
  try {
    await ui.click("Gọi thường");
    assert.doesNotMatch(ui.text(), /Chào em, chị muốn tìm hiểu dự án/);
    resolveTTS(new Response("RIFFfake")); await ui.settle();
    assert.doesNotMatch(ui.text(), /Chào em, chị muốn tìm hiểu dự án/);
    await ui.startAvatarSpeech();
    assert.match(ui.text(), /Chào em, chị muốn tìm hiểu dự án/);
    const rows = () => ui.nodes().filter(node => node.type === "button" && node.props.title === "Nghe lại câu này");
    const before = rows().length;
    rows()[0].props.onClick(); await ui.settle(); await ui.startAvatarSpeech();
    assert.equal(rows().length, before);
  } finally { ui.close(); }
});

test("audio fallback transcript waits for playing even when play promise has resolved", async () => {
  const ui = setup({ voices: [], audioStarts: false, ttsReply: () => new Response("RIFFfake") });
  try {
    await ui.click("Gọi thường");
    assert.equal(ui.audios.length, 2); // Silent autoplay unlock, then the actual TTS.
    assert.doesNotMatch(ui.text(), /Chào em, chị muốn tìm hiểu dự án/);
    ui.audios.at(-1).onplaying(); await ui.settle();
    assert.match(ui.text(), /Chào em, chị muốn tìm hiểu dự án/);
  } finally { ui.close(); }
});

test("failed speech has a retry without exposing an unspoken customer line", async () => {
  const ui = setup({ speechStarts: false });
  try {
    await ui.click("Gọi thường");
    ui.speech.at(-1).onerror(); await ui.settle();
    assert.doesNotMatch(ui.text(), /Chào em, chị muốn tìm hiểu dự án/);
    await ui.click("Nghe lại lời khách");
    assert.doesNotMatch(ui.text(), /Chào em, chị muốn tìm hiểu dự án/);
    ui.speech.at(-1).onstart(); await ui.settle();
    assert.match(ui.text(), /Chào em, chị muốn tìm hiểu dự án/);
    assert.equal(ui.nodes().filter(node => node.type === "button" && node.props.title === "Nghe lại câu này").length, 1);
  } finally { ui.close(); }
});

test("unfinished vision and its persistence cannot delay ASR, customer response or TTS", async () => {
  let resolveVision;
  const ui = setup({ avatarReady: true,
    visionFinish: () => new Promise(resolve => { resolveVision = resolve; }) });
  try {
    await ui.camera(true); await ui.click("Gọi video");
    await ui.finishAvatarSpeech(); await ui.say();
    assert.ok(ui.calls.some(call => call.path === "/api/voice/transcribe"));
    assert.ok(ui.calls.some(call => call.path.endsWith("/turn")));
    assert.equal(ui.avatarCalls.filter(call => call[0] === "speak").length, 2);
    assert.equal(ui.calls.filter(call => call.path === "/api/voice/vision").length, 0);
    resolveVision({ duration_ms: 1000, frames: [], reason: null }); await ui.settle();
    const ttsIndex = ui.calls.findLastIndex(call => call.path === "/api/voice/tts");
    assert.ok(ttsIndex < ui.calls.findIndex(call => call.path === "/api/voice/vision"));
    assert.ok(ttsIndex < ui.calls.findIndex(call => call.path.endsWith("/turns/2/audio")));
  } finally { ui.close(); }
});


test("a failed hang-up never reveals its unspoken reply live or duplicates it after resuming", async () => {
  const ui = setup({ failEnd: 1 });
  try {
    await ui.click("Gọi thường"); ui.speech.at(-1).onend(); await ui.settle();
    ui.button("Giữ để nói").props.onPointerDown({ currentTarget: { setPointerCapture() {} }, pointerId: 1 });
    ui.render(); ui.tick(); await ui.click("Kết thúc");
    assert.doesNotMatch(ui.text(), /Tôi thấy tài liệu ghi giảm 20%/);
    assert.deepEqual(ui.navigations, []);
    await ui.say();
    assert.match(ui.text(), /Tôi thấy tài liệu ghi giảm 20%/);
    await ui.click("Kết thúc");
    assert.deepEqual(ui.navigations, ["/trainee/bao-cao?session=101"]);
    assert.equal((ui.text().match(/Tôi thấy tài liệu ghi giảm 20%/g) ?? []).length, 1);
  } finally { ui.close(); }
});

test("no pre-call briefing document before the call; guided calls can still pin a pocket during the live call", async () => {
  const guided = setup({ assignmentId: "task-1", initialTraining: "assignment:task-1", scenarioIds: ["scenario-1"], saleFirst: true });
  try {
    await guided.settle();
    // Tài liệu hỗ trợ trước cuộc gọi đã bị xóa khỏi màn hình thiết lập, kể cả khi đã có tài liệu.
    assert.ok(!guided.nodes().some(n => n.type === "pre-call-briefing"));
    guided.setBriefingStatus("available"); await guided.settle();
    assert.ok(!guided.nodes().some(n => n.type === "pre-call-briefing"));
    await guided.click("Gọi thường");
    const start = JSON.parse(guided.calls.find(c => c.path.endsWith("/start")).body);
    assert.match(start.session_date, /^\d{4}-\d{2}-\d{2}$/);
    const pocket = () => guided.nodes().find(n => n.type === "pre-call-briefing" && n.props.variant === "pocket");
    assert.equal(pocket(), undefined, "the reference drawer starts closed so video stays prominent");
    await guided.click("Tờ phao");
    assert.deepEqual(JSON.parse(JSON.stringify(pocket().props.target)), { assignment_id: "task-1", project_id: "P1", persona_id: "persona-1",
      session_date: start.session_date });
    await guided.click("Tờ phao");
    assert.equal(pocket(), undefined);
    await guided.click("Tờ phao");
    pocket().props.onClose(); await guided.settle();
    assert.equal(pocket(), undefined);
  } finally { guided.close(); }

  const solo = setup({ initialPracticeMode: "solo", saleFirst: true });
  try {
    await solo.settle();
    solo.setBriefingStatus("available"); await solo.settle();
    assert.ok(!solo.nodes().some(n => n.type === "pre-call-briefing"));
    await solo.click("Gọi thường");
    assert.ok(!solo.nodes().some(n => n.type === "pre-call-briefing"));
    assert.ok(!solo.nodes().some(n => n.type === "button" && n.props["aria-label"] === "Tờ phao"));
  } finally { solo.close(); }

  // Trưởng nhóm tắt tài liệu hỗ trợ: phiên có trợ giúp cũng không có ngăn ghim hay nút tờ phao
  const off = setup({ saleFirst: true });
  try {
    await off.settle();
    off.setBriefingStatus("disabled"); await off.settle();
    await off.click("Gọi thường");
    assert.ok(!off.nodes().some(n => n.type === "pre-call-briefing"));
    assert.ok(!off.nodes().some(n => n.type === "button" && n.props["aria-label"] === "Tờ phao"));
    assert.ok(!off.nodes().some(n => typeof n.props?.className === "string" && n.props.className.includes("call-pocket-open")));
  } finally { off.close(); }
});

test("ElevenLabs voice is preferred over the browser voice and follows each turn's emotion; failures fall back to the browser", async () => {
  const elevenlabs = { state: "san_sang", label: "Sẵn sàng", tts_provider: "elevenlabs" };
  const ui = setup({ voiceState: elevenlabs, turnExpressions: ["angry"], ttsReply: () => new Response("RIFFfake") });
  try {
    await ui.click("Gọi thường");
    const tts = () => ui.calls.filter((call) => call.path === "/api/voice/tts").map((call) => JSON.parse(call.body));
    assert.equal(ui.speech.length, 0);  // trình duyệt có giọng Việt nhưng giọng ElevenLabs được ưu tiên
    assert.deepEqual(tts().map((b) => [b.text, b.expression]), [["Chào em, chị muốn tìm hiểu dự án.", "neutral"]]);
    ui.audios.at(-1).onended(); await ui.settle();
    await ui.say();
    assert.deepEqual(tts().at(-1).expression, "angry");
    assert.equal(tts().at(-1).text, "Tôi thấy tài liệu ghi giảm 20% mà sao em nói 10%?");
    // Nghe lại đúng câu đó vẫn đọc bằng sắc thái của câu (lấy từ cache phía trình duyệt, không gọi lại)
    const before = tts().length;
    ui.nodes().filter((n) => n.type === "button" && n.props.title === "Nghe lại câu này").at(-1).props.onClick();
    await ui.settle();
    assert.equal(tts().length, before);
  } finally { ui.close(); }

  const down = setup({ voiceState: elevenlabs, ttsReply: () => Response.json({ error: "quota" }, { status: 503 }) });
  try {
    await down.click("Gọi thường");
    assert.equal(down.calls.filter((call) => call.path === "/api/voice/tts").length, 1);
    assert.equal(down.speech.length, 1);  // vẫn nghe được khách bằng giọng Việt của trình duyệt
    assert.doesNotMatch(down.text(), /Chưa phát được giọng Việt/);
  } finally { down.close(); }
});
