"use client";

import { useEffect, useMemo, useState, useTransition } from "react";
import PageShell from "../PageShell";
import { PaginationBar } from "../PaginationBar";
import { FilterChips, SearchBox } from "../Filters";
import { Badge, Dot, EmptyState, Toolbar } from "../kit";
import { StatTile } from "../ui";
import {
  BTN_PRIMARY,
  BTN_SECONDARY,
  CheckField,
  ConfirmDelete,
  Dialog,
  Feedback,
  Flash,
  LoadError,
  SelectField,
  TextAreaField,
  TextField,
} from "./form";
import { createPersona, deletePersona, updatePersona, type PersonaInput } from "@/app/actions/admin";
import { DIFFICULTY, PERSONA_TRAITS, type AdminPersona, type AdminProject, type PersonaTraits } from "@/lib/admin";
import type { ActionResult } from "@/lib/admin-users";
import { usePagination } from "@/lib/use-pagination";

const ALL_PROJECTS = "";

function PersonaDialog({
  persona,
  projects,
  onClose,
  onDone,
}: {
  persona: AdminPersona | null;
  projects: AdminProject[];
  onClose: () => void;
  onDone: (msg: string) => void;
}) {
  const [projectId, setProjectId] = useState(persona?.project_id ?? ALL_PROJECTS);
  const [name, setName] = useState(persona?.name ?? "");
  const [description, setDescription] = useState(persona?.description ?? "");
  const [difficulty, setDifficulty] = useState<"1" | "2" | "3">(String(persona?.difficulty ?? 2) as "1" | "2" | "3");
  const [traits, setTraits] = useState<PersonaTraits>(persona?.traits ?? {});
  const [hiddenGoal, setHiddenGoal] = useState(persona?.hidden_goal ?? "");
  const [active, setActive] = useState(persona?.is_active ?? true);
  const [armed, setArmed] = useState(false);
  const [result, setResult] = useState<ActionResult | null>(null);
  const [pending, start] = useTransition();

  const run = (action: () => Promise<ActionResult>, msg: string) =>
    start(async () => {
      const r = await action();
      setResult(r);
      if (r.ok) onDone(msg);
    });

  const projectOptions = [
    { value: ALL_PROJECTS, label: "Mọi dự án" },
    ...projects.map((p) => ({ value: p.id, label: p.name })),
  ];

  return (
    <Dialog title={persona ? `Sửa chân dung · ${persona.name}` : "Tạo chân dung khách"} onClose={onClose} wide>
      <form
        className="flex flex-col gap-4 p-5"
        onSubmit={(e) => {
          e.preventDefault();
          const cleanTraits = Object.fromEntries(
            Object.entries(traits).map(([k, v]) => [k, (v ?? "").trim()]).filter(([, v]) => v),
          ) as PersonaTraits;
          const input: PersonaInput = {
            project_id: projectId || null,
            name: name.trim(),
            description: description.trim(),
            difficulty: Number(difficulty) as 1 | 2 | 3,
            traits: cleanTraits,
            hidden_goal: hiddenGoal.trim() || null,
            is_active: active,
          };
          run(
            () => (persona ? updatePersona(persona.id, input) : createPersona(input)),
            persona ? `Đã lưu chân dung ${input.name}.` : `Đã tạo chân dung ${input.name}.`,
          );
        }}
      >
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField label="Tên chân dung" value={name} onChange={(e) => setName(e.target.value)} minLength={2} maxLength={120} autoComplete="off" placeholder="Ví dụ: Khách đầu tư khó tính" />
          <SelectField label="Dự án" value={projectId} options={projectOptions} onChange={setProjectId} />
        </div>
        <TextAreaField
          label="Mô tả cho sale"
          required
          maxLength={4000}
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="Khách là ai, đang tìm gì — sale đọc trước khi vào phiên."
        />
        <SelectField
          label="Độ khó"
          value={difficulty}
          options={(["1", "2", "3"] as const).map((d) => ({ value: d, label: DIFFICULTY[Number(d) as 1 | 2 | 3].label }))}
          onChange={setDifficulty}
        />
        <div className="grid gap-4 sm:grid-cols-2">
          {PERSONA_TRAITS.map((t) => (
            <TextField
              key={t.key}
              label={t.label}
              required={false}
              maxLength={500}
              value={traits[t.key] ?? ""}
              placeholder={t.placeholder}
              onChange={(e) => setTraits((prev) => ({ ...prev, [t.key]: e.target.value }))}
            />
          ))}
        </div>
        <TextAreaField
          label="Mục tiêu ẩn"
          maxLength={2000}
          value={hiddenGoal}
          onChange={(e) => setHiddenGoal(e.target.value)}
          hint="Chỉ khách AI biết, sale không thấy — ví dụ khách thực ra chỉ muốn được giảm giá."
        />
        <CheckField label="Đang dùng" checked={active} onChange={setActive} hint="Tắt thì sale không chọn được chân dung này, lịch sử phiên vẫn giữ." />
        <Feedback result={result} />
        <div className="flex flex-wrap items-center justify-between gap-3">
          {persona ? (
            <ConfirmDelete
              label="Xoá chân dung"
              confirmLabel="Xoá hẳn"
              pending={pending}
              armed={armed}
              onArm={() => setArmed(true)}
              onConfirm={() => run(() => deletePersona(persona.id), `Đã xoá chân dung ${persona.name}.`)}
            />
          ) : (
            <span />
          )}
          <button type="submit" disabled={pending} className={BTN_PRIMARY}>
            {pending ? "Đang lưu…" : persona ? "Lưu thay đổi" : "Tạo chân dung"}
          </button>
        </div>
      </form>
    </Dialog>
  );
}

