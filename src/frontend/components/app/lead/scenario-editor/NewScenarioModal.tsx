"use client";

import { useState } from "react";
import type { DocumentCatalog } from "../ProjectDocuments";
import { documentRequest } from "../ProjectDocuments";
import { Dialog, TextField, TextAreaField, SelectField, BTN_PRIMARY, BTN_SECONDARY } from "../../admin/form";
import type { Claim, ScenarioTree, Tone } from "./types";
import { TONE_LABELS } from "./utils";
import { studioRequest } from "./studio-api";

export type ProjectSource = { studio_id: string; title: string; documents: Record<string, string>; taxonomy: string[] };

export function NewScenarioModal({ catalog, projectId, initial, onClose, onCreate, onBuild }: {
  catalog: DocumentCatalog | null; projectId: string;
  initial: { documents?: string; on?: string };
  onClose: () => void;
  onCreate: (tree: ScenarioTree) => Promise<void>;
  onBuild: (source: ProjectSource, title: string, claims: Claim[]) => Promise<void>;
}) {
  const project = catalog?.projects.find(p => p.id === projectId);
  const [title, setTitle] = useState(`Kịch bản ${project?.name || "mới"}`);
  const [mode, setMode] = useState<"manual" | "ai">(initial.documents ? "ai" : "manual");
  const [opening, setOpening] = useState("Chào anh/chị, em có thể hỗ trợ anh/chị tìm hiểu thông tin gì ạ?");
  const [tone, setTone] = useState<Tone>("trung_tinh");
  const [on, setOn] = useState(initial.on || new Date().toLocaleDateString("en-CA"));
  const [ids, setIds] = useState(initial.documents?.split(",").filter(Boolean) || []);
  const [source, setSource] = useState<ProjectSource | null>(null);
  const [claims, setClaims] = useState<Claim[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const docs = catalog?.documents.filter(d => d.project_id === projectId && d.index_status === "ready" && d.chunk_count > 0 && d.effective_from <= on && d.effective_to >= on) || [];
  const resetClaims = () => { setClaims([]); setSource(null); };

  async function extract() {
    setBusy(true); setError(""); resetClaims();
    try {
      const selected = await documentRequest<ProjectSource>(`/source/${encodeURIComponent(projectId)}?${new URLSearchParams({ ids: ids.join(","), on })}`);
      const extracted: Claim[] = [];
      if (!Object.keys(selected.documents).length) throw new Error("Dự án chưa có tài liệu sẵn sàng tại ngày này.");
      for (const [name, text] of Object.entries(selected.documents)) {
        const result = await studioRequest<{ claims: Claim[] }>("/extract", { document: text, doc_name: name, project_id: selected.studio_id });
        for (const claim of result.claims) extracted.push({ ...claim, id: `C${String(extracted.length + 1).padStart(3, "0")}`, approved: true });
      }
      setSource(selected); setClaims(extracted);
      if (!extracted.length) throw new Error("Chưa trích được dữ kiện. Kiểm tra lại tài liệu nguồn.");
    } catch (e) { setError(String(e instanceof Error ? e.message : e)); }
    finally { setBusy(false); }
  }

  return <Dialog title="Tạo kịch bản mới" onClose={onClose} busy={busy} wide>
    <form className="space-y-4 p-5" onSubmit={async e => {
      e.preventDefault(); setError(""); setBusy(true);
      try {
        if (mode === "ai") {
          if (!source || !claims.some(c => c.approved)) throw new Error("Trích và chọn dữ kiện trước khi sinh cây.");
          await onBuild(source, title.trim(), claims.filter(c => c.approved));
        } else {
          if (!project?.studio_id) throw new Error("Chưa xác định được kho dự án. Hãy tải lại trang.");
          await onCreate({ id: crypto.randomUUID(), project_id: project.studio_id, title: title.trim(), version: "", status: "draft", root: "N001", edges: [], claims: [],
            nodes: [{ id: "N001", kind: "root", title: "Mở đầu hội thoại", utterance_template: opening.trim(), tone: { label: tone, intensity: 2 }, allowed_claims: [], guardrails: [], is_terminal: true, review_status: "draft" }] });
        }
        onClose();
      } catch (e) { setError(e instanceof Error ? e.message : String(e)); }
      finally { setBusy(false); }
    }}>
      <fieldset disabled={busy} className="space-y-4">
        <p className="text-sm text-muted">Dự án: <b className="text-ink">{project?.name}</b>. Mỗi cây mới được lưu riêng; các cây đã có vẫn giữ nguyên.</p>
        <TextField label="Tên kịch bản" value={title} onChange={e => setTitle(e.target.value)} minLength={3} maxLength={160} />
        <SelectField label="Cách tạo" value={mode} options={[{ value: "manual", label: "Tự tạo và chỉnh sửa" }, { value: "ai", label: "Sinh bằng AI từ tài liệu dự án" }]} onChange={setMode} />
        {mode === "manual" ? <>
          <TextAreaField label="Lời thoại mở đầu của sale" value={opening} onChange={e => setOpening(e.target.value)} required minLength={10} rows={4} />
          <SelectField label="Giọng điệu" value={tone} options={Object.entries(TONE_LABELS).map(([value, label]) => ({ value: value as Tone, label }))} onChange={setTone} />
        </> : <>
          <TextField label="Ngày hiệu lực tài liệu" type="date" value={on} onChange={e => { setOn(e.target.value); setIds([]); resetClaims(); }} />
          <p className="text-sm text-muted">Chọn tài liệu; bỏ trống để dùng toàn bộ tài liệu sẵn sàng, còn hiệu lực.</p>
          <div className="max-h-40 space-y-2 overflow-auto rounded-lg border border-line p-3">
            {docs.length ? docs.map(doc => <label key={doc.id} className="flex gap-2 text-sm">
              <input type="checkbox" checked={ids.includes(doc.id)} onChange={e => { setIds(current => e.target.checked ? [...current, doc.id] : current.filter(id => id !== doc.id)); resetClaims(); }} />
              {doc.title} · {doc.version}
            </label>) : <p className="text-sm text-muted">Chưa có tài liệu sẵn sàng. Nạp tài liệu tại trang Tài liệu dự án.</p>}
          </div>
          <button type="button" className={BTN_SECONDARY} onClick={extract} disabled={!docs.length}>Trích dữ kiện từ tài liệu</button>
          {claims.length > 0 && <div className="max-h-64 space-y-3 overflow-auto rounded-lg border border-line p-3">
            <p className="text-sm font-semibold">Kiểm tra và chọn dữ kiện đưa vào cây</p>
            {claims.map((c, i) => <label key={c.id} className="flex items-start gap-2 text-sm">
              <input type="checkbox" checked={c.approved} onChange={e => setClaims(current => current.map((item, index) => index === i ? { ...item, approved: e.target.checked } : item))} />
              <span>{c.text}<small className="mt-1 block text-muted">“{c.source_span}” — {c.source_doc}</small></span>
            </label>)}
          </div>}
        </>}
      </fieldset>
      {error && <p role="alert" className="text-sm text-flag">{error}</p>}
      {busy && <p role="status" className="text-sm text-blue">Đang xử lý, vui lòng chờ…</p>}
      <div className="flex justify-end gap-2">
        <button type="button" className={BTN_SECONDARY} disabled={busy} onClick={onClose}>Hủy</button>
        <button className={BTN_PRIMARY} disabled={busy || !title.trim() || (mode === "ai" && (!source || !claims.some(c => c.approved)))}>
          {mode === "ai" ? "Duyệt dữ kiện và sinh cây" : "Tạo kịch bản"}
        </button>
      </div>
    </form>
  </Dialog>;
}
