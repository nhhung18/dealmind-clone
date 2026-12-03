import { NextResponse } from "next/server";
import { getSession } from "@/lib/session.server";
import { backendFetch } from "@/lib/backend.server";

export async function GET() {
  const session = await getSession();
  if (!session || session.role !== "trainee") return NextResponse.json({ state: "offline", label: "Cần đăng nhập sale" }, { status: 401 });
  const response = await backendFetch("/api/voice/stt/status", { token: session.token });
  if (!response?.ok) return NextResponse.json({ state: "offline", label: "Chưa kết nối được dịch vụ giọng nói" }, { status: response?.status ?? 503 });
  return NextResponse.json(await response.json(), { headers: { "Cache-Control": "no-store" } });
}
