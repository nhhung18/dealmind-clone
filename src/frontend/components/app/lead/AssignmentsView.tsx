"use client";

import { useState, useTransition } from "react";
import PageShell from "../PageShell";
import { PaginationBar } from "../PaginationBar";
import { Badge, Dot, EmptyState, Meter, TableWrap, Td, Th } from "../kit";
import { StatTile } from "../ui";
import {
  BTN_PRIMARY,
  BTN_SECONDARY,
  CheckField,
  Dialog,
  Feedback,
  Flash,
  LABEL,
  LoadError,
  SelectField,
  TextField,
} from "../admin/form";
import { closeAssignment, createAssignments, remindAssignment } from "@/app/actions/lead";
import { formatDate } from "@/lib/admin";
import type { ActionResult } from "@/lib/admin-users";
import { labelsFor, weakestAxis, type AxisKey } from "@/lib/axes";
import type { LeadAssignments, LeadMember, LeadTeam } from "@/lib/lead";
import { usePagination } from "@/lib/use-pagination";

type Draft = { trainees: string[]; reason: string };

function isoInDays(days: number): string {
  const d = new Date();
  d.setDate(d.getDate() + days);
  return d.toLocaleDateString("sv-SE"); // yyyy-mm-dd theo giờ máy
}

function AssignDialog({
  draft,
  axisLabels,
  members,
  scenarios,
  onClose,
  onDone,
}: {
  draft: Draft;
  axisLabels: Record<string, string>;
  members: LeadMember[];
  scenarios: LeadAssignments["scenarios"];
  onClose: () => void;
  onDone: (msg: string) => void;
}) {
  const [picked, setPicked] = useState<string[]>(draft.trainees);
  const AXIS_LABEL = labelsFor(axisLabels);
  const [scenario, setScenario] = useState(scenarios[0]?.id ?? "");
  const [reason, setReason] = useState(draft.reason);
  const [target, setTarget] = useState("3");
  const [due, setDue] = useState(isoInDays(7));
  const [result, setResult] = useState<ActionResult | null>(null);
  const [pending, start] = useTransition();
  const active = members.filter((m) => m.is_active);

  return (
    <Dialog title="Giao bài luyện" onClose={onClose} wide>
      <form
        className="flex flex-col gap-4 p-5"
        onSubmit={(e) => {
          e.preventDefault();
          start(async () => {
            const r = await createAssignments({
              trainee_ids: picked,
              scenario_id: scenario,
              reason,
              target_sessions: Number(target),
              due_on: due,
            });
            setResult(r);
            if (r.ok) onDone(`Đã giao «${scenarios.find((s) => s.id === scenario)?.name}» cho ${picked.length} người.`);
          });
        }}
      >
        <fieldset>
          <legend className={LABEL}>Giao cho ({picked.length} người)</legend>
          <div className="grid gap-2 sm:grid-cols-2">
            {active.map((m) => (
              <CheckField
                key={m.id}
                label={m.full_name}
                hint={m.axes && weakestAxis(m.axes) ? `Yếu nhất: ${AXIS_LABEL[weakestAxis(m.axes)!].toLowerCase()} ${m.axes[weakestAxis(m.axes)!]}` : "Chưa đủ dữ liệu đánh giá"}
                checked={picked.includes(m.id)}
                onChange={(on) => setPicked((p) => (on ? [...p, m.id] : p.filter((x) => x !== m.id)))}
              />
            ))}
          </div>
        </fieldset>
        <SelectField
          label="Kịch bản"
          value={scenario}
          options={scenarios.map((s) => ({ value: s.id, label: `${s.name} · ${s.project_name}` }))}
          onChange={setScenario}
          hint="Chỉ kịch bản đã duyệt, dùng chung hoặc của nhóm bạn."
        />
        <TextField label="Vì sao giao" value={reason} onChange={(e) => setReason(e.target.value)} minLength={3} maxLength={500} />
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField label="Số phiên cần luyện" type="number" min={1} max={20} value={target} onChange={(e) => setTarget(e.target.value)} />
          <TextField label="Hạn hoàn thành" type="date" min={isoInDays(0)} value={due} onChange={(e) => setDue(e.target.value)} />
        </div>
        <Feedback result={result} />
        <div className="flex justify-end">
          <button type="submit" disabled={pending || picked.length === 0 || !scenario} className={BTN_PRIMARY}>
            {pending ? "Đang giao…" : `Giao cho ${picked.length} người`}
          </button>
        </div>
      </form>
    </Dialog>
  );
}

