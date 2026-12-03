// Web Client (Khối 1): camera + mic realtime → mỗi lượt gửi audio + client metrics lên POST /api/sessions/{id}/turns.
import { MicMonitor, TurnRecorder } from "./audio.js";
import { now } from "./clock.js";
import { OfflineQueue } from "./offline.js";
import { loadVoices, speakCustomerLine, vietnameseVoice } from "./persona.js";

const MAX_TURN_MS = 120_000;
const QUEUE_FLUSH_INTERVAL_MS = 15_000;

const $ = (id) => document.getElementById(id);
const el = {
  status: $("sysStatus"),
  video: $("video"),
  overlay: $("overlay"),
  placeholder: $("placeholder"),
  calibDot: $("calibDot"),
  recBadge: $("recBadge"),
  recTime: $("recTime"),
  chipFace: $("chipFace"),
  chipEye: $("chipEye"),
  chipLight: $("chipLight"),
  chipCalib: $("chipCalib"),
  chipFps: $("chipFps"),
  mEyeRatio: $("mEyeRatio"),
  mEyeRatioLabel: $("mEyeRatioLabel"),
  mHead: $("mHead"),
  mBlink: $("mBlink"),
  mLatency: $("mLatency"),
  mSpeaking: $("mSpeaking"),
  micBar: $("micBar"),
  sessionId: $("sessionId"),
  btnStart: $("btnStart"),
  btnCalibrate: $("btnCalibrate"),
  customerPreset: $("customerPreset"),
  customerText: $("customerText"),
  btnSpeak: $("btnSpeak"),
  btnEnd: $("btnEnd"),
  turnIndex: $("turnIndex"),
  voiceNote: $("voiceNote"),
  queueCount: $("queueCount"),
  notice: $("notice"),
  resTitle: $("resTitle"),
  resultEmpty: $("resultEmpty"),
  resultBody: $("resultBody"),
  resLatency: $("resLatency"),
  resSpeech: $("resSpeech"),
  resPauses: $("resPauses"),
  resFillers: $("resFillers"),
  resEye: $("resEye"),
  resDegraded: $("resDegraded"),
  resDiagnostics: $("resDiagnostics"),
  resTranscriptLabel: $("resTranscriptLabel"),
  resSaleText: $("resSaleText"),
  resRaw: $("resRaw"),
  history: $("history"),
  historyBody: $("historyBody"),
};

const state = {
  phase: "off", // off → starting → idle ⇄ customer → recording → uploading → idle
  stream: null,
  mic: null,
  recorder: null,
  vision: null,
  visionUnavailable: null, // lý do không có vision, gửi lên server trong vision.reason
  turnIndex: 0,
  customerLine: "",
  customerStart: null,
  customerEnd: null,
  recordStart: null,
  liveLatency: null,
  flushing: false,
};
const queue = new OfflineQueue();

const pct = (x) => `${Math.round(x * 100)}%`;
const secs = (ms, digits = 1) => `${(ms / 1000).toFixed(digits)}s`;

function setStatus(text) {
  el.status.textContent = text;
}

function showNotice(text, isError = false) {
  el.notice.textContent = text;
  el.notice.classList.toggle("error", isError);
  el.notice.hidden = false;
}

function setChip(chip, text, tone) {
  chip.textContent = text;
  chip.className = `chip${tone ? ` ${tone}` : ""}`;
}

function setPhase(phase) {
  state.phase = phase;
  el.btnStart.disabled = phase !== "off";
  el.btnCalibrate.disabled = !(phase === "idle" && state.vision);
  el.btnSpeak.disabled = phase !== "idle";
  el.btnEnd.disabled = phase !== "recording";
  el.recBadge.hidden = phase !== "recording";
  el.mEyeRatioLabel.textContent = phase === "recording" ? "Nhìn vào khách (lượt này)" : "Nhìn vào khách (10s gần nhất)";
}

// ---------- Khởi động thiết bị ----------

