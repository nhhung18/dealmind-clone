import { headers } from "next/headers";
import { unstable_rethrow } from "next/navigation";

/**
 * Gọi backend FastAPI từ code phía server (route handler, server action,
 * server component). Trình duyệt không gọi backend trực tiếp — mọi lời gọi đi
 * qua Next để giữ token và khoá ở server.
 */
export function backendUrl(): string {
  return (
    process.env.BACKEND_URL ||
    process.env.FACT_CHECK_BACKEND_URL ||
    "http://127.0.0.1:8000"
  ).replace(/\/$/, "");
}

/**
 * IP thật của người dùng (Caddy đặt X-Forwarded-For) chuyển tiếp cho backend để giới hạn
 * token AI của tài khoản test theo IP. Backend chỉ tin header này từ proxy nội bộ.
 */
export function forwardedFor(incoming: Pick<Headers, "get">): Record<string, string> {
  const ip = incoming.get("x-forwarded-for")?.split(",")[0]?.trim() || incoming.get("x-real-ip")?.trim();
  return ip ? { "X-Forwarded-For": ip } : {};
}

async function requestIp(): Promise<Record<string, string>> {
  try {
    return forwardedFor(await headers());
  } catch (error) {
    unstable_rethrow(error);
    return {}; // ngoài request (build, script)
  }
}

/**
 * `null` khi không kết nối được backend (tắt, sai địa chỉ, quá thời gian).
 * Không gửi công ty: backend suy ra công ty từ tài khoản của token.
 */
export async function backendFetch(
  path: string,
  init: { method?: string; token?: string; body?: unknown; timeoutMs?: number; revalidate?: number } = {},
): Promise<Response | null> {
  try {
    // Fetch có cache dùng chung cho mọi người nên không gắn IP (và không ép trang thành dynamic)
    const ip = init.revalidate === undefined ? await requestIp() : {};
    return await fetch(`${backendUrl()}${path}`, {
      method: init.method ?? "GET",
      headers: {
        ...ip,
        ...(init.body === undefined ? {} : { "Content-Type": "application/json" }),
        ...(init.token ? { Authorization: `Bearer ${init.token}` } : {}),
      },
      body: init.body === undefined ? undefined : JSON.stringify(init.body),
      ...(init.revalidate !== undefined
        ? { next: { revalidate: init.revalidate } }
        : { cache: "no-store" }),
      signal: AbortSignal.timeout(init.timeoutMs ?? 8000),
    });
  } catch {
    return null;
  }
}
