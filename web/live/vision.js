// Xử lý camera ngay trên trình duyệt bằng MediaPipe Face Landmarker: ánh mắt, tư thế đầu, chớp mắt.
// Không gửi hình ảnh đi đâu; chỉ số tổng hợp của từng lượt đi lên server trong metrics.vision.
import {
  DrawingUtils,
  FaceLandmarker,
  FilesetResolver,
} from "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@1.0.1/vision_bundle.mjs";

import { now } from "./clock.js";

export const VISION_MODEL = "mediapipe-face-landmarker@1.0.1";
const WASM_BASE = "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@1.0.1/wasm";
const MODEL_URL =
  "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task";

const TARGET_FPS = 15;
// Độ lệch tối đa so với tư thế lúc hiệu chỉnh (đang nhìn màn hình) để vẫn tính là "nhìn vào khách".
const TOLERANCE = { yawDeg: 15, pitchDeg: 12, gaze: 0.35 };
const BLINK_ON = 0.5;
const BLINK_OFF = 0.3;
const MIN_GAZE_AWAY_MS = 500;
const DARK_LUMA = 50;
const ROLLING_WINDOW_MS = 10_000;
const MAX_FRAME_GAP_MS = 250; // tab bị ẩn/treo thì không cộng khoảng trống đó vào thời lượng
const LM = { noseTip: 1, faceLeft: 234, faceRight: 454, forehead: 10, chin: 152 };
const NEUTRAL_BASELINE = { yaw: 0, pitch: 0, gazeV: 0, gazeH: 0, noseX: 0, noseY: 0 };

const avg = (a, b) => ((a ?? 0) + (b ?? 0)) / 2;
const mean = (xs) => xs.reduce((sum, x) => sum + x, 0) / xs.length;
const toDeg = (rad) => (rad * 180) / Math.PI;
const round = (x, digits = 3) => Number(x.toFixed(digits));

function median(xs) {
  const sorted = [...xs].sort((a, b) => a - b);
  const mid = sorted.length >> 1;
  return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
}

function headPoseDeg(matrix) {
  if (!matrix) return { yaw: 0, pitch: 0 };
  // Ma trận 4x4 column-major (cùng quy ước với three.js Matrix4.fromArray): R[row][col] = data[col * 4 + row]
  const r = (row, col) => matrix.data[col * 4 + row];
  return {
    yaw: toDeg(Math.atan2(-r(2, 0), Math.hypot(r(2, 1), r(2, 2)))),
    pitch: toDeg(Math.atan2(r(2, 1), r(2, 2))),
  };
}

function extractFeatures(result) {
  const landmarks = result.faceLandmarks?.[0];
  if (!landmarks) return null;
  const bs = Object.fromEntries((result.faceBlendshapes?.[0]?.categories ?? []).map((c) => [c.categoryName, c.score]));
  const nose = landmarks[LM.noseTip];
  const left = landmarks[LM.faceLeft];
  const right = landmarks[LM.faceRight];
  const top = landmarks[LM.forehead];
  const chin = landmarks[LM.chin];
  return {
    landmarks,
    ...headPoseDeg(result.facialTransformationMatrixes?.[0]),
    // > 0: mắt nhìn xuống
    gazeV: avg(bs.eyeLookDownLeft, bs.eyeLookDownRight) - avg(bs.eyeLookUpLeft, bs.eyeLookUpRight),
    // > 0: mắt liếc sang trái của người dùng (tên blendshape theo quy ước ARKit)
    gazeH: avg(bs.eyeLookOutLeft, bs.eyeLookInRight) - avg(bs.eyeLookInLeft, bs.eyeLookOutRight),
    blink: avg(bs.eyeBlinkLeft, bs.eyeBlinkRight),
    // Vị trí đầu mũi trong khung mặt, toạ độ ảnh gốc chưa lật gương (x sang phải ảnh, y hướng xuống)
    noseX: (nose.x - (left.x + right.x) / 2) / (Math.abs(right.x - left.x) || 1e-6),
    noseY: (nose.y - (top.y + chin.y) / 2) / (Math.abs(chin.y - top.y) || 1e-6),
  };
}

