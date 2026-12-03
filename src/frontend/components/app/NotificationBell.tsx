"use client";

import { createContext, useCallback, useContext, useEffect, useId, useRef, useState, type ReactNode } from "react";
import { Bell, BellOff, CheckCheck, ChevronDown, ClipboardList, Info, MessageSquare, RefreshCw, SearchCheck, Trophy, TriangleAlert, X } from "lucide-react";
import { useRouter } from "next/navigation";
import type { Notice } from "@/lib/platform";
import { formatDateTime } from "@/lib/utils";
import { notificationPath, relativeTime, type NotificationList, type PersonalNotification } from "@/lib/notifications";

const button = "inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-muted transition-colors hover:bg-mist hover:text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal disabled:opacity-40";

type NotificationProps = {
  initialNotices: Notice[];
  storageKey: string;
  initialError?: string;
  initialPersonal?: PersonalNotification[];
  initialUnread?: number;
  initialHasMore?: boolean;
  initialPersonalError?: string;
};

const NotificationContext = createContext<NotificationProps | null>(null);

export function NotificationProvider({ value, children }: { value: NotificationProps | null; children: ReactNode }) {
  return <NotificationContext.Provider value={value}>{children}</NotificationContext.Provider>;
}

export function PageNotifications() {
  const props = useContext(NotificationContext);
  return props ? <NotificationBell key={props.storageKey} {...props} /> : null;
}

