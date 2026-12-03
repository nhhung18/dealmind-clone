"use client";

import { useEffect, useState } from "react";
import { useDHLive } from "@/lib/use-dh-live";
import { speechChunks } from "@/lib/practice-voice";

export default function CustomerFace({ face, className = "w-full max-w-[560px]" }: {
  face: ReturnType<typeof useDHLive>; className?: string;
}) {
  return <div className={className}>
    <iframe ref={face.avatar.attach} title="Khuôn mặt và giọng khách AI" allow="autoplay"
      className={`aspect-video w-full rounded-xl border-0 bg-slab ${face.state === "ready" ? "" : "hidden"}`} />
    {face.state !== "ready" && <div className="grid aspect-video place-items-center rounded-xl border border-line bg-mist text-muted">
      {face.state === "connecting" ? "Đang tải khuôn mặt khách…" : "Khách AI"}
    </div>}
    {face.error && <p role="status" className="mt-2 text-[14px] text-flag">{face.error}</p>}
  </div>;
}

export function TextCustomerFace({ sessionId, turn, isFemale }: {
  sessionId: number; turn?: { id: number; text: string; expression?: string }; isFemale: boolean;
}) {
  const face = useDHLive();
  const avatar = face.avatar;
  const [audioError, setAudioError] = useState("");
  useEffect(() => {
    void avatar.start(sessionId, isFemale);
    return () => avatar.stop();
  }, [avatar, sessionId, isFemale]);
  useEffect(() => {
    if (face.state !== "ready" || !turn) return;
    setAudioError("");
    const abort = new AbortController();
    void (async () => {
      for (const text of speechChunks(turn.text)) {
        let url = "";
        try {
          const response = await fetch("/api/voice/tts", {
            method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ session_id: sessionId, text, xung_ho: isFemale ? "chị" : "anh", expression: turn.expression ?? "neutral" }),
            signal: abort.signal,
          });
          if (!response.ok) throw new Error("Chưa phát được giọng khách AI.");
          url = URL.createObjectURL(await response.blob());
          if (abort.signal.aborted) return;
          if (!await avatar.speak(url, abort.signal, () => {})) return;
        } catch {
          if (!abort.signal.aborted) {
            setAudioError("Chưa phát được giọng khách AI. Bạn vẫn có thể đọc và trả lời trong hội thoại.");
            avatar.interrupt();
          }
          return;
        } finally { if (url) URL.revokeObjectURL(url); }
      }
    })();
    return () => { abort.abort(); avatar.interrupt(); };
  }, [avatar, face.state, turn?.id, turn?.text, turn?.expression, isFemale, sessionId]);
  return <div className="flex flex-col items-center border-b border-line-soft bg-mist/30 p-4">
    <CustomerFace face={face} />
    {audioError && <p role="status" className="mt-2 text-[14px] text-flag">{audioError}</p>}
  </div>;
}
