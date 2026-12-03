export type CapturedFrame = { timestamp_ms: number; blob: Blob };
export type BrowserVisionData = {
  duration_ms: number;
  frames: CapturedFrame[];
  reason: "camera_unavailable" | null;
};
export type BrowserVision = ReturnType<typeof createBrowserVision>;
type VisionTurn = { cancel(): void; finish(): Promise<BrowserVisionData> };

const STEP_MS = 500; // khoảng 2 khung mỗi giây khi Sale nói
const MAX_SIDE = 320; // đủ cho Face Landmarker, mỗi khung JPEG khoảng 10–20 KB
const MAX_FRAMES = 60; // khớp giới hạn của backend; lượt dài thì giãn nhịp chụp
const MAX_TURN_MS = 120_000;
const QUALITY = 0.7;

/** Chụp khung JPEG nhỏ khi Sale nói — không chạy model trên máy người dùng nên cuộc gọi không bị giật.
 * Face Landmarker chạy trên CPU server SAU cuộc gọi (src/services/vision_processor.py) rồi xoá ảnh. */
export function createBrowserVision(stream: MediaStream) {
  const video = document.createElement("video");
  video.muted = true;
  video.playsInline = true;
  video.srcObject = stream;
  const canvas = document.createElement("canvas");
  let closed = false;
  void video.play().catch(() => {});
  let active: VisionTurn | null = null;

  function start(): VisionTurn {
    active?.cancel();
    const frames: CapturedFrame[] = [];
    const started = performance.now();
    let cancelled = false, stopped = false, encoding = false, step = STEP_MS, lastShot = -Infinity;
    const capture = () => {
      const elapsed = performance.now() - started;
      if (encoding || cancelled || stopped || closed || elapsed - lastShot < step || video.readyState < 2 || !video.videoWidth) return;
      lastShot = elapsed;
      const scale = Math.min(1, MAX_SIDE / Math.max(video.videoWidth, video.videoHeight));
      canvas.width = Math.max(1, Math.round(video.videoWidth * scale));
      canvas.height = Math.max(1, Math.round(video.videoHeight * scale));
      const context = canvas.getContext("2d");
      if (!context) return;
      context.drawImage(video, 0, 0, canvas.width, canvas.height);
      const timestamp_ms = Math.round(elapsed);
      encoding = true;
      canvas.toBlob((blob) => {
        encoding = false;
        if (!blob || cancelled || stopped || timestamp_ms > MAX_TURN_MS) return;
        frames.push({ timestamp_ms, blob });
        if (frames.length >= MAX_FRAMES) {
          const keep = frames.filter((_, index) => index % 2 === 0);
          frames.splice(0, frames.length, ...keep);
          step *= 2;
        }
      }, "image/jpeg", QUALITY);
    };
    const interval = setInterval(capture, 100);
    capture();
    const turn = {
      cancel() { cancelled = true; stopped = true; clearInterval(interval); },
      async finish(): Promise<BrowserVisionData> {
        const duration_ms = Math.min(MAX_TURN_MS, Math.round(performance.now() - started));
        stopped = true; clearInterval(interval);
        if (active === turn) active = null;
        // Giọng nói không bao giờ chờ khung đang mã hoá; chỉ gửi khung đã xong
        const kept = frames.filter((frame) => frame.timestamp_ms <= duration_ms).slice(0, MAX_FRAMES);
        return { duration_ms, frames: cancelled ? [] : kept, reason: cancelled ? "camera_unavailable" : null };
      },
    };
    active = turn;
    return turn;
  }

  return {
    start,
    discard() { active?.cancel(); active = null; },
    close() {
      closed = true; active?.cancel(); active = null;
      video.pause(); video.srcObject = null;
    },
  };
}