async function startDevices() {
  setPhase("starting");
  setStatus("Đang xin quyền camera & mic…");
  const audio = { echoCancellation: true, noiseSuppression: true, autoGainControl: true };
  try {
    state.stream = await navigator.mediaDevices.getUserMedia({
      audio,
      video: { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: "user" },
    });
  } catch (err) {
    if (err.name === "NotAllowedError") {
      setStatus("Trình duyệt đang chặn camera/mic. Bấm biểu tượng ổ khoá cạnh thanh địa chỉ để cho phép, rồi tải lại trang.");
      setPhase("off");
      return;
    }
    // Không có camera hoặc camera đang bị app khác dùng → vẫn chạy được với mic, vision bị skip.
    try {
      state.stream = await navigator.mediaDevices.getUserMedia({ audio });
      state.visionUnavailable = "no_camera";
    } catch (micErr) {
      setStatus(`Không mở được mic: ${micErr.message}`);
      setPhase("off");
      return;
    }
  }

  state.mic = new MicMonitor(state.stream);
  await state.mic.ctx.resume();
  state.recorder = new TurnRecorder(state.stream);
  requestAnimationFrame(uiLoop);

  if (state.stream.getVideoTracks().length) {
    el.video.srcObject = state.stream;
    await el.video.play();
    el.placeholder.hidden = true;
    setStatus("Đang tải model MediaPipe Face Landmarker…");
    try {
      // Import động: CDN lỗi thì app vẫn chạy phần audio thay vì chết cả trang.
      const { VisionTracker } = await import("./vision.js");
      state.vision = new VisionTracker(el.video, el.overlay, renderVision);
      await state.vision.init();
      state.vision.start();
    } catch (err) {
      console.error("Không tải được MediaPipe:", err);
      state.vision = null;
      state.visionUnavailable = "model_load_failed";
    }
  } else {
    el.placeholder.textContent = "Không có camera — chỉ đo âm thanh";
  }

  setPhase("idle");
  setStatus(
    state.vision
      ? "Sẵn sàng. Nên bấm “Hiệu chỉnh ánh mắt” trước lượt đầu tiên."
      : `Sẵn sàng, không có phân tích hình (${state.visionUnavailable}).`,
  );
  flushQueue();
}

async function calibrate() {
  setPhase("calibrating");
  el.calibDot.hidden = false;
  try {
    await state.vision.calibrate(3000);
    showNotice("Đã hiệu chỉnh: tư thế vừa rồi được tính là “nhìn vào khách”.");
  } catch (err) {
    showNotice(err.message, true);
  } finally {
    el.calibDot.hidden = true;
    setPhase("idle");
  }
}

// ---------- Hiển thị realtime ----------

function renderVision(s) {
  setChip(el.chipFace, s.face ? "Khuôn mặt: có" : "Khuôn mặt: không thấy", s.face ? "ok" : "bad");
  if (s.eyeContact === null) setChip(el.chipEye, "Ánh mắt: –", "");
  else setChip(el.chipEye, s.eyeContact ? "Ánh mắt: nhìn khách" : "Ánh mắt: nhìn đi chỗ khác", s.eyeContact ? "ok" : "warn");
  if (s.luma !== null) setChip(el.chipLight, s.dark ? "Ánh sáng: quá tối" : "Ánh sáng: ổn", s.dark ? "bad" : "ok");
  setChip(el.chipCalib, s.calibrating ? "Đang hiệu chỉnh…" : s.calibrated ? "Đã hiệu chỉnh" : "Chưa hiệu chỉnh", s.calibrated ? "ok" : "warn");
  setChip(el.chipFps, `${s.fps} fps`, "muted");

  const ratio = state.phase === "recording" ? s.turnEyeRatio : s.rollingEyeRatio;
  el.mEyeRatio.textContent = ratio === null ? "–" : pct(ratio);
  el.mHead.textContent = s.dYaw === null ? "–" : `ngang ${s.dYaw.toFixed(0)}° · dọc ${s.dPitch.toFixed(0)}°`;
  el.mBlink.textContent = String(s.blinksLastMinute);
}

function uiLoop() {
  const { dbfs, speaking, onset } = state.mic.poll();
  el.micBar.style.width = `${Math.max(0, Math.min(100, ((dbfs + 60) / 60) * 100))}%`;
  el.mSpeaking.textContent = speaking ? "đang nói" : "im lặng";
  el.mSpeaking.classList.toggle("on", speaking);

  if (state.phase === "recording") {
    const elapsed = now() - state.recordStart;
    el.recTime.textContent = secs(elapsed);
    if (onset !== null && state.liveLatency === null) {
      state.liveLatency = onset - state.customerEnd;
      el.mLatency.textContent = secs(state.liveLatency, 2);
    }
    if (elapsed > MAX_TURN_MS) endTurn();
  }
  requestAnimationFrame(uiLoop);
}

