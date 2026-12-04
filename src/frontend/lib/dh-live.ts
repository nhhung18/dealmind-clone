import { trackAvatar } from "./avatar-activity";

export type AvatarState = "off" | "connecting" | "ready" | "error";
export const AVATAR_EXPRESSIONS = ["neutral", "interested", "confused", "skeptical", "angry"] as const;
export type AvatarExpression = typeof AVATAR_EXPRESSIONS[number];
type Connection = {
  endActivity?: () => void; channel: string; abort: AbortController; revision: number; failed?: boolean;
  message: (event: MessageEvent) => void; finish?: (success: boolean) => void;
};
// The renderer page requests these exact URLs (public/dh-live/index.html, bridge.js): ~98% of its bytes.
const RENDERER_ASSETS = ["/dh-live/DHLiveMini.wasm", "/dh-live/js/DHLiveMini.js"];
const FACE_ASSETS = {
  male: ["/dh-live/assets/01.mp4?v=expressions-4", "/dh-live/assets/combined_data.json.gz?v=expressions-4"],
  female: ["/dh-live/assets2/01.mp4?v=female-4ad66e78-1", "/dh-live/assets2/combined_data.json.gz?v=female-4ad66e78-1"],
};

/** DH_live's audio model consumes a PCM16 mono WAV at 16 kHz. */
export function avatarWav(audio: AudioBuffer): ArrayBuffer {
  if (audio.sampleRate !== 16_000 || audio.length > 3_000_000) throw new Error("Invalid avatar audio");
  const buffer = new ArrayBuffer(44 + audio.length * 2);
  const view = new DataView(buffer);
  const write = (offset: number, value: string) => {
    for (let i = 0; i < value.length; i++) view.setUint8(offset + i, value.charCodeAt(i));
  };
  write(0, "RIFF"); view.setUint32(4, buffer.byteLength - 8, true); write(8, "WAVEfmt ");
  view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true);
  view.setUint32(24, 16_000, true); view.setUint32(28, 32_000, true);
  view.setUint16(32, 2, true); view.setUint16(34, 16, true);
  write(36, "data"); view.setUint32(40, audio.length * 2, true);
  const mono = new Float32Array(audio.length);
  for (let channel = 0; channel < audio.numberOfChannels; channel++) {
    const samples = audio.getChannelData(channel);
    for (let i = 0; i < mono.length; i++) mono[i] += samples[i] / audio.numberOfChannels;
  }
  for (let i = 0; i < mono.length; i++) {
    const sample = Math.max(-1, Math.min(1, mono[i]));
    view.setInt16(44 + i * 2, Math.round(sample * (sample < 0 ? 32768 : 32767)), true);
  }
  return buffer;
}

export class CustomerAvatar {
  private frame: HTMLIFrameElement | null = null;
  private load: (() => void) | null = null;
  private connection: Connection | null = null;
  private isFemale = false;
  private prefetched = new Set<string>();
  state: AvatarState = "off";
  constructor(private readonly update: (state: AvatarState, error: string) => void) {}

  /** Warms the HTTP cache while the Sale checks devices; a failed prefetch only means the renderer downloads later. */
  prefetch = (isFemale: boolean) => {
    for (const url of [...RENDERER_ASSETS, ...FACE_ASSETS[isFemale ? "female" : "male"]]) {
      if (this.prefetched.has(url)) continue;
      this.prefetched.add(url);
      void fetch(url).then(response => response.arrayBuffer()).catch(() => { this.prefetched.delete(url); });
    }
  };