export default function PersonasView({
  personas,
  projects,
  loadError,
}: {
  personas: AdminPersona[];
  projects: AdminProject[];
  loadError?: string;
}) {
  const [q, setQ] = useState("");
  const [project, setProject] = useState("all");
  const [editing, setEditing] = useState<AdminPersona | "new" | null>(null);
  const [flash, setFlash] = useState<string | null>(null);

  const filters = [
    { value: "all", label: "Tất cả" },
    { value: "shared", label: "Mọi dự án" },
    ...projects.map((p) => ({ value: p.id, label: p.name })),
  ];

  const rows = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return personas.filter((p) => {
      if (project === "shared" && p.project_id) return false;
      if (project !== "all" && project !== "shared" && p.project_id !== project) return false;
      if (!needle) return true;
      return [p.name, p.description, ...Object.values(p.traits)].some((s) => (s ?? "").toLowerCase().includes(needle));
    });
  }, [personas, q, project]);

  const { page, totalPages, paged, setPage, reset } = usePagination(rows);
  useEffect(() => { reset(); }, [rows, reset]);

  const active = personas.filter((p) => p.is_active);

  return (
    <PageShell
      title="Kịch bản & chân dung khách"
      desc="Chân dung khách hàng AI: sale gặp kiểu khách nào, khó tới đâu, phản đối gì. Cây kịch bản theo tài liệu do trưởng nhóm dựng ở «Kịch bản của nhóm»."
      aside={
        <button type="button" onClick={() => setEditing("new")} disabled={!!loadError} className={BTN_PRIMARY}>
          Tạo chân dung
        </button>
      }
    >
      <LoadError message={loadError} />
      <Flash message={flash} />

      <div className="mb-5 grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
        <StatTile label="Đang dùng" value={String(active.length)} hint="Sale chọn được ngay" tone="blue" />
        <StatTile label="Đã tắt" value={String(personas.length - active.length)} hint="Không mở cho sale" />
        <StatTile label="Khách khó" value={String(active.filter((p) => p.difficulty === 3).length)} hint="Độ khó cao nhất, đang dùng" tone="warn" />
        <StatTile label="Phiên đã chạy" value={String(personas.reduce((n, p) => n + p.session_count, 0))} hint="Trên tất cả chân dung" />
      </div>

      <Toolbar>
        <SearchBox value={q} onChange={setQ} placeholder="Tìm theo tên, mô tả hoặc phản đối" />
        <FilterChips label="Lọc theo dự án" options={filters} value={project} onChange={setProject} />
        <span className="ml-auto font-mono text-[14px] text-muted">
          {rows.length}/{personas.length} chân dung
        </span>
      </Toolbar>

      {rows.length === 0 ? (
        <EmptyState
          title={personas.length === 0 ? "Chưa có chân dung khách nào" : "Không có chân dung nào khớp"}
          desc={
            personas.length === 0
              ? loadError
                ? "Chưa tải được dữ liệu từ backend."
                : "Tạo chân dung đầu tiên: mô tả khách, độ khó và phản đối chính."
              : "Thử đổi dự án hoặc tìm theo tên phản đối, ví dụ “giá” hoặc “pháp lý”."
          }
        />
      ) : (
        <div className="grid gap-3.5 md:grid-cols-2 xl:grid-cols-3" data-tour="personas-list">
          {paged.map((p) => {
            const d = DIFFICULTY[p.difficulty];
            return (
              <article key={p.id} className="company-persona-card card flex flex-col p-4.5">
                <div className="mb-3 flex items-start justify-between gap-3">
                  <h2 className="font-display text-[16.5px] leading-snug font-bold">{p.name}</h2>
                  <Badge tone={d.tone}>{d.label}</Badge>
                </div>
                <p className="mb-2 font-mono text-[14px] text-muted">{p.project_name ?? "Mọi dự án"}</p>
                <p className="mb-3 line-clamp-3 text-[14px] leading-[1.5] text-ink2">{p.description}</p>

                {p.traits.primary_objection && (
                  <>
                    <h3 className="mb-1 font-mono text-[11.5px] tracking-[0.12em] uppercase text-muted">Phản đối chính</h3>
                    <p className="mb-3 text-[14px] leading-[1.45] text-ink2">{p.traits.primary_objection}</p>
                  </>
                )}
                {p.hidden_goal && (
                  <p className="mb-3 rounded-lg border border-dashed border-line px-2.5 py-1.5 text-[14px] leading-[1.45] text-muted">
                    Mục tiêu ẩn: {p.hidden_goal}
                  </p>
                )}

                <div className="mt-auto flex items-center justify-between gap-3 border-t border-line-soft pt-3">
                  <span className="flex items-center gap-1.5 text-[14px] text-muted">
                    <Dot tone={p.is_active ? "good" : "muted"} />
                    {p.is_active ? `Đang dùng · ${p.session_count} phiên` : "Đã tắt"}
                  </span>
                  <button type="button" onClick={() => setEditing(p)} className={BTN_SECONDARY}>
                    Sửa
                  </button>
                </div>
              </article>
            );
          })}
        </div>
      )}
      <PaginationBar page={page} totalPages={totalPages} total={rows.length} pageSize={10} onPageChange={setPage} />

      {editing && (
        <PersonaDialog
          key={editing === "new" ? "new" : editing.id}
          persona={editing === "new" ? null : editing}
          projects={projects}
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
