"use client";

import Link from "next/link";
import { useState, useTransition } from "react";
import PageShell from "../PageShell";
import { PaginationBar } from "../PaginationBar";
import { Badge, Dot, EmptyState, Meter } from "../kit";
import { StatTile } from "../ui";
import { BTN_PRIMARY, BTN_SECONDARY, ConfirmDelete, Dialog, Feedback, Flash, INPUT, LoadError, SelectField, TextField } from "./form";
import { createProject, deleteProject, updateProject } from "@/app/actions/admin";
import {
  PRODUCT_TYPE_LABEL,
  PROJECT_STATUS,
  docKindLabel,
  formatDate,
  type AdminProject,
  type ProjectStatus,
} from "@/lib/admin";
import type { ActionResult } from "@/lib/admin-users";
import { usePagination } from "@/lib/use-pagination";

const STATUS_OPTIONS = (Object.keys(PROJECT_STATUS) as ProjectStatus[]).map((s) => ({
  value: s,
  label: PROJECT_STATUS[s].label,
}));

function ProjectDialog({
  project,
  onClose,
  onDone,
}: {
  project: AdminProject | null;
  onClose: () => void;
  onDone: (msg: string) => void;
}) {
  const [code, setCode] = useState(project?.id ?? "");
  const [name, setName] = useState(project?.name ?? "");
  const [status, setStatus] = useState<ProjectStatus>(project?.status ?? "prep");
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
    <Dialog title={project ? `Sửa dự án · ${project.name}` : "Thêm dự án"} onClose={onClose}>
      <form
        className="flex flex-col gap-4 p-5"
        onSubmit={(e) => {
          e.preventDefault();
          run(
            () =>
              project
                ? updateProject(project.id, { name: name.trim(), status })
                : createProject({ id: code.trim(), name: name.trim(), status }),
            project ? `Đã lưu dự án ${name.trim()}.` : `Đã thêm dự án ${name.trim()}.`,
          );
        }}
      >
        <TextField
          label="Mã dự án"
          value={code}
          onChange={(e) => setCode(e.target.value.toUpperCase())}
          disabled={!!project}
          pattern="[A-Za-z0-9_\-]{2,64}"
          autoComplete="off"
          className={`${INPUT} font-mono`}
          hint={
            project
              ? "Mã không đổi được: tài liệu RAG gắn với dự án qua mã này."
              : "Chữ không dấu, số, gạch dưới — ví dụ SUNRISE_RESIDENCE. Trùng với project_id trong tài liệu."
          }
        />
        <TextField label="Tên dự án" value={name} onChange={(e) => setName(e.target.value)} minLength={2} maxLength={120} autoComplete="off" />
        <SelectField
          label="Trạng thái"
          value={status}
          options={STATUS_OPTIONS}
          onChange={setStatus}
          hint="Đang mở bán = sale luyện trên dự án này; Đã đóng giữ lại lịch sử nhưng không dùng nữa."
        />
        <Feedback result={result} />
        <div className="flex flex-wrap items-center justify-between gap-3">
          {project ? (
            <ConfirmDelete
              label="Xoá dự án"
              confirmLabel="Xoá hẳn dự án"
              pending={pending}
              armed={armed}
              onArm={() => setArmed(true)}
              onConfirm={() => run(() => deleteProject(project.id), `Đã xoá dự án ${project.name}.`)}
            />
          ) : (
            <span />
          )}
          <button type="submit" disabled={pending} className={BTN_PRIMARY}>
            {pending ? "Đang lưu…" : project ? "Lưu thay đổi" : "Thêm dự án"}
          </button>
        </div>
      </form>
    </Dialog>
  );
}

