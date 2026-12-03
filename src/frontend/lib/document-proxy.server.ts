import { backendUrl, forwardedFor } from "@/lib/backend.server";

/**
 * Chuyển một request nạp/đọc tài liệu sang backend, giữ bearer ở server. Dùng chung cho proxy
 * của lead (`/api/project-documents`) và admin (`/api/admin-documents`); route tự kiểm phiên.
 * Body tối đa ~10 MB file + phần multipart; file gốc tải về giữ nguyên kiểu và tên backend đặt.
 */
export async function forwardDocumentRequest(
  request: Request,
  backendPath: string,
  token: string,
  extraHeaders: Record<string, string> = {},
): Promise<Response> {
  const fail = (detail: string, status: number) => Response.json({ detail }, { status });
  try {
    let body: Uint8Array | undefined;
    if (request.method === "POST") {
      const reader = request.body?.getReader();
      const chunks: Uint8Array[] = [];
      let length = 0;
      if (reader) for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        length += value.length;
        if (length > 11 * 1024 * 1024) { await reader.cancel(); return fail("File vượt 10 MB", 413); }
        chunks.push(value);
      }
      body = new Uint8Array(length);
      let offset = 0;
      for (const chunk of chunks) { body.set(chunk, offset); offset += chunk.length; }
    }
    const headers = new Headers({ ...extraHeaders, ...forwardedFor(request.headers), Authorization: `Bearer ${token}` });
    const contentType = request.headers.get("content-type");
    if (contentType) headers.set("Content-Type", contentType);
    const res = await fetch(`${backendUrl()}${backendPath}${new URL(request.url).search}`, {
      method: request.method, headers, body: body as BodyInit | undefined,
      cache: "no-store", redirect: "error", signal: AbortSignal.timeout(60000),
    });
    const download = res.ok && backendPath.endsWith("/original");
    const out = new Headers({ "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff" });
    out.set("Content-Type", download ? res.headers.get("content-type") ?? "application/octet-stream" : "application/json");
    const disposition = res.headers.get("content-disposition");
    if (download && disposition) out.set("Content-Disposition", disposition);
    return new Response(res.body, { status: res.status, headers: out });
  } catch { return fail("Chưa kết nối được máy chủ. Tải lại danh sách để kiểm tra trước khi gửi lại.", 503); }
}