function compare(f, base) {
  const dYaw = f.yaw - base.yaw;
  const dPitch = f.pitch - base.pitch;
  const dGazeV = f.gazeV - base.gazeV;
  const dGazeH = f.gazeH - base.gazeH;
  return {
    dYaw,
    dPitch,
    eyeContact:
      Math.abs(dYaw) <= TOLERANCE.yawDeg &&
      Math.abs(dPitch) <= TOLERANCE.pitchDeg &&
      Math.abs(dGazeV) <= TOLERANCE.gaze &&
      Math.abs(dGazeH) <= TOLERANCE.gaze,
    // Hướng nhìn đi lấy từ toạ độ ảnh + tên blendshape (đều có nghĩa rõ ràng),
    // nên không phụ thuộc quy ước dấu của ma trận xoay.
    vertical: (f.noseY - base.noseY) * 4 + dGazeV, // > 0: xuống
    horizontal: (f.noseX - base.noseX) * 4 + dGazeH, // > 0: sang trái người dùng
  };
}

function directionOf(vertical, horizontal) {
  if (Math.max(Math.abs(vertical), Math.abs(horizontal)) < 0.05) return "unknown";
  if (Math.abs(vertical) >= Math.abs(horizontal)) return vertical > 0 ? "down" : "up";
  return horizontal > 0 ? "left" : "right";
}

// Gom số liệu trong một lượt ghi âm → VisionMetrics (Payload #2). Thời lượng tính theo khoảng giữa các frame.
class TurnAggregator {
  constructor(startT) {
    this.startT = startT;
    this.lastT = startT;
    this.frames = 0;
    this.totalMs = 0;
    this.faceMs = 0;
    this.eyeMs = 0;
    this.darkMs = 0;
    this.dYaw = [];
    this.dPitch = [];
    this.blinks = 0;
    this.events = [];
    this.away = null;
  }

  add(t, s) {
    const dt = Math.min(t - this.lastT, MAX_FRAME_GAP_MS);
    this.lastT = t;
    this.frames += 1;
    this.totalMs += dt;
    if (s.dark) this.darkMs += dt;
    if (!s.face) {
      this.closeAway(t);
      return;
    }
    this.faceMs += dt;
    this.dYaw.push(s.dYaw);
    this.dPitch.push(s.dPitch);
    if (s.blinkStarted) this.blinks += 1;
    if (s.eyeContact) {
      this.eyeMs += dt;
      this.closeAway(t);
      return;
    }
    this.away ??= { startT: t, v: 0, h: 0 };
    this.away.v += s.vertical;
    this.away.h += s.horizontal;
  }

  closeAway(t) {
    if (!this.away) return;
    if (t - this.away.startT >= MIN_GAZE_AWAY_MS) {
      this.events.push({
        start_ms: Math.round(this.away.startT - this.startT),
        end_ms: Math.round(t - this.startT),
        direction: directionOf(this.away.v, this.away.h),
      });
    }
    this.away = null;
  }

