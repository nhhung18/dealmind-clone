// Mic: đo mức âm realtime (Web Audio) và ghi âm từng lượt (MediaRecorder, chỉ audio track).
import { now } from "./clock.js";

// Ngưỡng có trễ (hysteresis) để đèn "đang nói" không nhấp nháy. Chỉ để hiển thị; số chính thức do Silero VAD trên server tính.
const SPEECH_ON_DBFS = -45;
const SPEECH_OFF_DBFS = -52;
const ONSET_HOLD_MS = 150;
const RELEASE_HOLD_MS = 300;
const MIME_CANDIDATES = ["audio/webm;codecs=opus", "audio/ogg;codecs=opus", "audio/webm", "audio/mp4"];

export class MicMonitor {
  constructor(stream) {
    this.ctx = new AudioContext();
    this.analyser = this.ctx.createAnalyser();
    this.analyser.fftSize = 2048;
    this.ctx.createMediaStreamSource(stream).connect(this.analyser);
    this.buf = new Float32Array(this.analyser.fftSize);
    this.speaking = false;
    this.aboveSince = null;
    this.belowSince = null;
  }

  // Gọi mỗi khung hình. `onset` khác null đúng một lần mỗi khi chuyển sang trạng thái đang nói.
  poll() {
    this.analyser.getFloatTimeDomainData(this.buf);
    let sum = 0;
    for (const v of this.buf) sum += v * v;
    const dbfs = 10 * Math.log10(sum / this.buf.length + 1e-12);
    const t = now();
    let onset = null;
    if (dbfs > SPEECH_ON_DBFS) {
      this.belowSince = null;
      this.aboveSince ??= t;
      if (!this.speaking && t - this.aboveSince >= ONSET_HOLD_MS) {
        this.speaking = true;
        onset = this.aboveSince;
      }
    } else if (dbfs < SPEECH_OFF_DBFS) {
      this.aboveSince = null;
      this.belowSince ??= t;
      if (this.speaking && t - this.belowSince >= RELEASE_HOLD_MS) this.speaking = false;
    }
    return { dbfs, speaking: this.speaking, onset };
  }
}

export class TurnRecorder {
  constructor(stream) {
    this.stream = new MediaStream(stream.getAudioTracks()); // không bao giờ ghi hình
    this.mime = MIME_CANDIDATES.find((m) => MediaRecorder.isTypeSupported(m)) ?? "";
  }

  get extension() {
    if (this.mime.includes("ogg")) return ".ogg";
    if (this.mime.includes("mp4")) return ".mp4";
    return ".webm";
  }

  // Resolve bằng t_record_start: thời điểm MediaRecorder thực sự bắt đầu ghi.
  start() {
    this.chunks = [];
    this.recorder = new MediaRecorder(this.stream, this.mime ? { mimeType: this.mime } : undefined);
    this.recorder.ondataavailable = (e) => {
      if (e.data.size) this.chunks.push(e.data);
    };
    return new Promise((resolve, reject) => {
      this.recorder.onstart = () => resolve(now());
      this.recorder.onerror = (e) => reject(e.error ?? new Error("MediaRecorder lỗi"));
      this.recorder.start(1000);
    });
  }

  stop() {
    return new Promise((resolve) => {
      this.recorder.onstop = () =>
        resolve(new Blob(this.chunks, { type: this.recorder.mimeType || this.mime || "audio/webm" }));
      this.recorder.stop();
    });
  }
}
