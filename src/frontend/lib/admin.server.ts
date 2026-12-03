import { pageGet } from "./page-data.server";

/** Đọc một API quản trị công ty (`/api/v1/admin…`) cho server component. */
export function adminGet<T>(path: string, what: string, options?: { revalidate?: number }): Promise<{ data: T | null; error?: string }> {
  return pageGet<T>(`/api/v1/admin${path}`, what, options);
}

/** Các path này ít thay đổi — revalidate 60 giây để giảm tải backend. */
const SLOW_CHANGE_PATHS = ["/rubric", "/settings", "/projects", "/personas"];

/** adminGet với TTL 60 giây cho data cấu hình (rubric, settings, projects, personas). */
export function adminGetCached<T>(path: string, what: string): Promise<{ data: T | null; error?: string }> {
  const revalidate = SLOW_CHANGE_PATHS.some((p) => path === p || path.startsWith(`${p}?`)) ? 60 : undefined;
  return adminGet<T>(path, what, { revalidate });
}
