import type { BrowserVisionData } from "./browser-vision";
import { reportQuotaError } from "./quota";

/** Không để trình duyệt tự chọn giọng mặc định (thường là tiếng Anh). */
export function vietnameseVoice(voices: SpeechSynthesisVoice[], isFemale?: boolean): SpeechSynthesisVoice | undefined {
  const viVoices = voices.filter((voice) => /^vi(?:[-_]|$)/i.test(voice.lang) || /vietnam|tiếng việt/i.test(voice.name));
  if (!viVoices.length) return undefined;
  if (isFemale !== undefined) {
    const match = viVoices.find((v) => isFemale
      ? /female|hoaimy|mai|lan|nữ/i.test(v.name)
      : /male|namminh|minh|nam/i.test(v.name));
    if (match) return match;
  }
  return viVoices[0];
}

export type PracticeTranscript = { text: string; provider: string };

/** Gửi một lượt nói tới backend nhận dạng; `provider` là dịch vụ đã nhận dạng (elevenlabs). */
export async function transcribePracticeAudio(audio: Blob, signal: AbortSignal, sessionId?: number): Promise<PracticeTranscript> {
  const form = new FormData();
  form.append("audio", audio, "turn.webm");
  if (sessionId !== undefined) form.append("session_id", String(sessionId));
  const response = await fetch("/api/voice/transcribe", { method: "POST", body: form, signal });
  const data = await response.json().catch(() => null);
  reportQuotaError(response.status, data?.error);
  if (!response.ok) throw new Error(typeof data?.error === "string" ? data.error
    : "Chưa nhận dạng được tiếng Việt. Kiểm tra dịch vụ giọng nói hoặc nhập câu trả lời bằng chữ.");
  const text = typeof data?.text === "string" ? data.text.trim() : "";
  if (!text) throw new Error("Không nghe rõ lời nói. Hãy thu lại.");
  if (text.length > 4000) throw new Error("Lượt nói quá dài (tối đa 4000 ký tự). Hãy chia thành các lượt ngắn hơn.");
  return { text, provider: typeof data?.provider === "string" ? data.provider : "" };
}

/** Lưu ghi âm lượt sale đã ghi vào phiên (MinIO) để trưởng nhóm nghe lại; lỗi thì ném Error có lý do. */
export async function uploadTurnAudio(sessionId: number, turnNo: number, audio: Blob): Promise<void> {
  const form = new FormData();
  form.append("audio", audio, audio.type.includes("ogg") ? "turn.ogg" : audio.type.includes("mp4") ? "turn.m4a" : "turn.webm");
  const response = await fetch(`/api/practice-chat/${sessionId}/turns/${turnNo}/audio`, { method: "POST", body: form });
  if (response.status === 204) return;
  const data = await response.json().catch(() => null);
  reportQuotaError(response.status, data?.error);
  throw new Error(typeof data?.error === "string" ? data.error : "Chưa lưu được ghi âm lượt này.");
}

export type VisionAnalysisResult = {
  status: "queued" | "ok" | "no_face_detected" | "vision_skipped" | string;
  frames?: number;
  reason?: string;
  summary?: string;
  provider?: string;
  processing_ms?: number;
  model?: { gpu?: string; detector?: string; device?: string };
};

/** Gửi khung JPEG của một lượt; server phân tích khuôn mặt sau khi kết thúc cuộc gọi rồi xoá ảnh. */
export async function savePracticeVision(capture: BrowserVisionData, signal?: AbortSignal, sessionId?: number, turnNo?: number): Promise<VisionAnalysisResult> {
  const form = new FormData();
  form.append("meta", JSON.stringify({ duration_ms: capture.duration_ms, timestamps: capture.frames.map((frame) => frame.timestamp_ms) }));
  capture.frames.forEach((frame, index) => form.append("frames", frame.blob, `${index}.jpg`));
  if (sessionId !== undefined) form.append("session_id", String(sessionId));
  if (turnNo !== undefined) form.append("turn_no", String(turnNo));
  const response = await fetch("/api/voice/vision", { method: "POST", body: form, signal });
  if (!response.ok) {
    throw new Error("Chưa lưu được phân tích khuôn mặt. Bạn vẫn có thể tiếp tục cuộc gọi.");
  }
  return response.json();
}

/** TTS backend nhận tối đa 800 ký tự; giữ 1 request mỗi lượt để tiết kiệm quota API. */
export function speechChunks(text: string): string[] {
  const chunks: string[] = [];
  let rest = text.trim();
  while (rest) {
    let end = Math.min(800, rest.length);
    if (end < rest.length) {
      const space = rest.lastIndexOf(" ", end);
      if (space > 0) end = space;
    }
    chunks.push(rest.slice(0, end));
    rest = rest.slice(end).trimStart();
  }
  return chunks;
}
