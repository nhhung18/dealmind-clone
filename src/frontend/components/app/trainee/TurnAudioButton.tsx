"use client";

import { useRef, useState } from "react";
import { Pause, Play } from "lucide-react";

/**
 * Nghe lại ghi âm của một lượt nói (phòng gọi). Dữ liệu lưu theo từng lượt, không
 * phải một bản ghi âm liền mạch cả cuộc gọi — nên đây là nút phát riêng từng lượt,
 * không phải một thanh tua chung cho cả phiên.
 */
export default function TurnAudioButton({ sessionId, turnNo }: { sessionId: number; turnNo: number }) {
  const [playing, setPlaying] = useState(false);
  const [error, setError] = useState(false);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  const toggle = () => {
    const audio = audioRef.current;
    if (!audio) return;
    if (playing) {
      audio.pause();
    } else {
      audio.play().catch(() => setError(true));
    }
  };

  if (error) {
    return <span className="font-mono text-[14px] text-muted">ghi âm lỗi</span>;
  }

  return (
    <button
      type="button"
      onClick={toggle}
      aria-label={playing ? `Dừng nghe lượt ${turnNo}` : `Nghe lại lượt ${turnNo}`}
      title={playing ? "Dừng" : "Nghe lại lượt này"}
      className="grid h-6 w-6 shrink-0 place-items-center rounded-full border border-line bg-paper text-ink2 transition-colors hover:border-blue hover:text-blue"
    >
      {playing ? <Pause className="h-3 w-3" /> : <Play className="h-3 w-3" />}
      <audio
        ref={audioRef}
        src={`/api/session-audio/${sessionId}/${turnNo}`}
        preload="none"
        onPlay={() => setPlaying(true)}
        onPause={() => setPlaying(false)}
        onEnded={() => setPlaying(false)}
        onError={() => setError(true)}
        className="hidden"
      />
    </button>
  );
}
