"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { QUOTA_EVENT } from "@/lib/quota";
import type { Role } from "@/lib/roles";
import { BTN_PRIMARY, BTN_SECONDARY, Dialog } from "./admin/form";

export default function QuotaDialog({ role }: { role: Role }) {
  const [message, setMessage] = useState<string | null>(null);
  useEffect(() => {
    const show = (event: Event) => setMessage((event as CustomEvent<string>).detail);
    window.addEventListener(QUOTA_EVENT, show);
    return () => window.removeEventListener(QUOTA_EVENT, show);
  }, []);
  if (!message) return null;
  return <Dialog title="Đã đạt hạn mức gói dịch vụ" onClose={() => setMessage(null)}>
    <div className="space-y-4 p-5">
      <p role="alert" className="text-sm text-ink">{message}</p>
      <p className="text-sm leading-relaxed text-muted">{role === "company_admin"
        ? "Xem gói cao hơn để tăng hạn mức. Nếu đang dùng gói cao nhất hoặc có hạn mức riêng, hãy liên hệ quản trị nền tảng."
        : "Vui lòng liên hệ quản trị công ty để nâng cấp gói hoặc điều chỉnh việc sử dụng dịch vụ."}</p>
      <div className="flex flex-wrap justify-end gap-3">
        <button type="button" className={BTN_SECONDARY} onClick={() => setMessage(null)}>Để sau</button>
        {role === "company_admin" && <Link href="/cong-ty/goi-dich-vu" className={BTN_PRIMARY} onClick={() => setMessage(null)}>Xem gói & nâng cấp</Link>}
        {role === "lead" && <Link href="/lead/goi-dich-vu" className={BTN_SECONDARY} onClick={() => setMessage(null)}>Xem hạn mức</Link>}
      </div>
    </div>
  </Dialog>;
}
