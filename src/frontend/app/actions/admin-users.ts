"use server";

import { revalidatePath } from "next/cache";
import type { ActionResult } from "@/lib/admin-users";
import { backendFetch } from "@/lib/backend.server";
import type { CompanyRole } from "@/lib/roles";
import { getSession } from "@/lib/session.server";
import type { QuotaSnapshot } from "@/lib/platform";

const UUID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

/**
 * Gọi API quản trị tài khoản bằng token của quản trị công ty đang đăng nhập — luôn trong
 * công ty của họ. Backend mới là nơi quyết định quyền — kiểm vai trò ở đây chỉ để báo lỗi sớm.
 */
async function call(method: "POST" | "PATCH", path: string, body: unknown): Promise<ActionResult> {
  const session = await getSession();
  if (!session || session.role !== "company_admin") {
    return { ok: false, error: "Bạn cần đăng nhập bằng tài khoản quản trị công ty." };
  }

  const res = await backendFetch(`/api/v1/admin/users${path}`, { method, token: session.token, body });
  if (!res) return { ok: false, error: "Không kết nối được máy chủ. Thử lại sau ít phút." };
  if (res.ok) {
    revalidatePath("/cong-ty/nguoi-dung");
    return { ok: true };
  }

  if (res.status === 401) return { ok: false, error: "Phiên đăng nhập đã hết hạn. Tải lại trang để đăng nhập lại." };
  if (res.status === 403) return { ok: false, error: "Tài khoản của bạn không còn quyền quản trị công ty." };
  if (res.status === 404) return { ok: false, error: "Không tìm thấy người dùng này." };
  if (res.status === 409 || res.status === 429) {
    // 409 là lỗi nghiệp vụ backend viết sẵn cho người đọc (trùng email, tự khoá chính mình).
    const data: unknown = await res.json().catch(() => null);
    const detail = (data as { detail?: unknown } | null)?.detail;
    return { ok: false, status: res.status, error: typeof detail === "string" ? `${detail}.` : "Thao tác bị từ chối." };
  }
  if (res.status === 422) {
    return { ok: false, error: "Dữ liệu chưa hợp lệ: email đúng dạng, họ tên từ 2 ký tự, mật khẩu từ 8 ký tự." };
  }
  return { ok: false, error: "Máy chủ đang gặp lỗi. Thử lại sau ít phút." };
}

/** Kiểm tra mới nhất khi bấm thêm/mở khóa; API ghi vẫn kiểm tra lại dưới khóa tenant. */
export async function checkUserCapacity(): Promise<ActionResult> {
  const session = await getSession();
  if (!session || session.role !== "company_admin") return { ok: false, error: "Bạn cần đăng nhập bằng tài khoản quản trị công ty." };
  const res = await backendFetch("/api/v1/auth/quota", { token: session.token });
  const quota: QuotaSnapshot | null = res?.ok ? await res.json().catch(() => null) : null;
  const metric = quota?.metrics?.active_users;
  if (!metric || metric.used === null || metric.status === "unknown") return { ok: false, error: "Chưa kiểm tra được hạn mức tài khoản. Vui lòng thử lại." };
  if (metric.limit !== null && Number(metric.used) >= Number(metric.limit)) return {
    ok: false, status: 429,
    error: `Đã hết hạn mức tài khoản hoạt động của công ty (${metric.used}/${metric.limit}). Tài khoản bị khóa không tính vào hạn mức.`,
  };
  return { ok: true };
}

export async function createUser(input: {
  email: string;
  full_name: string;
  role: CompanyRole;
  password: string;
}): Promise<ActionResult> {
  return call("POST", "", input);
}

export async function updateUser(
  id: string,
  patch: { email?: string; full_name?: string; role?: CompanyRole; is_active?: boolean },
): Promise<ActionResult> {
  if (!UUID.test(id)) return { ok: false, error: "Không tìm thấy người dùng này." };
  return call("PATCH", `/${id}`, patch);
}

export async function resetUserPassword(id: string, password: string): Promise<ActionResult> {
  if (!UUID.test(id)) return { ok: false, error: "Không tìm thấy người dùng này." };
  return call("POST", `/${id}/reset-password`, { password });
}
