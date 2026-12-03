"use client";

import { useId, useState, useTransition } from "react";
import PageShell from "../PageShell";
import { PaginationBar } from "../PaginationBar";
import { Avatar, Badge, EmptyState } from "../kit";
import { StatTile } from "../ui";
import {
  BTN_PRIMARY,
  BTN_SECONDARY,
  ConfirmDelete,
  Dialog,
  Feedback,
  Flash,
  HINT,
  INPUT,
  LoadError,
  SelectField,
  TextField,
} from "./form";
import { addTeamMember, createTeam, deleteTeam, removeTeamMember, updateTeam, assignTeamProjects } from "@/app/actions/admin";
import type { AdminTeam, AdminProject } from "@/lib/admin";
import type { ActionResult, AdminUser } from "@/lib/admin-users";
import { usePagination } from "@/lib/use-pagination";

const ROLE_LABEL = { trainee: "Sale tập sự", lead: "Trưởng nhóm", company_admin: "Quản trị công ty" } as const;
const NO_LEAD = "";

function leadOptions(users: AdminUser[]) {
  return [
    { value: NO_LEAD, label: "— Chưa có trưởng nhóm —" },
    ...users.filter((u) => u.role === "lead" && u.is_active).map((u) => ({ value: u.id, label: u.full_name })),
  ];
}

function TeamDialog({
  team,
  users,
  onClose,
  onDone,
}: {
  team: AdminTeam | null;
  users: AdminUser[];
  onClose: () => void;
  onDone: (msg: string) => void;
}) {
  const [name, setName] = useState(team?.name ?? "");
  const [lead, setLead] = useState(team?.lead_id ?? NO_LEAD);
  const [armed, setArmed] = useState(false);
  const [result, setResult] = useState<ActionResult | null>(null);
  const [pending, start] = useTransition();

  const run = (action: () => Promise<ActionResult>, msg: string) =>
    start(async () => {
      const r = await action();
      setResult(r);
      if (r.ok) onDone(msg);
    });

  return (
    <Dialog title={team ? `Sửa nhóm · ${team.name}` : "Tạo nhóm"} onClose={onClose}>
      <form
        className="flex flex-col gap-4 p-5"
        onSubmit={(e) => {
          e.preventDefault();
          const input = { name: name.trim(), lead_id: lead || null };
          run(
            () => (team ? updateTeam(team.id, input) : createTeam(input)),
            team ? `Đã lưu nhóm ${input.name}.` : `Đã tạo nhóm ${input.name}.`,
          );
        }}
      >
        <TextField label="Tên nhóm" value={name} onChange={(e) => setName(e.target.value)} minLength={2} maxLength={120} autoComplete="off" />
        <SelectField
          label="Trưởng nhóm"
          value={lead}
          options={leadOptions(users)}
          onChange={setLead}
          hint="Chỉ tài khoản vai trò trưởng nhóm đang hoạt động. Trưởng nhóm duyệt phiên luyện của thành viên."
        />
        <Feedback result={result} />
        <div className="flex flex-wrap items-center justify-between gap-3">
          {team ? (
            <ConfirmDelete
              label="Xoá nhóm"
              confirmLabel={`Xoá hẳn · ${team.member_count} người về «chưa gán»`}
              pending={pending}
              armed={armed}
              onArm={() => setArmed(true)}
              onConfirm={() => run(() => deleteTeam(team.id), `Đã xoá nhóm ${team.name}.`)}
            />
          ) : (
            <span />
          )}
          <button type="submit" disabled={pending} className={BTN_PRIMARY}>
            {pending ? "Đang lưu…" : team ? "Lưu thay đổi" : "Tạo nhóm"}
          </button>
        </div>
      </form>
    </Dialog>
  );
}

/** Chọn người rồi thêm vào nhóm — dùng cho cả thẻ nhóm và danh sách chưa gán. */
function AssignRow({
  label,
  options,
  onAssign,
  pending,
}: {
  label: string;
  options: { value: string; label: string }[];
  onAssign: (value: string) => void;
  pending: boolean;
}) {
  const [value, setValue] = useState("");
  const id = useId();
  if (options.length === 0) return null;
  return (
    <div className="flex gap-2">
      <label className="sr-only" htmlFor={id}>
        {label}
      </label>
      <select id={id} value={value} onChange={(e) => setValue(e.target.value)} className={`${INPUT} py-1.5 text-[14px]`}>
        <option value="">{label}</option>
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
      <button
        type="button"
        disabled={!value || pending}
        onClick={() => {
          onAssign(value);
          setValue("");
        }}
        className={`${BTN_SECONDARY} shrink-0`}
      >
        Gán
      </button>
    </div>
  );
}

