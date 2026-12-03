// Persona Player tạm thời: đọc câu của khách bằng Web Speech API và bắt mốc t_customer_start / t_customer_end.
// Khi có persona engine thật (audio TTS từ server), thay hàm này bằng <audio> và sự kiện `ended`.
import { now } from "./clock.js";

let voices = [];

export function loadVoices(timeoutMs = 1500) {
  if (!("speechSynthesis" in window)) return Promise.resolve([]);
  voices = speechSynthesis.getVoices();
  if (voices.length) return Promise.resolve(voices);
  return new Promise((resolve) => {
    const done = () => resolve((voices = speechSynthesis.getVoices()));
    speechSynthesis.addEventListener("voiceschanged", done, { once: true });
    setTimeout(done, timeoutMs);
  });
}

export const vietnameseVoice = () => voices.find((v) => v.lang?.toLowerCase().startsWith("vi")) ?? null;

export function speakCustomerLine(text) {
  if (!("speechSynthesis" in window)) return Promise.resolve({ tStart: now(), tEnd: now(), spoken: false });
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.lang = "vi-VN";
  utterance.voice = vietnameseVoice();

  return new Promise((resolve) => {
    let tStart = null;
    let settled = false;
    const finish = (spoken) => {
      if (settled) return;
      settled = true;
      clearTimeout(guard);
      resolve({ tStart: tStart ?? now(), tEnd: now(), spoken });
    };
    utterance.onstart = () => {
      tStart = now();
    };
    utterance.onend = () => finish(true);
    utterance.onerror = () => finish(false);
    // Chrome đôi khi không bắn `end`, hoặc máy không có giọng nào → tự chốt theo độ dài câu.
    const guard = setTimeout(() => {
      speechSynthesis.cancel();
      finish(tStart !== null);
    }, 2000 + text.length * 120);
    speechSynthesis.cancel();
    speechSynthesis.speak(utterance);
  });
}
