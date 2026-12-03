"use client";

import { useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { BTN_SECONDARY } from "../admin/form";

export default function RetryScoring({ sessionId }: { sessionId: number }) {
  const [pending, start] = useTransition();
  const [error, setError] = useState("");
  const router = useRouter();
  return <div className="mb-4 rounded-xl border border-flag-edge bg-flag-soft p-4">
    <p className="mb-2 text-sm">Hội thoại đã lưu. Chấm điểm chưa thành công; chưa có điểm để lead duyệt.</p>
    <button disabled={pending} className={BTN_SECONDARY} onClick={() => start(async () => {
      try {
        const response = await fetch(`/api/practice-chat/${sessionId}/end`, { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
        const result = await response.json();
        setError(!response.ok ? result.error ?? "Chưa thể chấm lại." : result.scoring_status === "error" ? "Dịch vụ chấm điểm chưa sẵn sàng. Bạn có thể thử lại sau." : "");
        router.refresh();
      } catch { setError("Không kết nối được dịch vụ chấm điểm."); }
    })}>{pending ? "Đang chấm…" : "Thử chấm lại"}</button>
    {error && <p role="alert" className="mt-2 text-sm text-flag">{error}</p>}
  </div>;
}
