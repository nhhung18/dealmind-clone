"use client";

import { useCallback, useEffect, useRef, useState } from "react";

export type MicState = "idle" | "asking" | "ok" | "denied" | "unsupported";

export const BAND_COUNT = 15;

const EMPTY = new Array<number>(BAND_COUNT).fill(0);

/**
 * Đo mức âm thanh thật từ micro của người dùng.
 *
 * Hook chỉ đo phổ tần. CallRoom dùng getStream() để thu từng lượt,
 * gửi sang nhận dạng tiếng Việt khi người dùng bấm Dừng thu âm.
 */
export function useMic() {
  const [state, setState] = useState<MicState>("idle");
  const [bands, setBands] = useState<number[]>(EMPTY);
  const [level, setLevel] = useState(0);
  const [muted, setMuted] = useState(false);

  const streamRef = useRef<MediaStream | null>(null);
  const ctxRef = useRef<AudioContext | null>(null);
  const rafRef = useRef<number | null>(null);

  const stop = useCallback(() => {
    if (rafRef.current !== null) cancelAnimationFrame(rafRef.current);
    rafRef.current = null;
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    void ctxRef.current?.close().catch(() => {});
    ctxRef.current = null;
    setBands(EMPTY);
    setLevel(0);
  }, []);

  const reset = useCallback(() => {
    stop();
    setState("idle");
  }, [stop]);

  const start = useCallback(async () => {
    if (typeof navigator === "undefined" || !navigator.mediaDevices?.getUserMedia) {
      setState("unsupported");
      return;
    }
    setState("asking");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true },
      });
      streamRef.current = stream;

      const ctx = new AudioContext();
      ctxRef.current = ctx;
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 128;
      analyser.smoothingTimeConstant = 0.72;
      ctx.createMediaStreamSource(stream).connect(analyser);

      const spectrum = new Uint8Array(analyser.frequencyBinCount);
      // Giọng người nằm ở nhóm bin thấp; lấy 45 bin đầu là đủ và đỡ nhiễu.
      const usable = Math.min(45, analyser.frequencyBinCount);
      const per = Math.max(1, Math.floor(usable / BAND_COUNT));
      let last = 0;

      const loop = () => {
        rafRef.current = requestAnimationFrame(loop);
        const now = performance.now();
        if (now - last < 55) return; // ~18 khung/giây là đủ mượt, đỡ tốn render
        last = now;

        analyser.getByteFrequencyData(spectrum);
        const next: number[] = [];
        let sum = 0;
        for (let b = 0; b < BAND_COUNT; b++) {
          let acc = 0;
          for (let i = 0; i < per; i++) acc += spectrum[b * per + i] ?? 0;
          const v = acc / per / 255;
          sum += v;
          next.push(v);
        }
        setBands(next);
        setLevel(sum / BAND_COUNT);
      };
      loop();

      setState("ok");
    } catch {
      setState("denied");
    }
  }, []);

  const toggleMute = useCallback(() => {
    setMuted((prev) => {
      const next = !prev;
      streamRef.current?.getAudioTracks().forEach((t) => {
        t.enabled = !next;
      });
      return next;
    });
  }, []);

  const getStream = useCallback(() => streamRef.current, []);

  useEffect(() => stop, [stop]);

  return { state, bands, level: muted ? 0 : level, muted, start, stop, reset, toggleMute, getStream } as const;
}
