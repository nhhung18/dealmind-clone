import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { SESSION_COOKIE } from "@/lib/session";

/**
 * Layout (server component) không xoá cookie được, nên khi backend báo phiên
 * đã bị thu hồi nó chuyển về đây: xoá cookie rồi mới sang trang đăng nhập —
 * nếu không middleware thấy cookie còn chữ ký hợp lệ sẽ đẩy ngược lại.
 */
export async function GET() {
  (await cookies()).delete(SESSION_COOKIE);
  redirect("/login?expired=1");
}
