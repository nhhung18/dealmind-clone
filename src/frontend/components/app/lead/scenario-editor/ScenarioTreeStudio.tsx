"use client";

import React, { useState, useEffect, useCallback, useRef } from "react";
import { useRouter } from "next/navigation";
import { Loader2 } from "lucide-react";
import type { DocumentCatalog } from "../ProjectDocuments";
import type { BuildJob, Claim, GateReport, ScenarioEdge, ScenarioNode, ScenarioTree, ToastMessage } from "./types";
import { TreeHeaderToolbar } from "./TreeHeaderToolbar";
import { TreeCanvas } from "./TreeCanvas";
import { NodeInspectorDrawer } from "./NodeInspectorDrawer";
import { EdgeInspectorDrawer } from "./EdgeInspectorDrawer";
import { GateReportModal } from "./GateReportModal";
import { TestRunModal } from "./TestRunModal";
import { PublishApprovalModal } from "./PublishApprovalModal";
import { ToastNotification } from "./ToastNotification";
import { NewScenarioModal, type ProjectSource } from "./NewScenarioModal";
import { Dialog, BTN_SECONDARY } from "../../admin/form";
import { studioRequest } from "./studio-api";

type StoredTree = { tree: ScenarioTree; report: GateReport | null };
type TreeSummary = { version: string; id: string; title: string; status: string; nodes: number; edges: number };
type ProjectStore = { trees: string[]; tree_summaries: TreeSummary[] };
const nextId = (prefix: string, rows: { id: string }[]) => `${prefix}${String(Math.max(0, ...rows.map(r => Number(r.id.slice(1)) || 0)) + 1).padStart(3, "0")}`;

