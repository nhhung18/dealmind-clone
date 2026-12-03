"use client";

import Link from "next/link";
import { useEffect, useState, useTransition } from "react";
import PageShell from "../PageShell";
import { PaginationBar } from "../PaginationBar";
import { Badge, EmptyState, TableWrap, Td, Th } from "../kit";
import { StatTile } from "../ui";
import { BTN_PRIMARY, BTN_SECONDARY, Dialog, Feedback, Flash, LoadError, SelectField, TextField } from "../admin/form";
import { archiveScenario, setProjectBriefing, updateScenario } from "@/app/actions/lead";
import { formatDate } from "@/lib/admin";
import type { ActionResult } from "@/lib/admin-users";
import type { BriefingMode, LeadScenario, LeadScenarios, ProjectBriefing } from "@/lib/lead";
import { usePagination } from "@/lib/use-pagination";

const SHARED = "shared";
const STATUS_LABEL = { draft: "nháp chờ duyệt", approved: "đã duyệt", retired: "đã thay" } as const;
const BRIEFING_OPTIONS: { value: BriefingMode; label: string }[] = [
  { value: "inherit", label: "Theo dự án" }, { value: "on", label: "Bật" }, { value: "off", label: "Tắt" },
];

/* Tài liệu hỗ trợ = tờ phao trước cuộc gọi của sale. Dự án đặt mặc định cho riêng nhóm của lead;
   từng kịch bản chọn theo dự án hoặc ghi đè bật/tắt. Kết quả tính ở backend (tenancy.briefing_switch). */
function Switch({ on, label, disabled, onChange }: { on: boolean; label: string; disabled?: boolean; onChange: (on: boolean) => void }) {
  return (
    <button type="button" role="switch" aria-checked={on} aria-label={label} disabled={disabled} onClick={() => onChange(!on)}
      className={`relative inline-flex h-6 w-11 shrink-0 items-center rounded-full transition-colors disabled:opacity-50 ${on ? "bg-ok" : "bg-line"}`}>
      <span aria-hidden="true" className={`inline-block h-5 w-5 rounded-full bg-paper shadow transition-transform ${on ? "translate-x-5" : "translate-x-0.5"}`} />
    </button>
  );
}

function BriefingResult({ s }: { s: LeadScenario }) {
  const text = s.briefing_on === null ? "Sale các nhóm của bạn: khác nhau theo nhóm"
    : s.briefing_on ? "Sale nhóm bạn: có tài liệu hỗ trợ" : "Sale nhóm bạn: không có tài liệu hỗ trợ";
  return (
    <>
      <span className={`block text-[14px] ${s.briefing_on === false ? "text-muted" : "text-ink2"}`}>{text}</span>
      {s.briefing_on !== false && !s.has_claims && s.live_version && (
        <span className="block text-[14px] text-warn">Bản đang dùng chưa kèm dữ kiện — sale sẽ thấy «chưa có dữ kiện».</span>
      )}
    </>
  );
}

function ProjectSwitches({ rows, pending, onToggle }: { rows: ProjectBriefing[]; pending: boolean; onToggle: (row: ProjectBriefing, on: boolean) => void }) {
  if (rows.length === 0) return null;
  const multiTeam = new Set(rows.map((r) => r.team_id)).size > 1;
  return (
    <section aria-labelledby="project-briefing-title" className="mb-5 rounded-xl border border-line bg-paper p-4" data-tour="scenarios-support">
      <h2 id="project-briefing-title" className="text-[16px] font-bold">Tài liệu hỗ trợ theo dự án</h2>
      <p className="mt-1 text-[14px] text-muted">
        Mặc định cho sale nhóm bạn trước khi gọi (tờ phao số liệu và vùng cấm). Chỉ áp dụng cho nhóm bạn; kịch bản chọn «Bật» hoặc «Tắt» sẽ ghi đè.
      </p>
      <ul className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
        {rows.map((r) => (
          <li key={`${r.team_id}:${r.project_id}`} className="flex items-center justify-between gap-3 rounded-lg border border-line-soft px-3 py-2">
            <span className="min-w-0">
              <span className="block truncate text-[15px] font-semibold text-ink">{r.project_name}</span>
              <span className="block text-[13px] text-muted">{multiTeam ? `${r.team_name} · ` : ""}{r.enabled ? "Đang bật" : "Đang tắt"}</span>
            </span>
            <Switch on={r.enabled} disabled={pending} label={`Tài liệu hỗ trợ dự án ${r.project_name}${multiTeam ? ` (${r.team_name})` : ""}`}
              onChange={(on) => onToggle(r, on)} />
          </li>
        ))}
      </ul>
    </section>
  );
}

