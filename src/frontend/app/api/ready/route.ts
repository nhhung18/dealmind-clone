import { backendUrl } from "@/lib/backend.server";

export async function GET() {
  try {
    const response = await fetch(`${backendUrl()}/ready`, { cache: "no-store", signal: AbortSignal.timeout(5000) });
    const data = await response.json();
    if (!response.ok || data.status !== "ready") throw new Error("Not ready");
    return Response.json({ status: "ready" }, { headers: { "Cache-Control": "no-store" } });
  } catch {
    return Response.json({ status: "not_ready" }, { status: 503, headers: { "Cache-Control": "no-store" } });
  }
}