// ---------- Một lượt hội thoại ----------

async function customerSpeaks() {
  const text = el.customerText.value.trim();
  if (!text) {
    showNotice("Nhập câu khách nói trước đã.", true);
    return;
  }
  el.notice.hidden = true;
  setPhase("customer");
  state.liveLatency = null;
  el.mLatency.textContent = "…";

  const { tStart, tEnd, spoken } = await speakCustomerLine(text);
  state.customerLine = text;
  state.customerStart = tStart;
  state.customerEnd = tEnd;
  if (!spoken) showNotice("Trình duyệt không đọc được câu này; mốc “khách dứt câu” lấy theo thời gian ước lượng.");

  // Ghi âm bắt đầu ngay khi khách dứt câu, nên file audio không lẫn giọng persona.
  state.recordStart = await state.recorder.start();
  state.vision?.beginTurn(state.recordStart);
  if (state.mic.speaking) {
    // Mic đã có tiếng từ trước khi khách dứt câu → không có "thời điểm bắt đầu nói" để đo.
    state.liveLatency = 0;
    el.mLatency.textContent = "nói chen";
  }
  setPhase("recording");
}

async function endTurn() {
  if (state.phase !== "recording") return;
  setPhase("uploading");
  const tEnd = now();
  const blob = await state.recorder.stop();
  const vision = state.vision
    ? state.vision.endTurn(tEnd)
    : { status: "skipped", reason: state.visionUnavailable ?? "vision_unavailable" };

  const sessionId = el.sessionId.value.trim();
  const turnIndex = state.turnIndex++;
  el.turnIndex.textContent = String(state.turnIndex);
  const audioSettings = state.stream.getAudioTracks()[0]?.getSettings() ?? {};
  const item = {
    blob,
    filename: `turn-${turnIndex}${state.recorder.extension}`,
    customerText: state.customerLine,
    metrics: {
      session_id: sessionId,
      turn_index: turnIndex,
      idempotency_key: `${sessionId}-t${turnIndex}`,
      clock: { t_customer_start: state.customerStart, t_customer_end: state.customerEnd, t_record_start: state.recordStart },
      audio: { mime: blob.type, duration_ms: Math.round(tEnd - state.recordStart), sample_rate: audioSettings.sampleRate },
      vision,
      client_flags: { echo_cancellation: audioSettings.echoCancellation ?? false, offline_replayed: false, retry_count: 0 },
    },
  };

  try {
    renderResult(await uploadTurn(item));
  } catch (err) {
    if (err.retryable) {
      await queue.add(item);
      showNotice(`Chưa gửi được (${err.message}). Đã lưu offline, sẽ tự gửi lại khi có mạng.`);
    } else {
      showNotice(err.message, true);
    }
  }
  await refreshQueueCount();
  setPhase("idle");
}

async function uploadTurn(item) {
  const form = new FormData();
  form.append("audio", item.blob, item.filename);
  form.append("metrics", JSON.stringify(item.metrics));
  if (item.customerText) form.append("customer_text", item.customerText);

  let response;
  try {
    response = await fetch(`/api/sessions/${encodeURIComponent(item.metrics.session_id)}/turns`, {
      method: "POST",
      body: form,
    });
  } catch (err) {
    throw Object.assign(new Error(`mất kết nối: ${err.message}`), { retryable: true });
  }
  if (!response.ok) {
    const body = await response.text();
    throw Object.assign(new Error(`HTTP ${response.status}: ${body.slice(0, 300)}`), { retryable: response.status >= 500 });
  }
  return response.json();
}

// ---------- Hàng đợi offline ----------

async function refreshQueueCount() {
  el.queueCount.textContent = String(await queue.count());
}