export default function TeamsView({
  teams,
  users,
  loadError,
  projects = [],
}: {
  teams: AdminTeam[];
  users: AdminUser[];
  loadError?: string;
  projects?: AdminProject[];
}) {
  const [editing, setEditing] = useState<AdminTeam | "new" | null>(null);
  const [flash, setFlash] = useState<string | null>(null);
  const [error, setError] = useState<ActionResult | null>(null);
  const [pending, start] = useTransition();

  const members = (teamId: string) => users.filter((u) => u.team_id === teamId);
  const unassigned = users.filter((u) => u.role === "trainee" && !u.team_id);
  const noLead = teams.filter((t) => !t.lead_id).length;
  const inTeams = users.filter((u) => u.team_id).length;
  const { page, totalPages, paged: pagedTeams, setPage } = usePagination(teams, 10);

  const act = (action: () => Promise<ActionResult>, msg: string) =>
    start(async () => {
      const r = await action();
      setError(r.ok ? null : r);
      if (r.ok) setFlash(msg);
    });

  const done = (msg: string) => {
    setFlash(msg);
    setError(null);
    setEditing(null);
  };

  return (
    <PageShell
      title="Cơ cấu đội nhóm"
      desc="Ai kèm ai. Mỗi sale tập sự cần đúng một trưởng nhóm chịu trách nhiệm duyệt phiên luyện của họ."
      aside={
        <button type="button" onClick={() => setEditing("new")} disabled={!!loadError} className={BTN_PRIMARY}>
          Tạo nhóm
        </button>
      }
    >
      <LoadError message={loadError} />
      <Flash message={flash} />
      {error && (
        <div className="mb-5">
          <Feedback result={error} />
        </div>
      )}

      <div className="mb-5 grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
        <StatTile label="Số nhóm" value={String(teams.length)} hint="Mỗi nhóm một trưởng nhóm" />
        <StatTile label="Người trong nhóm" value={String(inTeams)} hint="Đã có người duyệt phiên" tone="blue" />
        <StatTile label="Sale chưa gán nhóm" value={String(unassigned.length)} hint="Phiên luyện không ai duyệt" tone={unassigned.length ? "warn" : "plain"} />
        <StatTile label="Nhóm thiếu trưởng nhóm" value={String(noLead)} hint="Cần gán người duyệt" tone={noLead ? "warn" : "plain"} />
      </div>

      {unassigned.length > 0 && teams.length > 0 && (
        <section className="mb-5 rounded-xl border border-flag-edge bg-flag-soft p-4">
          <h2 className="mb-1 text-[14px] font-bold text-flag">Chưa được gán nhóm</h2>
          <p className="mb-3 max-w-[78ch] text-[14px] leading-[1.5] text-ink2">
            Sale không thuộc nhóm nào thì phiên luyện của họ không vào hàng đợi duyệt của ai cả.
          </p>
          <ul className="grid list-none gap-2 md:grid-cols-2">
            {unassigned.map((u) => (
              <li key={u.id} className="flex flex-wrap items-center gap-2.5 rounded-lg border border-line bg-paper px-3 py-2">
                <Avatar name={u.full_name} />
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-[14px] font-semibold text-ink">{u.full_name}</span>
                  <span className="block truncate font-mono text-[14px] text-muted">{u.email}</span>
                </span>
                <AssignRow
                  label="Chọn nhóm"
                  options={teams.map((t) => ({ value: t.id, label: t.name }))}
                  pending={pending}
                  onAssign={(teamId) =>
                    act(() => addTeamMember(teamId, u.id), `Đã gán ${u.full_name} vào ${teams.find((t) => t.id === teamId)?.name}.`)
                  }
                />
              </li>
            ))}
          </ul>
        </section>
      )}

      {teams.length === 0 ? (
        <EmptyState
          title="Chưa có nhóm nào"
          desc={loadError ? "Chưa tải được dữ liệu từ backend." : "Tạo nhóm đầu tiên rồi gán trưởng nhóm và sale vào nhóm."}
        />
      ) : (
        <div className="grid gap-3.5 lg:grid-cols-2" data-tour="teams-list">
          {pagedTeams.map((t) => {
            const list = members(t.id);
            const candidates = users
              .filter((u) => u.role !== "company_admin" && u.team_id !== t.id)
              .map((u) => ({
                value: u.id,
                label: `${u.full_name} · ${ROLE_LABEL[u.role]}${u.team_name ? ` · đang ở ${u.team_name}` : ""}`,
              }));
            return (
              <section key={t.id} className="card overflow-hidden">
                <div className="flex items-center gap-2.5 border-b border-line-soft bg-mist px-4 py-3">
                  {t.lead_name ? <Avatar name={t.lead_name} /> : null}
                  <span className="min-w-0 flex-1">
                    <span className="block text-[14px] font-bold text-ink">{t.name}</span>
                    <span className={`block font-mono text-[14px] ${t.lead_name ? "text-muted" : "text-flag"}`}>
                      {t.lead_name ? `Trưởng nhóm: ${t.lead_name}` : "Chưa có trưởng nhóm"}
                    </span>
                  </span>
                  <Badge tone="blue">{t.member_count} người</Badge>
                  <button type="button" onClick={() => setEditing(t)} className={BTN_SECONDARY}>
                    Sửa
                  </button>
                </div>

                {list.length === 0 ? (
                  <p className={`px-4 py-3 ${HINT}`}>Nhóm chưa có thành viên.</p>
                ) : (
                  <ul className="list-none">
                    {list.map((u) => (
                      <li key={u.id} className="flex items-center gap-3 border-b border-line-soft px-4 py-2.5 last:border-b-0">
                        <Avatar name={u.full_name} />
                        <span className="min-w-0 flex-1">
                          <span className="block truncate text-[14px] font-semibold text-ink">{u.full_name}</span>
                          <span className="block truncate font-mono text-[14px] text-muted">
                            {ROLE_LABEL[u.role]} · {u.email}
                          </span>
                        </span>
                        <button
                          type="button"
                          disabled={pending}
                          onClick={() => act(() => removeTeamMember(t.id, u.id), `Đã đưa ${u.full_name} ra khỏi ${t.name}.`)}
                          className={BTN_SECONDARY}
                        >
                          Bỏ khỏi nhóm
                        </button>
                      </li>
                    ))}
                  </ul>
                )}

                <div className="border-t border-line-soft px-4 py-3">
                  <fieldset className="mb-4 space-y-2"><legend className="mb-2 text-[14px] font-semibold">Dự án nhóm được phụ trách</legend>
                    {projects.map(project => <label key={project.id} className="flex items-center gap-2 text-[14px]"><input type="checkbox" className="accent-blue" disabled={pending} checked={(t.project_ids ?? []).includes(project.id)} onChange={e => {
                      const ids = e.target.checked ? [...(t.project_ids ?? []), project.id] : (t.project_ids ?? []).filter(id => id !== project.id);
                      act(() => assignTeamProjects(t.id, ids), `Đã cập nhật dự án cho ${t.name}.`);
                    }} />{project.name}</label>)}
                    {!projects.length && <p className={HINT}>Tạo dự án trước khi phân công cho nhóm.</p>}
                  </fieldset>
                  <AssignRow
                    label="Thêm người vào nhóm"
                    options={candidates}
                    pending={pending}
                    onAssign={(userId) =>
                      act(() => addTeamMember(t.id, userId), `Đã gán ${users.find((u) => u.id === userId)?.full_name} vào ${t.name}.`)
                    }
                  />
                </div>
              </section>
            );
          })}
        </div>
      )}
      <PaginationBar page={page} totalPages={totalPages} total={teams.length} pageSize={10} onPageChange={setPage} />

      {editing && (
        <TeamDialog
          key={editing === "new" ? "new" : editing.id}
          team={editing === "new" ? null : editing}
          users={users}
          onClose={() => setEditing(null)}
          onDone={done}
        />
      )}
    </PageShell>
  );
}
