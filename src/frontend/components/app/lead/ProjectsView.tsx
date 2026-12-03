"use client";

import Link from "next/link";
import { useState, useTransition } from "react";
import {
  BTN_PRIMARY,
  BTN_SECONDARY,
  ConfirmDelete,
  Dialog,
  Feedback,
  Flash,
  SelectField,
  TextField,
} from "../admin/form";
import { createLeadProject, deleteLeadProject, updateLeadProject } from "@/app/actions/lead";
import type { ProjectStatus } from "@/lib/admin";
import type { ActionResult } from "@/lib/admin-users";

type Project = { id: string; name: string; status: string };

const STATUS_LABEL: Record<string, string> = { selling: "Đang mở bán", closed: "Đã đóng", prep: "Chuẩn bị" };
const STATUS_OPTIONS: { value: ProjectStatus; label: string }[] = [
  { value: "prep", label: "Chuẩn bị" },
  { value: "selling", label: "Đang mở bán" },
  { value: "closed", label: "Đã đóng" },
];

function ProjectDialog({
  project,
  onClose,
  onDone,
}: {
  project: Project | "new";
  onClose: () => void;
  onDone: (msg: string) => void;
}) {
  const editing = project !== "new" ? project : null;
  const [id, setId] = useState(editing?.id ?? "");
  const [name, setName] = useState(editing?.name ?? "");
  const [status, setStatus] = useState<ProjectStatus>((editing?.status as ProjectStatus) ?? "prep");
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
    <Dialog title={editing ? `Sửa dự án · ${editing.name}` : "Thêm dự án mới"} onClose={onClose}>
      <form
        className="flex flex-col gap-4 p-5"
        onSubmit={(e) => {
          e.preventDefault();
          if (editing) {
            run(() => updateLeadProject(editing.id, { name: name.trim(), status }), `Đã lưu dự án ${name.trim()}.`);
          } else {
            run(
              () => createLeadProject({ id: id.trim(), name: name.trim(), status }),
              `Đã tạo dự án ${name.trim()}.`,
            );
          }
        }}
      >
        {!editing && (
          <TextField
            label="Mã dự án"
            value={id}
            onChange={(e) => setId(e.target.value)}
            minLength={2}
            maxLength={64}
            pattern="[A-Za-z0-9_-]+"
            autoComplete="off"
            placeholder="Ví dụ: SUNRISE_RESIDENCE"
            hint="Chỉ chữ cái, số, gạch dưới/ngang — dùng làm mã kỹ thuật, không đổi được sau khi tạo."
          />
        )}
        <TextField label="Tên dự án" value={name} onChange={(e) => setName(e.target.value)} minLength={2} maxLength={120} autoComplete="off" />
        <SelectField label="Trạng thái" value={status} options={STATUS_OPTIONS} onChange={setStatus} />
        <Feedback result={result} />
        <div className="flex flex-wrap items-center justify-between gap-3">
          {editing ? (
            <ConfirmDelete
              label="Xoá dự án"
              confirmLabel="Xoá hẳn / đóng dự án"
              pending={pending}
              armed={armed}
              onArm={() => setArmed(true)}
              onConfirm={() =>
                start(async () => {
                  const r = await deleteLeadProject(editing.id);
                  setResult(r);
                  if (r.ok) {
                    onDone(
                      r.data?.mode === "closed"
                        ? `Dự án ${editing.name} còn dữ liệu nên đã chuyển sang Đã đóng thay vì xoá hẳn.`
                        : `Đã xoá hẳn dự án ${editing.name}.`,
                    );
                  }
                })
              }
            />
          ) : (
            <span />
          )}
          <button type="submit" disabled={pending} className={BTN_PRIMARY}>
            {pending ? "Đang lưu…" : editing ? "Lưu thay đổi" : "Tạo dự án"}
          </button>
        </div>
      </form>
    </Dialog>
  );
}

export default function LeadProjectsView({ projects, loadError }: { projects: Project[]; loadError?: string }) {
  const [editing, setEditing] = useState<Project | "new" | null>(null);
  const [flash, setFlash] = useState<string | null>(null);

  return (
    <>
      <div className="mb-5 flex justify-end" data-tour="lead-projects-add">
        <button type="button" onClick={() => setEditing("new")} disabled={!!loadError} className={BTN_PRIMARY}>
          + Thêm dự án mới
        </button>
      </div>
      <Flash message={flash} />

      <div className="grid gap-4 sm:grid-cols-2" data-tour="lead-projects-list">
        {projects.map((p) => (
          <div key={p.id} className="card flex flex-col gap-2 p-5">
            <div className="flex items-start justify-between gap-2">
              <Link href={`/lead/du-an/${encodeURIComponent(p.id)}`} className="min-w-0 no-underline hover:underline">
                <h2 className="truncate text-lg font-bold text-ink">{p.name}</h2>
              </Link>
              <button
                type="button"
                onClick={() => setEditing(p)}
                aria-label={`Sửa hoặc xoá dự án ${p.name}`}
                className={`shrink-0 ${BTN_SECONDARY}`}
              >
                Sửa · Xoá
              </button>
            </div>
            <p className="text-xs text-muted">{p.id} · {STATUS_LABEL[p.status] ?? p.status}</p>
            <Link href={`/lead/du-an/${encodeURIComponent(p.id)}`} className="text-sm font-medium text-blue no-underline hover:underline">
              Mở tổng quan dự án →
            </Link>
          </div>
        ))}
      </div>
      {projects.length === 0 && (
        <p className="text-sm text-muted">Chưa có dự án nào — bấm "Thêm dự án mới" để tạo dự án đầu tiên cho nhóm.</p>
      )}

      {editing && (
        <ProjectDialog
          project={editing}
          onClose={() => setEditing(null)}
          onDone={(msg) => {
            setFlash(msg);
            setEditing(null);
          }}
        />
      )}
    </>
  );
}
