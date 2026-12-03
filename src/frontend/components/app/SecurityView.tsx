"use client";

import { useState, useTransition } from "react";
import { securityWrite } from "@/app/actions/security";
import { logout } from "@/app/actions/auth";
import type { ActionResult } from "@/lib/admin-users";
import { formatDateTime } from "@/lib/utils";
import PageShell from "./PageShell";
import { BTN_PRIMARY, BTN_SECONDARY, Feedback, LoadError, TextField } from "./admin/form";

export type SecurityFlags = { must_change_password: boolean };
export type SecuritySession = { id: string; created_at: string; expires_at: string; current: boolean };

export default function SecurityView({ flags, sessions, error }: { flags: SecurityFlags | null; sessions: SecuritySession[]; error?: string }) {
  const [pending, start] = useTransition();
  const [result, setResult] = useState<ActionResult | null>(null);
  const [revoked, setRevoked] = useState<string[]>([]);
  const [ended, setEnded] = useState(false);
  function submit(path: string, body: unknown, done?: (data: Record<string, unknown>) => void) {
    start(async () => { const r = await securityWrite(path, body); setResult(r); if (r.ok) done?.(r.data ?? {}); });
  }
  return <PageShell title="Bảo mật tài khoản" desc="Quản lý mật khẩu và phiên đăng nhập của chính bạn."><LoadError message={error} /><Feedback result={result} />
    {flags?.must_change_password && <p className="mb-4 rounded border border-flag-edge bg-flag-soft p-3 text-sm text-flag">Hoàn tất đổi mật khẩu trước khi sử dụng chức năng khác.</p>}
    {ended ? <div className="card space-y-3 p-5"><p>Thay đổi bảo mật đã lưu. Phiên hiện tại đã được thu hồi.</p><form action={logout}><button className={BTN_PRIMARY}>Đăng nhập lại</button></form></div> : flags && <div className="grid gap-5 lg:grid-cols-2">
      <section className="card p-5"><h2 className="mb-3 font-bold">Đổi mật khẩu</h2><form className="space-y-3" onSubmit={e => { e.preventDefault(); const f = new FormData(e.currentTarget); if (f.get("new_password") !== f.get("confirm_password")) { setResult({ ok: false, error: "Mật khẩu xác nhận không khớp." }); return; } submit("password", { password: String(f.get("password") ?? ""), new_password: String(f.get("new_password")) }, () => setEnded(true)); }}><TextField label="Mật khẩu hiện tại" name="password" type="password" minLength={8} maxLength={128} autoComplete="current-password" /><TextField label="Mật khẩu mới" name="new_password" type="password" minLength={8} maxLength={128} autoComplete="new-password" /><TextField label="Nhập lại mật khẩu mới" name="confirm_password" type="password" minLength={8} maxLength={128} autoComplete="new-password" /><button disabled={pending} className={BTN_PRIMARY}>Đổi mật khẩu & thu hồi phiên</button></form></section>
      <section className="card p-5"><h2 className="mb-3 font-bold">Phiên đăng nhập đang hoạt động</h2><ul className="space-y-3">{sessions.filter(s => !revoked.includes(s.id)).map(s => <li className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-3" key={s.id}><span className="text-sm">{s.current ? "Phiên hiện tại · " : ""}Mở {formatDateTime(s.created_at)} · hết hạn {formatDateTime(s.expires_at)}</span><button disabled={pending} className={BTN_SECONDARY} onClick={() => start(async () => { const r = await securityWrite(`sessions/${s.id}`, undefined, "DELETE"); setResult(r); if (r.ok) { setRevoked([...revoked, s.id]); if (s.current) setEnded(true); } })}>Thu hồi</button></li>)}</ul></section>
    </div>}
  </PageShell>;
}