export default function ProjectsView({ projects, loadError }: { projects: AdminProject[]; loadError?: string }) {
  const [editing, setEditing] = useState<AdminProject | "new" | null>(null);
  const [flash, setFlash] = useState<string | null>(null);

  const selling = projects.filter((p) => p.status === "selling");
  // Loại bắt buộc đi theo loại sản phẩm của dự án (căn hộ cần pháp lý, xe cần thông số kỹ thuật…)
  const required = (p: AdminProject) => p.required_kinds ?? [];
  const missing = (p: AdminProject) => required(p).filter((k) => !p.doc_kinds.includes(k));
  const incomplete = selling.filter((p) => missing(p).length > 0);
  const { page, totalPages, paged, setPage } = usePagination(projects, 10);

  return (
    <PageShell
      title="Dự án"
      desc="Mỗi dự án là một kho tri thức riêng. Thiếu tài liệu nào thì hệ thống không bắt được lỗi nói sai thuộc phần đó."
      aside={
        <button type="button" onClick={() => setEditing("new")} disabled={!!loadError} className={BTN_PRIMARY}>
          Thêm dự án
        </button>
      }
    >
      <LoadError message={loadError} />
      <Flash message={flash} />

      <div className="mb-5 grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
        <StatTile label="Đang mở bán" value={String(selling.length)} hint="Sale đang luyện trên các dự án này" tone="blue" />
        <StatTile label="Thiếu tài liệu" value={String(incomplete.length)} hint="Dự án mở bán, fact-check chưa phủ hết" tone={incomplete.length ? "warn" : "plain"} />
        <StatTile label="Tổng dự án" value={String(projects.length)} hint="Kể cả dự án đã đóng" />
        <StatTile
          label="Chân dung khách"
          value={String(projects.reduce((n, p) => n + p.persona_count, 0))}
          hint="Gắn riêng từng dự án"
        />
      </div>

      {projects.length === 0 ? (
        <EmptyState
          title="Chưa có dự án nào"
          desc={loadError ? "Chưa tải được dữ liệu từ backend." : "Thêm dự án, hoặc ingest tài liệu RAG — dự án sẽ tự được tạo theo project_id."}
        />
      ) : (
        <div className="flex flex-col gap-3.5" data-tour="admin-projects-list">
          {paged.map((p) => {
            const lacking = missing(p);
            const have = required(p).length - lacking.length;
            const full = lacking.length === 0;
            const meta = PROJECT_STATUS[p.status];
            return (
              <section key={p.id} className="company-project-card card p-4.5">
                <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <h2 className="mb-1.5 flex flex-wrap items-center gap-2.5 font-display text-[18px] font-bold">
                      <Link href={`/cong-ty/du-an/${encodeURIComponent(p.id)}`} className="text-blue hover:underline">{p.name}</Link>
                      <Badge tone={meta.tone}>{meta.label}</Badge>
                      {p.product_type && (
                        <Badge>{PRODUCT_TYPE_LABEL[p.product_type]}{p.product_source === "auto" ? " · tự nhận" : ""}</Badge>
                      )}
                    </h2>
                    <p className="font-mono text-[14px] text-muted">
                      {p.id} · {p.doc_count} tài liệu · {p.scenario_count} kịch bản · {p.persona_count} chân dung · tạo {formatDate(p.created_at)}
                    </p>
                  </div>
                  <div className="flex shrink-0 gap-2">
                    <Link
                      href="/cong-ty/tai-lieu"
                      className="rounded-lg border border-line px-3 py-2 text-[14px] font-medium text-ink2 no-underline transition-colors hover:border-blue-edge hover:text-blue"
                    >
                      Xem tài liệu
                    </Link>
                    <button type="button" onClick={() => setEditing(p)} className={BTN_SECONDARY}>
                      Sửa
                    </button>
                  </div>
                </div>

                <div className="mb-2.5 flex items-baseline justify-between gap-3">
                  <span className="font-mono text-[14px] tracking-[0.1em] uppercase text-muted">Độ phủ tài liệu bắt buộc</span>
                  <span className={`font-mono text-[14px] font-semibold tabular-nums ${full ? "text-ok" : "text-flag"}`}>
                    {have}/{required(p).length}
                  </span>
                </div>
                <Meter value={have} max={required(p).length} tone={full ? "good" : "warn"} />

                <ul className="mt-3 flex list-none flex-wrap gap-x-5 gap-y-1.5">
                  {required(p).map((k) => {
                    const ok = p.doc_kinds.includes(k);
                    return (
                      <li key={k} className={`flex items-center gap-1.5 text-[14px] ${ok ? "text-ink2" : "text-flag"}`}>
                        <Dot tone={ok ? "good" : "warn"} />
                        {docKindLabel(k, p.product_type)}
                        {!ok && <span className="font-mono text-[14px]">· thiếu</span>}
                      </li>
                    );
                  })}
                </ul>

                {!full && p.status === "selling" && (
                  <p className="mt-3.5 rounded-lg border border-flag-edge bg-flag-soft px-3 py-2 text-[14px] leading-[1.5] text-ink2">
                    Dự án đang mở bán nhưng thiếu tài liệu. Sale nói sai phần này sẽ{" "}
                    <b className="font-semibold text-flag">không bị hệ thống phát hiện</b>. Loại tài liệu được đặt ở Kho tài liệu.
                  </p>
                )}
              </section>
            );
          })}
        </div>
      )}
      <PaginationBar page={page} totalPages={totalPages} total={projects.length} pageSize={10} onPageChange={setPage} />

      {editing && (
        <ProjectDialog
          key={editing === "new" ? "new" : editing.id}
          project={editing === "new" ? null : editing}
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
