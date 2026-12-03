import { backendFetch } from "@/lib/backend.server";
import { getSession } from "@/lib/session.server";

export async function GET(_request: Request, { params }: { params: Promise<{ id: string }> }) {
  const session = await getSession();
  if (!session || session.role !== "admin") return Response.json({ error: "Không có quyền truy cập." }, { status: 403 });
  const { id } = await params;
  if (!/^[0-9a-f-]{36}$/i.test(id)) return Response.json({ error: "Mã yêu cầu không hợp lệ." }, { status: 422 });
  const r = await backendFetch(`/api/v1/platform/notices/${id}/statistics`, { token: session.token });
  if (!r?.ok) return Response.json({ error: "Không tìm thấy hoặc không tải được yêu cầu." }, { status: r?.status ?? 503 });
  return Response.json(await r.json(), { headers: { "Cache-Control": "no-store" } });
}
