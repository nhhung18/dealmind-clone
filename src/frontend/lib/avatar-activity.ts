/** Observed connection time only; billing remains server/provider controlled. */
export async function trackAvatar(sessionId: number, signal?: AbortSignal) {
  const bounded = AbortSignal.any([AbortSignal.timeout(8000), ...(signal ? [signal] : [])]);
  let avatarId: string;
  {
    const response = await fetch("/api/avatar-sessions", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ session_id: sessionId }), signal: bounded });
    const data = await response.json();
    if (!response.ok || typeof data.id !== "string") throw new Error("Chưa ghi nhận được kết nối avatar");
    avatarId = data.id;
  }
  const url = `/api/avatar-sessions/${avatarId}`;
  const update = (status: "connected" | "ended", signal = AbortSignal.timeout(8000)) => fetch(url, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ status }), keepalive: status === "ended", signal });
  const response = await update("connected", bounded);
  if (!response.ok) throw new Error("Chưa ghi nhận được trạng thái avatar");
  const timer = setInterval(() => { void update("connected").catch(() => {}); }, 30_000);
  let ended = false;
  return () => {
    if (ended) return;
    ended = true; clearInterval(timer);
    void update("ended").catch(() => {});
  };
}