function EditDialog({
  scenario,
  teams,
  onClose,
  onDone,
}: {
  scenario: LeadScenario;
  teams: LeadScenarios["teams"];
  onClose: () => void;
  onDone: (msg: string) => void;
}) {
  const [name, setName] = useState(scenario.name);
  const [scope, setScope] = useState(scenario.team_id ?? SHARED);
  const [result, setResult] = useState<ActionResult | null>(null);
  const [pending, start] = useTransition();

  return (
    <Dialog title="Sửa kịch bản" onClose={onClose}>
      <form
        className="flex flex-col gap-4 p-5"
        onSubmit={(e) => {
          e.preventDefault();
          start(async () => {
            const r = await updateScenario(scenario.id, { name, team_id: scope === SHARED ? null : scope });
            setResult(r);
            if (r.ok) onDone(`Đã lưu kịch bản «${name.trim()}».`);
          });
        }}
      >
        <TextField label="Tên kịch bản" value={name} onChange={(e) => setName(e.target.value)} maxLength={120} />
        <SelectField
          label="Phạm vi"
          value={scope}
          options={[...teams.map((t) => ({ value: t.id, label: `Riêng ${t.name}` })), { value: SHARED, label: "Dùng chung toàn công ty" }]}
          onChange={setScope}
          hint="Dùng chung thì sale mọi nhóm đều luyện được; chỉ bạn (người tạo) và quản trị viên sửa được."
        />
        <Feedback result={result} />
        <div className="flex justify-end">
          <button type="submit" disabled={pending || !name.trim()} className={BTN_PRIMARY}>
            {pending ? "Đang lưu…" : "Lưu thay đổi"}
          </button>
        </div>
      </form>
    </Dialog>
  );
}

