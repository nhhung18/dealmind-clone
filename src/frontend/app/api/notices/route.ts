import { backendFetch } from "@/lib/backend.server";
import { getSession } from "@/lib/session.server";

export async function GET() {
  const headers = { "Cache-Control": "private, no-store" };
  const session = await getSession();
  if (!session) return Response.json({ error: "Cần đăng nhập lại." }, { status: 401, headers });
  const response = await backendFetch("/api/v1/auth/notices", { token: session.token, timeoutMs: 4000 });
  if (!response?.ok) return Response.json({ error: "Không tải được thông báo." }, { status: response?.status ?? 503, headers });
  return Response.json(await response.json(), { headers });
}


export async function POST(request: Request) {
  const headers = { "Cache-Control": "private, no-store" };
  if (request.headers.get("origin") !== new URL(request.url).origin) return Response.json({ error: "Nguồn yêu cầu không hợp lệ." }, { status: 403, headers });
  const session = await getSession();
  if (!session) return Response.json({ error: "Cần đăng nhập lại." }, { status: 401, headers });
  const body = await request.json().catch(() => null);
  const path = body?.all === true ? "read-all" : typeof body?.id === "string" && /^[0-9a-f-]{36}$/i.test(body.id) ? `${body.id}/read` : null;
  if (!path) return Response.json({ error: "Thông báo không hợp lệ." }, { status: 422, headers });
  const response = await backendFetch(`/api/v1/auth/notices/${path}`, { method: "POST", token: session.token });
  if (response?.status !== 204) return Response.json({ error: "Chưa lưu được trạng thái đã đọc." }, { status: response?.status ?? 503, headers });
  return new Response(null, { status: 204, headers });
}
