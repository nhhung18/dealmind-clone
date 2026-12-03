"use client";

import { useEffect, useId, useMemo, useState, useTransition } from "react";
import PageShell from "../PageShell";
import { PaginationBar } from "../PaginationBar";
import { FilterChips, SearchBox } from "../Filters";
import { Avatar, Badge, Dot, EmptyState, TableWrap, Td, Th, Toolbar } from "../kit";
import { StatTile } from "../ui";
import { BTN_DANGER, BTN_PRIMARY, BTN_SECONDARY, Dialog, Feedback, Flash, INPUT, LABEL, LoadError, TextField } from "./form";
import { checkUserCapacity, createUser, resetUserPassword, updateUser } from "@/app/actions/admin-users";
import { MIN_PASSWORD, type ActionResult, type AdminUser } from "@/lib/admin-users";
import { COMPANY_ROLES, type CompanyRole } from "@/lib/roles";
import { usePagination } from "@/lib/use-pagination";

const ROLE_LABEL: Record<CompanyRole, string> = {
  trainee: "Sale tập sự",
  lead: "Trưởng nhóm",
  company_admin: "Quản trị công ty",
};

const ROLE_FILTERS = [
  { value: "all", label: "Tất cả" },
  ...COMPANY_ROLES.map((r) => ({ value: r, label: ROLE_LABEL[r] })),
];

type Status = "active" | "idle" | "locked";

const STATUS_META: Record<Status, { label: string; tone: "good" | "muted" | "warn" }> = {
  active: { label: "Đang dùng", tone: "good" },
  idle: { label: "Lâu không dùng", tone: "muted" },
  locked: { label: "Đã khoá", tone: "warn" },
};

const HOUR = 3_600_000;
const IDLE_AFTER = 7 * 24 * HOUR;

function statusOf(u: AdminUser, now: number): Status {
  if (!u.is_active) return "locked";
  if (!u.last_login_at || now - Date.parse(u.last_login_at) > IDLE_AFTER) return "idle";
  return "active";
}

function lastSeen(u: AdminUser, now: number): string {
  if (!u.last_login_at) return "chưa đăng nhập";
  const diff = now - Date.parse(u.last_login_at);
  if (diff < HOUR) return "vừa xong";
  if (diff < 24 * HOUR) return `${Math.floor(diff / HOUR)} giờ trước`;
  return `${Math.floor(diff / (24 * HOUR))} ngày trước`;
}

/** Mật khẩu ngẫu nhiên, bỏ ký tự dễ nhầm (0/O, 1/l/I) vì admin phải đọc cho người dùng. */
function randomPassword(): string {
  const chars = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789@#%";
  const picks = new Uint32Array(14);
  crypto.getRandomValues(picks);
  return Array.from(picks, (n) => chars[n % chars.length]).join("");
}

