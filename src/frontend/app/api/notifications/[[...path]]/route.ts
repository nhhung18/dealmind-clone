import { backendFetch } from "@/lib/backend.server";
import { getSession } from "@/lib/session.server";

type Context = { params: Promise<{ path?: string[] }> };
const headers = { "Cache-Control": "private, no-store" };

async function proxy(request: Request, context: Context) {
  if (request.method !== "GET" && request.headers.get("origin") !== new URL(request.url).origin)
    return Response.json({ error: "Nguồn yêu cầu không hợp lệ." }, { status: 403, headers });
  const session = await getSession();
  if (!session) return Response.json({ error: "Cần đăng nhập lại." }, { status: 401, headers });
  const path = (await context.params).path?.join("/") ?? "";
  const valid = request.method === "GET" ? ["", "unread-count"].includes(path)
    : request.method === "POST" ? path === "mark-all-read"
    : request.method === "PATCH" && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\/read$/i.test(path);
  if (!valid) return Response.json({ error: "Thông báo không hợp lệ." }, { status: 404, headers });
  const query = new URLSearchParams();
  if (request.method === "GET" && !path) {
    const input = new URL(request.url).searchParams;
    for (const key of ["limit", "offset", "unread"]) if (input.has(key)) query.set(key, input.get(key)!);
  }
  const response = await backendFetch(`/api/v1/notifications${path ? `/${path}` : ""}${query.size ? `?${query}` : ""}`,
    { method: request.method, token: session.token, timeoutMs: 4000 });
  if (!response?.ok) return Response.json({ error: "Chưa xử lý được thông báo. Vui lòng thử lại." },
    { status: response?.status ?? 503, headers });
  return response.status === 204 ? new Response(null, { status: 204, headers })
    : Response.json(await response.json(), { headers });
}

export const GET = proxy;
export const PATCH = proxy;
export const POST = proxy;
