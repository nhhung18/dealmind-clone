import { getSession } from "@/lib/session.server";
import { backendFetch } from "@/lib/backend.server";

export async function POST(request: Request) {
  if (process.env.NODE_ENV === "production" && process.env.DEALMIND_OPEN_ALL_FEATURES !== "1") return Response.json({ error: "Cần xác thực thật trước khi bật fact-check công khai." }, { status: 503 });
  if (request.headers.get("origin") !== new URL(request.url).origin) return Response.json({ error: "Nguồn yêu cầu không hợp lệ." }, { status: 403 });
  const session = await getSession();
  if (!session || session.role !== "trainee") return Response.json({ error: "Bạn cần đăng nhập bằng tài khoản sale." }, { status: 401 });
  const body: unknown = await request.json().catch(() => null);
  if (!body || typeof body !== "object" || Array.isArray(body)) return Response.json({ error: "Dữ liệu không hợp lệ." }, { status: 400 });
  const input = body as Record<string, unknown>;
  const claim = typeof input.claim === "string" ? input.claim.trim() : "";
  if (Object.keys(input).some(f => !["claim", "session_date", "project_id"].includes(f)) || !claim || claim.length > 5000 || typeof input.project_id !== "string" || !input.project_id || input.project_id.length > 64 || typeof input.session_date !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(input.session_date)) return Response.json({ error: "Cần dự án, phát ngôn và ngày phiên hợp lệ." }, { status: 400 });
  const res = await backendFetch("/api/v1/trainee/fact-check", { method: "POST", token: session.token, body: { project_id: input.project_id, session_date: input.session_date, claim }, timeoutMs: 120000 });
  if (!res) return Response.json({ error: "Chưa thể kiểm chứng lúc này; thử lại sau." }, { status: 503 });
  if (!res.ok) return Response.json({ error: res.status === 404 ? "Không tìm thấy dự án được phân công." : "Không thể kiểm chứng phát ngôn lúc này." }, { status: res.status });
  return Response.json(await res.json(), { headers: { "Cache-Control": "no-store" } });
}
