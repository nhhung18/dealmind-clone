"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { BTN_PRIMARY, BTN_SECONDARY } from "./admin/form";
import { formatQuotaValue, quotaLabel } from "@/lib/platform";
import type { BillingState } from "@/lib/billing";

const STATUS: Record<string, string> = { pending: "Chờ thanh toán", active: "Đang gia hạn tự động", trialing: "Dùng thử Stripe", past_due: "Thanh toán quá hạn", unpaid: "Chưa thanh toán", canceled: "Đã hủy gia hạn", incomplete: "Chưa hoàn tất thanh toán", incomplete_expired: "Phiên đăng ký đã hết hạn", paused: "Tạm dừng" };

export default function BillingView({ data, admin }: { data: BillingState; admin: boolean }) {
  const router = useRouter();
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const sub = data.subscription;
  const subscribed = sub?.has_subscription && (!["canceled", "incomplete_expired"].includes(sub.status) || !!sub.paid_until && new Date(sub.paid_until).getTime() > Date.now());

  async function action(path: string, plan_code?: string) {
    setBusy(plan_code ?? path); setError(""); setMessage("");
    try {
      const response = await fetch(`/api/billing/${path}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(plan_code ? { plan_code } : {}) });
      const result = await response.json();
      if (!response.ok) throw new Error(typeof result.error === "string" ? result.error : "Chưa hoàn tất thao tác. Vui lòng thử lại.");
      if (result.url) { window.location.assign(result.url); return; }
      setMessage(path === "refresh" ? "Đã đối soát với Stripe. Hạn mức chỉ được cấp khi thanh toán được xác nhận." : "Đã đăng ký gói miễn phí.");
      router.refresh();
    } catch (e) { setError(e instanceof Error ? e.message : "Không kết nối được dịch vụ."); }
    finally { setBusy(null); }
  }

  return <>
    <section className="mb-6 rounded-2xl border border-line bg-paper p-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div><h2 className="text-base font-bold text-ink">Thanh toán & gia hạn</h2>
          <p className="mt-2 text-sm text-muted">{sub ? STATUS[sub.status] ?? "Đang đối soát" : "Chưa đăng ký thanh toán định kỳ."}</p>
          {sub?.paid_until && <p className="mt-1 text-sm text-ink">Đã thanh toán đến {new Date(sub.paid_until).toLocaleString("vi-VN", { timeZone: "Asia/Ho_Chi_Minh" })} (UTC+7).</p>}
          {subscribed && sub?.price_minor != null && <p className="mt-1 text-sm text-ink">Giá gia hạn theo đăng ký hiện tại: {new Intl.NumberFormat("vi-VN", { style: "currency", currency: sub.currency, maximumFractionDigits: sub.currency === "VND" ? 0 : 2 }).format(sub.price_minor / (sub.currency === "USD" ? 100 : 1))} / tháng.</p>}
          {sub?.cancel_at_period_end && <p className="mt-1 text-sm text-warn">Đã tắt gia hạn. Gói trả phí được giữ đến hết thời gian đã thanh toán, sau đó về Free.</p>}
        </div>
        {admin && <div className="flex flex-wrap gap-2">
          <button type="button" className={BTN_SECONDARY} disabled={busy !== null} onClick={() => action("refresh")}>{busy === "refresh" ? "Đang đối soát…" : "Cập nhật thanh toán"}</button>
          {sub && <button type="button" className={BTN_SECONDARY} disabled={busy !== null} onClick={() => action("portal")}>{busy === "portal" ? "Đang mở…" : "Quản lý thanh toán"}</button>}
        </div>}
      </div>
      <p className="mt-3 text-xs leading-relaxed text-muted">{admin ? "Thanh toán hằng tháng qua Stripe; tự gia hạn cho đến khi hủy. Quản lý thẻ, hóa đơn và hủy gia hạn tại cổng thanh toán. Nếu vừa thanh toán, bấm Cập nhật thanh toán để đối soát." : "Trưởng nhóm xem hạn mức chung của công ty. Liên hệ quản trị công ty để đăng ký gói hoặc quản lý thanh toán."}</p>
      {subscribed && admin && <p className="mt-2 text-xs text-muted">Nâng cấp lên gói cao hơn: xem và xác nhận số tiền chênh lệch cho thời gian còn lại trên Stripe. Hạn mức mới chỉ áp dụng sau khi thanh toán được xác nhận. Muốn hạ gói, hủy gia hạn và chờ hết kỳ đã thanh toán.</p>}
      {admin && !data.checkout_enabled && <p role="status" className="mt-3 text-sm text-warn">Thanh toán chưa sẵn sàng. Cần cấu hình Stripe secret key và webhook secret trên backend.</p>}
      {error && <p role="alert" className="mt-3 text-sm text-flag">{error}</p>}
      {message && <p role="status" className="mt-3 text-sm text-ink">{message}</p>}
    </section>
    <p className="mb-4 text-sm text-muted">Mỗi dịch vụ có hạn mức riêng theo tháng. Phiên luyện tính cả chat và voice; nhận giọng nói tính thời lượng audio gửi lên. Xử lý kịch bản tính mỗi lần trích claim hoặc sinh/sửa cây; các bước tự sửa trong cùng lần dựng không tính thêm lượt. Nạp tài liệu tính token mới hoặc tái nạp, không tính truy vấn tra cứu.</p>
    {admin && <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">{data.plans.map(plan => {
      const contractOnly = plan.self_service === false;
      const canUpgrade = !!subscribed && data.upgrade_plan_codes?.includes(plan.code);
      return <section key={plan.code} data-current={data.plan_code === plan.code} className={`company-plan flex flex-col rounded-2xl border bg-paper p-5 ${data.plan_code === plan.code ? "border-blue" : "border-line"}`}>
      <p className="min-h-5 text-xs font-semibold text-muted">{data.plan_code === plan.code ? "GÓI ĐANG DÙNG" : contractOnly ? "THEO HỢP ĐỒNG" : "ĐĂNG KÝ THEO THÁNG"}</p>
      <h2 className="mt-2 text-lg font-bold text-ink">{plan.name}</h2>
      <p className="mt-4 font-display text-2xl font-bold text-ink">{new Intl.NumberFormat("vi-VN", { style: "currency", currency: plan.currency, maximumFractionDigits: plan.currency === "VND" ? 0 : 2 }).format(plan.price_minor / (plan.currency === "USD" ? 100 : 1))}<span className="text-xs font-normal text-muted"> / tháng</span></p>
      <dl className="my-5 flex-1 space-y-3 text-sm">{Object.entries(plan.limits).filter(([key]) => !["budget_usd", "concurrent_jobs"].includes(key)).map(([key, limit]) => <div key={key} className="flex justify-between gap-2"><dt className="text-muted">{quotaLabel(key)}</dt><dd className="text-right font-mono text-ink">{limit === null ? "Không giới hạn" : formatQuotaValue(key, limit)}</dd></div>)}</dl>
      {contractOnly ? <p className="text-sm text-muted">Liên hệ quản trị nền tảng để thỏa thuận và cấp gói.</p> : <button type="button" className={BTN_PRIMARY} disabled={busy !== null || !!subscribed && !canUpgrade || data.plan_code === plan.code || plan.price_minor > 0 && !data.checkout_enabled} onClick={() => action(canUpgrade ? "upgrade" : "checkout", plan.code)}>{busy === plan.code ? "Đang xử lý…" : data.plan_code === plan.code ? "Đang sử dụng" : canUpgrade ? "Nâng cấp gói" : subscribed ? "Chưa thể đổi gói" : plan.price_minor === 0 ? "Dùng gói miễn phí" : "Đăng ký qua Stripe"}</button>}
    </section>;
    })}</div>}
  </>;
}
