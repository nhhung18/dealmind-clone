import { CompaniesSkeleton } from "@/components/app/admin/CompaniesView";
import PageShell from "@/components/app/PageShell";

export default function Loading() {
  return (
    <PageShell
      title="Quản lý công ty"
      desc="Tìm khách hàng, quản lý quyền truy cập và theo dõi vòng đời sử dụng. Các thống kê hoạt động bên dưới tính trên danh sách đang hiển thị."
    >
      <CompaniesSkeleton />
    </PageShell>
  );
}
