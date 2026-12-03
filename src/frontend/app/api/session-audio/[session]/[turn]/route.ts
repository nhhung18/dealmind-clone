import { backendUrl } from "@/lib/backend.server";
import { getSession } from "@/lib/session.server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
type Context = { params: Promise<{ session: string; turn: string }> };

const POSITIVE_INT = /^[1-9]\d*$/;

/**
 * Nghe lại ghi âm một lượt sale: trưởng nhóm nghe phiên trong nhóm mình, sale tập sự
 * nghe phiên của chính mình. Backend kiểm quyền sở hữu/phạm vi theo từng vai trò.
 */
export async function GET(_request: Request, context: Context) {
  const fail = (detail: string, status: number) => Response.json({ detail }, { status });
  const { session: sessionId, turn } = await context.params;
  if (!POSITIVE_INT.test(sessionId) || !POSITIVE_INT.test(turn)) return fail("Không có ghi âm này", 404);
  const session = await getSession();
  if (!session) return fail("Bạn cần đăng nhập", 401);
  const area = session.role === "lead" ? "lead" : session.role === "trainee" ? "trainee" : null;
  if (!area) return fail("Chỉ trưởng nhóm hoặc sale tập sự được nghe lại ghi âm", 403);
  try {
    const res = await fetch(`${backendUrl()}/api/v1/${area}/sessions/${sessionId}/turns/${turn}/audio`, {
      headers: { Authorization: `Bearer ${session.token}` }, cache: "no-store", redirect: "error",
      signal: AbortSignal.timeout(60_000),
    });
    const contentType = res.ok ? res.headers.get("content-type") ?? "application/octet-stream" : "application/json";
    return new Response(res.body, { status: res.status, headers: {
      "Content-Type": contentType, "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
    } });
  } catch { return fail("Chưa kết nối được máy chủ", 503); }
}
