"use server";

import { backendWrite } from "@/lib/write.server";
import type { ActionResult } from "@/lib/admin-users";

/**
 * Thao tác của quản trị hệ thống: công ty và tài khoản quản trị công ty. Không có thao tác
 * nào trên dữ liệu nội bộ công ty — việc đó do quản trị công ty làm ở khu `/cong-ty`.
 */

const UUID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;
const NOT_FOUND: ActionResult = { ok: false, error: "Không tìm thấy tài khoản này." };

const seg = (value: string) => encodeURIComponent(value);
const companyPages = (id: string) => ["/admin", "/admin/cong-ty", `/admin/cong-ty/${seg(id)}`];

export async function platformWrite<T = unknown>(path: string, method: "POST" | "PATCH" | "DELETE", body: unknown): Promise<ActionResult & { data?: T }> {
  if (!path.startsWith("/api/v1/platform/") || path.includes("..") || path.includes("//") || !/^[A-Za-z0-9_./%:-]+$/.test(path)) {
    return { ok: false, error: "Đường dẫn thao tác không hợp lệ." };
  }
  return backendWrite<T>("admin", method, path, body, ["/admin", "/admin/cong-ty", "/admin/su-dung", "/admin/van-hanh", "/admin/nhat-ky", "/admin/goi-dich-vu", "/admin/thong-bao", "/admin/quan-tri-vien"]);
}

export async function createCompany(input: {
  id: string; name: string; admin_email: string; admin_name: string; admin_password: string;
}): Promise<ActionResult> {
  return backendWrite("admin", "POST", "/api/v1/platform/tenants", input, ["/admin", "/admin/cong-ty"]);
}

export async function updateCompany(id: string, input: { name?: string; is_active?: boolean }): Promise<ActionResult> {
  return backendWrite("admin", "PATCH", `/api/v1/platform/tenants/${seg(id)}`, input, companyPages(id));
}

export async function createCompanyAdmin(
  company: string,
  input: { email: string; full_name: string; password: string },
): Promise<ActionResult> {
  return backendWrite("admin", "POST", `/api/v1/platform/tenants/${seg(company)}/admins`, input, companyPages(company));
}

export async function updateCompanyAdmin(
  company: string,
  userId: string,
  patch: { email?: string; full_name?: string; is_active?: boolean },
): Promise<ActionResult> {
  if (!UUID.test(userId)) return NOT_FOUND;
  return backendWrite("admin", "PATCH", `/api/v1/platform/tenants/${seg(company)}/admins/${userId}`, patch, companyPages(company));
}

export async function resetCompanyAdminPassword(company: string, userId: string, password: string): Promise<ActionResult> {
  if (!UUID.test(userId)) return NOT_FOUND;
  return backendWrite(
    "admin", "POST", `/api/v1/platform/tenants/${seg(company)}/admins/${userId}/reset-password`, { password },
    companyPages(company),
  );
}