export function PasswordField({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const id = useId();
  return (
    <div>
      <label htmlFor={id} className={LABEL}>
        Mật khẩu
      </label>
      <div className="flex gap-2">
        {/* Hiện rõ chữ: admin là người đặt và phải chuyển mật khẩu cho người dùng. */}
        <input
          id={id}
          type="text"
          autoComplete="off"
          spellCheck={false}
          required
          minLength={MIN_PASSWORD}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          placeholder={`Ít nhất ${MIN_PASSWORD} ký tự`}
          className={`${INPUT} font-mono`}
        />
        <button type="button" onClick={() => onChange(randomPassword())} className={`${BTN_SECONDARY} shrink-0`}>
          Tạo ngẫu nhiên
        </button>
      </div>
      <p className="mt-1.5 text-[14px] leading-[1.45] text-muted">
        Hệ thống không gửi email. Bạn tự chuyển mật khẩu này cho người dùng.
      </p>
    </div>
  );
}

function RoleSelect({
  value,
  onChange,
  disabled,
}: {
  value: CompanyRole;
  onChange: (r: CompanyRole) => void;
  disabled?: boolean;
}) {
  const id = useId();
  return (
    <div>
      <label htmlFor={id} className={LABEL}>
        Vai trò
      </label>
      <select
        id={id}
        value={value}
        disabled={disabled}
        onChange={(e) => onChange(e.target.value as CompanyRole)}
        className={INPUT}
      >
        {COMPANY_ROLES.map((r) => (
          <option key={r} value={r}>
            {ROLE_LABEL[r]}
          </option>
        ))}
      </select>
    </div>
  );
}

/* ============================================================
   Thêm người dùng
   ============================================================ */

function CreateDialog({ onClose, onDone }: { onClose: () => void; onDone: (msg: string) => void }) {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<CompanyRole>("trainee");
  const [password, setPassword] = useState("");
  const [result, setResult] = useState<ActionResult | null>(null);
  const [pending, start] = useTransition();

  return (
    <Dialog title="Thêm người dùng" onClose={onClose}>
      <form
        className="flex flex-col gap-4 p-5"
        onSubmit={(e) => {
          e.preventDefault();
          start(async () => {
            const r = await createUser({ full_name: name.trim(), email: email.trim(), role, password });
            setResult(r);
            if (r.ok) onDone(`Đã tạo tài khoản ${email.trim().toLowerCase()} (${ROLE_LABEL[role]}).`);
          });
        }}
      >
        <TextField label="Họ và tên" value={name} onChange={(e) => setName(e.target.value)} minLength={2} autoComplete="off" />
        <TextField label="Email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="off" />
        <RoleSelect value={role} onChange={setRole} />
        <PasswordField value={password} onChange={setPassword} />
        <Feedback result={result} />
        <div className="flex justify-end">
          <button type="submit" disabled={pending} className={BTN_PRIMARY}>
            {pending ? "Đang tạo…" : "Tạo tài khoản"}
          </button>
        </div>
      </form>
    </Dialog>
  );
}

/* ============================================================
   Sửa · khoá · đặt lại mật khẩu
   ============================================================ */

function EditDialog({
  user,
  isMe,
  onClose,
  onDone,
}: {
  user: AdminUser;
  isMe: boolean;
  onClose: () => void;
  onDone: (msg: string) => void;
}) {
  const [name, setName] = useState(user.full_name);
  const [email, setEmail] = useState(user.email);
  const [role, setRole] = useState<CompanyRole>(user.role);
  const [password, setPassword] = useState("");
  const [result, setResult] = useState<ActionResult | null>(null);
  const [resetDone, setResetDone] = useState(false);
  const [pending, start] = useTransition();

  const run = (action: () => Promise<ActionResult>, done: (r: ActionResult) => void) =>
    start(async () => {
      const r = await action();
      setResult(r);
      if (r.ok) done(r);
    });

  const section = "border-b border-line-soft px-5 py-4 last:border-b-0";
  const legend = "mb-3 font-mono text-[14px] font-bold tracking-[0.12em] uppercase text-muted";

  return (
    <Dialog title={`Sửa tài khoản · ${user.full_name}`} onClose={onClose}>
      <form
        className={`${section} flex flex-col gap-4`}
        onSubmit={(e) => {
          e.preventDefault();
          run(
            () => updateUser(user.id, { full_name: name.trim(), email: email.trim(), role }),
            () => onDone(`Đã lưu thay đổi cho ${name.trim()}.`),
          );
        }}
      >
        <p className={legend}>Thông tin & vai trò</p>
        <TextField label="Họ và tên" value={name} onChange={(e) => setName(e.target.value)} minLength={2} autoComplete="off" />
        <TextField label="Email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="off" />
        <RoleSelect value={role} onChange={setRole} disabled={isMe} />
        <p className="-mt-2 text-[14px] leading-[1.45] text-muted">
          {isMe
            ? "Bạn không tự đổi vai trò của chính mình được — nhờ một quản trị khác."
            : "Đổi vai trò sẽ đăng xuất người này khỏi mọi thiết bị; họ đăng nhập lại để nhận quyền mới."}
        </p>
        <div className="flex justify-end">
          <button type="submit" disabled={pending} className={BTN_PRIMARY}>
            Lưu thay đổi
          </button>
        </div>
      </form>

      <form
        className={`${section} flex flex-col gap-3`}
        onSubmit={(e) => {
          e.preventDefault();
          setResetDone(false);
          run(
            () => resetUserPassword(user.id, password),
            () => setResetDone(true),
          );
        }}
      >
        <p className={legend}>Đặt lại mật khẩu</p>
        <PasswordField value={password} onChange={(v) => { setPassword(v); setResetDone(false); }} />
        {resetDone && (
          <p role="status" className="rounded-lg border border-ok-edge bg-ok-soft px-3 py-2 text-[14px] text-ok">
            Đã đặt lại. Mật khẩu mới đang hiện ở ô trên — chép lại trước khi đóng.
            {!isMe && " Người này đã bị đăng xuất khỏi mọi thiết bị."}
          </p>
        )}
        <div className="flex justify-end">
          <button type="submit" disabled={pending} className={BTN_SECONDARY}>
            Đặt lại mật khẩu
          </button>
        </div>
      </form>

      <div className={`${section} flex flex-col gap-3`}>
        <p className={legend}>Quyền truy cập</p>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="min-w-[14rem] flex-1 text-[14px] leading-[1.5] text-ink2">
            {isMe
              ? "Bạn không tự khoá tài khoản của chính mình được."
              : user.is_active
                ? "Khoá thì người này bị đăng xuất ngay và không đăng nhập lại được. Dữ liệu luyện tập vẫn giữ."
                : "Tài khoản đang bị khoá. Mở khoá để người này đăng nhập lại."}
          </p>
          <button
            type="button"
            disabled={pending || isMe}
            onClick={() =>
              run(
                async () => {
                  if (!user.is_active) {
                    const capacity = await checkUserCapacity();
                    if (!capacity.ok) return capacity;
                  }
                  return updateUser(user.id, { is_active: !user.is_active });
                },
                () => onDone(user.is_active ? `Đã khoá tài khoản ${user.email}.` : `Đã mở khoá tài khoản ${user.email}.`),
              )
            }
            className={user.is_active ? BTN_DANGER : BTN_PRIMARY}
          >
            {user.is_active ? "Khoá tài khoản" : "Mở khoá"}
          </button>
        </div>
        <Feedback result={result} />
      </div>
    </Dialog>
  );
}

/* ============================================================
   Màn chính
   ============================================================ */

export default function UsersView({
  users,
  loadError,
  meEmail,
  now,
}: {
  users: AdminUser[];
  loadError?: string;
  meEmail: string;
  now: number;
}) {
  const [q, setQ] = useState("");
  const [role, setRole] = useState("all");
  const [creating, setCreating] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [flash, setFlash] = useState<string | null>(null);
  const [capacityResult, setCapacityResult] = useState<ActionResult | null>(null);
  const [checkingCapacity, startCapacityCheck] = useTransition();

  const rows = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return users.filter((u) => {
      if (role !== "all" && u.role !== role) return false;
      if (!needle) return true;
      return (
        u.full_name.toLowerCase().includes(needle) ||
        u.email.toLowerCase().includes(needle) ||
        (u.team_name ?? "").toLowerCase().includes(needle)
      );
    });
  }, [users, q, role]);

  const { page, totalPages, paged, setPage, reset } = usePagination(rows);
  useEffect(() => { reset(); }, [rows, reset]);

  const count = (r: CompanyRole) => users.filter((u) => u.role === r).length;
  const unassigned = users.filter((u) => u.role === "trainee" && !u.team_name).length;
  const locked = users.filter((u) => !u.is_active).length;
  const editing = users.find((u) => u.id === editingId) ?? null;

  const done = (msg: string) => {
    setFlash(msg);
    setCreating(false);
    setEditingId(null);
  };

  return (
    <PageShell
      title="Tài khoản & phân quyền"
      desc="Tạo tài khoản, gán vai trò và kiểm soát ai còn được vào hệ thống."
      aside={
        <button type="button" onClick={() => startCapacityCheck(async () => {
          const result = await checkUserCapacity();
          setCapacityResult(result);
          if (result.ok) setCreating(true);
        })} disabled={!!loadError || checkingCapacity} className={BTN_PRIMARY}>
          {checkingCapacity ? "Đang kiểm tra…" : "Thêm người dùng"}
        </button>
      }
    >
      <LoadError message={loadError} />
      <Flash message={flash} />
      <Feedback result={capacityResult} />

      <div className="mb-5 grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
        <StatTile label="Tổng tài khoản" value={String(users.length)} hint={`${count("lead")} trưởng nhóm · ${count("company_admin")} quản trị`} />
        <StatTile label="Sale tập sự" value={String(count("trainee"))} hint="Nhóm dùng hệ thống nhiều nhất" tone="blue" />
        <StatTile label="Chưa gán nhóm" value={String(unassigned)} hint="Không ai duyệt phiên cho họ" tone={unassigned ? "warn" : "plain"} />
        <StatTile label="Đang bị khoá" value={String(locked)} hint="Không đăng nhập được" tone={locked ? "warn" : "plain"} />
      </div>

      <Toolbar tour="users-filters">
        <SearchBox value={q} onChange={setQ} placeholder="Tìm theo tên, email hoặc nhóm" />
        <FilterChips label="Lọc theo vai trò" options={ROLE_FILTERS} value={role} onChange={setRole} />
        <span className="ml-auto font-mono text-[14px] text-muted">
          {rows.length}/{users.length} tài khoản
        </span>
      </Toolbar>

      {rows.length === 0 ? (
        <EmptyState
          title={users.length === 0 ? "Chưa có tài khoản nào" : "Không có tài khoản nào khớp"}
          desc={
            users.length === 0
              ? "Danh sách trống hoặc chưa tải được từ backend."
              : "Thử bỏ bớt bộ lọc hoặc kiểm tra lại từ khoá tìm kiếm."
          }
        />
      ) : (
        <TableWrap tour="users-table">
          <thead>
            <tr>
              <Th>Người dùng</Th>
              <Th>Vai trò</Th>
              <Th>Nhóm</Th>
              <Th>Đăng nhập gần nhất</Th>
              <Th>Trạng thái</Th>
              <Th className="text-right">Thao tác</Th>
            </tr>
          </thead>
          <tbody>
            {paged.map((u) => {
              const s = STATUS_META[statusOf(u, now)];
              return (
                <tr key={u.id} className="transition-colors hover:bg-mist">
                  <Td>
                    <span className="flex items-center gap-2.5">
                      <Avatar name={u.full_name} />
                      <span className="min-w-0">
                        <span className="block text-[14px] font-semibold whitespace-nowrap text-ink">
                          {u.full_name}
                          {u.email === meEmail && <span className="ml-1.5 font-mono text-[14px] font-normal text-muted">(bạn)</span>}
                        </span>
                        <span className="block font-mono text-[14px] text-muted">{u.email}</span>
                      </span>
                    </span>
                  </Td>
                  <Td>
                    <Badge tone={u.role === "company_admin" ? "blue" : "plain"}>{ROLE_LABEL[u.role]}</Badge>
                  </Td>
                  <Td className="text-[14px] whitespace-nowrap text-ink2">{u.team_name ?? "—"}</Td>
                  <Td className="font-mono text-[14px] whitespace-nowrap text-muted">{lastSeen(u, now)}</Td>
                  <Td>
                    <span className="flex items-center gap-1.5 text-[14px] whitespace-nowrap text-ink2">
                      <Dot tone={s.tone} />
                      {s.label}
                    </span>
                  </Td>
                  <Td className="text-right">
                    <button type="button" onClick={() => setEditingId(u.id)} className={BTN_SECONDARY}>
                      Sửa
                    </button>
                  </Td>
                </tr>
              );
            })}
          </tbody>
        </TableWrap>
      )}
      <PaginationBar page={page} totalPages={totalPages} total={rows.length} pageSize={10} onPageChange={setPage} />

      {creating && <CreateDialog onClose={() => setCreating(false)} onDone={done} />}
      {editing && (
        <EditDialog
          key={editing.id}
          user={editing}
          isMe={editing.email === meEmail}
          onClose={() => setEditingId(null)}
          onDone={done}
        />
      )}
    </PageShell>
  );
}
