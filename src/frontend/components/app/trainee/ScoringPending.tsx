"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

const REFRESH_MS = 5000;
const MAX_REFRESHES = 60; // ~5 phút; quá lâu thì người tập tải lại trang

/** Hậu kiểm + chấm điểm chạy nền sau khi kết thúc phiên: tự tải lại báo cáo cho tới khi có kết quả. */
export default function ScoringPending() {
  const router = useRouter();
  useEffect(() => {
    let refreshes = 0;
    const timer = setInterval(() => {
      refreshes += 1;
      if (refreshes > MAX_REFRESHES) clearInterval(timer);
      else router.refresh();
    }, REFRESH_MS);
    return () => clearInterval(timer);
  }, [router]);
  return (
    <div role="status" className="mb-4 rounded-xl border border-blue-edge bg-blue-soft p-4 text-sm text-ink">
      <p className="font-semibold">Đang đối chiếu tài liệu và chấm điểm phiên này…</p>
      <p className="mt-1 text-ink2">
        Hệ thống kiểm chứng từng câu bạn nói với tài liệu dự án, rồi chấm bốn trục và điểm từng lượt. Trang tự cập nhật khi xong.
      </p>
    </div>
  );
}
