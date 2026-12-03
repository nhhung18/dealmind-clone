import { backendFetch } from "@/lib/backend.server";
import { getSession } from "@/lib/session.server";

export async function POST(request: Request, context: { params: Promise<{ action: string }> }) {
  const headers = { "Cache-Control": "private, no-store" };
  if (request.headers.get("origin") !== new URL(request.url).origin) return Response.json({ error: "Nguồn yêu cầu không hợp lệ." }, { status: 403, headers });
  const session = await getSession();
  if (!session) return Response.json({ error: "Cần đăng nhập lại." }, { status: 401, headers });
  if (session.role !== "company_admin") return Response.json({ error: "Chỉ quản trị công ty được quản lý thanh toán." }, { status: 403, headers });
  const { action } = await context.params;
  if (!["checkout", "portal", "refresh", "upgrade"].includes(action)) return Response.json({ error: "Thao tác không hợp lệ." }, { status: 404, headers });
  const body = await request.json().catch(() => null);
  if (!body || typeof body !== "object" || Array.isArray(body)) return Response.json({ error: "Yêu cầu không hợp lệ." }, { status: 422, headers });
  const response = await backendFetch(`/api/v1/billing/${action}`, { method: "POST", token: session.token, body, timeoutMs: 60000 });
  if (!response) return Response.json({ error: "Không kết nối được Stripe. Vui lòng thử lại." }, { status: 503, headers });
  const result = await response.json().catch(() => null);
  if (!response.ok) return Response.json({ error: typeof result?.detail === "string" ? result.detail : "Chưa hoàn tất thao tác thanh toán." }, { status: response.status, headers });
  return Response.json(result, { headers });
}
