import { redirect } from "next/navigation";
import { backendFetch } from "./backend.server";
import { getSession } from "./session.server";

/**
 * Đọc một API backend bằng token của người đang đăng nhập (server component).
 * Không ném lỗi: trả `error` là câu người dùng đọc được để trang tự hiển thị.
 * Truyền `revalidate` (giây) cho data ít thay đổi để tận dụng Next.js Data Cache.
 */
export async function pageGet<T>(path: string, what: string, options?: { revalidate?: number; timeoutMs?: number }): Promise<{ data: T | null; error?: string }> {
  const session = await getSession();
  if (!session) redirect("/login");

  const res = await backendFetch(path, { token: session.token, revalidate: options?.revalidate, timeoutMs: options?.timeoutMs });
  if (res?.ok) {
    try { return { data: (await res.json()) as T }; }
    catch { return { data: null, error: `Dữ liệu ${what} từ backend không hợp lệ. Thử tải lại trang.` }; }
  }
  if (!res) return { data: null, error: `Không kết nối được backend nên chưa tải được ${what}.` };
  if (res.status === 401) redirect("/api/auth/expired");
  if (res.status === 403) {
    return { data: null, error: "Phiên của bạn không có quyền xem mục này. Đăng xuất rồi đăng nhập lại." };
  }
  if (res.status === 404) return { data: null, error: `Không tìm thấy ${what}; mục này có thể đã bị xóa hoặc không thuộc phạm vi của bạn.` };
  return { data: null, error: `Backend trả lỗi khi tải ${what}.` };
}
