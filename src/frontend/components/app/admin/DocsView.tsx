"use client";

import { reportQuotaError } from "@/lib/quota";

import { useRouter } from "next/navigation";
import { useMemo, useState, useTransition } from "react";
import PageShell from "../PageShell";
import FileViewer from "../FileViewer";
import { FilterChips, SearchBox } from "../Filters";
import { Badge, Dot, EmptyState, TableWrap, Td, Th, Toolbar } from "../kit";
import { StatTile } from "../ui";
import {
  BTN_PRIMARY,
  BTN_SECONDARY,
  CheckField,
  ConfirmDelete,
  Dialog,
  Feedback,
  Flash,
  HINT,
  LoadError,
  SelectField,
  TextAreaField,
  TextField,
} from "./form";
import { deleteDocument, updateDocument } from "@/app/actions/admin";
import { docKindLabel, docKindOptions, formatDate, type AdminDocument, type AdminProject, type DocKind } from "@/lib/admin";
import type { ActionResult } from "@/lib/admin-users";

const STATE_META: Record<AdminDocument["index_status"], { label: string; tone: "good" | "blue" | "warn" }> = {
  ready: { label: "Đã lập chỉ mục", tone: "good" },
  processing: { label: "Đang xử lý", tone: "blue" },
  error: { label: "Lỗi đọc file", tone: "warn" },
};

const today = () => new Date().toLocaleDateString("en-CA");

/** Gọi `/api/admin-documents` (proxy giữ bearer ở server; backend suy ra công ty từ tài khoản). */
async function adminDocumentRequest<T>(path: string, init: RequestInit): Promise<T> {
  const res = await fetch(`/api/admin-documents${path}`, init);
  const body = await res.json().catch(() => null);
  reportQuotaError(res.status, body?.detail);
  if (!res.ok) throw new Error(typeof body?.detail === "string" ? body.detail : "Chưa xử lý được yêu cầu. Kiểm tra các ô bắt buộc.");
  return body as T;
}

function UploadDialog({
  projects,
  onClose,
  onDone,
}: {
  projects: AdminProject[];
  onClose: () => void;
  onDone: (msg: string) => void;
}) {
  const [projectId, setProjectId] = useState(projects[0]?.id ?? "");
  const [title, setTitle] = useState("");
  const [version, setVersion] = useState("v1");
  const [kind, setKind] = useState<DocKind>("other");
  const [from, setFrom] = useState(today);
  const [to, setTo] = useState("2099-12-31");
  const [content, setContent] = useState("");
  const [uploadId, setUploadId] = useState<string | null>(null);
  const [result, setResult] = useState<ActionResult | null>(null);
  const [busy, setBusy] = useState(false);

  async function readFile(file: File | undefined) {
    if (!file) return;
    setBusy(true); setResult(null); setContent(""); setUploadId(null);
    try {
      if (file.size > 10 * 1024 * 1024) throw new Error("File vượt 10 MB");
      const form = new FormData(); form.append("file", file);
      const r = await adminDocumentRequest<{ content: string; upload_id: string }>("/preview", { method: "POST", body: form });
      setContent(r.content); setUploadId(r.upload_id); setTitle(file.name.replace(/\.[^.]+$/, ""));
    } catch (e) { setResult({ ok: false, error: e instanceof Error ? e.message : "Không đọc được file" }); }
    finally { setBusy(false); }
  }

  async function save(event: React.FormEvent) {
    event.preventDefault(); setBusy(true); setResult(null);
    try {
      await adminDocumentRequest("", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({
        project_id: projectId, title, version, kind, effective_from: from, effective_to: to, content,
        ...(uploadId ? { upload_id: uploadId } : {}),
      }) });
      onDone(`Đã lưu ${title}, đang lập chỉ mục nền. Làm mới trang để xem trạng thái.`);
    } catch (e) { setResult({ ok: false, error: e instanceof Error ? e.message : "Chưa lưu được tài liệu" }); }
    finally { setBusy(false); }
  }

  return (
    <Dialog title="Tải tài liệu lên" onClose={onClose} wide>
      {projects.length === 0 ? (
        <p className={`p-5 ${HINT}`}>Công ty chưa có dự án đang hoạt động. Thêm dự án trước khi nạp tài liệu.</p>
      ) : (
        <form className="flex flex-col gap-4 p-5" onSubmit={save}>
          <SelectField label="Dự án" value={projectId} options={projects.map((p) => ({ value: p.id, label: p.name }))} onChange={setProjectId} disabled={busy} />
          <TextField label="File PDF có chữ, TXT hoặc Markdown · tối đa 10 MB" type="file" accept=".pdf,.txt,.md,.markdown"
            required={false} disabled={busy} onChange={(e) => void readFile(e.target.files?.[0])}
            hint="File gốc được lưu trong kho lưu trữ để tải lại; nội dung bên dưới là bản hệ thống trích dẫn." />
          <TextField label="Tên tài liệu" maxLength={200} value={title} disabled={busy} onChange={(e) => setTitle(e.target.value)} />
          <div className="grid gap-4 sm:grid-cols-2">
            <TextField label="Phiên bản" maxLength={200} value={version} disabled={busy} onChange={(e) => setVersion(e.target.value)} />
            <SelectField label="Loại tài liệu" value={kind} options={docKindOptions(projects.find((p) => p.id === projectId)?.product_type)} onChange={setKind} disabled={busy} />
            <TextField label="Hiệu lực từ" type="date" value={from} disabled={busy} onChange={(e) => setFrom(e.target.value)} />
            <TextField label="Hiệu lực đến" type="date" min={from} value={to} disabled={busy} onChange={(e) => setTo(e.target.value)} />
          </div>
          <TextAreaField label="Nội dung trích xuất · kiểm tra và sửa trước khi lưu" required rows={10} maxLength={200000}
            value={content} disabled={busy} onChange={(e) => setContent(e.target.value)}
            hint="PDF scan cần OCR trước. Với chính sách thay thế, đặt ngày hiệu lực rõ ràng để tránh hai phiên bản cùng hiệu lực." />
          <Feedback result={result} />
          <div className="flex justify-end">
            <button type="submit" disabled={busy || !projectId || !content.trim()} className={BTN_PRIMARY}>
              {busy ? "Đang xử lý…" : "Lưu và xử lý tài liệu"}
            </button>
          </div>
        </form>
      )}
    </Dialog>
  );
}

