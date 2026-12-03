import { forwardDocumentRequest } from "@/lib/document-proxy.server";
import { getSession } from "@/lib/session.server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
type Context = { params: Promise<{ path?: string[] }> };

/** Kho tài liệu của quản trị công ty; backend suy ra công ty từ tài khoản, không nhận từ request. */
async function proxy(request: Request, context: Context) {
  const fail = (detail: string, status: number) => Response.json({ detail }, { status });
  const path = ((await context.params).path ?? []).join("/");
  const allowed = request.method === "GET"
    ? /^[A-Za-z0-9_-]+\/[A-Za-z0-9_-]+\/original$/
    : /^(?:|preview)$/;
  if (!allowed.test(path)) return fail("Không có chức năng này", 404);
  if (request.method === "POST" && request.headers.get("origin") !== new URL(request.url).origin) {
    return fail("Nguồn yêu cầu không hợp lệ", 403);
  }
  const session = await getSession();
  if (!session) return fail("Bạn cần đăng nhập", 401);
  if (session.role !== "company_admin") return fail("Chỉ quản trị công ty được nạp tài liệu", 403);
  return forwardDocumentRequest(request, `/api/v1/admin/documents${path ? `/${path}` : ""}`, session.token);
}

export const GET = proxy;
export const POST = proxy;
