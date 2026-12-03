"use client";

import { useActionState, useState } from "react";
import { useFormStatus } from "react-dom";
import { login, type LoginState } from "@/app/actions/auth";
import { ROLE_META, type Role } from "@/lib/roles";

export type Hint = {
  email: string;
  password: string;
  role: Role;
  name: string;
};

function SubmitButton() {
  const { pending } = useFormStatus();
  return (
    <button
      type="submit"
      disabled={pending}
      className="w-full rounded-lg bg-blue px-4 py-2.5 text-[14px] font-semibold text-white transition-colors hover:bg-blue-hi active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-60"
    >
      {pending ? "Đang kiểm tra…" : "Đăng nhập"}
    </button>
  );
}

export default function LoginForm({
  hints,
  next,
}: {
  hints: Hint[];
  next?: string;
}) {
  const [state, formAction] = useActionState<LoginState, FormData>(login, {});
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  return (
    <div className="flex flex-col gap-5">
      <form action={formAction} className="flex flex-col gap-3.5">
        {next && <input type="hidden" name="next" value={next} />}

        <div>
          <label htmlFor="email" className="mb-1.5 block text-[13px] font-medium text-ink2">
            Email
          </label>
          <input
            id="email"
            name="email"
            type="email"
            autoComplete="username"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="ten.ban@congty.vn"
            className="h-10 w-full rounded-lg border border-line bg-paper px-3 text-[14px] text-ink outline-none transition-colors placeholder:text-muted focus:border-blue focus:ring-1 focus:ring-blue/20"
          />
        </div>

        <div>
          <label htmlFor="password" className="mb-1.5 block text-[13px] font-medium text-ink2">
            Mật khẩu
          </label>
          <input
            id="password"
            name="password"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="••••••••"
            className="h-10 w-full rounded-lg border border-line bg-paper px-3 text-[14px] text-ink outline-none transition-colors placeholder:text-muted focus:border-blue focus:ring-1 focus:ring-blue/20"
          />
        </div>

        {state.error && (
          <p
            role="alert"
            className="rounded-lg border border-flag-edge bg-flag-soft px-3.5 py-2.5 text-[14px] text-flag"
          >
            {state.error}
          </p>
        )}

        <SubmitButton />
      </form>

      {hints.length > 0 && <>
      <div className="relative">
        <div className="absolute inset-0 flex items-center">
          <div className="w-full border-t border-line" />
        </div>
        <div className="relative flex justify-center text-sm">
          <span className="bg-paper px-4 text-[11px] font-medium uppercase tracking-widest text-muted">
            Hoặc
          </span>
        </div>
      </div>

      {/* Bảng tài khoản dùng thử */}
      <div className="flex flex-col gap-2">
        <p className="text-center font-mono text-[11px] font-medium uppercase tracking-[0.12em] text-muted">
          Tài khoản dùng thử - bấm để điền sẵn
        </p>
        {hints.map((h) => (
          <button
            key={h.email}
            type="button"
            onClick={() => {
              setEmail(h.email);
              setPassword(h.password);
            }}
            className="flex min-h-10 w-full items-center gap-3 rounded-lg border border-line bg-paper px-3 py-2 text-left text-[14px] font-medium text-ink transition-colors hover:bg-mist hover:border-blue/20"
          >
            <span className="grid h-7 w-7 shrink-0 place-items-center rounded-md bg-blue-soft font-mono text-[12px] font-bold text-blue">
              {h.role === "trainee" ? "ST" : h.role === "lead" ? "TN" : "QT"}
            </span>
            <span className="min-w-0 flex-1">
              <span className="block text-[13px] font-semibold text-ink">
                {ROLE_META[h.role].label}
              </span>
              <span className="block truncate font-mono text-[12px] text-muted">
                {h.email}
              </span>
            </span>
          </button>
        ))}
      </div></>}
    </div>
  );
}
