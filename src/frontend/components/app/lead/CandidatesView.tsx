"use client";

import { useState, useTransition } from "react";
import PageShell from "../PageShell";
import { PaginationBar } from "../PaginationBar";
import { Avatar, Badge, EmptyState, TableWrap, Td, Th } from "../kit";
import { StatTile } from "../ui";
import { BTN_PRIMARY, BTN_SECONDARY, Dialog, Feedback, Flash, LoadError, SelectField, TextField } from "../admin/form";
import { approveCandidate } from "@/app/actions/lead";
import { formatDate, formatDateTime } from "@/lib/admin";
import type { ActionResult } from "@/lib/admin-users";
import type { Candidate, LeadCandidates } from "@/lib/lead";
import { usePagination } from "@/lib/use-pagination";

const today = () => new Date().toLocaleDateString("sv-SE"); // yyyy-mm-dd theo giờ máy

function ApproveDialog({
  candidate,
  teams,
  onClose,
  onDone,
}: {
  candidate: Candidate;
  teams: LeadCandidates["teams"];
  onClose: () => void;
  onDone: (msg: string) => void;
}) {
  const [team, setTeam] = useState(teams[0]?.id ?? "");
  const [hired, setHired] = useState(candidate.hired_on ?? "");
  const [result, setResult] = useState<ActionResult | null>(null);
  const [pending, start] = useTransition();

  return (
    <Dialog title={`Nhận ${candidate.full_name} vào nhóm`} onClose={onClose}>
      <form
        className="flex flex-col gap-4 p-5"
        onSubmit={(e) => {
          e.preventDefault();
          start(async () => {
            const r = await approveCandidate(candidate.id, { team_id: team, hired_on: hired });
            setResult(r);
            if (r.ok) onDone(`Đã nhận ${candidate.full_name} vào ${teams.find((t) => t.id === team)?.name}.`);
          });
        }}
      >
        <SelectField label="Nhóm" value={team} options={teams.map((t) => ({ value: t.id, label: t.name }))} onChange={setTeam} />
        <TextField
          label="Ngày vào làm"
          type="date"
          max={today()}
          value={hired}
          required={false}
          onChange={(e) => setHired(e.target.value)}
          hint="Không bắt buộc. Dùng để tính thâm niên và đánh dấu người mới dưới 3 tháng."
        />
        <Feedback result={result} />
        <div className="flex justify-end">
          <button type="submit" disabled={pending || !team} className={BTN_PRIMARY}>
            {pending ? "Đang nhận…" : "Nhận vào nhóm"}
          </button>
        </div>
      </form>
    </Dialog>
  );
}

export default function CandidatesView({ data, loadError }: { data: LeadCandidates | null; loadError?: string }) {
  const [picked, setPicked] = useState<Candidate | null>(null);
  const [flash, setFlash] = useState<string | null>(null);
  const rows = data?.candidates ?? [];
  const { page, totalPages, paged, setPage } = usePagination(rows);
  const teams = data?.teams ?? [];
  const weekAgo = Date.now() - 7 * 86_400_000;

  return (
    <PageShell
      title="Duyệt nhân sự sale"
      desc="Tài khoản sale quản trị viên đã cấp nhưng chưa thuộc nhóm nào. Nhận đúng người vào nhóm bạn để họ được giao bài và xuất hiện trong báo cáo của đội."
    >
      <LoadError message={loadError} />
      <Flash message={flash} />
      {data && teams.length === 0 && (
        <p className="mb-5 rounded-lg border border-flag-edge bg-flag-soft px-4 py-2.5 text-[14px] text-ink2">
          Bạn chưa phụ trách nhóm nào nên chưa nhận được sale. Nhờ quản trị viên gán bạn làm trưởng nhóm.
        </p>
      )}

      <div className="mb-5 grid gap-3.5 sm:grid-cols-3">
        <StatTile label="Đang chờ nhận" value={String(rows.length)} unit="người" tone={rows.length ? "warn" : "plain"} hint="Chưa thuộc nhóm nào" />
        <StatTile
          label="Tạo trong 7 ngày qua"
          value={String(rows.filter((c) => new Date(c.created_at).getTime() >= weekAgo).length)}
          hint="Trong danh sách chờ"
        />
        <StatTile label="Nhóm bạn phụ trách" value={String(teams.length)} hint={teams.map((t) => t.name).join(", ") || "Chưa có"} tone="blue" />
      </div>

      {rows.length === 0 ? (
        <EmptyState title="Không còn ai chờ duyệt" desc="Tài khoản sale quản trị viên mới cấp mà chưa gán nhóm sẽ hiện ở đây cho tới khi một trưởng nhóm nhận họ." />
      ) : (
        <TableWrap>
          <thead>
            <tr>
              <Th>Sale</Th>
              <Th>Ngày tạo</Th>
              <Th>Đăng nhập gần nhất</Th>
              <Th className="text-right">Thao tác</Th>
            </tr>
          </thead>
          <tbody>
            {paged.map((c) => (
              <tr key={c.id} className="transition-colors hover:bg-mist">
                <Td>
                  <span className="flex items-center gap-2.5">
                    <Avatar name={c.full_name} />
                    <span>
                      <span className="block text-[14px] font-semibold text-ink">{c.full_name}</span>
                      <span className="block font-mono text-[14px] text-muted">{c.email}</span>
                    </span>
                  </span>
                </Td>
                <Td className="font-mono text-[14px] whitespace-nowrap text-ink2">
                  {formatDate(c.created_at)}
                  {new Date(c.created_at).getTime() >= weekAgo && (
                    <span className="ml-2">
                      <Badge tone="blue">Mới</Badge>
                    </span>
                  )}
                </Td>
                <Td className="font-mono text-[14px] whitespace-nowrap text-ink2">
                  {c.last_login_at ? formatDateTime(c.last_login_at) : <span className="text-muted">Chưa đăng nhập</span>}
                </Td>
                <Td>
                  <span className="flex justify-end">
                    <button type="button" disabled={teams.length === 0} onClick={() => setPicked(c)} className={BTN_SECONDARY}>
                      Nhận vào nhóm
                    </button>
                  </span>
                </Td>
              </tr>
            ))}
          </tbody>
        </TableWrap>
      )}
      <PaginationBar page={page} totalPages={totalPages} total={rows.length} pageSize={10} onPageChange={setPage} />
      <p className="mt-4 max-w-[76ch] text-[14px] leading-[1.5] text-muted">
        Tài khoản tạo nhầm hoặc người đã nghỉ: báo quản trị viên khoá ở màn «Người dùng». Trưởng nhóm không khoá được tài khoản.
      </p>

      {picked && (
        <ApproveDialog
          candidate={picked}
          teams={teams}
          onClose={() => setPicked(null)}
          onDone={(msg) => {
            setFlash(msg);
            setPicked(null);
          }}
        />
      )}
    </PageShell>
  );
}
