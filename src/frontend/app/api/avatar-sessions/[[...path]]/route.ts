import { NextResponse } from "next/server";
import { getSession } from "@/lib/session.server";
import { backendFetch } from "@/lib/backend.server";

type Context = { params: Promise<{ path?: string[] }> };
async function write(request: Request, context: Context) {
  if (request.headers.get("origin") !== new URL(request.url).origin) return NextResponse.json({ error: "Nguồn yêu cầu không hợp lệ" }, { status: 403 });
  const session = await getSession();
  if (!session || session.role !== "trainee") return NextResponse.json({ error: "Cần đăng nhập sale" }, { status: 401 });
  const { path = [] } = await context.params;
  if ((request.method === "POST" && path.length) || (request.method === "PATCH" && (path.length !== 1 || !/^[0-9a-f-]{36}$/i.test(path[0])))) return NextResponse.json({ error: "Đường dẫn không hợp lệ" }, { status: 404 });
  const body = await request.json().catch(() => null);
  const response = await backendFetch(`/api/v1/trainee/avatar-sessions${path.length ? `/${path[0]}` : ""}`, { method: request.method, token: session.token, body });
  const data = await response?.json().catch(() => null);
  if (!response?.ok) return NextResponse.json({ error: typeof data?.detail === "string" ? data.detail : "Chưa lưu được trạng thái avatar" }, { status: response?.status ?? 503 });
  return NextResponse.json(data, { status: response.status, headers: { "Cache-Control": "no-store" } });
}
export const POST = write;
export const PATCH = write;