export default function ScenariosView({ data, loadError }: { data: LeadScenarios | null; loadError?: string }) {
  const [editing, setEditing] = useState<LeadScenario | null>(null);
  const [flash, setFlash] = useState<string | null>(null);
  const [error, setError] = useState<ActionResult | null>(null);
  const [showArchived, setShowArchived] = useState(false);
  const [pending, start] = useTransition();

  const all = data?.scenarios ?? [];
  const active = all.filter((s) => !s.archived_at);
  const archived = all.length - active.length;
  const rows = showArchived ? all : active;
  const { page, totalPages, paged, setPage, reset } = usePagination(rows);
  useEffect(() => { reset(); }, [rows, reset]);

  const toggleProject = (r: ProjectBriefing, on: boolean) =>
    start(async () => {
      const result = await setProjectBriefing(r.team_id, r.project_id, on);
      setError(result.ok ? null : result);
      if (result.ok) setFlash(`Đã ${on ? "bật" : "tắt"} tài liệu hỗ trợ cho dự án «${r.project_name}» (${r.team_name}).`);
    });

  const setBriefing = (s: LeadScenario, mode: BriefingMode) =>
    start(async () => {
      const result = await updateScenario(s.id, { briefing_mode: mode });
      setError(result.ok ? null : result);
      if (result.ok) setFlash(`Tài liệu hỗ trợ của «${s.name}»: ${BRIEFING_OPTIONS.find((o) => o.value === mode)!.label.toLowerCase()}.`);
    });

  const toggleArchive = (s: LeadScenario) =>
    start(async () => {
      const r = await archiveScenario(s.id, !s.archived_at);
      setError(r.ok ? null : r);
      if (r.ok) setFlash(s.archived_at ? `Đã khôi phục «${s.name}».` : `Đã lưu trữ «${s.name}» — sale không luyện hay được giao nữa.`);
    });

  return (
    <PageShell
      title="Kịch bản của nhóm"
      desc="Kịch bản nhóm bạn đang dùng và kịch bản dùng chung: đổi tên, đổi phạm vi, lưu trữ khi không còn dùng."
      aside={
        <Link href="/lead/kich-ban/xuong" className={BTN_PRIMARY}>
          Xem kịch bản hiện tại
        </Link>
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
        <StatTile label="Đang dùng" value={String(active.filter((s) => s.live_version).length)} hint="Có bản đã duyệt, chưa lưu trữ" tone="blue" />
        <StatTile label="Nháp chờ duyệt" value={String(active.filter((s) => s.latest_status === "draft").length)} hint="Bản mới nhất chưa duyệt" />
        <StatTile label="Phiên nhóm đã luyện" value={String(all.reduce((n, s) => n + s.team_sessions, 0))} hint="Trên các kịch bản này" />
        <StatTile label="Đã lưu trữ" value={String(archived)} hint="Không giao, không luyện" />
      </div>

      <ProjectSwitches rows={data?.project_briefing ?? []} pending={pending} onToggle={toggleProject} />

      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-[14px] font-bold">Danh sách kịch bản</h2>
        {archived > 0 && (
          <label className="flex items-center gap-2 text-[14px] text-ink2">
            <input type="checkbox" checked={showArchived} onChange={(e) => setShowArchived(e.target.checked)} className="accent-blue" />
            Hiện {archived} kịch bản đã lưu trữ
          </label>
        )}
      </div>

      {rows.length === 0 ? (
        <EmptyState title="Chưa có kịch bản nào" desc="Bấm «Xem kịch bản hiện tại» để mở kho cây hoặc tạo kịch bản mới cho dự án." />
      ) : (
        <TableWrap tour="scenarios-list">
          <thead>
            <tr>
              <Th>Kịch bản</Th>
              <Th>Phạm vi</Th>
              <Th>Phiên bản</Th>
              <Th>Tài liệu hỗ trợ</Th>
              <Th className="text-right">Phiên của nhóm</Th>
              <Th>Tạo bởi</Th>
              <Th className="text-right">Thao tác</Th>
            </tr>
          </thead>
          <tbody>
            {paged.map((s) => (
              <tr key={s.id} className={`transition-colors hover:bg-mist ${s.archived_at ? "opacity-60" : ""}`}>
                <Td>
                  <span className="block text-[14px] font-semibold text-ink">{s.name}</span>
                  <span className="block font-mono text-[14px] text-muted">{s.project_name}</span>
                </Td>
                <Td>
                  <Badge tone={s.team_id ? "blue" : "plain"}>{s.team_name ?? "Dùng chung"}</Badge>
                </Td>
                <Td>
                  <span className="block font-mono text-[14px] text-ink2">
                    {s.live_version ? `Đang dùng v${s.live_version}` : "Chưa phát hành"}
                  </span>
                  {s.latest_status && s.latest_version !== s.live_version && (
                    <span className="block font-mono text-[14px] text-muted">
                      v{s.latest_version} {STATUS_LABEL[s.latest_status]}
                    </span>
                  )}
                  {s.archived_at && <span className="block font-mono text-[14px] text-muted">Lưu trữ {formatDate(s.archived_at)}</span>}
                </Td>
                <Td>
                  {s.editable && !s.archived_at ? (
                    <select aria-label={`Tài liệu hỗ trợ của ${s.name}`} value={s.briefing_mode} disabled={pending}
                      onChange={(e) => setBriefing(s, e.target.value as BriefingMode)}
                      className="rounded-lg border border-line bg-paper px-2.5 py-1.5 text-[15px] text-ink">
                      {BRIEFING_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                    </select>
                  ) : (
                    <span className="block text-[15px] text-ink2">{BRIEFING_OPTIONS.find((o) => o.value === s.briefing_mode)?.label}</span>
                  )}
                  <BriefingResult s={s} />
                </Td>
                <Td className="text-right font-mono text-[16px] tabular-nums text-ink2">
                  {s.team_sessions}
                  {s.open_assignments > 0 && <span className="block text-[14px] text-muted">{s.open_assignments} bài đang mở (mọi nhóm)</span>}
                </Td>
                <Td className="text-[14px] text-ink2">
                  {s.created_by_name}
                  <span className="block font-mono text-[14px] text-muted">{formatDate(s.created_at)}</span>
                </Td>
                <Td>
                  <Link href={`/lead/kich-ban/xuong?project=${encodeURIComponent(s.project_id)}`} className="mb-2 inline-block text-sm font-semibold text-blue hover:underline">Xem cây của dự án</Link>
                  {s.editable ? (
                    <span className="flex items-center justify-end gap-2">
                      {!s.archived_at && (
                        <button type="button" disabled={pending} onClick={() => setEditing(s)} className={BTN_SECONDARY}>
                          Sửa
                        </button>
                      )}
                      <button
                        type="button"
                        disabled={pending || (!s.archived_at && s.open_assignments > 0)}
                        title={!s.archived_at && s.open_assignments > 0 ? "Đóng các bài luyện đang mở trước khi lưu trữ" : undefined}
                        onClick={() => toggleArchive(s)}
                        className={BTN_SECONDARY}
                      >
                        {s.archived_at ? "Khôi phục" : "Lưu trữ"}
                      </button>
                    </span>
                  ) : (
                    <span className="block text-right text-[14px] text-muted">Chỉ người tạo sửa</span>
                  )}
                </Td>
              </tr>
            ))}
          </tbody>
        </TableWrap>
      )}
      <PaginationBar page={page} totalPages={totalPages} total={rows.length} pageSize={10} onPageChange={setPage} />

      {editing && data && (
        <EditDialog
          scenario={editing}
          teams={data.teams}
          onClose={() => setEditing(null)}
          onDone={(msg) => {
            setFlash(msg);
            setEditing(null);
          }}
        />
      )}
    </PageShell>
  );
}
