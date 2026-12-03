"use client";
import { useState } from "react";
import { BTN_SECONDARY } from "./form";

export default function NoticeStatistics({ id }: { id: string }) {
  const [data, setData] = useState<{ recipients: number; read: number; unread: number }>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function load() {
    setBusy(true); setError("");
    try {
      const response = await fetch(`/api/notice-statistics/${id}`, { cache: "no-store" });
      if (!response.ok) throw new Error();
      setData(await response.json());
    } catch { setError("Chưa tải được thống kê đọc"); }
    finally { setBusy(false); }
  }
  return <div className="mt-3 flex flex-wrap items-center gap-3 text-xs text-muted">
    <button type="button" className={BTN_SECONDARY} disabled={busy} onClick={() => void load()}>{busy ? "Đang tải…" : "Thống kê đã đọc"}</button>
    {data && <span>{data.read}/{data.recipients} tài khoản đang hoạt động đã đọc · {data.unread} chưa đọc</span>}
    {error && <span role="alert" className="text-flag">{error}</span>}
  </div>;
}
