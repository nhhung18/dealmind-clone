"use client";

import Link from "next/link";
import { Suspense, useState, useTransition } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  ArrowUpRight,
  Building2,
  CheckCircle2,
  FolderKanban,
  Lock,
  Mail,
  Plus,
  RotateCcw,
  Search,
  ShieldAlert,
  ShieldCheck,
  Unlock,
  UserCheck,
  Users,
} from "lucide-react";
import PageShell from "../PageShell";
import {
  ACCESS_LABELS,
  STATUS_LABELS,
  type Company,
  type CompanyProfile,
  type Paged,
} from "@/lib/platform";
import type { ActionResult } from "@/lib/admin-users";
import { createCompany } from "@/app/actions/platform";
import { CompanyStatusDialog } from "./CompanyProfilePanel";
import { Pagination } from "./PlatformViews";
import {
  BTN_PRIMARY,
  BTN_SECONDARY,
  BTN_WARN,
  Dialog,
  Feedback,
  INPUT,
  LoadError,
  TextField,
} from "./form";

function initialsOf(name: string) {
  const parts = name.trim().split(/\s+/);
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase() || "DM";
  return (parts[parts.length - 2][0] + parts[parts.length - 1][0]).toUpperCase();
}

/** Thanh tìm kiếm phong cách Floating Control Island */
function FilterToolbarIsland({
  canWrite,
  onOpenCreate,
  totalResults,
}: {
  canWrite: boolean;
  onOpenCreate: () => void;
  totalResults: number;
}) {
  const searchParams = useSearchParams();
  const q = searchParams.get("q") ?? "";
  const status = searchParams.get("status") ?? "";
  const hasFilter = Boolean(q || status);

  return (
    <div className="relative mb-6 rounded-2xl border border-line bg-paper/90 p-3 shadow-bento backdrop-blur-md transition-all hover:shadow-bento-hover">
      <form method="get" className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex flex-1 flex-wrap items-center gap-2.5">
          {/* Ô tìm kiếm với icon và phím tắt */}
          <div className="relative min-w-0 basis-full sm:basis-auto flex-1 sm:max-w-sm">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" aria-hidden="true" />
            <input
              type="text"
              name="q"
              aria-label="Tìm công ty theo tên hoặc mã"
              defaultValue={q}
              placeholder="Tìm tên hoặc mã công ty…"
              className="h-10 w-full rounded-xl border border-line bg-mist/40 pl-10 pr-12 text-[13.5px] text-ink placeholder:text-muted/60 transition-all focus:border-blue focus:bg-paper focus:outline-none focus:ring-2 focus:ring-blue/10"
            />
          </div>

          {/* Bộ lọc trạng thái */}
          <div className="w-full sm:w-auto">
            <select
              name="status"
              defaultValue={status}
              aria-label="Lọc theo trạng thái tổ chức"
              className="h-10 w-full rounded-xl border border-line bg-mist/40 px-3 text-[13px] font-medium text-ink transition-colors focus:border-blue focus:bg-paper focus:outline-none focus:ring-2 focus:ring-blue/10 sm:w-auto"
            >
              <option value="">Tất cả trạng thái</option>
              {Object.entries(STATUS_LABELS).map(([v, label]) => (
                <option key={v} value={v}>
                  {label}
                </option>
              ))}
              <option value="expired">Đã hết hạn sử dụng</option>
              <option value="expiring">Hết hạn trong 7 ngày tới</option>
            </select>
          </div>

          {/* Nút Tìm kiếm */}
          <button
            type="submit"
            className="inline-flex h-10 items-center gap-1.5 rounded-xl border border-line bg-paper px-4 text-[13px] font-semibold text-ink shadow-2xs transition-all hover:border-blue hover:text-blue active:scale-[0.98]"
          >
            <Search className="h-3.5 w-3.5 text-muted" aria-hidden="true" />
            <span>Lọc</span>
          </button>

          {/* Nút Xóa bộ lọc nếu đang kích hoạt */}
          {hasFilter && (
            <Link
              href="/admin/cong-ty"
              className="inline-flex h-10 items-center gap-1.5 rounded-xl border border-line bg-paper px-3 text-[12.5px] font-semibold text-ink2 transition-colors hover:bg-mist"
              title="Đặt lại bộ lọc về mặc định"
            >
              <RotateCcw className="h-3.5 w-3.5 text-muted" aria-hidden="true" />
              <span>Xóa lọc</span>
            </Link>
          )}

          {hasFilter && (
            <span className="font-mono text-xs text-muted">
              ({totalResults} công ty khớp)
            </span>
          )}
        </div>

        {/* Nút Thêm công ty */}
        {canWrite && (
          <div className="border-t border-line-soft pt-3 lg:border-t-0 lg:pt-0">
            <button
              type="button"
              onClick={onOpenCreate}
              className="group inline-flex h-10 items-center gap-2 rounded-xl bg-blue px-4 text-[13px] font-semibold text-white shadow-sm transition-all hover:bg-blue-hi active:scale-[0.98]"
            >
              <span className="flex h-5 w-5 items-center justify-center rounded-md bg-white/15 transition-transform duration-200 group-hover:rotate-90">
                <Plus className="h-3.5 w-3.5 text-white" aria-hidden="true" />
              </span>
              <span>Tạo công ty</span>
            </button>
          </div>
        )}
      </form>
    </div>
  );
}

