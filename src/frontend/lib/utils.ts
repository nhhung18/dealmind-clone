import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export const TIME_ZONE = "Asia/Ho_Chi_Minh";

/**
 * Định dạng ngày giờ chuẩn Việt Nam (UTC+7)
 * Ví dụ: "16:29:22 11/10/2026"
 */
export function formatDateTime(
  value: string | number | Date | null | undefined,
  fallback = "—"
): string {
  if (!value) return fallback;
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return fallback;
  return d.toLocaleString("vi-VN", {
    timeZone: TIME_ZONE,
    hour12: false,
  });
}

/**
 * Định dạng chỉ ngày chuẩn Việt Nam (UTC+7)
 * Ví dụ: "11/10/2026"
 */
export function formatDate(
  value: string | number | Date | null | undefined,
  fallback = "—"
): string {
  if (!value) return fallback;
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return fallback;
  return d.toLocaleDateString("vi-VN", {
    timeZone: TIME_ZONE,
  });
}

/**
 * Định dạng chỉ giờ chuẩn Việt Nam (UTC+7)
 * Ví dụ: "16:29:22"
 */
export function formatTime(
  value: string | number | Date | null | undefined,
  fallback = "—"
): string {
  if (!value) return fallback;
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return fallback;
  return d.toLocaleTimeString("vi-VN", {
    timeZone: TIME_ZONE,
    hour12: false,
  });
}

/**
 * Lấy chuỗi YYYY-MM-DD theo giờ Việt Nam (UTC+7) dùng cho input type="date"
 */
export function toLocalDateString(date = new Date()): string {
  const formatter = new Intl.DateTimeFormat("en-CA", {
    timeZone: TIME_ZONE,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  });
  return formatter.format(date);
}
