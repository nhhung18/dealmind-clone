"use client";

import { useEffect, useState } from "react";
import { Download, Headphones } from "lucide-react";

type State =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "ready"; url: string; missing: number }
  | { status: "error"; message: string };

const BUTTON =
  "inline-flex items-center gap-1.5 rounded-lg border border-line bg-paper px-3 py-1.5 text-[13px] font-medium text-ink2 no-underline transition-colors hover:border-blue hover:text-blue";

/**
 * Nghe/tải MP3 cả cuộc gọi (sale + khách AI) sau khi phiên gọi kết thúc. Backend ghép file
 * khi được yêu cầu (lần đầu có thể đọc lại lời khách bằng TTS), nên chỉ tải khi người dùng bấm.
 */
export default function CallRecording({ sessionId, className = "" }: { sessionId: number; className?: string }) {
  const [state, setState] = useState<State>({ status: "idle" });

  useEffect(() => () => {
    if (state.status === "ready") URL.revokeObjectURL(state.url);
  }, [state]);

  const load = async () => {
    setState({ status: "loading" });
    let message = "Chưa kết nối được máy chủ. Thử lại sau.";
    try {
      const res = await fetch(`/api/session-audio/${sessionId}/recording`, { cache: "no-store" });
      if (res.ok) {
        const missing = Number(res.headers.get("x-recording-missing-turns")) || 0;
        setState({ status: "ready", url: URL.createObjectURL(await res.blob()), missing });
        return;
      }
      const data = await res.json().catch(() => null);
      message = typeof data?.detail === "string" ? data.detail : "Chưa tạo được ghi âm cuộc gọi.";
    } catch { /* giữ thông báo mất kết nối */ }
    setState({ status: "error", message });
  };

  return (
    <div className={`flex flex-wrap items-center gap-x-3 gap-y-2 ${className}`}>
      <span className="flex items-center gap-1.5 text-[13px] font-semibold text-ink">
        <Headphones aria-hidden="true" className="h-4 w-4 text-ink2" />
        Ghi âm cuộc gọi
      </span>
      {(state.status === "idle" || state.status === "error") && (
        <button type="button" onClick={load} className={BUTTON}>
          {state.status === "error" ? "Thử lại" : "Nghe lại cả cuộc gọi"}
        </button>
      )}
      {state.status === "loading" && (
        <span role="status" className="text-[12.5px] text-muted">Đang ghép ghi âm…</span>
      )}
      {state.status === "ready" && (
        <>
          <audio controls src={state.url} className="h-9 w-full max-w-sm">
            Trình duyệt không phát được ghi âm.
          </audio>
          <a href={state.url} download={`phien-${sessionId}.mp3`} className={BUTTON}>
            <Download aria-hidden="true" className="h-3.5 w-3.5" />
            Tải MP3
          </a>
          {state.missing > 0 && (
            <p className="w-full text-[12.5px] text-warn">
              Thiếu tiếng {state.missing} lượt (lưu ghi âm lỗi hoặc chưa đọc được lời khách) — xem nguyên văn bên dưới.
            </p>
          )}
        </>
      )}
      {state.status === "error" && (
        <p role="alert" className="w-full text-[12.5px] text-flag">{state.message}</p>
      )}
    </div>
  );
}
