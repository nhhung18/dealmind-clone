import { notFound } from "next/navigation";
import AppShell from "@/components/app/AppShell";
import ScenarioPicker from "@/components/app/trainee/ScenarioPicker";

export const metadata = {
  title: "Xem trước trainee",
  robots: { index: false, follow: false },
};

export default function TraineePreviewPage() {
  if (
    process.env.NODE_ENV !== "development" ||
    process.env.DEALMIND_DEV_PREVIEW !== "1"
  ) {
    notFound();
  }

  return (
    <div className="min-h-dvh bg-mist lg:flex">
      <AppShell role="trainee" name="Nguyễn Văn Minh" email="trainee@dealmind.vn" consoleClass="">
        <main className="flex-1">
          <div className="border-b border-amber-200 bg-amber-50 px-4 py-2 text-center text-xs font-medium text-amber-900">
            Xem trước giao diện dev · Không tạo phiên đăng nhập · Nút luyện tập vẫn cần đăng nhập
          </div>
          <ScenarioPicker catalog={null} lastAxes={null} />
        </main>
      </AppShell>
    </div>
  );
}