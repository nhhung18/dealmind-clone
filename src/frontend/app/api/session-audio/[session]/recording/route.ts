import { backendUrl, forwardedFor } from "@/lib/backend.server";
import { getSession } from "@/lib/session.server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
type Context = { params: Promise<{ session: string }> };

const POSITIVE_INT = /^[1-9]\d*$/;

/**
 * MP3 cả cuộc gọi (sale + khách AI), backend ghép sau khi phiên kết thúc: trưởng nhóm tải
 * phiên trong nhóm mình, sale tập sự tải phiên của chính mình.
 */
export async function GET(request: Request, context: Context) {
  const fail = (detail: string, status: number) => Response.json({ detail }, { status });
  const { session: sessionId } = await context.params;
  if (!POSITIVE_INT.test(sessionId)) return fail("Không có ghi âm này", 404);
  const session = await getSession();
  if (!session) return fail("Bạn cần đăng nhập", 401);
  const area = session.role === "lead" ? "lead" : session.role === "trainee" ? "trainee" : null;
  if (!area) return fail("Chỉ trưởng nhóm hoặc sale tập sự được nghe lại ghi âm", 403);
  try {
    // Lần đầu có thể đọc lại lời khách bằng TTS nên cho thời gian dài hơn ghi âm từng lượt.
    const res = await fetch(`${backendUrl()}/api/v1/${area}/sessions/${sessionId}/recording`, {
      headers: { Authorization: `Bearer ${session.token}`, ...forwardedFor(request.headers) }, cache: "no-store", redirect: "error",
      signal: AbortSignal.timeout(180_000),
    });
    const contentType = res.ok ? res.headers.get("content-type") ?? "audio/mpeg" : "application/json";
    return new Response(res.body, { status: res.status, headers: {
      "Content-Type": contentType, "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
      "X-Recording-Missing-Turns": res.headers.get("x-recording-missing-turns") ?? "0",
    } });
  } catch { return fail("Chưa kết nối được máy chủ", 503); }
}
