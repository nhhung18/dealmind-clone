import { backendUrl } from "@/lib/backend.server";

/**
 * Kiểm tra frontend có gọi được backend không. Gọi từ phía server để trình
 * duyệt chỉ nói chuyện với cùng origin — không phụ thuộc cấu hình CORS.
 */
export async function GET() {
  const started = Date.now();
  try {
    const response = await fetch(`${backendUrl()}/api/v1/ping`, {
      cache: "no-store",
      signal: AbortSignal.timeout(3000),
    });
    if (!response.ok) throw new Error(`Backend trả về ${response.status}`);
    const data = (await response.json()) as { status?: unknown; version?: unknown };
    if (data?.status !== "ok") throw new Error("Phản hồi ping không hợp lệ");
    return Response.json(
      {
        ok: true,
        latency_ms: Date.now() - started,
        // Git SHA lúc build image (deploy/vm/docker-compose.yml), để đối chiếu bản đang chạy với commit mới nhất
        version: process.env.APP_VERSION || "dev",
        backend_version: typeof data.version === "string" ? data.version : null,
      },
      { headers: { "Cache-Control": "no-store" } },
    );
  } catch {
    return Response.json(
      { ok: false, error: "Không gọi được backend.", version: process.env.APP_VERSION || "dev" },
      { status: 503, headers: { "Cache-Control": "no-store" } },
    );
  }
}