function EditDialog({
  doc,
  project,
  onClose,
  onDone,
}: {
  doc: AdminDocument;
  /** Dự án của tài liệu — tên loại tài liệu và loại bắt buộc đi theo loại sản phẩm của dự án. */
  project?: AdminProject;
  onClose: () => void;
  onDone: (msg: string) => void;
}) {
  const [kind, setKind] = useState<DocKind>(doc.kind);
  const [mustRead, setMustRead] = useState(doc.must_read);
  const [minutes, setMinutes] = useState(doc.read_minutes ? String(doc.read_minutes) : "");
  const [summary, setSummary] = useState(doc.summary ?? "");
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
    <Dialog title={`Tài liệu · ${doc.title}`} onClose={onClose}>
      <form
        className="flex flex-col gap-4 p-5"
        onSubmit={(e) => {
          e.preventDefault();
          run(
            () =>
              updateDocument(doc.project_id, doc.id, {
                kind,
                must_read: mustRead,
                read_minutes: minutes ? Number(minutes) : null,
                summary: summary.trim() || null,
              }),
            `Đã lưu thông tin tài liệu ${doc.title}.`,
          );
        }}
      >
        <p className={HINT}>
          <span className="font-mono">{doc.source_path}</span> · phiên bản {doc.version} · hiệu lực {formatDate(doc.effective_from)} –{" "}
          {formatDate(doc.effective_to)}. Tiêu đề, phiên bản và ngày hiệu lực lấy từ file nguồn khi ingest.
        </p>
        <SelectField
          label="Loại tài liệu"
          value={kind}
          options={docKindOptions(project?.product_type)}
          onChange={setKind}
          hint={project?.required_kinds?.length
            ? `Loại tính độ phủ của dự án này: ${project.required_kinds.map((k) => docKindLabel(k, project.product_type)).join(", ")}.`
            : undefined}
        />
        <CheckField label="Bắt buộc đọc" checked={mustRead} onChange={setMustRead} hint="Sale phải đọc trước khi được chứng nhận dự án." />
        <TextField
          label="Thời gian đọc (phút)"
          type="number"
          min={1}
          max={600}
          required={false}
          value={minutes}
          onChange={(e) => setMinutes(e.target.value)}
        />
        <TextAreaField label="Tóm tắt" value={summary} maxLength={2000} onChange={(e) => setSummary(e.target.value)} placeholder="Hiện cho sale trong Tài liệu sản phẩm" />
        <Feedback result={result} />
        <div className="flex flex-wrap items-center justify-between gap-3">
          <ConfirmDelete
            label="Xoá khỏi kho"
            confirmLabel={`Xoá tài liệu và ${doc.chunk_count} đoạn`}
            pending={pending}
            armed={armed}
            onArm={() => setArmed(true)}
            onConfirm={() => run(() => deleteDocument(doc.project_id, doc.id), `Đã xoá ${doc.title} khỏi kho.`)}
          />
          <button type="submit" disabled={pending} className={BTN_PRIMARY}>
            {pending ? "Đang lưu…" : "Lưu thay đổi"}
          </button>
        </div>
        {armed && (
          <p className={HINT}>
            Fact-check sẽ không còn dẫn được tài liệu này. Tài liệu tải lên bị xoá cả file trong kho lưu trữ; tài liệu nạp bằng
            lệnh ingest sẽ được nạp lại ở lần ingest sau nếu không gỡ file nguồn.
          </p>
        )}
      </form>
    </Dialog>
  );
}

