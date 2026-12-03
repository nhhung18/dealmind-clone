"use client";

import Link from "next/link";
import { useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import {
  Building2,
  Calendar,
  FileText,
  Layers,
  Lock,
  Mail,
  Phone,
  Plus,
  Shield,
  ShieldAlert,
  Trash2,
  User,
} from "lucide-react";
import { platformWrite } from "@/app/actions/platform";
import type { ActionResult } from "@/lib/admin-users";
import {
  ACCESS_LABELS,
  STATUS_LABELS,
  LIMIT_LABELS,
  type Company,
  type CompanyProfile,
  type Plan,
} from "@/lib/platform";
import {
  BTN_PRIMARY,
  BTN_SECONDARY,
  BTN_WARN,
  Dialog,
  Feedback,
  Flash,
  INPUT,
  TextField,
} from "./form";
import { LimitFields, limitsOf } from "./PlatformViews";

const text = (f: FormData, key: string) => String(f.get(key) ?? "").trim();
type Access = "owner" | "support" | "billing" | "viewer";

export function CompanyStatusDialog({
  company,
  onClose,
}: {
  company: Company;
  onClose: () => void;
}) {
  const [pending, start] = useTransition();
  const [result, setResult] = useState<ActionResult | null>(null);
  const router = useRouter();

  return (
    <Dialog
      title={`${company.is_active ? "Tạm ngưng quyền truy cập" : "Mở lại quyền truy cập"} · ${company.name}`}
      onClose={onClose}
    >
      <form
        className="space-y-4 p-6"
        onSubmit={(e) => {
          e.preventDefault();
          const reason = text(new FormData(e.currentTarget), "reason");
          start(async () => {
            const r = await platformWrite(
              `/api/v1/platform/tenants/${encodeURIComponent(company.id)}/profile`,
              "PATCH",
              { status: company.is_active ? "suspended" : "active", reason }
            );
            setResult(r);
            if (r.ok) {
              router.refresh();
              onClose();
            }
          });
        }}
      >
        <p className="rounded-xl border border-warn-edge bg-warn-soft p-3.5 text-xs text-warn leading-relaxed">
          {company.is_active
            ? "Tất cả phiên đăng nhập hiện tại của nhân viên công ty sẽ bị thu hồi. Toàn bộ dữ liệu dự án và phiên luyện vẫn được bảo toàn nguyên vẹn."
            : "Doanh nghiệp sẽ được mở khóa và có thể đăng nhập bình thường nếu thời hạn gói cước còn hiệu lực."}
        </p>
        <TextField
          label="Căn cứ / Lý do thực hiện"
          name="reason"
          minLength={3}
          maxLength={1000}
          placeholder="vd: Hết hạn hợp đồng hoặc yêu cầu từ đại diện công ty"
        />
        <Feedback result={result} />
        <div className="flex justify-end gap-2 border-t border-line-soft pt-3">
          <button type="button" className={BTN_SECONDARY} onClick={onClose}>
            Hủy
          </button>
          <button disabled={pending} className={company.is_active ? BTN_WARN : BTN_PRIMARY}>
            {pending ? "Đang xử lý…" : "Xác nhận thay đổi"}
          </button>
        </div>
      </form>
    </Dialog>
  );
}

export default function CompanyProfilePanel({
  company,
  profile: p,
  plans,
  access,
}: {
  company: Company;
  profile: CompanyProfile;
  plans: Plan[];
  access: Access;
}) {
  const [editing, setEditing] = useState<"profile" | "billing" | null>(null);
  const [inherit, setInherit] = useState(!Object.keys(p.limits).length);
  const [pending, start] = useTransition();
  const [result, setResult] = useState<ActionResult | null>(null);
  const [flash, setFlash] = useState<string | null>(null);
  const router = useRouter();

  const base = `/api/v1/platform/tenants/${encodeURIComponent(company.id)}`;
  const canCompany = access === "owner" || access === "support";
  const canBilling = access === "owner" || access === "billing";

  function run(path: string, method: "POST" | "PATCH", body: unknown) {
    start(async () => {
      const r = await platformWrite(path, method, body);
      setResult(r);
      if (r.ok) {
        setEditing(null);
        setFlash("Đã lưu thay đổi.");
        router.refresh();
      }
    });
  }

  return (
    <section className="mb-8 space-y-6">
      <Link className={`${BTN_SECONDARY} inline-flex`} href={`/admin?revenue_tenant_id=${encodeURIComponent(company.id)}#doanh-thu`}>Xem lịch sử giao dịch</Link>
      <Flash message={flash} />
      <Feedback result={result} />

      {/* 1. Hồ sơ Doanh nghiệp & Vòng đời */}
      <div className="rounded-2xl border border-line bg-paper p-6 shadow-bento">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line-soft pb-4 mb-4">
          <div>
            <h2 className="text-base font-bold text-ink">Hồ sơ Doanh nghiệp & Vòng đời Hợp đồng</h2>
            <p className="mt-0.5 text-xs text-muted">Thông tin pháp nhân, người đại diện liên hệ và tiến độ triển khai.</p>
          </div>
          {canCompany && !p.deleted_at && (
            <button className={BTN_SECONDARY} onClick={() => setEditing("profile")}>
              Chỉnh sửa hồ sơ
            </button>
          )}
        </div>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 text-xs">
          <div className="rounded-xl border border-line-soft bg-mist/50 p-3.5">
            <span className="text-muted block text-[11px] mb-1">Trạng thái hợp đồng</span>
            <span className="font-bold text-ink text-sm block">{STATUS_LABELS[p.status]}</span>
            <span className="text-muted text-[11px] mt-0.5 block">{ACCESS_LABELS[p.access_state]}</span>
          </div>

          <div className="rounded-xl border border-line-soft bg-mist/50 p-3.5">
            <span className="text-muted block text-[11px] mb-1">Thời hạn sử dụng</span>
            <span className="font-mono text-ink text-xs block">
              {p.starts_on ?? "Từ đầu"} → {p.ends_on ?? "Không giới hạn"}
            </span>
          </div>

          <div className="rounded-xl border border-line-soft bg-mist/50 p-3.5 sm:col-span-2 lg:col-span-1">
            <span className="text-muted block text-[11px] mb-1">Đại diện liên hệ</span>
            <b className="text-ink text-xs block">{p.contact_name ?? "Chưa có"}</b>
            <span className="font-mono text-muted text-[11px] block truncate">
              {p.contact_email ?? "—"} {p.contact_phone ? `· ${p.contact_phone}` : ""}
            </span>
          </div>
        </div>

        {p.notes && (
          <div className="mt-4 rounded-xl border border-line-soft bg-mist/40 p-3.5 text-xs text-ink2 leading-relaxed">
            <span className="font-semibold text-ink block mb-0.5">Ghi chú vận hành:</span>
            <p className="whitespace-pre-wrap">{p.notes}</p>
          </div>
        )}
      </div>

      {/* 2. Gói Cước & Hạn mức Tài nguyên */}
      <div className="rounded-2xl border border-line bg-paper p-6 shadow-bento">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line-soft pb-4 mb-4">
          <div>
            <h2 className="text-base font-bold text-ink">Gói Dịch vụ & Hạn mức Tài nguyên</h2>
            <p className="mt-0.5 text-xs text-muted">
              Đang gắn gói: <b className="text-blue">{plans.find((v) => v.code === p.plan_code)?.name ?? p.plan_code ?? "Chưa gắn gói"}</b>
            </p>
          </div>
          {canBilling && !p.deleted_at && (
            <button
              className={BTN_SECONDARY}
              onClick={() => {
                setInherit(!Object.keys(p.limits).length);
                setEditing("billing");
              }}
            >
              Chỉnh sửa hạn mức & Gia hạn
            </button>
          )}
        </div>

        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 text-xs">
          {Object.entries(LIMIT_LABELS).map(([key, label]) => {
            const val = p.effective_limits[key as keyof typeof p.effective_limits];
            return (
              <div key={key} className="rounded-xl border border-line-soft bg-mist/40 p-3">
                <span className="text-muted block text-[11px] mb-1">{label}</span>
                <span className="font-mono font-bold text-ink text-sm tabular-nums">
                  {val === null || val === undefined ? "Không giới hạn" : val.toLocaleString("vi-VN")}
                </span>
              </div>
            );
          })}
        </div>

        {p.extra_until && (
          <p className="mt-3 text-xs text-warn font-mono">
            * Hạn mức bổ sung tạm thời có hiệu lực đến: {new Date(p.extra_until).toLocaleString("vi-VN")}
          </p>
        )}
      </div>

      {/* Dialogs chỉnh sửa */}
      {editing && (
        <Dialog
          wide
          title={editing === "profile" ? "Sửa hồ sơ doanh nghiệp" : "Gói dịch vụ & Hạn mức"}
          onClose={() => setEditing(null)}
        >
          <form
            className="space-y-4 p-6"
            onSubmit={(e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              const reason = text(f, "reason");

              const values =
                editing === "billing"
                  ? {
                      starts_on: text(f, "starts_on") || null,
                      ends_on: text(f, "ends_on") || null,
                      plan_code: text(f, "plan_code") || null,
                      limits: inherit ? {} : limitsOf(f),
                      extra_limits: Object.fromEntries(
                        Object.entries(limitsOf(f, "extra_")).filter(([, v]) => v !== null)
                      ),
                      extra_until: text(f, "extra_until")
                        ? new Date(text(f, "extra_until")).toISOString()
                        : null,
                    }
                  : {
                      status: text(f, "status"),
                      contact_name: text(f, "contact_name") || null,
                      contact_email: text(f, "contact_email") || null,
                      contact_phone: text(f, "contact_phone") || null,
                      notes: text(f, "notes") || null,
                      starts_on: text(f, "starts_on") || null,
                      ends_on: text(f, "ends_on") || null,
                    };

              run(`${base}/profile`, "PATCH", { ...values, reason });
            }}
          >
            {editing === "profile" && (
              <>
                <label className="block text-sm font-semibold text-ink">
                  Trạng thái hợp đồng
                  <select className={`${INPUT} mt-1`} name="status" defaultValue={p.status}>
                    {Object.entries(STATUS_LABELS).map(([v, label]) => (
                      <option key={v} value={v}>
                        {label}
                      </option>
                    ))}
                  </select>
                </label>
                <div className="grid gap-3 sm:grid-cols-2">
                  <TextField label="Người liên hệ" name="contact_name" minLength={2} maxLength={120} defaultValue={p.contact_name ?? ""} required={false} />
                  <TextField label="Email liên hệ" name="contact_email" maxLength={254} type="email" defaultValue={p.contact_email ?? ""} required={false} />
                  <TextField label="Số điện thoại" name="contact_phone" maxLength={40} defaultValue={p.contact_phone ?? ""} required={false} />
                  <TextField label="Ngày bắt đầu" name="starts_on" type="date" required={false} defaultValue={p.starts_on ?? ""} />
                  <TextField label="Ngày hết hạn" name="ends_on" type="date" required={false} defaultValue={p.ends_on ?? ""} />
                </div>
                <div className="col-span-2">
                  <TextField label="Ghi chú nội bộ" name="notes" defaultValue={p.notes ?? ""} required={false} maxLength={4000} />
                </div>
              </>
            )}

            {editing === "billing" && (
              <>
                <div className="grid gap-3 sm:grid-cols-2">
                  <TextField label="Ngày bắt đầu" name="starts_on" type="date" required={false} defaultValue={p.starts_on ?? ""} />
                  <TextField label="Ngày hết hạn" name="ends_on" type="date" required={false} defaultValue={p.ends_on ?? ""} />
                </div>
                <label className="block text-sm font-semibold text-ink">
                  Gói dịch vụ
                  <select className={`${INPUT} mt-1`} name="plan_code" defaultValue={p.plan_code ?? ""}>
                    <option value="">Không gắn gói dịch vụ</option>
                    {plans
                      .filter((v) => v.is_active || v.code === p.plan_code)
                      .map((v) => (
                        <option value={v.code} key={v.code}>
                          {v.name}
                        </option>
                      ))}
                  </select>
                </label>
                <label className="flex items-center gap-2 text-sm font-medium text-ink">
                  <input
                    type="checkbox"
                    checked={inherit}
                    onChange={(e) => setInherit(e.target.checked)}
                    className="h-4 w-4 rounded accent-blue"
                  />
                  Sử dụng hạn mức mặc định của gói
                </label>
                {!inherit && <LimitFields limits={p.limits} />}
                <div className="border-t border-line-soft pt-3">
                  <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted">
                    Hạn mức cộng thêm tạm thời
                  </h3>
                  <LimitFields limits={p.extra_limits} prefix="extra_" />
                  <TextField
                    label="Hết hạn bổ sung (giờ địa phương)"
                    name="extra_until"
                    type="datetime-local"
                    required={false}
                    defaultValue={
                      p.extra_until
                        ? new Date(new Date(p.extra_until).getTime() - new Date(p.extra_until).getTimezoneOffset() * 60000)
                            .toISOString()
                            .slice(0, 16)
                        : ""
                    }
                  />
                </div>
              </>
            )}

            <TextField label="Lý do thay đổi" name="reason" minLength={3} maxLength={1000} placeholder="Ghi nhận lý do vào nhật ký kiểm toán..." />
            <Feedback result={result} />
            <div className="flex justify-end gap-2 border-t border-line-soft pt-3">
              <button type="button" className={BTN_SECONDARY} onClick={() => setEditing(null)}>
                Hủy
              </button>
              <button disabled={pending} className={BTN_PRIMARY}>
                Xác nhận
              </button>
            </div>
          </form>
        </Dialog>
      )}
    </section>
  );
}
