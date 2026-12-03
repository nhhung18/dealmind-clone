import { NextResponse, type NextRequest } from "next/server";
import { ROLE_META, ROLES } from "@/lib/roles";
import { readSessionToken, SESSION_COOKIE } from "@/lib/session";

const AREAS = ROLES.map((r) => ROLE_META[r].home); // ["/trainee", "/lead", "/cong-ty", "/admin"]

export async function middleware(req: NextRequest) {
  const { pathname } = req.nextUrl;
  const session = await readSessionToken(req.cookies.get(SESSION_COOKIE)?.value);

  // Đã đăng nhập mà mở lại trang đăng nhập -> đưa thẳng về khu vực của mình.
  if (pathname === "/login") {
    const meta = session ? ROLE_META[session.role] : null;
    return meta
      ? NextResponse.redirect(new URL(meta.landing ?? meta.home, req.url))
      : NextResponse.next();
  }

  const area = AREAS.find((a) => pathname === a || pathname.startsWith(`${a}/`));
  if (!area) return NextResponse.next();

  // Chưa đăng nhập -> về trang đăng nhập, nhớ chỗ định vào.
  if (!session) {
    const url = new URL("/login", req.url);
    url.searchParams.set("next", pathname);
    return NextResponse.redirect(url);
  }

  // Đăng nhập rồi nhưng đi lạc sang khu vực của vai trò khác.
  const meta = ROLE_META[session.role];
  if (area !== meta.home) return NextResponse.redirect(new URL(meta.landing ?? meta.home, req.url));

  const headers = new Headers(req.headers);
  headers.set("x-dealmind-path", pathname);
  return NextResponse.next({ request: { headers } });
}

export const config = {
  matcher: ["/login", "/trainee/:path*", "/lead/:path*", "/cong-ty/:path*", "/admin/:path*"],
};