  finish(endT) {
    this.closeAway(endT);
    const durationS = Math.max((endT - this.startT) / 1000, 1e-3);
    const fps = round(this.frames / durationS, 1);
    const facePresent = this.totalMs ? this.faceMs / this.totalMs : 0;

    let reason = null;
    if (fps < 5) reason = "low_fps";
    else if (facePresent < 0.7) reason = "low_face_presence";
    else if (this.darkMs > this.totalMs / 2) reason = "too_dark";
    if (reason) return { status: "skipped", reason, model: VISION_MODEL, fps_effective: fps };

    const yawMean = mean(this.dYaw);
    return {
      status: "ok",
      model: VISION_MODEL,
      fps_effective: fps,
      face_present_ratio: round(facePresent),
      eye_contact_ratio: round(this.eyeMs / this.faceMs),
      // Độ lệch so với tư thế lúc hiệu chỉnh, không phải góc tuyệt đối
      head_pose_deg: {
        yaw_mean: round(yawMean, 1),
        pitch_mean: round(mean(this.dPitch), 1),
        yaw_std: round(Math.sqrt(mean(this.dYaw.map((y) => (y - yawMean) ** 2))), 1),
      },
      blink_per_min: round(this.blinks / (durationS / 60), 1),
      gaze_away_events: this.events,
    };
  }
}

export class VisionTracker {
  constructor(video, canvas, onUpdate) {
    this.video = video;
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
    this.onUpdate = onUpdate;
    this.baseline = { ...NEUTRAL_BASELINE };
    this.calibrated = false;
    this.calibration = null;
    this.turn = null;
    this.rolling = [];
    this.blinkTimes = [];
    this.frameTimes = [];
    this.eyesClosed = false;
    this.lastEyeContact = true;
    this.luma = null;
    this.dark = false;
    this.lastLumaCheck = 0;
    this.lastProcessed = 0;
    this.running = false;
    this.lumaCanvas = document.createElement("canvas");
    this.lumaCanvas.width = 32;
    this.lumaCanvas.height = 24;
    this.lumaCtx = this.lumaCanvas.getContext("2d", { willReadFrequently: true });
  }

  async init() {
    const fileset = await FilesetResolver.forVisionTasks(WASM_BASE);
    const options = (delegate) => ({
      baseOptions: { modelAssetPath: MODEL_URL, delegate },
      runningMode: "VIDEO",
      numFaces: 1,
      outputFaceBlendshapes: true,
      outputFacialTransformationMatrixes: true,
    });
    try {
      this.landmarker = await FaceLandmarker.createFromOptions(fileset, options("GPU"));
    } catch {
      // Máy không có WebGL2 / GPU bị chặn → chạy CPU, chậm hơn nhưng vẫn đủ 10–15 fps
      this.landmarker = await FaceLandmarker.createFromOptions(fileset, options("CPU"));
    }
    this.drawing = new DrawingUtils(this.ctx);
  }

  start() {
    this.running = true;
    this.schedule();
  }

  stop() {
    this.running = false;
  }

  schedule() {
    if (!this.running) return;
    if (this.video.requestVideoFrameCallback) this.video.requestVideoFrameCallback(() => this.tick());
    else requestAnimationFrame(() => this.tick());
  }

  tick() {
    const t = now();
    if (t - this.lastProcessed >= 1000 / TARGET_FPS && this.video.readyState >= 2) {
      this.lastProcessed = t;
      try {
        this.process(t);
      } catch (err) {
        console.error("Vision frame lỗi:", err);
      }
    }
    this.schedule();
  }

  process(t) {
    const result = this.landmarker.detectForVideo(this.video, performance.now());
    const f = extractFeatures(result);
    this.updateLuma(t);
    this.frameTimes.push(t);
    while (this.frameTimes[0] < t - 1000) this.frameTimes.shift();

    let sample = { face: false, dark: this.dark };
    if (f) {
      const c = compare(f, this.baseline);
      let blinkStarted = false;
      if (!this.eyesClosed && f.blink > BLINK_ON) {
        this.eyesClosed = true;
        blinkStarted = true;
        this.blinkTimes.push(t);
      } else if (this.eyesClosed && f.blink < BLINK_OFF) {
        this.eyesClosed = false;
      }
      // Lúc nhắm mắt, blendshape "nhìn xuống" tăng vọt → giữ nguyên trạng thái ánh mắt của frame trước.
      const eyeContact = this.eyesClosed ? this.lastEyeContact : c.eyeContact;
      this.lastEyeContact = eyeContact;
      sample = { ...c, face: true, eyeContact, blinkStarted, dark: this.dark };
      if (!this.eyesClosed) this.calibration?.push(f);
    }

    this.turn?.add(t, sample);
    this.rolling.push({ t, face: sample.face, eye: sample.face && sample.eyeContact });
    while (this.rolling[0].t < t - ROLLING_WINDOW_MS) this.rolling.shift();
    while (this.blinkTimes.length && this.blinkTimes[0] < t - 60_000) this.blinkTimes.shift();

    this.draw(f, sample);
    this.onUpdate(this.snapshot(sample));
  }