export default function AssignmentsView({
  data,
  team,
  preselect,
  loadError,
}: {
  data: LeadAssignments | null;
  team: LeadTeam | null;
  preselect: string | null;
  loadError?: string;
}) {
  const members = team?.members ?? [];
  const passMark = team?.pass_mark ?? 65;
  const AXIS_LABEL = labelsFor(team?.axis_labels);
  const initial = preselect && members.some((m) => m.id === preselect) ? { trainees: [preselect], reason: "" } : null;
  const [draft, setDraft] = useState<Draft | null>(initial);
  const [flash, setFlash] = useState<string | null>(null);
  const [error, setError] = useState<ActionResult | null>(null);
  const [pending, start] = useTransition();

  const rows = data?.assignments ?? [];
  const { page, totalPages, paged, setPage } = usePagination(rows);
  const open = rows.filter((a) => !a.closed_at);
  const overdue = open.filter((a) => a.overdue).length;
  const finished = rows.filter((a) => a.done_sessions >= a.target_sessions).length;

  // Gom người dưới ngưỡng theo trục yếu nhất để giao chung một lượt.
  const byWeak = new Map<AxisKey, LeadMember[]>();
  for (const m of members) {
    if (!m.axes || !m.is_active) continue;
    const w = weakestAxis(m.axes);
    if (w === null || (m.axes[w] ?? 100) >= passMark) continue;
    byWeak.set(w, [...(byWeak.get(w) ?? []), m]);
  }
  const suggestions = [...byWeak.entries()].sort((a, b) => b[1].length - a[1].length);

  const act = (action: () => Promise<ActionResult>, msg: string) =>
    start(async () => {
      const r = await action();
      setError(r.ok ? null : r);
      if (r.ok) setFlash(msg);
    });

  return (
    <PageShell
      title="Giao bài luyện"
      desc="Giao đúng kịch bản cho đúng người dựa trên trục họ đang yếu, thay vì bắt cả nhóm luyện cùng một thứ."
      aside={
        <button
          type="button"
          onClick={() => setDraft({ trainees: [], reason: "" })}
          disabled={!!loadError || !data?.scenarios.length}
          className={BTN_PRIMARY}
        >
          Giao bài mới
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
      {data && data.scenarios.length === 0 && (
        <p className="mb-5 rounded-lg border border-flag-edge bg-flag-soft px-4 py-2.5 text-[14px] text-ink2">
          Chưa có kịch bản nào được duyệt để giao. Dựng và duyệt kịch bản ở màn «Kịch bản của nhóm» trước.
        </p>
      )}

      <div className="mb-5 grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
        <StatTile label="Đang giao" value={String(open.length)} hint="Bài chưa đóng" tone="blue" />
        <StatTile label="Quá hạn" value={String(overdue)} hint="Chưa đủ phiên khi đã qua hạn" tone={overdue ? "warn" : "plain"} />
        <StatTile label="Đủ số phiên" value={String(finished)} hint="Kể cả bài đóng trong 7 ngày" tone="good" />
        <StatTile label="Kịch bản giao được" value={String(data?.scenarios.length ?? 0)} hint="Đã duyệt, dùng chung hoặc của nhóm" />
      </div>

      {suggestions.length > 0 && (
        <section className="mb-5">
          <div className="mb-3">
            <h2 className="mb-1 text-[14px] font-bold">Đề xuất theo trục yếu</h2>
            <p className="max-w-[76ch] text-[14px] leading-[1.55] text-muted">
              Người dưới ngưỡng {passMark}, nhóm theo trục yếu nhất (trung bình 5 phiên gần nhất). Cùng yếu một trục thì giao chung một lượt.
            </p>
          </div>
          <div className="grid gap-3.5 md:grid-cols-2">
            {suggestions.map(([axis, people]) => (
              <article key={axis} className="card p-4.5">
                <div className="mb-2.5 flex items-start justify-between gap-3">
                  <h3 className="font-display text-[14px] font-bold">Yếu {AXIS_LABEL[axis].toLowerCase()}</h3>
                  <Badge tone="warn">{people.length} người</Badge>
                </div>
                <ul className="mb-4 flex list-none flex-wrap gap-1.5">
                  {people.map((m) => (
                    <li key={m.id} className="rounded-[5px] border border-line bg-mist px-2 py-1 font-mono text-[14px] text-ink2">
                      {m.full_name} · {m.axes?.[axis]}
                    </li>
                  ))}
                </ul>
                <button
                  type="button"
                  disabled={!data?.scenarios.length}
                  onClick={() => setDraft({ trainees: people.map((m) => m.id), reason: `Yếu ${AXIS_LABEL[axis].toLowerCase()}` })}
                  className={BTN_SECONDARY}
                >
                  Giao cho cả nhóm này
                </button>
              </article>
            ))}
          </div>
        </section>
      )}

      <h2 className="mb-3 text-[14px] font-bold">Bài đang giao</h2>
      {rows.length === 0 ? (
        <EmptyState title="Chưa giao bài nào" desc="Bấm «Giao bài mới» hoặc dùng đề xuất theo trục yếu ở trên." />
      ) : (
        <TableWrap tour="assign-list">
          <thead>
            <tr>
              <Th>Nhân sự</Th>
              <Th>Kịch bản</Th>
              <Th>Vì sao giao</Th>
              <Th>Tiến độ</Th>
              <Th>Hạn</Th>
              <Th className="text-right">Thao tác</Th>
            </tr>
          </thead>
          <tbody>
            {paged.map((a) => {
              const done = a.done_sessions >= a.target_sessions;
              return (
                <tr key={a.id} className={`transition-colors hover:bg-mist ${a.overdue ? "bg-flag-soft/40" : ""} ${a.closed_at ? "opacity-60" : ""}`}>
                  <Td className="text-[14px] font-semibold whitespace-nowrap text-ink">{a.trainee_name}</Td>
                  <Td>
                    <span className="block text-[14px] text-ink2">{a.scenario_name}</span>
                    <span className="block font-mono text-[14px] text-muted">{a.project_name}</span>
                  </Td>
                  <Td className="text-[14px] text-muted">{a.reason}</Td>
                  <Td>
                    <span className="block w-28">
                      <span className="mb-1 block font-mono text-[14px] tabular-nums text-ink2">
                        {a.done_sessions}/{a.target_sessions} phiên
                      </span>
                      <Meter value={Math.min(a.done_sessions, a.target_sessions)} max={a.target_sessions} tone={done ? "good" : a.overdue ? "warn" : "blue"} />
                    </span>
                  </Td>
                  <Td>
                    <span className="flex items-center gap-1.5 font-mono text-[14px] whitespace-nowrap text-ink2">
                      <Dot tone={a.overdue ? "warn" : "muted"} />
                      {formatDate(a.due_on)}
                      {a.closed_at && <span className="text-muted">· đã đóng</span>}
                    </span>
                  </Td>
                  <Td>
                    {!a.closed_at && (
                      <span className="flex items-center justify-end gap-2">
                        {!done && (
                          <button
                            type="button"
                            disabled={pending}
                            onClick={() => act(() => remindAssignment(a.id), `Đã gửi lời nhắc cho ${a.trainee_name} (hiện trong góp ý của họ).`)}
                            className={BTN_SECONDARY}
                          >
                            Nhắc
                          </button>
                        )}
                        <button
                          type="button"
                          disabled={pending}
                          onClick={() => act(() => closeAssignment(a.id), `Đã đóng bài của ${a.trainee_name}.`)}
                          className={BTN_SECONDARY}
                        >
                          Đóng
                        </button>
                      </span>
                    )}
                  </Td>
                </tr>
              );
            })}
          </tbody>
        </TableWrap>
      )}
      <PaginationBar page={page} totalPages={totalPages} total={rows.length} pageSize={10} onPageChange={setPage} />

      {draft && data && (
        <AssignDialog
          axisLabels={AXIS_LABEL}
          draft={draft}
          members={members}
          scenarios={data.scenarios}
          onClose={() => setDraft(null)}
          onDone={(msg) => {
            setFlash(msg);
            setDraft(null);
          }}
        />
      )}
    </PageShell>
  );
}
