import { revalidatePath } from "next/cache";
import type { ActionResult } from "./admin-users";
import { backendFetch } from "./backend.server";
import type { Role } from "./roles";
import { getSession } from "./session.server";

export const NOT_FOUND: ActionResult = { ok: false, error: "Không tìm thấy mục này — có thể đã bị xoá." };

const ROLE_NAME: Record<Role, string> = {
  admin: "quản trị hệ thống",
  company_admin: "quản trị công ty",
  lead: "trưởng nhóm",
  trainee: "sale",
};

/**
 * Thao tác ghi từ server action: gọi backend bằng token của người đang đăng nhập rồi
 * làm mới các trang bị ảnh hưởng. Kiểm vai trò ở đây chỉ để báo lỗi sớm — backend
 * mới là nơi quyết định quyền và tenant. Trả về JSON backend khi thành công.
 */
export async function backendWrite<T = unknown>(
  role: Role,
  method: "POST" | "PATCH" | "DELETE" | "PUT",
  path: string,
  body: unknown,
  pages: string[],
): Promise<ActionResult & { data?: T }> {
  const session = await getSession();
  if (!session || session.role !== role) {
    return { ok: false, error: `Bạn cần đăng nhập bằng tài khoản ${ROLE_NAME[role]}.` };
  }

  const res = await backendFetch(path, { method, token: session.token, body });
  if (!res) return { ok: false, error: "Không kết nối được máy chủ. Thử lại sau ít phút." };
  if (res.ok) {
    for (const page of pages) revalidatePath(page);
    const data = res.status === 204 ? undefined : ((await res.json().catch(() => undefined)) as T | undefined);
    return { ok: true, data };
  }

  if (res.status === 401) return { ok: false, error: "Phiên đăng nhập đã hết hạn. Tải lại trang để đăng nhập lại." };
  if (res.status === 403) return { ok: false, error: `Tài khoản của bạn không còn quyền ${ROLE_NAME[role]}.` };
  // 404/409/422 từ service là câu backend viết sẵn cho người đọc; 422 của FastAPI (dữ liệu sai kiểu) là mảng.
  const data: unknown = await res.json().catch(() => null);
  const detail = (data as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return { ok: false, status: res.status, error: `${detail}.` };
  if (res.status === 404) return NOT_FOUND;
  if (res.status === 422) return { ok: false, error: "Dữ liệu chưa hợp lệ — kiểm tra lại các ô bắt buộc và giới hạn độ dài." };
  return { ok: false, error: "Máy chủ đang gặp lỗi. Thử lại sau ít phút." };
}
