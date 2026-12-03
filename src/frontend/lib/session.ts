import { isRole, type Role } from "./roles";

export const SESSION_COOKIE = "dm_session";
export const SESSION_MAX_AGE = 60 * 60 * 8; // 8 tiếng

export type Session = {
  email: string;
  name: string;
  role: Role;
  /** Token phiên do backend cấp (`Authorization: Bearer`); chỉ dùng phía server. */
  token: string;
  /** hết hạn, tính bằng giây kể từ epoch — trùng hạn phiên ở backend */
  exp: number;
};

const DEV_SECRET = "dealmind-dev-secret-doi-truoc-khi-len-production";

export function sessionSecret(): string {
  const configured = process.env.AUTH_SECRET?.trim();
  if (process.env.NODE_ENV === "production" && (!configured || configured.length < 32 || configured === DEV_SECRET)) {
    throw new Error("AUTH_SECRET phải là khóa riêng ít nhất 32 ký tự khi production.");
  }
  return configured || DEV_SECRET;
}

/* Dùng Web Crypto thay vì node:crypto để middleware chạy được trên Edge. */

function b64urlEncode(bytes: Uint8Array): string {
  let bin = "";
  for (const b of bytes) bin += String.fromCharCode(b);
  return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function b64urlDecode(s: string): Uint8Array {
  const pad = s.length % 4 === 0 ? "" : "=".repeat(4 - (s.length % 4));
  const bin = atob(s.replace(/-/g, "+").replace(/_/g, "/") + pad);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

async function hmacKey(): Promise<CryptoKey> {
  return crypto.subtle.importKey(
    "raw",
    new TextEncoder().encode(sessionSecret()),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"],
  );
}

async function sign(payload: string): Promise<string> {
  const sig = await crypto.subtle.sign(
    "HMAC",
    await hmacKey(),
    new TextEncoder().encode(payload),
  );
  return b64urlEncode(new Uint8Array(sig));
}

/** So sánh không phụ thuộc thời gian, tránh rò rỉ qua độ trễ. */
function safeEqual(a: string, b: string): boolean {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

/**
 * Cookie phiên = hồ sơ người dùng + token backend, ký HMAC để middleware (Edge)
 * đọc được vai trò mà không phải gọi backend mỗi request. Backend vẫn là nơi
 * quyết định token còn hiệu lực: đăng xuất thu hồi token ở đó.
 */
export async function createSessionToken(
  data: Omit<Session, "exp">,
  exp: number = Math.floor(Date.now() / 1000) + SESSION_MAX_AGE,
): Promise<string> {
  const session: Session = { ...data, exp };
  // TextEncoder giữ đúng dấu tiếng Việt trong tên người dùng
  const payload = b64urlEncode(new TextEncoder().encode(JSON.stringify(session)));
  return `${payload}.${await sign(payload)}`;
}

export async function readSessionToken(
  token: string | undefined,
): Promise<Session | null> {
  if (!token) return null;

  const dot = token.lastIndexOf(".");
  if (dot < 1) return null;

  const payload = token.slice(0, dot);
  const signature = token.slice(dot + 1);

  if (!safeEqual(signature, await sign(payload))) return null;

  try {
    const parsed: unknown = JSON.parse(new TextDecoder().decode(b64urlDecode(payload)));
    if (typeof parsed !== "object" || parsed === null) return null;

    const s = parsed as Record<string, unknown>;
    if (
      typeof s.email !== "string" ||
      typeof s.name !== "string" ||
      typeof s.role !== "string" ||
      typeof s.token !== "string" ||
      typeof s.exp !== "number" ||
      !isRole(s.role)
    ) {
      return null;
    }
    if (s.exp * 1000 < Date.now()) return null;

    return { email: s.email, name: s.name, role: s.role, token: s.token, exp: s.exp };
  } catch {
    return null;
  }
}