export default function NotificationBell({ initialNotices, initialError, initialPersonal, initialUnread = 0,
  initialHasMore = false, initialPersonalError }: NotificationProps) {
  const router = useRouter();
  const [notices, setNotices] = useState(initialNotices);
  const [error, setError] = useState(initialError);
  const [personal, setPersonal] = useState(initialPersonal ?? []);
  const [personalUnread, setPersonalUnread] = useState(initialUnread);
  const [hasMore, setHasMore] = useState(initialHasMore);
  const [personalError, setPersonalError] = useState(initialPersonalError);
  const [tab, setTab] = useState<"personal" | "system">(initialPersonal === undefined ? "system" : "personal");
  const [open, setOpen] = useState(false);
  const [expanded, setExpanded] = useState<string | null>(null);
  const [read, setRead] = useState<string[]>(initialNotices.filter(n => n.read_at).map(n => n.id));
  const [saving, setSaving] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const close = useRef<HTMLButtonElement>(null);
  const request = useRef<AbortController | null>(null);
  const writing = useRef(false);
  const writeRequest = useRef<AbortController | null>(null);
  const id = useId();
  const active = notices.filter(n => !n.cancelled_at && Date.parse(n.starts_at) <= Date.now() && Date.parse(n.expires_at) > Date.now());
  const systemUnread = active.filter(n => !read.includes(n.id)).length;
  const unread = systemUnread + personalUnread;
  const displayError = tab === "personal" ? personalError : error;
  const personalEnabled = initialPersonal !== undefined;

  const refresh = useCallback(async () => {
    if (writing.current) return;
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    setRefreshing(true);
    async function loadSystem() { try {
      const response = await fetch("/api/notices", { cache: "no-store", signal: controller.signal });
      if (controller.signal.aborted) return;
      if (response.status === 401 || response.status === 403) setNotices([]);
      if (!response.ok) throw new Error("notices-unavailable");
      const items: Notice[] = await response.json();
      if (!Array.isArray(items)) throw new Error("notices-invalid");
      if (!controller.signal.aborted) { setNotices(items); setRead(items.filter(n => n.read_at).map(n => n.id)); setError(undefined); }
    } catch {
      if (!controller.signal.aborted) setError("Chưa tải được thông báo mới. Bấm tải lại để thử lại.");
    } }
    async function loadPersonal() { try {
      const response = await fetch("/api/notifications", { cache: "no-store", signal: controller.signal });
      if (controller.signal.aborted) return;
      if (response.status === 401 || response.status === 403) { setPersonal([]); setPersonalUnread(0); setHasMore(false); }
      if (!response.ok) throw new Error("personal-unavailable");
      const data: NotificationList = await response.json();
      if (!Array.isArray(data.items) || !Number.isInteger(data.unread_count) || data.unread_count < 0)
        throw new Error("personal-invalid");
      if (!controller.signal.aborted) {
        setPersonal(data.items); setPersonalUnread(data.unread_count); setHasMore(data.has_more); setPersonalError(undefined);
      }
    } catch {
      if (!controller.signal.aborted) setPersonalError("Chưa tải được thông báo cá nhân. Bấm tải lại để thử lại.");
    } }
    await Promise.all([loadSystem(), loadPersonal()]);
    if (!controller.signal.aborted) setRefreshing(false);
  }, []);

  useEffect(() => {
    const update = () => { if (!document.hidden) void refresh(); };
    // The app layout survives client navigation; its initial inbox snapshot can be stale on a new page.
    if (personalEnabled) update();
    const timer = window.setInterval(update, 60_000);
    window.addEventListener("focus", update);
    document.addEventListener("visibilitychange", update);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener("focus", update);
      document.removeEventListener("visibilitychange", update);
      request.current?.abort();
      writeRequest.current?.abort();
    };
  }, [refresh, personalEnabled]);

  useEffect(() => {
    if (!open) return;
    close.current?.focus();
    const outside = (event: PointerEvent) => { if (!root.current?.contains(event.target as Node)) setOpen(false); };
    const escape = (event: KeyboardEvent) => {
      if (event.key === "Escape") { setOpen(false); trigger.current?.focus(); }
    };
    document.addEventListener("pointerdown", outside);
    document.addEventListener("keydown", escape);
    return () => { document.removeEventListener("pointerdown", outside); document.removeEventListener("keydown", escape); };
  }, [open]);

  async function markRead(noticeId?: string) {
    if (writing.current) return;
    writing.current = true;
    request.current?.abort();
    setRefreshing(false);
    setSaving(true);
    try {
      const response = await fetch("/api/notices", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(noticeId ? { id: noticeId } : { all: true }) });
      if (!response.ok) throw new Error("read-failed");
      setRead(current => [...new Set([...current, ...(noticeId ? [noticeId] : active.map(n => n.id))])]);
      setError(undefined);
    } catch { setError("Chưa lưu được trạng thái đã đọc. Vui lòng thử lại."); }
    finally { writing.current = false; setSaving(false); }
  }

  async function markPersonalRead(notification?: PersonalNotification): Promise<boolean> {
    if (writing.current) return false;
    if (notification?.is_read) return true;
    writing.current = true;
    request.current?.abort();
    setRefreshing(false); setSaving(true);
    const controller = new AbortController();
    writeRequest.current = controller;
    try {
      const response = await fetch(notification ? `/api/notifications/${notification.id}/read` : "/api/notifications/mark-all-read",
        { method: notification ? "PATCH" : "POST", signal: controller.signal });
      if (response.status !== 204 || controller.signal.aborted) throw new Error("read-failed");
      const now = new Date().toISOString();
      setPersonal(current => current.map(n => !notification || n.id === notification.id ? { ...n, is_read: true, read_at: n.read_at ?? now } : n));
      setPersonalUnread(current => notification ? Math.max(0, current - 1) : 0);
      setPersonalError(undefined);
      return true;
    } catch { if (!controller.signal.aborted) setPersonalError("Chưa lưu được trạng thái đã đọc. Vui lòng thử lại."); return false; }
    finally { writing.current = false; setSaving(false); }
  }

  async function loadMore() {
    if (writing.current || refreshing) return;
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    setRefreshing(true);
    try {
      const response = await fetch(`/api/notifications?offset=${personal.length}`, { cache: "no-store", signal: controller.signal });
      if (controller.signal.aborted) return;
      if (response.status === 401 || response.status === 403) { setPersonal([]); setPersonalUnread(0); setHasMore(false); }
      if (!response.ok) throw new Error("load-failed");
      const data: NotificationList = await response.json();
      if (!Array.isArray(data.items) || !Number.isInteger(data.unread_count) || data.unread_count < 0) throw new Error("invalid-list");
      if (!controller.signal.aborted) {
        setPersonal(current => [...current, ...data.items.filter(n => !current.some(old => old.id === n.id))]);
        setPersonalUnread(data.unread_count); setHasMore(data.has_more); setPersonalError(undefined);
      }
    } catch { if (!controller.signal.aborted) setPersonalError("Chưa tải được thông báo tiếp theo. Vui lòng thử lại."); }
    finally { if (!controller.signal.aborted) setRefreshing(false); }
  }

  return <div ref={root} className="relative z-40 shrink-0" onBlur={event => {
    if (event.relatedTarget && !event.currentTarget.contains(event.relatedTarget as Node)) setOpen(false);
  }}>
    <button ref={trigger} type="button" aria-label={unread ? `Thông báo, ${unread} chưa đọc` : "Thông báo"}
      aria-haspopup="dialog" aria-expanded={open} aria-controls={id}
      className={`${button} relative border border-line bg-paper text-ink2 hover:border-teal-edge${unread > 0 ? " bell-swing" : ""}`}
      onClick={() => { setOpen(!open); if (!open) void refresh(); }}>
      <Bell className="h-[18px] w-[18px]" strokeWidth={1.8} aria-hidden="true" />
      {unread > 0 && <span aria-hidden="true" className="absolute -right-1.5 -top-1.5 min-w-4 rounded-full bg-teal px-1 text-center font-mono text-[14px] leading-4 font-bold text-paper ring-2 ring-paper">{unread}</span>}
    </button>
    {open && <section id={id} role="dialog" aria-labelledby={`${id}-title`}
      className="notification-popover absolute right-0 top-full mt-3 w-[min(380px,calc(100vw-64px))] overflow-hidden rounded-2xl border border-line bg-paper shadow-lg">
      <header className="flex items-center justify-between gap-2 border-b border-line-soft px-4 py-3">
        <div><h2 id={`${id}-title`} className="text-sm font-semibold text-ink">Thông báo</h2>
          <p className="mt-0.5 text-xs text-muted">{unread ? `${unread} thông báo chưa đọc` : "Bạn đã xem tất cả thông báo"}</p></div>
        <div className="flex items-center gap-1">
          <button type="button" className={button} aria-label="Tải lại thông báo" disabled={refreshing} onClick={() => void refresh()}>
            <RefreshCw className={`h-4 w-4 ${refreshing ? "motion-safe:animate-spin" : ""}`} aria-hidden="true" /></button>
          <button ref={close} type="button" className={button} aria-label="Đóng thông báo" onClick={() => { setOpen(false); trigger.current?.focus(); }}><X className="h-4 w-4" aria-hidden="true" /></button>
        </div>
      </header>
      <div role="group" aria-label="Loại thông báo" className="flex gap-1 border-b border-line-soft p-2">
        {([ ["personal", "Thông báo cá nhân", personalUnread], ["system", "Thông báo hệ thống", systemUnread] ] as const).map(([key, label, count]) =>
          <button key={key} type="button" aria-pressed={tab === key} onClick={() => { setTab(key); setExpanded(null); }}
            className={`flex-1 rounded-lg px-2 py-2 text-xs font-medium focus-visible:outline-2 focus-visible:outline-teal ${tab === key ? "bg-teal-soft text-teal" : "text-muted hover:bg-mist"}`}>
            {label}{count > 0 && <span className="ml-1 font-mono">({count})</span>}
          </button>)}
      </div>
      {displayError && <p role="alert" className="border-b border-warn-edge bg-warn-soft px-4 py-3 text-xs leading-relaxed text-warn-hi">{displayError} Danh sách bên dưới có thể chưa cập nhật.</p>}
      <div className="max-h-[min(60dvh,440px)] overflow-y-auto overscroll-contain">
        {tab === "personal" ? personal.length === 0 ? <div className="flex flex-col items-center px-6 py-10 text-center">
          <BellOff className="mb-3 h-6 w-6 text-muted" aria-hidden="true" />
          <p className="text-sm font-medium text-ink">{personalError ? "Chưa tải được thông báo" : "Chưa có thông báo cá nhân"}</p>
          <p className="mt-1.5 text-xs leading-relaxed text-muted">Bài luyện, góp ý và kết quả chấm điểm sẽ xuất hiện tại đây.</p>
        </div> : <ul className="divide-y divide-line-soft">{personal.map(n => {
          const CategoryIcon = { assignment: ClipboardList, feedback: MessageSquare, review: SearchCheck, scoring: Trophy, system_alert: TriangleAlert }[n.category] ?? Info;
          const label = { assignment: "Bài luyện", feedback: "Góp ý", review: "Thẩm định", scoring: "Điểm số", system_alert: "Hệ thống" }[n.category];
          return <li key={n.id}><button type="button" disabled={saving}
            className={`flex w-full gap-3 px-4 py-4 text-left hover:bg-mist focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-teal disabled:opacity-60 ${n.is_read ? "bg-paper" : "bg-teal-soft/50"}`}
            onClick={async () => {
              if (!await markPersonalRead(n)) return;
              const path = notificationPath(n.action_url);
              if (path) { setOpen(false); router.push(path); }
              else setExpanded(expanded === n.id ? null : n.id);
            }}>
            <span className="mt-0.5 grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-teal-soft text-teal"><CategoryIcon className="h-4 w-4" aria-hidden="true" /></span>
            <span className="min-w-0 flex-1">
              <span className="flex items-start justify-between gap-2"><span className="break-words text-sm font-semibold leading-snug text-ink">{n.title}</span>
                {!n.is_read && <span aria-label="Chưa đọc" className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-teal" />}</span>
              <span className={`mt-1 block whitespace-pre-wrap break-words text-xs leading-relaxed text-muted ${expanded === n.id ? "" : "line-clamp-2"}`}>{n.body}</span>
              <span className="mt-2 flex gap-2 text-[14px] text-muted"><span>{label}</span><span aria-hidden="true">·</span>
                <time dateTime={n.created_at} title={formatDateTime(n.created_at)}>{relativeTime(n.created_at)}</time></span>
            </span>
          </button></li>;
        })}</ul> : active.length === 0 ? <div className="flex flex-col items-center px-6 py-10 text-center">
          <span className="mb-3 grid h-11 w-11 place-items-center rounded-xl bg-mist text-muted"><BellOff className="h-5 w-5" strokeWidth={1.5} aria-hidden="true" /></span>
          <p className="text-sm font-medium text-ink">{error ? "Chưa tải được thông báo" : "Chưa có thông báo"}</p>
          <p className="mt-1.5 max-w-[28ch] text-xs leading-relaxed text-muted">Thông báo vận hành và bảo trì từ nền tảng sẽ xuất hiện tại đây.</p>
        </div> : <ul className="divide-y divide-line-soft">{active.map(n => {
          const isRead = read.includes(n.id), isExpanded = expanded === n.id;
          const LevelIcon = n.level === "info" ? Info : TriangleAlert;
          const tone = n.level === "critical" ? "bg-flag-soft text-flag" : n.level === "warning" ? "bg-warn-soft text-warn" : "bg-teal-soft text-teal";
          return <li key={n.id}>
            <button type="button" aria-expanded={isExpanded} aria-controls={`${id}-${n.id}`} className={`flex w-full gap-3 px-4 py-4 text-left transition-colors hover:bg-mist focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-teal ${isRead ? "bg-paper" : "bg-teal-soft/50"}`}
              onClick={() => { setExpanded(isExpanded ? null : n.id); if (!isExpanded) void markRead(n.id); }}>
              <span className={`mt-0.5 grid h-8 w-8 shrink-0 place-items-center rounded-lg ${tone}`}><LevelIcon className="h-4 w-4" aria-hidden="true" /></span>
              <span className="min-w-0 flex-1">
                <span className="flex items-start justify-between gap-2"><span className="break-words text-sm leading-snug font-semibold text-ink">{n.title}</span>
                  {!isRead && <span aria-label="Chưa đọc" className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-teal" />}</span>
                {!isExpanded && <span className="mt-1 block line-clamp-2 break-words text-xs leading-relaxed text-muted">{n.body}</span>}
                <span className="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1 text-[14px] text-muted">
                  <span>{n.level === "critical" ? "Sự cố" : n.level === "warning" ? "Bảo trì" : "Thông tin"}</span><span aria-hidden="true">·</span>
                  <time dateTime={n.starts_at} title={formatDateTime(n.starts_at)}>{relativeTime(n.starts_at)}</time>
                  <ChevronDown className={`ml-auto h-3.5 w-3.5 transition-transform ${isExpanded ? "rotate-180" : ""}`} aria-hidden="true" />
                </span>
              </span>
            </button>
            {isExpanded && <div id={`${id}-${n.id}`} className="px-4 pb-4 pl-[60px]"><p className="whitespace-pre-wrap break-words text-[14px] leading-relaxed text-ink2">{n.body}</p><p className="mt-3 text-[14px] text-muted">{n.tenant_id ? "Gửi đến công ty của bạn" : "Gửi đến toàn hệ thống"}</p></div>}
          </li>;
        })}</ul>}
        {tab === "personal" && hasMore && <button type="button" disabled={refreshing || saving} onClick={() => void loadMore()}
          className="w-full px-4 py-3 text-xs font-medium text-teal hover:bg-mist disabled:text-muted">Xem thêm thông báo</button>}
      </div>
      {(tab === "personal" ? personal.length > 0 : active.length > 0) && <footer className="border-t border-line-soft px-4 py-3">
        <button type="button" disabled={!(tab === "personal" ? personalUnread : systemUnread) || saving}
          onClick={() => { if (tab === "personal") void markPersonalRead(); else void markRead(); }} className="inline-flex items-center gap-2 text-xs font-medium text-teal transition-colors hover:text-teal-hi disabled:text-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal"><CheckCheck className="h-4 w-4" aria-hidden="true" />Đánh dấu tất cả đã đọc</button>
      </footer>}

    </section>}
  </div>;
}