export default function DocsView({
  documents,
  projects,
  loadError,
}: {
  documents: AdminDocument[];
  projects: AdminProject[];
  loadError?: string;
}) {
  const router = useRouter();
  const [uploading, setUploading] = useState(false);
  const [q, setQ] = useState("");
  const [project, setProject] = useState("all");
  const [editing, setEditing] = useState<AdminDocument | null>(null);
  const [viewing, setViewing] = useState<AdminDocument | null>(null);
  const [flash, setFlash] = useState<string | null>(null);

  const productOf = (id: string) => projects.find((p) => p.id === id)?.product_type;
  const projectOptions = useMemo(() => {
    const seen = new Map(documents.map((d) => [d.project_id, d.project_name]));
    return [{ value: "all", label: "Tất cả dự án" }, ...[...seen].map(([value, label]) => ({ value, label }))];
  }, [documents]);

  const rows = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return documents.filter((d) => {
      if (project !== "all" && d.project_id !== project) return false;
      if (!needle) return true;
      return (
        d.title.toLowerCase().includes(needle) ||
        d.source_path.toLowerCase().includes(needle) ||
        docKindLabel(d.kind, productOf(d.project_id)).toLowerCase().includes(needle)
      );
    });
  }, [documents, q, project, projects]);

  const ready = documents.filter((d) => d.index_status === "ready");
  const problems = documents.filter((d) => d.index_status === "error");
  const totalChunks = documents.reduce((n, d) => n + d.chunk_count, 0);

  return (
    <PageShell
      title="Kho tài liệu"
      desc="Nguồn sự thật để hệ thống đối chiếu câu trả lời của sale. Tài liệu lỗi hoặc cũ là chỗ dễ sinh cảnh báo sai nhất."
      aside={
        <button type="button" onClick={() => setUploading(true)} className={BTN_PRIMARY}>
          Tải tài liệu lên
        </button>
      }
    >
      <LoadError message={loadError} />
      <Flash message={flash} />

      <p className="mb-5 rounded-lg border border-line bg-mist px-4 py-2.5 text-[12.5px] leading-[1.55] text-ink2">
        Tài liệu tải lên sẽ được lập chỉ mục để kiểm chứng câu trả lời của sale. Đặt loại tài liệu,
        đánh dấu bắt buộc đọc và cập nhật tóm tắt để nhân viên tìm đúng thông tin.
      </p>

      <div className="mb-5 grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
        <StatTile label="Tài liệu" value={String(documents.length)} hint="Trên tất cả dự án" />
        <StatTile label="Đã lập chỉ mục" value={String(ready.length)} hint="Sẵn sàng cho đối chiếu" tone="good" />
        <StatTile label="Đoạn tri thức" value={totalChunks.toLocaleString("vi-VN")} hint="Đơn vị hệ thống trích dẫn" tone="blue" />
        <StatTile label="Cần xử lý" value={String(problems.length)} hint="File lỗi, chưa dùng được" tone={problems.length ? "warn" : "plain"} />
      </div>

      {problems.map((d) => (
        <p key={`${d.project_id}/${d.id}`} className="mb-4 rounded-lg border border-flag-edge bg-flag-soft px-4 py-2.5 text-[13px] leading-[1.5] text-ink2">
          <b className="font-semibold text-flag">Không đọc được {d.title}.</b>{" "}
          <span className="font-mono text-[12px]">{d.source_path}</span>
          {d.index_error ? ` — ${d.index_error}` : ""}
        </p>
      ))}

      <Toolbar tour="admin-docs-filters">
        <SearchBox value={q} onChange={setQ} placeholder="Tìm theo tiêu đề, file hoặc loại" />
        <FilterChips label="Lọc theo dự án" options={projectOptions} value={project} onChange={setProject} />
        <span className="ml-auto font-mono text-[11.5px] text-muted">
          {rows.length}/{documents.length} tài liệu
        </span>
      </Toolbar>

      {rows.length === 0 ? (
        <EmptyState
          title={documents.length === 0 ? "Kho chưa có tài liệu" : "Không có tài liệu nào khớp"}
          desc={
            documents.length === 0
              ? "Bấm «Tải tài liệu lên» để nạp tài liệu dự án vào kho."
              : "Thử đổi bộ lọc dự án hoặc tìm bằng từ khoá khác."
          }
        />
      ) : (
        <TableWrap tour="admin-docs-table">
          <thead>
            <tr>
              <Th>Tài liệu</Th>
              <Th>Dự án</Th>
              <Th>Loại</Th>
              <Th className="text-right">Đoạn</Th>
              <Th>Cập nhật</Th>
              <Th>Trạng thái</Th>
              <Th className="text-right">Thao tác</Th>
            </tr>
          </thead>
          <tbody>
            {rows.map((d) => {
              const s = STATE_META[d.index_status];
              return (
                <tr key={`${d.project_id}/${d.id}`} className="transition-colors hover:bg-mist">
                  <Td>
                    <span className="block text-[13px] font-semibold text-ink">
                      {d.title}
                      {d.must_read && <span className="ml-1.5 font-mono text-[12px] font-normal text-flag">bắt buộc đọc</span>}
                    </span>
                    <span className="block font-mono text-[11px] text-muted">
                      {d.source_path} · {d.version}
                    </span>
                  </Td>
                  <Td className="text-[13px] whitespace-nowrap text-ink2">{d.project_name}</Td>
                  <Td>
                    <Badge>{docKindLabel(d.kind, productOf(d.project_id))}</Badge>
                  </Td>
                  <Td className="text-right font-mono text-[12.5px] tabular-nums text-ink2">{d.chunk_count || "—"}</Td>
                  <Td className="font-mono text-[12px] whitespace-nowrap text-muted">{formatDate(d.updated_at)}</Td>
                  <Td>
                    <span className="flex items-center gap-1.5 text-[12.5px] whitespace-nowrap text-ink2">
                      <Dot tone={s.tone} />
                      {s.label}
                    </span>
                  </Td>
                  <Td className="text-right whitespace-nowrap">
                    {d.has_original && (
                      <button type="button" onClick={() => setViewing(d)} className={`${BTN_SECONDARY} mr-2`}>
                        Xem file gốc
                      </button>
                    )}
                    <button type="button" onClick={() => setEditing(d)} className={BTN_SECONDARY}>
                      Sửa
                    </button>
                  </Td>
                </tr>
              );
            })}
          </tbody>
        </TableWrap>
      )}

      {uploading && (
        <UploadDialog
          projects={projects.filter((p) => p.status !== "closed")}
          onClose={() => setUploading(false)}
          onDone={(msg) => {
            setFlash(msg);
            setUploading(false);
            router.refresh();
          }}
        />
      )}

      {editing && (
        <EditDialog
          key={`${editing.project_id}/${editing.id}`}
          doc={editing}
          project={projects.find((p) => p.id === editing.project_id)}
          onClose={() => setEditing(null)}
          onDone={(msg) => {
            setFlash(msg);
            setEditing(null);
          }}
        />
      )}

      {viewing && (
        <FileViewer
          src={`/api/admin-documents/${viewing.project_id}/${viewing.id}/original`}
          title={`${viewing.title} · ${viewing.version}`}
          onClose={() => setViewing(null)}
        />
      )}
    </PageShell>
  );
}