  updateLuma(t) {
    if (t - this.lastLumaCheck < 500) return;
    this.lastLumaCheck = t;
    this.lumaCtx.drawImage(this.video, 0, 0, 32, 24);
    const { data } = this.lumaCtx.getImageData(0, 0, 32, 24);
    let sum = 0;
    for (let i = 0; i < data.length; i += 4) sum += 0.299 * data[i] + 0.587 * data[i + 1] + 0.114 * data[i + 2];
    this.luma = sum / (data.length / 4);
    this.dark = this.luma < DARK_LUMA;
  }

  draw(f, sample) {
    const { videoWidth: w, videoHeight: h } = this.video;
    if (this.canvas.width !== w || this.canvas.height !== h) {
      this.canvas.width = w;
      this.canvas.height = h;
    }
    this.ctx.clearRect(0, 0, w, h);
    if (!f) return;
    const color = sample.eyeContact ? "#22c55e" : "#f59e0b";
    this.drawing.drawConnectors(f.landmarks, FaceLandmarker.FACE_LANDMARKS_FACE_OVAL, { color, lineWidth: 2 });
    for (const eye of [FaceLandmarker.FACE_LANDMARKS_LEFT_EYE, FaceLandmarker.FACE_LANDMARKS_RIGHT_EYE]) {
      this.drawing.drawConnectors(f.landmarks, eye, { color, lineWidth: 1 });
    }
    for (const iris of [FaceLandmarker.FACE_LANDMARKS_LEFT_IRIS, FaceLandmarker.FACE_LANDMARKS_RIGHT_IRIS]) {
      this.drawing.drawConnectors(f.landmarks, iris, { color: "#38bdf8", lineWidth: 1.5 });
    }
  }

  snapshot(sample) {
    const faceFrames = this.rolling.filter((r) => r.face).length;
    const turn = this.turn;
    return {
      face: sample.face,
      eyeContact: sample.face ? sample.eyeContact : null,
      dYaw: sample.dYaw ?? null,
      dPitch: sample.dPitch ?? null,
      dark: this.dark,
      luma: this.luma,
      fps: this.frameTimes.length,
      blinksLastMinute: this.blinkTimes.length,
      rollingEyeRatio: faceFrames ? this.rolling.filter((r) => r.eye).length / faceFrames : null,
      turnEyeRatio: turn?.faceMs ? turn.eyeMs / turn.faceMs : null,
      calibrated: this.calibrated,
      calibrating: this.calibration !== null,
    };
  }

  async calibrate(durationMs = 3000) {
    this.calibration = [];
    await new Promise((resolve) => setTimeout(resolve, durationMs));
    const samples = this.calibration;
    this.calibration = null;
    if (samples.length < 10) throw new Error("Không thấy rõ khuôn mặt trong lúc hiệu chỉnh — thử lại khi đủ sáng");
    this.baseline = Object.fromEntries(Object.keys(NEUTRAL_BASELINE).map((k) => [k, median(samples.map((s) => s[k]))]));
    this.calibrated = true;
  }

  beginTurn(t) {
    this.turn = new TurnAggregator(t);
  }

  endTurn(t) {
    const metrics = this.turn ? this.turn.finish(t) : { status: "skipped", reason: "no_frames" };
    this.turn = null;
    return metrics;
  }
}
