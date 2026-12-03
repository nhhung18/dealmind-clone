"use client";

import Link from "next/link";
import { useState, useTransition } from "react";
import { activateAccount } from "@/app/actions/security";
import type { ActionResult } from "@/lib/admin-users";
import { BTN_PRIMARY, Feedback, TextField } from "./app/admin/form";

export default function ActivationForm({ token }: { token: string }) {
  const [pending, start] = useTransition();
  const [result, setResult] = useState<ActionResult | null>(null);
  if (result?.ok) return <p>Đã đặt mật khẩu. <Link className="underline" href="/login">Đăng nhập</Link></p>;
  return <form className="space-y-4" onSubmit={e => { e.preventDefault(); const f = new FormData(e.currentTarget); const password = String(f.get("password")); if (password !== f.get("confirm")) { setResult({ ok: false, error: "Mật khẩu xác nhận không khớp." }); return; } start(async () => setResult(await activateAccount(token, password))); }}><TextField name="password" label="Mật khẩu mới" type="password" minLength={8} maxLength={128} autoComplete="new-password" /><TextField name="confirm" label="Nhập lại mật khẩu" type="password" minLength={8} maxLength={128} autoComplete="new-password" /><Feedback result={result} /><button disabled={pending || !token} className={BTN_PRIMARY}>Kích hoạt tài khoản</button></form>;
}
