"use server";

import { backendFetch } from "@/lib/backend.server";
import { getSession } from "@/lib/session.server";
import type { ActionResult } from "@/lib/admin-users";

export async function securityWrite(path: string, body?: unknown, method: "POST" | "DELETE" = "POST"): Promise<ActionResult & { data?: Record<string, unknown> }> {
  if (!/^(password|sessions\/[0-9a-f-]{36})$/.test(path)) return { ok: false, error: "Thao tác không hợp lệ." };
  const session = await getSession();
  if (!session) return { ok: false, error: "Cần đăng nhập lại." };
  const r = await backendFetch(`/api/v1/auth/security/${path}`, { method, body, token: session.token });
  const data = r?.status !== 204 ? await r?.json().catch(() => null) : null;
  if (!r?.ok) return { ok: false, error: typeof data?.detail === "string" ? data.detail : "Không thực hiện được. Kiểm tra kết nối và đăng nhập." };
  return { ok: true, data };
}

export async function activateAccount(token: string, password: string): Promise<ActionResult> {
  const r = await backendFetch("/api/v1/auth/activate", { method: "POST", body: { token, password } });
  if (r?.ok) return { ok: true };
  const d = await r?.json().catch(() => null);
  return { ok: false, error: typeof d?.detail === "string" ? d.detail : "Liên kết không hợp lệ / hết hạn hoặc không kết nối được máy chủ." };
}
