import { redirect } from "next/navigation";
import { headers } from "next/headers";
import { ROLE_META } from "@/lib/roles";
import type { Notice } from "@/lib/platform";
import type { NotificationList } from "@/lib/notifications";
import AppShell from "@/components/app/AppShell";
import QuotaDialog from "@/components/app/QuotaDialog";
import { NotificationProvider } from "@/components/app/NotificationBell";
import { backendFetch } from "@/lib/backend.server";
import { getSession } from "@/lib/session.server";

/**
 * Khung khu vực đã đăng nhập. Middleware đã chặn người chưa đăng nhập,
 * đây là lớp chặn thứ hai phòng khi matcher bị sửa sót.
 */
export default async function AppLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  const session = await getSession();
  if (!session) redirect("/login");

  // Cookie chỉ chứng minh "đã từng đăng nhập". Hỏi lại backend để tài khoản bị
  // khoá, bị đặt lại mật khẩu hay đổi vai trò mất quyền ngay, không chờ cookie
  // hết hạn. Backend không phản hồi thì cho qua — footer đã báo mất kết nối.
  const me = await backendFetch("/api/v1/auth/me", { token: session.token, timeoutMs: 4000 });
  let liveUser: { role?: string; email?: string; tenant_id?: string; tenant_name?: string | null; platform_access?: string; must_change_password?: boolean } | null = null;
  if (me) {
    const live = me.ok ? await me.json().catch(() => null) : null;
    liveUser = live;
    if (me.status === 401 || (live && (live.role !== session.role || live.email !== session.email))) {
      redirect("/api/auth/expired");
    }
  }
  const securityPath = `${ROLE_META[session.role].home}/bao-mat`;
  const path = (await headers()).get("x-dealmind-path");
  if (liveUser?.must_change_password && path && path !== securityPath) redirect(securityPath);
  const [noticeResponse, personalResponse] = liveUser && !liveUser.must_change_password
    ? await Promise.all([
      backendFetch("/api/v1/auth/notices", { token: session.token, timeoutMs: 3000 }),
      backendFetch("/api/v1/notifications", { token: session.token, timeoutMs: 3000 }),
    ]) : [null, null];
  const notices: Notice[] = noticeResponse?.ok ? await noticeResponse.json() : [];
  const personal: NotificationList | null = personalResponse?.ok ? await personalResponse.json().catch(() => null) : null;

  const consoleClass = session.role === "company_admin" ? " company-console bg-canvas" : session.role === "admin" ? " platform-console bg-canvas" : "";

  return (
    <div className="lg:flex min-h-dvh bg-canvas">
      <NotificationProvider value={liveUser && !liveUser.must_change_password ? {
        initialNotices: notices,
        initialPersonal: personal?.items ?? [],
        initialUnread: personal?.unread_count ?? 0,
        initialHasMore: personal?.has_more ?? false,
        initialPersonalError: personal ? undefined : "Chưa tải được thông báo cá nhân. Bấm tải lại để thử lại.",
        storageKey: `dealmind:notices:${JSON.stringify([liveUser.tenant_id, session.email])}`,
        initialError: noticeResponse?.ok ? undefined : "Chưa tải được thông báo. Bấm tải lại để thử lại.",
      } : null}>
        <AppShell
          role={session.role}
          name={session.name}
          email={session.email}
          platformAccess={liveUser?.platform_access}
          consoleClass={consoleClass}
        >
          <main className="flex-1">{children}</main>
          {session.role !== "admin" && <QuotaDialog role={session.role} />}
        </AppShell>
      </NotificationProvider>
    </div>
  );
}