export function ScenarioTreeStudio({ catalog, loadError, initial }: {
  catalog: DocumentCatalog | null; loadError?: string;
  initial: { project?: string; documents?: string; on?: string };
}) {
  const router = useRouter();
  const [selectedProjectId, setSelectedProjectId] = useState(initial.project || catalog?.projects[0]?.id || "");
  const project = catalog?.projects.find(p => p.id === selectedProjectId);
  const studioId = project?.studio_id || "";
  const [tree, setTree] = useState<ScenarioTree | null>(null);
  const [gateReport, setGateReport] = useState<GateReport | null>(null);
  const [versions, setVersions] = useState<TreeSummary[]>([]);
  const [isDirty, setIsDirty] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(loadError || "");
  const [reload, setReload] = useState(0);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [selectedEdgeId, setSelectedEdgeId] = useState<string | null>(null);
  const [collapsedSubtrees, setCollapsedSubtrees] = useState(new Set<string>());
  const [past, setPast] = useState<ScenarioTree[]>([]);
  const [future, setFuture] = useState<ScenarioTree[]>([]);
  const [isSaving, setIsSaving] = useState(false);
  const [isValidating, setIsValidating] = useState(false);
  const [isPublishing, setIsPublishing] = useState(false);
  const [isBuilding, setIsBuilding] = useState(false);
  const [jobEpoch, setJobEpoch] = useState(0);
  const [buildStatusText, setBuildStatusText] = useState("");
  const [showGateModal, setShowGateModal] = useState(false);
  const [showTestRunModal, setShowTestRunModal] = useState(false);
  const [showNewModal, setShowNewModal] = useState(false);
  const [showLibrary, setShowLibrary] = useState(false);
  const [showClaims, setShowClaims] = useState(false);
  const [showPublishModal, setShowPublishModal] = useState(false);
  const [toast, setToast] = useState<ToastMessage | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const generation = useRef(0);
  const dirtyRef = useRef(false);
  dirtyRef.current = isDirty;
  const appliedJob = useRef<string | null>(null);
  const activeBuild = useRef(false);
  const showToast = useCallback((type: ToastMessage["type"], message: string) => setToast({ id: String(Date.now()), type, message }), []);
  const resetSelection = () => { setSelectedNodeId(null); setSelectedEdgeId(null); setCollapsedSubtrees(new Set()); };
  const acceptTree = useCallback((data: StoredTree) => {
    setTree(data.tree); setGateReport(data.report); setIsDirty(false); setPast([]); setFuture([]);
    setSelectedNodeId(null); setSelectedEdgeId(null); setCollapsedSubtrees(new Set());
  }, []);
  const discard = () => !isDirty || window.confirm("Có thay đổi chưa lưu. Bỏ thay đổi để tiếp tục?");
  const editTree = (updated: ScenarioTree) => {
    if (!tree || isSaving || isBuilding) return;
    setPast(current => [...current.slice(-39), tree]); setFuture([]);
    setTree({ ...updated, status: "draft", approval: undefined }); setIsDirty(true); setGateReport(null);
  };
  const refreshVersions = async (pid: string, signal?: AbortSignal) => {
    const data = await studioRequest<ProjectStore>(`/store/projects/${encodeURIComponent(pid)}`, undefined, signal);
    if (!signal?.aborted) setVersions(data.tree_summaries || []);
  };
  useEffect(() => {
    const controller = new AbortController();
    const current = ++generation.current;
    setTree(null); setGateReport(null); setVersions([]); setPast([]); setFuture([]);
    setIsDirty(false); resetSelection(); setError(loadError || ""); setIsLoading(true);
    setIsBuilding(false); setBuildStatusText(""); appliedJob.current = null; activeBuild.current = false;
    if (!studioId) { setIsLoading(false); return () => controller.abort(); }
    void (async () => {
      try {
        const data = await studioRequest<ProjectStore>(`/store/projects/${studioId}`, undefined, controller.signal);
        if (current !== generation.current) return;
        setVersions(data.tree_summaries || []);
        if (data.trees[0]) {
          const stored = await studioRequest<StoredTree>(`/store/projects/${studioId}/trees/${data.trees[0]}`, undefined, controller.signal);
          if (current === generation.current) acceptTree(stored);
        }
      } catch (e) {
        if (!controller.signal.aborted && (e as { status?: number }).status !== 404) setError(e instanceof Error ? e.message : String(e));
      } finally { if (current === generation.current) setIsLoading(false); }
    })();
    return () => controller.abort();
  }, [studioId, reload, loadError, acceptTree]);

  // Resume persisted jobs and open newly completed results without discarding unsaved edits.
  useEffect(() => {
    if (!studioId || isLoading) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    const poll = async () => {
      let pollAgain = false;
      try {
        const { job } = await studioRequest<{ job: BuildJob | null }>(`/build/jobs/${studioId}`, undefined, controller.signal);
        if (controller.signal.aborted) return;
        const busy = job?.status === "queued" || job?.status === "running";
        if (busy) activeBuild.current = true;
        pollAgain = busy;
        setIsBuilding(busy);
        if (busy) setBuildStatusText("AI đang sinh cây từ tài liệu. Bạn có thể rời trang và quay lại.");
        else if (job?.status === "failed") setBuildStatusText(job.error || "Sinh cây thất bại. Vui lòng thử lại.");
        else setBuildStatusText("");
        if (job?.status === "succeeded" && job.result && appliedJob.current !== job.id) {
          appliedJob.current = job.id;
          await refreshVersions(studioId, controller.signal);
          if (controller.signal.aborted) return;
          if (activeBuild.current && !dirtyRef.current && job.result.tree.project_id === studioId) {
            acceptTree({ tree: job.result.tree, report: job.result.report });
          }
          activeBuild.current = false;
          setBuildStatusText(job.result.passed
            ? `Cây đã tạo xong và đạt cổng kiểm tra.${job.result.errors?.length ? " Một số lời thoại dùng mẫu chuẩn; dữ kiện và cấu trúc đã được kiểm tra." : ""} Mở kho cây để xem.`
            : "Cây đã sinh xong nhưng cần kiểm tra thêm. Mở kho cây để xem các mục cần sửa.");
        }
      } catch (e) {
        pollAgain = true;
        if (!controller.signal.aborted) setBuildStatusText(`Chưa kiểm tra được tác vụ: ${e instanceof Error ? e.message : String(e)}`);
      } finally { if (pollAgain && !controller.signal.aborted) timer = setTimeout(poll, 2500); }
    };
    void poll();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [studioId, isLoading, jobEpoch, acceptTree]);
  useEffect(() => {
    const leave = (event: BeforeUnloadEvent) => { if (dirtyRef.current) { event.preventDefault(); event.returnValue = ""; } };
    window.addEventListener("beforeunload", leave);
    return () => window.removeEventListener("beforeunload", leave);
  }, []);

  const selectNode = (id: string | null) => { setSelectedNodeId(id); setSelectedEdgeId(null); };
  const selectEdge = (id: string | null) => { setSelectedEdgeId(id); setSelectedNodeId(null); };
  function addNode(parentId?: string) {
    if (!tree) { setShowNewModal(true); return; }
    const id = nextId("N", tree.nodes);
    const source = parentId || selectedNodeId || tree.root;
    const node: ScenarioNode = { id, kind: "probe", title: "Bước hội thoại mới", utterance_template: "Anh/chị có thể chia sẻ thêm nhu cầu của mình được không ạ?", tone: { label: "trung_tinh", intensity: 2 }, allowed_claims: [], guardrails: [], is_terminal: true, review_status: "draft" };
    const edge: ScenarioEdge = { id: nextId("E", tree.edges), source, target: id, intent: "tim_hieu_them", condition: "Khách muốn tìm hiểu thêm", examples: ["Tôi muốn biết thêm thông tin.", "Em tư vấn rõ hơn giúp tôi nhé."], priority: 0 };
    editTree({ ...tree, nodes: [...tree.nodes.map(n => n.id === source ? { ...n, is_terminal: false } : n), node], edges: [...tree.edges, edge] });
    selectNode(id);
  }
  function updateNode(node: ScenarioNode) { if (tree) editTree({ ...tree, nodes: tree.nodes.map(n => n.id === node.id ? node : n) }); }
  function deleteNode(id: string) {
    if (!tree) return;
    if (tree.nodes.length === 1) { showToast("warn", "Cây cần giữ ít nhất một bước."); return; }
    if (!window.confirm("Xóa bước này và các nhánh nối với nó? Có thể hoàn tác.")) return;
    const nodes = tree.nodes.filter(n => n.id !== id);
    const root = tree.root === id ? nodes[0].id : tree.root;
    const positions = { ...tree.editor_positions }; delete positions[id];
    editTree({ ...tree, root, nodes: nodes.map(n => ({ ...n, kind: n.id === root ? "root" : n.kind === "root" ? "probe" : n.kind })), edges: tree.edges.filter(e => e.source !== id && e.target !== id), editor_positions: positions });
    resetSelection();
  }
  function duplicateNode(id: string) {
    if (!tree) return;
    const node = tree.nodes.find(n => n.id === id); if (!node) return;
    const newId = nextId("N", tree.nodes);
    editTree({ ...tree, nodes: [...tree.nodes, { ...node, id: newId, kind: node.kind === "root" ? "probe" : node.kind, title: `${node.title} (bản sao)`, review_status: "draft" }] }); selectNode(newId);
  }
  function setRoot(id: string) { if (tree) editTree({ ...tree, root: id, nodes: tree.nodes.map(n => ({ ...n, kind: n.id === id ? "root" : n.kind === "root" ? "probe" : n.kind })) }); }
  function addEdge(source: string, target: string) {
    if (!tree || source === target || tree.edges.some(e => e.source === source && e.target === target)) return;
    const edge: ScenarioEdge = { id: nextId("E", tree.edges), source, target, intent: "phan_hoi_moi", condition: "Khách muốn tiếp tục", examples: ["Tư vấn thêm giúp tôi.", "Tôi muốn tìm hiểu phần này."], priority: 0 };
    editTree({ ...tree, nodes: tree.nodes.map(n => n.id === source ? { ...n, is_terminal: false } : n), edges: [...tree.edges, edge] });
  }
  function updateEdge(edge: ScenarioEdge) { if (tree) editTree({ ...tree, edges: tree.edges.map(e => e.id === edge.id ? edge : e) }); }
  function deleteEdge(id: string) { if (tree) editTree({ ...tree, edges: tree.edges.filter(e => e.id !== id) }); setSelectedEdgeId(null); }
  function undo() {
    if (!tree || !past.length) return;
    setFuture(current => [tree, ...current]); setTree(past[past.length - 1]); setPast(past.slice(0, -1)); setGateReport(null); setIsDirty(true); resetSelection();
  }
  function redo() {
    if (!tree || !future.length) return;
    setPast(current => [...current, tree]); setTree(future[0]); setFuture(future.slice(1)); setGateReport(null); setIsDirty(true); resetSelection();
  }
  async function saveDraft(draft = tree) {
    if (!draft || isSaving || isBuilding) return;
    setIsSaving(true);
    try {
      const saved = await studioRequest<StoredTree>(`/store/projects/${draft.project_id}/trees`, { tree: draft });
      acceptTree(saved);
      await refreshVersions(draft.project_id).catch(() => showToast("warn", "Đã lưu; chưa làm mới được danh sách cây."));
      showToast("success", "Đã lưu phiên bản nháp mới trên máy chủ.");
    } catch (e) { showToast("error", e instanceof Error ? e.message : String(e)); throw e; }
    finally { setIsSaving(false); }
  }
  async function openVersion(version: string) {
    if (!discard()) return;
    setIsSaving(true);
    try { acceptTree(await studioRequest<StoredTree>(`/store/projects/${studioId}/trees/${version}`)); setShowLibrary(false); }
    catch (e) { showToast("error", e instanceof Error ? e.message : String(e)); }
    finally { setIsSaving(false); }
  }
  async function reevaluate() {
    if (!tree) return; setIsValidating(true);
    try { setGateReport(await studioRequest<GateReport>("/evaluate", { tree })); }
    catch (e) { showToast("error", e instanceof Error ? e.message : String(e)); }
    finally { setIsValidating(false); }
  }
  async function publish(approved_by: string, note: string) {
    if (!tree || isDirty || !tree.version) { showToast("warn", "Lưu nháp trước khi duyệt phiên bản này."); return; }
    setIsPublishing(true);
    try {
      await studioRequest(`/store/projects/${studioId}/trees/${tree.version}/approve`, { approved_by, note });
      acceptTree(await studioRequest<StoredTree>(`/store/projects/${studioId}/trees/${tree.version}`));
      setShowPublishModal(false); await refreshVersions(studioId); showToast("success", "Đã duyệt và công bố phiên bản kịch bản.");
    } catch (e) { showToast("error", e instanceof Error ? e.message : String(e)); }
    finally { setIsPublishing(false); }
  }
  async function startBuild(source: ProjectSource, title: string, claims: Claim[]) {
    await studioRequest<{ job: BuildJob }>("/build/jobs", { project_id: source.studio_id, title, claims, documents: source.documents, taxonomy: source.taxonomy });
    appliedJob.current = null; activeBuild.current = true; setIsDirty(false); setJobEpoch(n => n + 1); setIsBuilding(true); setBuildStatusText("AI đang sinh cây. Cây mới sẽ mở khi hoàn tất.");
  }
  function exportJson() {
    if (!tree) return;
    const url = URL.createObjectURL(new Blob([JSON.stringify(tree, null, 2)], { type: "application/json" }));
    const a = document.createElement("a"); a.href = url; a.download = `scenario-${tree.version || "draft"}.json`; a.click(); URL.revokeObjectURL(url);
  }
  async function importJson(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]; event.target.value = ""; if (!file || !studioId || !discard()) return;
    try {
      if (file.size > 5 * 1024 * 1024) throw new Error("File JSON tối đa 5 MB.");
      const imported = JSON.parse(await file.text()) as ScenarioTree;
      const report = await studioRequest<GateReport>("/evaluate", { tree: { ...imported, project_id: studioId } });
      if (imported.project_id !== studioId || imported.claims.some(c => c.project_id !== studioId)) throw new Error("Chỉ nhập cây và dữ kiện thuộc dự án đang chọn.");
      const ids = new Set(imported.nodes.map(n => n.id));
      if (!ids.has(imported.root) || ids.size !== imported.nodes.length || imported.edges.some(e => !ids.has(e.source) || !ids.has(e.target))) throw new Error("Bước mở đầu hoặc liên kết không hợp lệ.");
      setTree({ ...imported, status: "draft", approval: undefined }); setIsDirty(true); setGateReport(report); setPast([]); setFuture([]); resetSelection();
    } catch (e) { showToast("error", e instanceof Error ? e.message : String(e)); }
  }
  useEffect(() => {
    const keydown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") {
        e.preventDefault();
        if (isDirty && !isSaving && !isBuilding && !showNewModal && !showLibrary && !showPublishModal) void saveDraft().catch(() => {});
      }
      if (e.key === "Escape") resetSelection();
    };
    window.addEventListener("keydown", keydown); return () => window.removeEventListener("keydown", keydown);
  });

  return <div className="flex h-[calc(100dvh-60px)] min-h-0 w-full flex-col overflow-hidden bg-canvas">
    <input ref={fileInputRef} type="file" accept=".json" className="hidden" onChange={importJson} />
    <div inert={isSaving || isPublishing || isBuilding}>
      <TreeHeaderToolbar tree={tree} gateReport={gateReport} isDirty={isDirty} isSaving={isSaving} selectedProjectId={selectedProjectId} catalog={catalog}
        onSelectProject={pid => { if (discard()) { setSelectedProjectId(pid); router.replace(`/lead/kich-ban/xuong?project=${encodeURIComponent(pid)}`, { scroll: false }); } }} onSaveDraft={() => { void saveDraft().catch(() => {}); }} onAddNode={() => addNode()}
        onOpenGateReport={() => setShowGateModal(true)} onOpenTestRun={() => setShowTestRunModal(true)}
        onOpenPublish={() => { if (isDirty) showToast("warn", "Lưu nháp trước khi duyệt và công bố."); else setShowPublishModal(true); }}
        onOpenDocModal={() => setShowClaims(true)} onExportJson={exportJson} onImportJson={() => fileInputRef.current?.click()}
        onCreateNew={() => { if (discard()) setShowNewModal(true); }} onOpenLibrary={() => setShowLibrary(true)}
        onRename={title => { if (tree) editTree({ ...tree, title }); }}
        onFocusIssueNode={nodeId => selectNode(nodeId)} />
      <div className="flex flex-wrap items-center gap-2 border-b border-line bg-paper px-5 py-2 text-xs">
        <button className={BTN_SECONDARY} disabled={!past.length} onClick={undo}>Hoàn tác</button>
        <button className={BTN_SECONDARY} disabled={!future.length} onClick={redo}>Làm lại</button>
        <span className="text-muted">Kéo tay nắm để di chuyển bước · Bấm lời thoại để đọc đầy đủ · Cuộn để zoom</span>
      </div>
    </div>
    {isSaving && <p role="status" className="px-5 py-2 text-sm text-blue">Đang lưu hoặc nạp phiên bản…</p>}
    {error && <div role="alert" className="flex items-center gap-3 bg-flag-soft px-5 py-2 text-sm text-flag">{error}<button onClick={() => setReload(n => n + 1)}>Thử lại</button></div>}
    {buildStatusText && !isBuilding && <p role="status" className="bg-blue-soft px-5 py-2 text-sm text-blue">{buildStatusText} <button className="ml-2 underline" onClick={() => setShowLibrary(true)}>Mở kho cây</button></p>}
    <main inert={isSaving || isPublishing} aria-busy={isBuilding} className="relative min-h-0 flex-1 overflow-hidden">
      <div inert={isBuilding} className={`relative h-full ${isBuilding ? "pointer-events-none select-none opacity-40 blur-[2px]" : ""}`}>
      {isLoading ? <div role="status" className="flex h-full items-center justify-center text-muted">Đang nạp kịch bản…</div> : <TreeCanvas
        key={`${tree?.id}-${tree?.version}`} tree={tree} gateReport={gateReport} selectedNodeId={selectedNodeId} selectedEdgeId={selectedEdgeId} collapsedSubtrees={collapsedSubtrees}
        onSelectNode={selectNode} onSelectEdge={selectEdge} onToggleCollapse={id => setCollapsedSubtrees(current => { const next = new Set(current); if (next.has(id)) next.delete(id); else next.add(id); return next; })}
        onCollapseAll={() => { if (!tree) return; const parentNodeIds = new Set(tree.edges.map(e => e.source)); setCollapsedSubtrees(parentNodeIds); }}
        onExpandAll={() => setCollapsedSubtrees(new Set())}
        onAddNode={() => addNode()} onAddBranch={addNode} onOpenDocModal={() => setShowNewModal(true)}
        onMoveNode={(id, pos) => { if (tree) editTree({ ...tree, editor_positions: { ...tree.editor_positions, [id]: pos } }); }} onAutoLayout={() => { if (tree) editTree({ ...tree, editor_positions: {} }); }} />}
      <NodeInspectorDrawer key={selectedNodeId} node={tree?.nodes.find(n => n.id === selectedNodeId) || null} isOpen={!!selectedNodeId} claims={tree?.claims || []} allNodes={tree?.nodes || []} edges={tree?.edges || []} isRoot={tree?.root === selectedNodeId}
        onClose={() => selectNode(null)} onUpdateNode={updateNode} onDeleteNode={deleteNode} onDuplicateNode={duplicateNode} onSetRoot={setRoot} onAddEdge={addEdge} onUpdateEdge={updateEdge} onDeleteEdge={deleteEdge} onJumpToNode={selectNode} />
      <EdgeInspectorDrawer edge={tree?.edges.find(e => e.id === selectedEdgeId) || null} isOpen={!!selectedEdgeId} allNodes={tree?.nodes || []} edges={tree?.edges || []} onClose={() => selectEdge(null)} onUpdateEdge={updateEdge} onDeleteEdge={deleteEdge} onJumpToNode={selectNode} />
      </div>
      {isBuilding && <div className="absolute inset-0 z-40 flex items-center justify-center bg-canvas/60 p-6 backdrop-blur-sm">
        <div role="status" aria-live="polite" className="w-full max-w-sm rounded-2xl border border-line bg-paper p-7 text-center shadow-card">
          <Loader2 aria-hidden="true" className="mx-auto mb-4 h-9 w-9 text-blue motion-safe:animate-spin" />
          <p className="font-semibold text-ink">AI đang tạo cây kịch bản</p>
          <p className="mt-2 text-sm text-muted">Đang sinh cây và kiểm tra nội dung. Quá trình này có thể mất vài phút.</p>
          <p className="mt-3 text-xs text-muted">Bạn có thể rời trang và quay lại.</p>
        </div>
      </div>}
    </main>
    <GateReportModal isOpen={showGateModal} gateReport={gateReport} isValidating={isValidating} tree={tree} onClose={() => setShowGateModal(false)} onReevaluate={reevaluate} onJumpToNode={selectNode} onOpenPublish={() => { setShowGateModal(false); if (isDirty) showToast("warn", "Lưu nháp trước khi duyệt."); else setShowPublishModal(true); }} />
    {showTestRunModal && tree && <TestRunModal isOpen tree={tree} onClose={() => setShowTestRunModal(false)} />}
    <PublishApprovalModal isOpen={showPublishModal} version={tree?.version || ""} gatePassed={gateReport?.passed || false} isPublishing={isPublishing} onClose={() => setShowPublishModal(false)} onPublish={publish} />
    {showNewModal && <NewScenarioModal catalog={catalog} projectId={selectedProjectId} initial={initial.project === selectedProjectId ? initial : {}} onClose={() => setShowNewModal(false)} onCreate={saveDraft} onBuild={startBuild} />}
    {showLibrary && <Dialog title={`Kho cây kịch bản · ${project?.name || "Dự án"}`} wide onClose={() => setShowLibrary(false)}><div className="space-y-3 p-5">
      <p className="text-sm text-muted">Tất cả cây và phiên bản đã lưu của dự án. Mở một bản để xem hoặc chỉnh sửa thành phiên bản mới.</p>
      <button className={BTN_SECONDARY} onClick={() => { void refreshVersions(studioId).catch(e => showToast("error", e.message)); }}>Làm mới danh sách</button>
      {!versions.length && <p className="text-sm text-muted">Dự án chưa có cây đã lưu.</p>}
      <ul className="max-h-[60dvh] space-y-2 overflow-auto">{versions.map(v => <li key={v.version} className="flex items-center justify-between gap-3 rounded-xl border border-line p-3">
        <div className="min-w-0"><p className="break-words text-sm font-semibold">{v.title}</p><p className="text-xs text-muted">{v.version} · {v.nodes} bước · {v.edges} nhánh · {v.status === "approved" ? "Đã duyệt" : "Bản nháp"}{tree?.version === v.version ? " · Đang xem" : ""}</p></div>
        <button disabled={isSaving} className={BTN_SECONDARY} onClick={() => { void openVersion(v.version); }}>Mở cây</button>
      </li>)}</ul>
    </div></Dialog>}
    {showClaims && <Dialog title="Dữ kiện của cây đang xem" wide onClose={() => setShowClaims(false)}><div className="max-h-[65dvh] space-y-3 overflow-auto p-5">
      {!tree?.claims.length && <p className="text-sm text-muted">Cây chưa có dữ kiện. Tạo cây bằng AI từ tài liệu để trích dữ kiện có dẫn nguồn.</p>}
      {tree?.claims.map(c => <article key={c.id} className="rounded-lg border border-line p-3 text-sm"><b>{c.id} · {c.text}</b><p className="mt-1 text-muted">“{c.source_span}” — {c.source_doc}</p></article>)}
    </div></Dialog>}
    <ToastNotification toast={toast} onDismiss={() => setToast(null)} />
  </div>;
}
