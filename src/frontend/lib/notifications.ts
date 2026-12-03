export type PersonalNotification = {
  id: string;
  tenant_id: string;
  recipient_id: string;
  sender_id: string | null;
  category: "assignment" | "feedback" | "review" | "scoring" | "system_alert";
  title: string;
  body: string;
  action_url: string | null;
  reference_type: string | null;
  reference_id: string | null;
  is_read: boolean;
  read_at: string | null;
  created_at: string;
};

export type NotificationList = {
  items: PersonalNotification[];
  unread_count: number;
  limit: number;
  offset: number;
  has_more: boolean;
};

export function relativeTime(value: string, now = Date.now()): string {
  const elapsed = Math.max(0, now - Date.parse(value));
  if (!Number.isFinite(elapsed)) return "";
  const minutes = Math.floor(elapsed / 60_000);
  if (minutes < 1) return "Vừa xong";
  if (minutes < 60) return `${minutes} phút trước`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours} giờ trước`;
  const days = Math.floor(hours / 24);
  if (days === 1) return "Hôm qua";
  if (days < 7) return `${days} ngày trước`;
  return new Intl.DateTimeFormat("vi-VN", { timeZone: "Asia/Ho_Chi_Minh", dateStyle: "short" }).format(new Date(value));
}

export function notificationPath(value: string | null): string | null {
  // Navigation is limited to application pages, including for old/corrupt stored notifications.
  if (!value?.startsWith("/") || /[\\\s\u0000-\u001f]/.test(value)) return null;
  try {
    const target = new URL(value, "https://dealmind.invalid");
    return target.origin === "https://dealmind.invalid" && /^\/(trainee|lead|cong-ty|admin)(?:\/|$)/.test(target.pathname)
      ? `${target.pathname}${target.search}${target.hash}` : null;
  } catch { return null; }
}
