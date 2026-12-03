import { forwardDocumentRequest } from "@/lib/document-proxy.server";
import { getSession } from "@/lib/session.server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
type Context = { params: Promise<{ path?: string[] }> };

async function proxy(request: Request, context: Context) {
  const fail = (detail: string, status: number) =>
    Response.json({ detail }, { status });
  const path = ((await context.params).path ?? []).join("/");
  const allowed =
    request.method === "GET"
      ? /^(?:sessions|[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})$/i
      : /^(?:import(?:\/sheets)?|trial)$/;
  if (!allowed.test(path)) return fail("Không có chức năng này", 404);
  if (
    request.method === "POST" &&
    request.headers.get("origin") !== new URL(request.url).origin
  ) {
    return fail("Nguồn yêu cầu không hợp lệ", 403);
  }
  const session = await getSession();
  if (!session) return fail("Bạn cần đăng nhập", 401);
  if (session.role !== "company_admin")
    return fail("Chỉ quản trị công ty được cấu hình khung đánh giá", 403);
  return forwardDocumentRequest(
    request,
    `/api/v1/admin/rubric/${path}`,
    session.token,
  );
}

export const GET = proxy;
export const POST = proxy;