  attach = (frame: HTMLIFrameElement | null) => {
    // React Strict Mode detaches refs temporarily; session/hook cleanup owns stopping.
    this.frame = frame;
    if (frame) { this.load?.(); return; }
    // Still detached after this task: React unmounted the renderer (camera turned off mid-call). Fail now so
    // pending and later speech fall back to plain audio instead of waiting for the speech timeout.
    const c = this.connection;
    if (c && this.state === "ready") setTimeout(() => { if (!this.frame) this.fail(c); });
  };
  private setState(state: AvatarState, error = "") { this.state = state; this.update(state, error); }
  private send(type: string, extra: Record<string, unknown> = {}, transfer: Transferable[] = []) {
    this.frame?.contentWindow?.postMessage({ channel: this.connection?.channel, type, ...extra }, window.location.origin, transfer);
  }
  stop = () => {
    const c = this.connection;
    if (c) {
      c.endActivity?.(); c.abort.abort(); c.finish?.(!c.failed);
      window.removeEventListener("message", c.message);
    }
    this.connection = null;
    this.load = null;
    // Navigating destroys the renderer's animation loop, WebGL/WASM heap and audio context.
    if (this.frame) this.frame.src = "about:blank";
    this.setState("off");
  };
  private fail(c: Connection) {
    if (this.connection !== c) return;
    c.failed = true;
    this.stop();
    this.setState("error", "Chưa mở được khuôn mặt khách. Bạn vẫn có thể tiếp tục luyện tập bằng giọng nói hoặc chữ.");
  }
  start = async (sessionId: number, isFemale = false, expression: AvatarExpression = "neutral"): Promise<boolean> => {
    this.stop();
    this.isFemale = isFemale;
    const c: Connection = { channel: crypto.randomUUID(), abort: new AbortController(), revision: 0, message: () => {} };
    this.connection = c;
    this.setState("connecting");
    const ready = await new Promise<boolean>((resolve) => {
      const timer = setTimeout(() => this.fail(c), 30_000);
      const finish = (success: boolean) => {
        clearTimeout(timer);
        this.load = null;
        if (c.finish === finish) c.finish = undefined;
        resolve(success);
      };
      c.finish = finish;
      c.message = (event) => {
        if (event.origin !== window.location.origin || event.source !== this.frame?.contentWindow
          || event.data?.channel !== c.channel || this.connection !== c) return;
        if (event.data.type === "ready") finish(true);
        if (event.data.type === "error") this.fail(c);
      };
      window.addEventListener("message", c.message);
      this.load = () => {
        if (this.frame) this.frame.src = `/dh-live/index.html?gender=${isFemale ? "female" : "male"}&expression=${!isFemale && AVATAR_EXPRESSIONS.includes(expression) ? expression : "neutral"}&channel=${c.channel}`;
      };
      this.load();
    });
    if (!ready || c.abort.signal.aborted) return false;
    this.setState("ready");
    // Observability must not delay or disable the local renderer.
    void trackAvatar(sessionId, c.abort.signal).then(endActivity => {
      if (this.connection !== c || c.abort.signal.aborted) endActivity();
      else c.endActivity = endActivity;
    }).catch(() => {});
    return true;
  };
  setExpression = (expression: AvatarExpression): boolean => {
    if (this.state !== "ready" || this.isFemale || !AVATAR_EXPRESSIONS.includes(expression)) return false;
    this.send("expression", { expression });
    return true;
  };
  interrupt = () => {
    const c = this.connection;
    if (!c) return;
    c.revision++;
    this.send("interrupt");
    if (this.state === "ready") c.finish?.(true);
  };
  speak = async (audioUrl: string, signal: AbortSignal, onStart: () => void): Promise<boolean> => {
    const c = this.connection;
    if (!c || this.state !== "ready") return false;
    this.interrupt();
    const id = c.revision;
    const cancelled = () => signal.aborted || c.abort.signal.aborted || id !== c.revision;
    try {
      const response = await fetch(audioUrl, { signal: AbortSignal.any([signal, c.abort.signal]) });
      if (!response.ok) throw new Error("Audio unavailable");
      const audio = await new OfflineAudioContext(1, 1, 16_000).decodeAudioData(await response.arrayBuffer());
      if (cancelled()) return !c.failed;
      const wav = avatarWav(audio);
      return await new Promise<boolean>((resolve) => {
        let started = false;
        const timer = setTimeout(() => this.fail(c), (audio.duration + 45) * 1000);
        const aborted = () => this.interrupt();
        const message = (event: MessageEvent) => {
          if (event.origin !== window.location.origin || event.source !== this.frame?.contentWindow
            || event.data?.channel !== c.channel || event.data.id !== id) return;
          if (event.data.type === "started" && !started) { started = true; onStart(); }
          if (event.data.type === "ended") finish(true);
        };
        const finish = (success: boolean) => {
          clearTimeout(timer); signal.removeEventListener("abort", aborted);
          window.removeEventListener("message", message);
          if (c.finish === finish) c.finish = undefined;
          resolve(success);
        };
        c.finish = finish;
        signal.addEventListener("abort", aborted, { once: true });
        window.addEventListener("message", message);
        try { this.send("speak", { id, wav }, [wav]); } catch { this.fail(c); }
      });
    } catch {
      if (cancelled()) return !c.failed;
      this.fail(c);
      return false;
    }
  };
}