async function flushQueue() {
  if (state.flushing || !navigator.onLine) return;
  state.flushing = true;
  try {
    for (const item of await queue.due(now())) {
      item.retryCount += 1;
      item.metrics.client_flags = { ...item.metrics.client_flags, offline_replayed: true, retry_count: item.retryCount };
      try {
        renderResult(await uploadTurn(item));
        await queue.remove(item.id);
      } catch (err) {
        if (err.retryable) {
          await queue.reschedule(item, now());
        } else {
          await queue.remove(item.id);
          showNotice(`Bỏ lượt ${item.metrics.turn_index} trong hàng đợi: ${err.message}`, true);
        }
      }
    }
  } finally {
    state.flushing = false;
    await refreshQueueCount();
  }
}

// ---------- Kết quả từ server ----------

function renderResult(response) {
  const f = response.fused;
  const t = f.timing;
  el.resultEmpty.hidden = true;
  el.resultBody.hidden = false;
  el.resTitle.textContent = `Kết quả lượt #${f.turn_index}${response.replayed ? " (gửi lại)" : ""}`;
  el.resLatency.textContent = t?.latency_ms != null ? secs(t.latency_ms, 2) : "–";
  el.resSpeech.textContent = t ? secs(t.speech_ms) : "–";
  el.resPauses.textContent = t
    ? t.pauses.length
      ? `${t.pauses.length} (dài nhất ${secs(Math.max(...t.pauses.map((p) => p.dur_ms)))})`
      : "0"
    : "–";
  el.resFillers.textContent = f.text_metrics ? String(f.text_metrics.filler_count) : "–";
  el.resEye.textContent = f.vision?.eye_contact_ratio != null ? pct(f.vision.eye_contact_ratio) : "–";

  el.resDegraded.replaceChildren(
    ...(f.degraded_modes.length ? f.degraded_modes : ["đủ cả 3 luồng"]).map((mode) => {
      const pill = document.createElement("span");
      pill.className = f.degraded_modes.length ? "pill" : "pill ok";
      pill.textContent = mode;
      return pill;
    }),
  );
  el.resDiagnostics.replaceChildren(
    ...f.diagnostics.map((d) => {
      const li = document.createElement("li");
      li.textContent = d;
      return li;
    }),
  );
  el.resTranscriptLabel.textContent = `Transcript (${f.asr_provider ?? "không có"}):`;
  el.resSaleText.textContent = f.sale_text ?? "—";
  el.resRaw.textContent = JSON.stringify(response, null, 2);

  const row = document.createElement("tr");
  for (const cell of [
    `#${f.turn_index}`,
    t?.latency_ms != null ? secs(t.latency_ms, 2) : "–",
    f.vision?.eye_contact_ratio != null ? pct(f.vision.eye_contact_ratio) : "–",
    t ? String(t.pauses.length) : "–",
    f.degraded_modes.join(", ") || "–",
  ]) {
    const td = document.createElement("td");
    td.textContent = cell;
    row.append(td);
  }
  el.historyBody.prepend(row);
  el.history.hidden = false;
}

// ---------- Gắn sự kiện ----------

el.sessionId.value = `ses_${Date.now().toString(36)}`;
el.customerText.value = el.customerPreset.value;
el.customerPreset.addEventListener("change", () => {
  el.customerText.value = el.customerPreset.value;
});
el.btnStart.addEventListener("click", startDevices);
el.btnCalibrate.addEventListener("click", calibrate);
el.btnSpeak.addEventListener("click", customerSpeaks);
el.btnEnd.addEventListener("click", endTurn);
document.addEventListener("keydown", (e) => {
  if (e.code !== "Space" || state.phase !== "recording") return;
  if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName)) return;
  e.preventDefault();
  endTurn();
});
window.addEventListener("online", flushQueue);
setInterval(flushQueue, QUEUE_FLUSH_INTERVAL_MS);

if (!window.isSecureContext) {
  setStatus("Camera/mic chỉ chạy trên https hoặc localhost. Hãy mở bằng http://127.0.0.1:8000/live/");
  el.btnStart.disabled = true;
}
refreshQueueCount();
loadVoices().then(() => {
  el.voiceNote.textContent = vietnameseVoice()
    ? `Giọng khách: ${vietnameseVoice().name}`
    : "Máy chưa có giọng đọc tiếng Việt, trình duyệt sẽ dùng giọng mặc định (Windows: Settings → Time & Language → Speech → thêm Tiếng Việt).";
});
