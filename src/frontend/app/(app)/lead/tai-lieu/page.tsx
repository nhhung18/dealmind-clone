import { permanentRedirect } from "next/navigation";

/**
 * Tài liệu dự án đã gộp vào tab "Tài liệu" trong trang chi tiết từng dự án
 * (`/lead/du-an/[project]?tab=tai-lieu`). Route này giữ lại để link cũ không vỡ.
 */
export default function Page() {
  permanentRedirect("/lead/du-an");
}
