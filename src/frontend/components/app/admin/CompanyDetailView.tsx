"use client";

import { useState, useTransition, type ReactNode } from "react";
import {
  Building2,
  CheckCircle2,
  FileText,
  FolderKanban,
  KeyRound,
  Link2,
  Lock,
  Plus,
  Play,
  Shield,
  ShieldAlert,
  Unlock,
  UserCheck,
  Users,
} from "lucide-react";
import { CompanyStatusDialog } from "./CompanyProfilePanel";
import { useRouter } from "next/navigation";
import PageShell from "../PageShell";
import { Badge, Dot, EmptyState, TableWrap, Td, Th } from "../kit";
import {
  BTN_DANGER,
  BTN_PRIMARY,
  BTN_SECONDARY,
  BTN_WARN,
  Dialog,
  Feedback,
  Flash,
  LoadError,
  TextField,
} from "./form";
import { PasswordField } from "./UsersView";
import {
  createCompanyAdmin,
  resetCompanyAdminPassword,
  platformWrite,
  updateCompanyAdmin,
} from "@/app/actions/platform";
import { formatDateTime } from "@/lib/admin";
import type { ActionResult, AdminUser } from "@/lib/admin-users";
import type { Company } from "@/lib/platform";

export default function CompanyDetailView({
  company,
  admins,
  loadError,
  children,
  access = "owner",
}: {
  company: Company;
  admins: AdminUser[];
  loadError?: string;
  children?: ReactNode;
  access?: string;
}) {
  const [pending, start] = useTransition();
  const [result, setResult] = useState<ActionResult | null>(null);
  const [flash, setFlash] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [resetting, setResetting] = useState<AdminUser | null>(null);
  const [statusOpen, setStatusOpen] = useState(false);
  const [invitation, setInvitation] = useState<string | null>(null);
  const canWrite = access === "owner" || access === "support";
  const router = useRouter();

  const run = (action: () => Promise<ActionResult>, message: string) =>
    start(async () => {
      const r = await action();
      setResult(r);
      setFlash(r.ok ? message : null);
      if (r.ok) router.refresh();
    });

  const done = (message: string) => {
    setCreating(false);
    setResetting(null);
    setResult(null);
    setFlash(message);
    router.refresh();
  };

  return (
    <PageShell
      title={company.name}
      desc="Quản trị hệ thống cấp và quản lý tài khoản quản trị công ty. Dữ liệu nội bộ (tài khoản nhân viên, dự án, tài liệu, phiên luyện) do quản trị công ty quản lý."
      aside={
        <div className="flex items-center gap-2.5">
          <Badge tone={company.is_active ? "good" : "warn"} className="gap-1.5">
            <Dot tone={company.is_active ? "good" : "warn"} />
            <span>{company.is_active ? "Đang hoạt động" : "Đã khóa truy cập"}</span>
          </Badge>
          {canWrite && (
            <button
              type="button"
              disabled={pending}
              className={company.is_active ? BTN_WARN : BTN_SECONDARY}
              onClick={() => setStatusOpen(true)}
            >
              {company.is_active ? (
                <>
                  <Lock className="mr-1 h-3.5 w-3.5 inline" aria-hidden="true" />
                  <span>Khóa sử dụng</span>
                </>
              ) : (
                <>
                  <Unlock className="mr-1 h-3.5 w-3.5 inline" aria-hidden="true" />
                  <span>Mở sử dụng</span>
                </>
              )}
            </button>
          )}
        </div>
      }
    >
      <LoadError message={loadError} />
      <Flash message={flash} />
      {!creating && !resetting && <Feedback result={result} />}

      {/* KPI Bento Strip */}
      <div className="mb-7 grid grid-cols-2 gap-4 lg:grid-cols-4">
        <div className="rounded-2xl border border-line bg-paper p-5 shadow-bento">
          <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-muted">
            <span>Người dùng</span>
            <Users className="h-4 w-4 text-muted" aria-hidden="true" />
          </div>
          <div className="mt-3 font-display text-3xl font-extrabold tabular-nums text-ink">
            {company.user_count}
          </div>
          <p className="mt-2 text-xs text-muted">
            {company.admin_count} tài khoản quản trị công ty
          </p>
        </div>

        <div className="rounded-2xl border border-line bg-paper p-5 shadow-bento">
          <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-muted">
            <span>Tổng dự án</span>
            <FolderKanban className="h-4 w-4 text-muted" aria-hidden="true" />
          </div>
          <div className="mt-3 font-display text-3xl font-extrabold tabular-nums text-ink">
            {company.project_count}
          </div>
          <p className="mt-2 text-xs text-muted">Dự án / Sản phẩm</p>
        </div>

        <div className="rounded-2xl border border-line bg-paper p-5 shadow-bento">
          <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-muted">
            <span>Kho tài liệu RAG</span>
            <FileText className="h-4 w-4 text-muted" aria-hidden="true" />
          </div>
          <div className="mt-3 font-display text-3xl font-extrabold tabular-nums text-ink">
            {company.document_count}
          </div>
          <p className="mt-2 text-xs text-muted">File đã lập chỉ mục</p>
        </div>

        <div className="rounded-2xl border border-line bg-paper p-5 shadow-bento">
          <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-muted">
            <span>Phiên luyện tập</span>
            <Play className="h-4 w-4 text-teal" aria-hidden="true" />
          </div>
          <div className="mt-3 font-display text-3xl font-extrabold tabular-nums text-teal">
            {company.session_count}
          </div>
          <p className="mt-2 text-xs text-muted">Đã lưu trong hệ thống</p>
        </div>
      </div>

      {children}

      {/* Bảng Quản trị viên công ty */}
      <section className="mt-8 rounded-2xl border border-line bg-paper shadow-bento overflow-hidden">
        <div className="flex items-center justify-between border-b border-line-soft bg-mist/40 px-5 py-4">
          <div>
            <h2 className="text-base font-bold text-ink">Tài khoản Quản trị Công ty (Company Admins)</h2>
            <p className="mt-0.5 text-xs text-muted">
              Quản trị viên công ty tự cấp quyền nhân sự và thiết lập dữ liệu nội bộ.
            </p>
          </div>
          {canWrite && (
            <button
              type="button"
              className={`${BTN_PRIMARY} flex items-center gap-1.5`}
              disabled={!!loadError}
              onClick={() => {
                setResult(null);
                setCreating(true);
              }}
            >
              <Plus className="h-4 w-4" aria-hidden="true" />
              <span>Thêm quản trị viên</span>
            </button>
          )}
        </div>

        {admins.length === 0 ? (
          <div className="p-8">
            <EmptyState
              title="Công ty chưa có tài khoản quản trị nào"
              desc="Hãy tạo tài khoản quản trị đầu tiên để bàn giao cho công ty tự cấp tài khoản sale và nạp tài liệu."
            />
          </div>
        ) : (
          <TableWrap>
            <thead>
              <tr className="border-b border-line bg-mist/60 text-[14px] font-mono uppercase tracking-[0.1em] text-muted">
                <th className="px-5 py-3.5 font-semibold min-w-[220px]">Họ tên & Email</th>
                <th className="px-4 py-3.5 font-semibold min-w-[180px]">Đăng nhập gần nhất</th>
                <th className="px-4 py-3.5 font-semibold min-w-[130px]">Trạng thái</th>
                <th className="px-5 py-3.5 text-right font-semibold min-w-[280px]">Thao tác bảo mật</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line-soft">
              {admins.map((u) => (
                <tr key={u.id} className="hover:bg-mist/40 transition-colors">
                  <td className="px-5 py-4">
                    <span className="block font-bold text-ink text-sm">{u.full_name}</span>
                    <span className="block font-mono text-xs text-muted">{u.email}</span>
                  </td>
                  <td className="px-4 py-4 font-mono text-xs text-muted">
                    {u.last_login_at ? formatDateTime(u.last_login_at) : "chưa đăng nhập"}
                  </td>
                  <td className="px-4 py-4">
                    <Badge tone={u.is_active ? "good" : "warn"} className="gap-1.5">
                      <Dot tone={u.is_active ? "good" : "warn"} />
                      <span>{u.is_active ? "Đang sử dụng" : "Đã khóa"}</span>
                    </Badge>
                  </td>
                  <td className="px-5 py-4 text-right">
                    {canWrite && (
                      <div className="flex items-center justify-end gap-1.5">
                        {u.is_active && (
                          <button
                            type="button"
                            className="inline-flex items-center gap-1 rounded-lg border border-line bg-paper px-2.5 py-1 text-xs font-semibold text-ink hover:border-blue transition-colors"
                            disabled={pending}
                            onClick={() =>
                              start(async () => {
                                const r = await platformWrite<{ activation_path: string }>(
                                  `/api/v1/platform/tenants/${encodeURIComponent(company.id)}/admins/${u.id}/invitation`,
                                  "POST",
                                  undefined
                                );
                                setResult(r);
                                if (r.ok && r.data) {
                                  setInvitation(new URL(r.data.activation_path, window.location.origin).href);
                                }
                              })
                            }
                            title="Tạo liên kết gửi riêng cho admin kích hoạt"
                          >
                            <Link2 className="h-3 w-3 text-muted" aria-hidden="true" />
                            <span>Link kích hoạt</span>
                          </button>
                        )}
                        <button
                          type="button"
                          className="inline-flex items-center gap-1 rounded-lg border border-line bg-paper px-2.5 py-1 text-xs font-semibold text-ink hover:border-blue transition-colors"
                          disabled={pending}
                          onClick={() => {
                            setResult(null);
                            setResetting(u);
                          }}
                        >
                          <KeyRound className="h-3 w-3 text-muted" aria-hidden="true" />
                          <span>Đổi mật khẩu</span>
                        </button>
                        <button
                          type="button"
                          className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-xs font-semibold transition-colors disabled:opacity-50 ${
                            u.is_active
                              ? "border-warn-edge bg-warn-soft text-warn hover:border-warn"
                              : "border-ok-edge bg-ok-soft text-ok hover:border-ok"
                          }`}
                          disabled={pending}
                          onClick={() =>
                            run(
                              () => updateCompanyAdmin(company.id, u.id, { is_active: !u.is_active }),
                              u.is_active ? `Đã khóa ${u.email}.` : `Đã mở khóa ${u.email}.`
                            )
                          }
                        >
                          {u.is_active ? (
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
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </TableWrap>
        )}
      </section>

      {/* Dialogs */}
      {creating && (
        <CreateAdminDialog company={company} onClose={() => setCreating(false)} onDone={done} />
      )}
      {resetting && (
        <ResetDialog company={company} user={resetting} onClose={() => setResetting(null)} onDone={done} />
      )}
      {statusOpen && (
        <CompanyStatusDialog company={company} onClose={() => setStatusOpen(false)} />
      )}
      {invitation && (
        <Dialog title="Liên kết kích hoạt tài khoản" onClose={() => setInvitation(null)}>
          <div className="space-y-4 p-6">
            <p className="text-xs text-muted leading-relaxed">
              Liên kết này chỉ có hiệu lực một lần duy nhất trong vòng 24 giờ. Vui lòng chuyển trực tiếp cho người nhận qua kênh an toàn.
            </p>
            <input
              aria-label="Liên kết kích hoạt"
              className="w-full rounded-xl border border-line bg-mist p-3 font-mono text-xs text-ink select-all focus:outline-none"
              readOnly
              value={invitation}
              onFocus={(e) => e.target.select()}
            />
          </div>
        </Dialog>
      )}
    </PageShell>
  );
}

function CreateAdminDialog({
  company,
  onClose,
  onDone,
}: {
  company: Company;
  onClose: () => void;
  onDone: (msg: string) => void;
}) {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [result, setResult] = useState<ActionResult | null>(null);
  const [pending, start] = useTransition();

  return (
    <Dialog title={`Thêm quản trị viên · ${company.name}`} onClose={onClose}>
      <form
        className="space-y-4 p-6"
        onSubmit={(e) => {
          e.preventDefault();
          start(async () => {
            const r = await createCompanyAdmin(company.id, {
              full_name: name.trim(),
              email: email.trim(),
              password,
            });
            setResult(r);
            if (r.ok) onDone(`Đã tạo tài khoản quản trị ${email.trim().toLowerCase()} cho ${company.name}.`);
          });
        }}
      >
        <TextField
          label="Họ và tên"
          value={name}
          onChange={(e) => setName(e.target.value)}
          minLength={2}
          autoComplete="off"
          placeholder="vd: Nguyễn Văn A"
        />
        <TextField
          label="Email công việc"
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          autoComplete="off"
          placeholder="admin@congty.com"
        />
        <PasswordField value={password} onChange={setPassword} />
        <Feedback result={result} />
        <div className="flex justify-end gap-2 border-t border-line-soft pt-3">
          <button type="button" className={BTN_SECONDARY} onClick={onClose}>
            Hủy
          </button>
          <button type="submit" disabled={pending} className={BTN_PRIMARY}>
            {pending ? "Đang tạo…" : "Tạo tài khoản"}
          </button>
        </div>
      </form>
    </Dialog>
  );
}

function ResetDialog({
  company,
  user,
  onClose,
  onDone,
}: {
  company: Company;
  user: AdminUser;
  onClose: () => void;
  onDone: (msg: string) => void;
}) {
  const [password, setPassword] = useState("");
  const [result, setResult] = useState<ActionResult | null>(null);
  const [pending, start] = useTransition();

  return (
    <Dialog title={`Đặt lại mật khẩu · ${user.email}`} onClose={onClose}>
      <form
        className="space-y-4 p-6"
        onSubmit={(e) => {
          e.preventDefault();
          start(async () => {
            const r = await resetCompanyAdminPassword(company.id, user.id, password);
            setResult(r);
            if (r.ok) onDone(`Đã đặt lại mật khẩu cho ${user.email}; toàn bộ phiên cũ đã bị thu hồi.`);
          });
        }}
      >
        <PasswordField value={password} onChange={setPassword} />
        <Feedback result={result} />
        <div className="flex justify-end gap-2 border-t border-line-soft pt-3">
          <button type="button" className={BTN_SECONDARY} onClick={onClose}>
            Hủy
          </button>
          <button type="submit" disabled={pending} className={BTN_PRIMARY}>
            {pending ? "Đang lưu…" : "Xác nhận đổi mật khẩu"}
          </button>
        </div>
      </form>
    </Dialog>
  );
}
