import Link from "next/link";
import PageShell from "@/components/app/PageShell";

export default function AppNotFound() {
  return (
    <PageShell
      title="Không tìm thấy màn hình này"
      desc="Đường dẫn không khớp với chức năng nào trong khu vực của bạn."
    >
      <div className="rounded-xl border border-dashed border-line bg-mist px-6 py-10 text-center">
        <p className="mb-4 text-[15px] text-ink2">
          Hãy chọn một mục ở thanh bên trái, hoặc quay lại bảng điều khiển.
        </p>
        <Link href="/" className="btn btn-secondary">
          Về trang giới thiệu
        </Link>
      </div>
    </PageShell>
  );
}
