"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { backendFetch } from "@/lib/backend.server";
import { isRole, ROLE_META, type Role } from "@/lib/roles";
import { createSessionToken, readSessionToken, SESSION_COOKIE } from "@/lib/session";

export type LoginState = { error?: string };

type AuthResult = {
  token: string;
  exp: number;
  user: { email: string; name: string; role: Role };
  securityRequired: boolean;
};

const UNREACHABLE = "Không kết nối được máy chủ. Thử lại sau ít phút.";
const SERVER_ERROR = "Máy chủ đang gặp lỗi. Thử lại sau ít phút.";

/** Gọi API xác thực của backend; `null` khi không kết nối được. */
function callAuth(
  path: "login" | "logout",
  init: { body?: unknown; token?: string },
): Promise<Response | null> {
  return backendFetch(`/api/v1/auth/${path}`, { method: "POST", ...init });
}

/** Kiểm hình dạng phản hồi thay vì tin mù — cookie ký từ đây quyết định quyền truy cập. */
function parseAuth(data: unknown): AuthResult | null {
  if (typeof data !== "object" || data === null) return null;
  const d = data as Record<string, unknown>;
  const u = d.user as Record<string, unknown> | undefined;
  const expMs = typeof d.expires_at === "string" ? Date.parse(d.expires_at) : NaN;
  if (
    typeof d.token !== "string" ||
    !Number.isFinite(expMs) ||
    !u ||
    typeof u.email !== "string" ||
    typeof u.full_name !== "string" ||
    typeof u.role !== "string" ||
    !isRole(u.role)
  ) {
    return null;
  }
  return {
    token: d.token,
    exp: Math.floor(expMs / 1000),
    user: { email: u.email, name: u.full_name, role: u.role },
    securityRequired: u.must_change_password === true,
  };
}

async function startSession(auth: AuthResult): Promise<void> {
  const cookie = await createSessionToken({ ...auth.user, token: auth.token }, auth.exp);
  const store = await cookies();
  store.set(SESSION_COOKIE, cookie, {
    httpOnly: true,
    sameSite: "lax",
    secure: process.env.NODE_ENV === "production",
    path: "/",
    expires: new Date(auth.exp * 1000),
  });
}

export async function login(
  _prev: LoginState,
  formData: FormData,
): Promise<LoginState> {
  const email = String(formData.get("email") ?? "").trim();
  const password = String(formData.get("password") ?? "");
  const next = String(formData.get("next") ?? "");

  if (!email || !password) {
    return { error: "Nhập email và mật khẩu để tiếp tục." };
  }

  const res = await callAuth("login", { body: { email, password } });
  if (!res) return { error: UNREACHABLE };
  // Không nói rõ sai email hay sai mật khẩu — tránh dò tài khoản tồn tại.
  if (res.status === 401 || res.status === 422) return { error: "Email hoặc mật khẩu không đúng." };
  if (res.status === 429) return { error: "Quá nhiều lần thử. Thử lại sau 15 phút." };
  if (res.status === 403) return { error: "Tài khoản đã bị khoá. Liên hệ quản trị hệ thống." };
  const auth = res.ok ? parseAuth(await res.json().catch(() => null)) : null;
  if (!auth) return { error: SERVER_ERROR };

  await startSession(auth);

  // Chỉ nhận lại `next` nếu nó nằm trong khu vực của chính vai trò này,
  // nếu không thì đây là đường mở để chuyển hướng đi chỗ khác.
  const meta = ROLE_META[auth.user.role];
  const home = meta.home;
  if (auth.securityRequired) redirect(`${home}/bao-mat`);
  redirect(next.startsWith(`${home}/`) || next === home ? next : (meta.landing ?? home));
}

export async function logout(): Promise<void> {
  const store = await cookies();
  const session = await readSessionToken(store.get(SESSION_COOKIE)?.value);
  // Thu hồi token ở backend; backend không phản hồi thì vẫn xoá cookie — token tự hết hạn.
  if (session) await callAuth("logout", { token: session.token });
  store.delete(SESSION_COOKIE);
  redirect("/login");
}

