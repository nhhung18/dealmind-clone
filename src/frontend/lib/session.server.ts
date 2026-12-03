import { cookies } from "next/headers";
import { readSessionToken, SESSION_COOKIE, type Session } from "./session";

/**
 * Đọc phiên đăng nhập trong server component.
 * Tách khỏi session.ts vì next/headers không dùng được trong middleware.
 */
export async function getSession(): Promise<Session | null> {
  const store = await cookies();
  return readSessionToken(store.get(SESSION_COOKIE)?.value);
}