/** Khung xương tải trang mượt mà */
export function CompaniesSkeleton() {
  return (
    <div className="space-y-6 animate-pulse">
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {Array.from({ length: 4 }).map((_, i) => (
          <div key={i} className="h-28 rounded-2xl border border-line bg-paper/60 p-5 shadow-bento" />
        ))}
      </div>
      <div className="h-16 rounded-2xl border border-line bg-paper/60 p-4 shadow-bento" />
      <div className="h-[480px] rounded-2xl border border-line bg-paper/60 shadow-bento" />
    </div>
  );
}

export default function CompaniesView({
  companies,
  loadError,
  paging,
  access = "owner",
}: {
  companies: (Company & { profile?: CompanyProfile })[];
  loadError?: string;
  paging?: Omit<Paged<Company>, "items">;
  access?: string;
}) {
  const [editing, setEditing] = useState(false);
  const [statusCompany, setStatusCompany] = useState<Company | null>(null);
  const canWrite = access === "owner" || access === "support";
  const [pending, start] = useTransition();
  const [result, setResult] = useState<ActionResult | null>(null);
  const router = useRouter();

  const totalCount = paging?.total ?? companies.length;
  const activeCount = companies.filter((c) => c.is_active).length;
  const lockedCount = companies.filter((c) => !c.is_active).length;
  const totalUsers = companies.reduce((sum, c) => sum + (c.user_count || 0), 0);
  const activePercent = companies.length > 0 ? Math.round((activeCount / companies.length) * 100) : 0;

  return (
    <PageShell
      title="Quản lý công ty"
      desc="Tìm khách hàng, quản lý quyền truy cập và theo dõi vòng đời sử dụng. Các thống kê hoạt động bên dưới tính trên danh sách đang hiển thị."

    >
      <LoadError message={loadError} />
      <Feedback result={result} />

      {/* KPI Section với Double-Bezel Architecture */}
      <div className="platform-company-metrics mb-6 grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
        {/* Card 1: Tổng tổ chức */}
        <div className="group relative overflow-hidden rounded-2xl border border-line bg-paper p-5 shadow-bento transition-all duration-300 hover:shadow-bento-hover">
          <div className="flex items-center justify-between">
            <span className="text-[12px] font-semibold uppercase tracking-wider text-muted">Tổng công ty khớp lọc</span>
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-mist text-blue transition-colors group-hover:bg-blue group-hover:text-white">
              <Building2 className="h-4 w-4" aria-hidden="true" />
            </div>
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="font-display text-3xl font-extrabold tracking-tight tabular-nums text-ink">
              {totalCount}
            </span>
            <span className="font-mono text-xs text-muted">doanh nghiệp</span>
          </div>
          <div className="mt-3.5 flex items-center gap-2">
            <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-mist">
              <div
                className="h-full rounded-full bg-blue transition-all duration-700"
                style={{ width: `${Math.min(activePercent, 100)}%` }}
              />
            </div>
            <span className="font-mono text-[11px] font-medium text-muted">
              {activePercent}% trong danh sách
            </span>
          </div>
        </div>

        {/* Card 2: Đang hoạt động */}
        <div className="group relative overflow-hidden rounded-2xl border border-line bg-paper p-5 shadow-bento transition-all duration-300 hover:shadow-bento-hover">
          <div className="flex items-center justify-between">
            <span className="text-[12px] font-semibold uppercase tracking-wider text-muted">Đang hoạt động</span>
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-ok-soft text-ok transition-colors group-hover:bg-ok group-hover:text-white">
              <ShieldCheck className="h-4 w-4" aria-hidden="true" />
            </div>
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="font-display text-3xl font-extrabold tracking-tight tabular-nums text-ok">
              {activeCount}
            </span>
            <span className="font-mono text-xs text-muted">đơn vị</span>
          </div>
          <div className="mt-3.5 flex items-center gap-1.5 text-[11.5px] text-ok">
            <span className="relative flex h-2 w-2">
              <span className="relative inline-flex h-2 w-2 rounded-full bg-ok" />
            </span>
            <span className="font-medium">Đang bật quyền truy cập</span>
          </div>
        </div>

        {/* Card 3: Đã khóa hoặc tạm ngưng */}
        <div className="group relative overflow-hidden rounded-2xl border border-line bg-paper p-5 shadow-bento transition-all duration-300 hover:shadow-bento-hover">
          <div className="flex items-center justify-between">
            <span className="text-[12px] font-semibold uppercase tracking-wider text-muted">Cần chú ý / Đã khóa</span>
            <div className={`flex h-8 w-8 items-center justify-center rounded-xl transition-colors ${
              lockedCount > 0 ? "bg-warn-soft text-warn group-hover:bg-warn group-hover:text-white" : "bg-mist text-muted"
            }`}>
              <ShieldAlert className="h-4 w-4" aria-hidden="true" />
            </div>
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className={`font-display text-3xl font-extrabold tracking-tight tabular-nums ${
              lockedCount > 0 ? "text-warn" : "text-muted"
            }`}>
              {lockedCount}
            </span>
            <span className="font-mono text-xs text-muted">tạm ngưng</span>
          </div>
          <div className="mt-3.5 flex items-center gap-1.5 text-[11.5px] text-muted">
            <span className={`h-1.5 w-1.5 rounded-full ${lockedCount > 0 ? "bg-warn" : "bg-muted/40"}`} />
            <span>Quyền truy cập đang tắt</span>
          </div>
        </div>

        {/* Card 4: Tổng quy mô nhân sự */}
        <div className="group relative overflow-hidden rounded-2xl border border-line bg-paper p-5 shadow-bento transition-all duration-300 hover:shadow-bento-hover">
          <div className="flex items-center justify-between">
            <span className="text-[12px] font-semibold uppercase tracking-wider text-muted">Nhân sự hiển thị</span>
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-mist text-ink transition-colors group-hover:bg-blue group-hover:text-white">
              <Users className="h-4 w-4" aria-hidden="true" />
            </div>
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="font-display text-3xl font-extrabold tracking-tight tabular-nums text-ink">
              {totalUsers.toLocaleString("vi-VN")}
            </span>
            <span className="font-mono text-xs text-muted">tài khoản</span>
          </div>
          <div className="mt-3.5 flex items-center gap-1.5 text-[11.5px] text-muted">
            <UserCheck className="h-3.5 w-3.5 text-muted/70" aria-hidden="true" />
            <span>Phân bổ trên {companies.length} công ty hiển thị</span>
          </div>
        </div>
      </div>

      {/* Floating Filter Toolbar */}
      <Suspense fallback={<div className="mb-6 h-16 animate-pulse rounded-2xl border border-line bg-paper/60 p-4 shadow-bento" />}>
        <FilterToolbarIsland
          canWrite={canWrite}
          onOpenCreate={() => {
            setResult(null);
            setEditing(true);
          }}
          totalResults={totalCount}
        />
      </Suspense>

      {/* Main Content Area */}
      {companies.length === 0 ? (
        !loadError && (
          <div className="rounded-2xl border border-dashed border-line bg-mist/40 p-12 text-center">
            <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl border border-line bg-paper text-muted shadow-xs">
              <Building2 className="h-7 w-7" aria-hidden="true" />
            </div>
            <h3 className="mt-4 font-display text-lg font-bold text-ink">Không có dữ liệu tổ chức phù hợp</h3>
            <p className="mx-auto mt-1.5 max-w-[46ch] text-[13.5px] leading-relaxed text-muted">
              Không tìm thấy công ty nào khớp với bộ lọc hiện tại. Thử điều chỉnh lại từ khóa hoặc xóa bộ lọc để xem toàn bộ danh sách.
            </p>
            <div className="mt-5 flex items-center justify-center gap-3">
              <Link
                href="/admin/cong-ty"
                className="inline-flex items-center gap-1.5 rounded-xl border border-line bg-paper px-4 py-2 text-xs font-semibold text-ink shadow-2xs hover:border-blue transition-all"
              >
                <RotateCcw className="h-3.5 w-3.5 text-muted" aria-hidden="true" />
                <span>Đặt lại bộ lọc</span>
              </Link>
              {canWrite && (
                <button
                  type="button"
                  onClick={() => {
                    setResult(null);
                    setEditing(true);
                  }}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-blue px-4 py-2 text-xs font-semibold text-white shadow-xs hover:bg-blue-hi transition-all"
                >
                  <Plus className="h-3.5 w-3.5 text-white" aria-hidden="true" />
                  <span>Tạo công ty mới</span>
                </button>
              )}
            </div>
          </div>
        )
      ) : (
        /* ==================== FLAGSHIP B2B DATA TABLE ==================== */
        <div className="mb-6 overflow-hidden rounded-2xl border border-line bg-paper shadow-bento">
          <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Danh sách công ty, cuộn ngang để xem thêm cột">
            <table className="w-full border-collapse text-left text-sm">
              <caption className="sr-only">Danh sách công ty và quyền truy cập</caption>
              <thead>
                <tr className="border-b border-line bg-mist/60 text-[11px] font-mono uppercase tracking-[0.1em] text-muted">
                  <th scope="col" className="px-5 py-3.5 font-semibold min-w-[220px]">Tổ chức & Mã định danh</th>
                  <th scope="col" className="px-4 py-3.5 font-semibold min-w-[180px]">Quản trị viên công ty</th>
                  <th scope="col" className="px-4 py-3.5 font-semibold min-w-[130px]">Trạng thái</th>
                  <th scope="col" className="px-4 py-3.5 text-right font-semibold min-w-[76px]">Nhân sự</th>
                  <th scope="col" className="px-4 py-3.5 text-right font-semibold min-w-[76px]">Dự án</th>
                  <th scope="col" className="px-4 py-3.5 text-right font-semibold min-w-[76px]">Tài liệu</th>
                  <th scope="col" className="px-4 py-3.5 text-right font-semibold min-w-[76px]">Phiên luyện</th>
                  <th scope="col" className="px-4 py-3.5 font-semibold min-w-[140px]">Gói / Hạn dùng</th>
                  <th scope="col" className="px-5 py-3.5 text-right font-semibold min-w-[110px]">Thao tác</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line-soft">
                {companies.map((c) => (
                  <tr
                    key={c.id}
                    className="group relative transition-colors duration-150 hover:bg-mist/40"
                  >
                    {/* Tên & Logo công ty */}
                    <td className="px-5 py-4 align-middle">
                      <div className="flex items-center gap-3.5">
                        <span
                          aria-hidden="true"
                          className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-slab to-slab2 font-mono text-[12px] font-bold text-white shadow-2xs transition-transform duration-200 group-hover:scale-105"
                        >
                          {initialsOf(c.name)}
                        </span>
                        <div className="min-w-0">
                          <Link
                            href={`/admin/cong-ty/${encodeURIComponent(c.id)}`}
                            className="block truncate text-[14px] font-bold text-ink transition-colors hover:text-blue hover:underline"
                          >
                            {c.name}
                          </Link>
                          <div className="mt-0.5 flex items-center gap-1.5">
                            <span className="rounded bg-mist px-1.5 py-0.5 font-mono text-[11px] text-muted border border-line-soft">
                              {c.id}
                            </span>
                          </div>
                        </div>
                      </div>
                    </td>

                    {/* Quản trị viên */}
                    <td className="px-4 py-4 align-middle">
                      <div className="min-w-0">
                        <div className="flex items-center gap-1.5">
                          <span className="truncate text-[13.5px] font-semibold text-ink">
                            {c.admin_name ?? "Chưa chỉ định"}
                          </span>
                          {c.admin_count > 1 && (
                            <span className="rounded-full bg-mist px-1.5 py-0.2 font-mono text-[12px] text-muted border border-line-soft">
                              +{c.admin_count - 1}
                            </span>
                          )}
                        </div>
                        {c.admin_email ? (
                          <div className="mt-0.5 flex items-center gap-1 text-[11.5px] text-muted">
                            <Mail className="h-3 w-3 shrink-0 text-muted/60" aria-hidden="true" />
                            <span className="truncate font-mono">{c.admin_email}</span>
                          </div>
                        ) : (
                          <span className="text-[11.5px] text-muted/60">—</span>
                        )}
                      </div>
                    </td>

                    {/* Trạng thái hoạt động */}
                    <td className="px-4 py-4 align-middle">
                      <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 font-mono text-[11px] font-semibold border ${
                        c.is_active
                          ? "border-ok-edge bg-ok-soft text-ok"
                          : "border-warn-edge bg-warn-soft text-warn"
                      }`}>
                        <span className={`h-1.5 w-1.5 rounded-full ${c.is_active ? "bg-ok" : "bg-warn"}`} />
                        <span>
                          {c.profile
                            ? STATUS_LABELS[c.profile.status]
                            : c.is_active
                              ? "Hoạt động"
                              : "Đã khóa"}
                        </span>
                      </span>
                    </td>

                    {/* Các cột số liệu (căn phải, tabular-nums) */}
                    <td className="px-4 py-4 text-right align-middle font-mono text-[13.5px] font-semibold tabular-nums text-ink">
                      {c.user_count.toLocaleString("vi-VN")}
                    </td>

                    <td className="px-4 py-4 text-right align-middle font-mono text-[13.5px] font-semibold tabular-nums text-ink">
                      {c.project_count.toLocaleString("vi-VN")}
                    </td>

                    <td className="px-4 py-4 text-right align-middle font-mono text-[13.5px] font-semibold tabular-nums text-ink">
                      {c.document_count.toLocaleString("vi-VN")}
                    </td>

                    <td className="px-4 py-4 text-right align-middle font-mono text-[13.5px] font-semibold tabular-nums text-ink">
                      {c.session_count.toLocaleString("vi-VN")}
                    </td>

                    {/* Hạn sử dụng & Gói */}
                    <td className="px-4 py-4 align-middle">
                      <div className="min-w-0">
                        <span className="block truncate text-[12.5px] font-medium text-ink">
                          {c.profile?.ends_on ? `Hết: ${c.profile.ends_on}` : "Không giới hạn"}
                        </span>
                        {c.profile ? (
                          <span className="block truncate text-[11px] text-muted">
                            {ACCESS_LABELS[c.profile.access_state]}
                          </span>
                        ) : (
                          <span className="text-[11px] text-muted">Tiêu chuẩn</span>
                        )}
                      </div>
                    </td>

                    {/* Thao tác */}
                    <td className="px-5 py-4 text-right align-middle">
                      <div className="flex items-center justify-end gap-1.5">
                        <Link
                          href={`/admin/cong-ty/${encodeURIComponent(c.id)}`}
                          className="group/btn inline-flex items-center gap-1 rounded-xl border border-line bg-paper px-2.5 py-1.5 text-xs font-semibold text-ink shadow-2xs transition-all hover:border-blue hover:bg-mist/50 hover:text-blue active:scale-[0.98]"
                        >
                          <span>Chi tiết</span>
                          <ArrowUpRight className="h-3 w-3 text-muted transition-transform duration-200 group-hover/btn:translate-x-0.5 group-hover/btn:-translate-y-0.5" aria-hidden="true" />
                        </Link>

                        {canWrite && (
                          <button
                            type="button"
                            disabled={pending}
                            onClick={() => setStatusCompany(c)}
                            className={`inline-flex items-center gap-1 rounded-xl border px-2.5 py-1.5 text-xs font-semibold transition-all disabled:opacity-50 active:scale-[0.98] ${
                              c.is_active
                                ? "border-warn-edge bg-warn-soft text-warn hover:border-warn hover:text-warn-hi"
                                : "border-ok-edge bg-ok-soft text-ok hover:border-ok hover:text-ok-hi"
                            }`}
                            title={c.is_active ? "Tạm ngưng quyền truy cập của công ty" : "Mở lại quyền truy cập cho công ty"}
                          >
                            {c.is_active ? (
                              <>
                                <Lock className="h-3 w-3" aria-hidden="true" />
                                <span>Khóa</span>
                              </>
                            ) : (
                              <>
                                <Unlock className="h-3 w-3" aria-hidden="true" />
                                <span>Mở</span>
                              </>
                            )}
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Pagination thanh lịch */}
      {paging && (
        <div className="mt-2 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-line bg-paper px-5 py-3.5 shadow-bento">
          <span className="font-mono text-xs text-muted">
            {companies.length} công ty đang hiển thị · {totalCount} kết quả
          </span>
          <Pagination {...paging} />
        </div>
      )}

      {/* Dialog Khóa / Mở lại công ty */}
      {statusCompany && (
        <CompanyStatusDialog
          company={statusCompany}
          onClose={() => setStatusCompany(null)}
        />
      )}

      {/* Dialog Tạo công ty mới */}
      {editing && (
        <Dialog title="Đăng ký tổ chức & Quản trị viên" onClose={() => setEditing(false)}>
          <form
            className="space-y-4 p-6"
            onSubmit={(e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              const get = (key: string) => String(f.get(key) ?? "").trim();
              start(async () => {
                const r = await createCompany({
                  id: get("id"),
                  name: get("name"),
                  admin_name: get("admin_name"),
                  admin_email: get("admin_email"),
                  admin_password: String(f.get("admin_password") ?? ""),
                });
                setResult(r);
                if (r.ok) {
                  setEditing(false);
                  router.refresh();
                }
              });
            }}
          >
            <TextField
              label="Mã định danh công ty (Company ID)"
              name="id"
              pattern="[A-Za-z0-9_-]+"
              maxLength={64}
              hint="Chuỗi viết thường không dấu, dùng ký tự chữ, số và dấu gạch nối (vd: vinfast, vinhomes-central)."
              placeholder="vd: masterise-homes"
            />
            <TextField
              label="Tên doanh nghiệp / Tổ chức"
              name="name"
              minLength={2}
              maxLength={120}
              placeholder="vd: Công ty Cổ phần Tập đoàn Masterise"
            />
            <div className="grid gap-3 sm:grid-cols-2">
              <TextField
                label="Họ và tên Quản trị viên"
                name="admin_name"
                minLength={2}
                placeholder="vd: Trần Quốc Bảo"
              />
              <TextField
                label="Email quản trị công ty"
                name="admin_email"
                type="email"
                placeholder="admin@masterise.vn"
              />
            </div>
            <div>
              <label className="mb-1.5 block text-[13.5px] font-semibold text-ink">
                Mật khẩu khởi tạo ban đầu
              </label>
              <input
                className={`${INPUT} font-mono`}
                name="admin_password"
                type="password"
                autoComplete="new-password"
                minLength={8}
                required
                placeholder="Tối thiểu 8 ký tự an toàn"
              />
            </div>
            <div className="rounded-xl border border-line-soft bg-mist p-3.5 text-xs leading-relaxed text-muted">
              <p className="font-semibold text-ink">Lưu ý phân quyền multi-tenant:</p>
              Tài khoản này sẽ nắm toàn quyền `company_admin` để quản lý tài liệu, dự án, kịch bản và phân quyền cho các trưởng nhóm (lead) cùng chuyên viên tư vấn (trainee) của đơn vị.
            </div>

            <Feedback result={result} />

            <div className="flex items-center justify-end gap-2.5 border-t border-line-soft pt-4">
              <button
                type="button"
                onClick={() => setEditing(false)}
                className={BTN_SECONDARY}
              >
                Hủy bỏ
              </button>
              <button
                disabled={pending}
                className="inline-flex items-center gap-2 rounded-xl bg-blue px-5 py-2.5 text-[13.5px] font-semibold text-white shadow-sm transition-all hover:bg-blue-hi disabled:cursor-not-allowed disabled:opacity-50 active:scale-[0.98]"
              >
                {pending ? "Đang khởi tạo…" : "Xác nhận tạo tổ chức"}
              </button>
            </div>
          </form>
        </Dialog>
      )}
    </PageShell>
  );
}
