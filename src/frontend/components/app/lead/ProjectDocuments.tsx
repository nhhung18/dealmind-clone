"use client";

import { reportQuotaError } from "@/lib/quota";
import { PageNotifications } from "../NotificationBell";
import Link from "next/link";
import { useEffect, useState } from "react";
import type { AdminDocument, DocKind, ProductType } from "@/lib/admin";
import { PRODUCT_TYPE_LABEL, docKindLabel, docKindOptions } from "@/lib/admin";
import FileViewer from "../FileViewer";
import { Dialog } from "../admin/form";
import DocText from "../trainee/DocText";

export type DocumentCatalog = { projects: { id: string; name: string; studio_id?: string }[]; documents: AdminDocument[] };
type Insights = { suggested_kind: DocKind; confidence: "high" | "medium" | "low"; signals: string[]; product?: ProductType;
  relevance: { status: "related" | "check" | "unrelated"; reasons: string[] } };
/** Loại sản phẩm của dự án: lead chọn, hoặc tự nhận từ tên dự án + tài liệu (backend: admin.project_products). */
type ProductInfo = { type: ProductType; source: "lead" | "auto"; signals: string[] };
type Review = { product?: ProductInfo; coverage: { required: DocKind[]; missing_required: DocKind[]; missing_recommended: DocKind[];
  expired_only: DocKind[]; upcoming_only: DocKind[];
  unconfirmed?: Record<string, string[]>; possibly_mislabeled?: Record<string, string[]> };
  documents: { id: string; insights: (Insights & { kind_mismatch: boolean }) | null }[] };
const today = () => new Date().toLocaleDateString("en-CA");
const CONFIDENCE = { high: "độ tin cậy cao", medium: "độ tin cậy vừa", low: "độ tin cậy thấp" };

export async function documentRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api/project-documents${path}`, init);
  const body = await res.json().catch(() => null);
  reportQuotaError(res.status, body?.detail);
  if (!res.ok) throw new Error(typeof body?.detail === "string" ? body.detail : "Chưa xử lý được yêu cầu. Kiểm tra các ô bắt buộc.");
  return body as T;
}

export default function ProjectDocuments({
  initial,
  loadError,
  fixedProjectId,
  embedded = false,
}: {
  initial: DocumentCatalog | null;
  loadError?: string;
  /** Khoá cố định về 1 dự án — dùng khi nhúng trong tab "Tài liệu" của trang chi tiết dự án. */
  fixedProjectId?: string;
  /** Ẩn tiêu đề/khung trang riêng — trang cha đã có PageShell của nó. */
  embedded?: boolean;
}) {
  const [catalog, setCatalog] = useState(initial);
  const [projectId, setProjectId] = useState(fixedProjectId || initial?.projects[0]?.id || "");
  const [title, setTitle] = useState("");
  const [version, setVersion] = useState("v1");
  const [kind, setKind] = useState("other");
  const [from, setFrom] = useState(today);
  const [to, setTo] = useState("2099-12-31");
  const [on, setOn] = useState(today);
  const [content, setContent] = useState("");
  const [uploadId, setUploadId] = useState<string | null>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(loadError ?? "");
  const [notice, setNotice] = useState("");
  const [preview, setPreview] = useState<{ title: string; content: string } | null>(null);
  const [viewing, setViewing] = useState<AdminDocument | null>(null);
  const [insights, setInsights] = useState<Insights | null>(null);
  const [reviewResult, setReviewResult] = useState<{ key: string; data: Review } | null>(null);
  const [reviewError, setReviewError] = useState<{ key: string; message: string } | null>(null);
  const [reviewRetry, setReviewRetry] = useState(0);
  const [productBusy, setProductBusy] = useState(false);
  async function refresh() {
    try {
      const next = await documentRequest<DocumentCatalog>("");
      setCatalog(next);
      setProjectId(current => current || next.projects[0]?.id || "");
    }
    catch (e) { setError(e instanceof Error ? e.message : "Không tải được danh sách"); }
  }
  useEffect(() => {
    // Keep observing after navigation/reload; processing status is stored in the backend.
    const timer = setInterval(() => { void refresh(); }, 5000);
    return () => clearInterval(timer);
  }, []);
  const docs = catalog?.documents.filter(d => d.project_id === projectId) ?? [];
  const ready = docs.filter(d => d.index_status === "ready" && d.chunk_count > 0 && d.effective_from <= on && d.effective_to >= on);
  const selectedReady = selected.filter(id => ready.some(d => d.id === id));
  // Chỉ đọc lại các chunk khi tài liệu hoặc ngày dùng đổi, không theo mỗi lần poll.
  const reviewKey = JSON.stringify([projectId, on, docs.map(d => [d.id, d.index_status, d.chunk_count, d.kind, d.effective_from, d.effective_to, d.title])]);
  const review = reviewResult?.key === reviewKey ? reviewResult.data : null;
  useEffect(() => {
    if (!projectId || !on) return;
    let live = true;
    setReviewError(null);
    documentRequest<Review>(`/review/${encodeURIComponent(projectId)}?on=${encodeURIComponent(on)}`)
      .then(data => { if (live) setReviewResult({ key: reviewKey, data }); })
      .catch(e => { if (live) setReviewError({ key: reviewKey, message: e instanceof Error ? e.message : "Không soát được tài liệu" }); });
    return () => { live = false; };
  }, [projectId, on, reviewKey, reviewRetry]);
  const reviewed = new Map((review?.documents ?? []).map(d => [d.id, d.insights]));
  const titles = (ids: string[]) => ids.map(id => `«${docs.find(d => d.id === id)?.title ?? id}»`).join(", ");
  // Tên loại tài liệu theo loại sản phẩm của dự án (bảng hàng căn hộ, bảng giá xe…); file đang nạp thì theo gợi ý của file
  const product = review?.product?.type ?? null;
  const kindLabel = (kind: string) => docKindLabel(kind, product);
  const kindList = (kinds: string[]) => kinds.map(kindLabel).join(", ");
  const uploadProduct = insights?.product ?? product;
  async function changeProduct(value: string) {
    setProductBusy(true); setError(""); setNotice("");
    try {
      const next = await documentRequest<ProductInfo>(`/product/${encodeURIComponent(projectId)}`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ product_type: value || null }) });
      setNotice(`Đã lưu loại sản phẩm: ${PRODUCT_TYPE_LABEL[next.type]}${next.source === "auto" ? " (tự nhận)" : ""}. Loại tài liệu bắt buộc và cách soát cập nhật theo.`);
      setReviewResult(null); setReviewRetry(n => n + 1);
    } catch (e) { setError(e instanceof Error ? e.message : "Chưa lưu được loại sản phẩm"); }
    finally { setProductBusy(false); }
  }
  async function readFile(file: File | undefined) {
    if (!file) return;
    setBusy(true); setError(""); setNotice(""); setContent(""); setUploadId(null); setInsights(null);
    try {
      if (file.size > 10 * 1024 * 1024) throw new Error("File vượt 10 MB");
      const form = new FormData(); form.append("file", file);
      const result = await documentRequest<{ content: string; upload_id: string; insights?: Insights }>(
        `/preview?project_id=${encodeURIComponent(projectId)}`, { method: "POST", body: form });
      setContent(result.content); setUploadId(result.upload_id); setTitle(file.name.replace(/\.[^.]+$/, ""));
      setInsights(result.insights ?? null);
      setKind(result.insights && result.insights.confidence !== "low" ? result.insights.suggested_kind : "other");
    } catch (e) { setError(e instanceof Error ? e.message : "Không đọc được file"); }
    finally { setBusy(false); }
  }
  async function save(event: React.FormEvent) {
    event.preventDefault(); setBusy(true); setError(""); setNotice("");
    try {
      await documentRequest("", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({
        project_id: projectId, title, version, kind, effective_from: from, effective_to: to, content,
        ...(uploadId ? { upload_id: uploadId } : {}),
      }) });
      setContent(""); setUploadId(null); setTitle(""); setInsights(null); setNotice("Đã lưu tài liệu, đang xử lý nền. Bạn có thể chuyển trang và quay lại.");
      await refresh();
    } catch (e) { setError(e instanceof Error ? e.message : "Chưa lưu được tài liệu"); }
    finally { setBusy(false); }
  }
  const field = "mt-1 w-full rounded-lg border border-line bg-paper px-3 py-2 text-sm text-ink";
  return <div className={embedded ? "" : "mx-auto max-w-[1600px] px-5 py-6 sm:px-7"}>
    {!embedded && (
      <>
        <div className="flex items-center justify-between gap-4">
          <h1 className="min-w-0 font-display text-2xl font-extrabold">Tài liệu dự án</h1>
          <PageNotifications />
        </div>
        <p className="mb-5 mt-2 text-sm text-ink2">Tải tài liệu, kiểm tra nội dung rồi lưu. Tài liệu sẵn sàng dùng chung cho sinh cây và kiểm chứng lời sale.</p>
      </>
    )}
    {error && <p role="alert" className="mb-4 rounded-lg border border-flag-edge p-3 text-sm text-flag">{error}</p>}
    {notice && <p role="status" className="mb-4 rounded-lg bg-blue-soft p-3 text-sm text-blue">{notice}</p>}
    {!fixedProjectId && (
      <label className="block max-w-md text-sm font-semibold">Dự án
        <select className={field} value={projectId} disabled={busy} onChange={e => { setProjectId(e.target.value); setSelected([]); setPreview(null); setInsights(null); setContent(""); setUploadId(null); setTitle(""); setKind("other"); }}>
          {!catalog?.projects.length && <option value="">Chưa có dự án — thêm tại quản trị dự án</option>}
          {catalog?.projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
        </select>
      </label>
    )}
    <div className="mt-5 grid gap-5 lg:grid-cols-2">
      <form onSubmit={save} className="card space-y-4 p-5">
        <h2 className="font-bold">Nạp tài liệu</h2>
        <label className="block text-sm">File PDF có chữ, TXT hoặc Markdown · tối đa 10 MB
          <input type="file" accept=".pdf,.txt,.md,.markdown" disabled={busy || !projectId} className={field}
            onChange={e => void readFile(e.target.files?.[0])} />
        </label>
        {insights && <div className="space-y-2 text-sm">
          {insights.confidence !== "low"
            ? <p role="status" className="rounded-lg bg-blue-soft p-3 text-blue">
                Hệ thống nhận ra đây là <b>{docKindLabel(insights.suggested_kind, uploadProduct)}</b> ({CONFIDENCE[insights.confidence]})
                {insights.signals.length > 0 && <> — dựa trên {insights.signals.map(s => `«${s}»`).join(", ")}</>}.
                Bạn có thể đổi loại trước khi lưu. Gợi ý dựa trên file vừa tải lên.</p>
            : <p role="status" className="rounded-lg bg-mist p-3 text-ink2">Chưa nhận ra loại tài liệu — hãy chọn loại phù hợp.</p>}
          {insights.relevance.status !== "related" && <div role="alert" className={insights.relevance.status === "unrelated"
            ? "rounded-lg border border-flag-edge bg-flag-soft p-3 text-flag" : "rounded-lg border border-warn-edge bg-warn-soft p-3 text-warn"}>
            <p className="font-semibold">{insights.relevance.status === "unrelated" ? "Tài liệu có vẻ không liên quan đến dự án" : "Nên kiểm tra lại tài liệu này"}</p>
            <ul className="mt-1 list-disc pl-5">{insights.relevance.reasons.map(reason => <li key={reason}>{reason}</li>)}</ul>
          </div>}
        </div>}
        <label className="block text-sm">Tên tài liệu<input className={field} required maxLength={200} value={title} disabled={busy} onChange={e => { setTitle(e.target.value); setInsights(null); }} /></label>
        <div className="grid grid-cols-2 gap-3">
          <label className="text-sm">Phiên bản<input className={field} required maxLength={200} value={version} disabled={busy} onChange={e => setVersion(e.target.value)} /></label>
          <label className="text-sm">Loại tài liệu<select className={field} value={kind} disabled={busy} onChange={e => setKind(e.target.value)}>
            {docKindOptions(uploadProduct).map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
          </select></label>
          <label className="text-sm">Hiệu lực từ<input type="date" className={field} required value={from} disabled={busy} onChange={e => setFrom(e.target.value)} /></label>
          <label className="text-sm">Hiệu lực đến<input type="date" className={field} required min={from} value={to} disabled={busy} onChange={e => setTo(e.target.value)} /></label>
        </div>
        <label className="block text-sm">Nội dung trích xuất · kiểm tra và sửa trước khi lưu
          <textarea className={`${field} min-h-64`} required maxLength={200000} value={content} disabled={busy} onChange={e => { setContent(e.target.value); setInsights(null); }} />
        </label>
        <p className="text-xs text-muted">PDF scan cần OCR trước. Với chính sách thay thế, đặt ngày hiệu lực rõ ràng để tránh hai phiên bản mâu thuẫn cùng có hiệu lực.</p>
        <button className="btn btn-primary disabled:opacity-50" disabled={busy || !projectId || !content.trim()}>{busy ? "Đang xử lý…" : "Lưu và xử lý tài liệu"}</button>
      </form>
      <section className="card p-5">
        <div className="flex items-center justify-between"><h2 className="font-bold">Tài liệu đã lưu</h2><button className="btn btn-secondary" onClick={() => { void refresh(); setReviewResult(null); setReviewRetry(n => n + 1); }}>Làm mới</button></div>
        <label className="mt-4 block text-sm">Ngày dùng tài liệu<input type="date" className={field} value={on} onChange={e => setOn(e.target.value)} /></label>
        {review?.product && <div className="mt-3">
          <label className="block text-sm">Loại sản phẩm của dự án
            <select className={field} value={review.product.source === "lead" ? review.product.type : ""} disabled={productBusy || busy}
              onChange={e => void changeProduct(e.target.value)}>
              <option value="">{review.product.source === "auto" ? `Tự nhận: ${PRODUCT_TYPE_LABEL[review.product.type]}` : "Tự nhận từ tài liệu"}</option>
              {(Object.keys(PRODUCT_TYPE_LABEL) as ProductType[]).map(p => <option key={p} value={p}>{PRODUCT_TYPE_LABEL[p]}</option>)}
            </select>
          </label>
          <p className="mt-1 text-xs text-muted">{review.product.source === "lead"
            ? "Trưởng nhóm đã chọn loại sản phẩm. Chọn «Tự nhận» để hệ thống nhận lại theo tài liệu."
            : review.product.signals.length
              ? `Nhận theo tên dự án và tài liệu: ${review.product.signals.map(s => `«${s}»`).join(", ")}. Nếu sai, chọn đúng loại sản phẩm.`
              : "Chưa đủ nội dung để nhận loại sản phẩm — chọn nếu dự án bán bất động sản hoặc xe."}
            {" "}Loại sản phẩm quyết định tài liệu bắt buộc và cách nhận loại tài liệu.</p>
        </div>}
        {reviewError?.key === reviewKey && <p role="alert" className="mt-3 text-sm text-warn">Chưa soát được tài liệu: {reviewError.message}. Bấm Làm mới để thử lại.</p>}
        {review && (review.coverage.missing_required.length > 0
          ? <div role="alert" className="mt-3 rounded-lg border border-warn-edge bg-warn-soft p-3 text-sm text-warn">
              <p className="font-semibold">Dự án còn thiếu tài liệu bắt buộc: {kindList(review.coverage.missing_required)}</p>
              <p className="mt-1">Thiếu các tài liệu này thì lời sale về nội dung tương ứng không được kiểm chứng và kịch bản có thể thiếu thông tin.</p>
            </div>
          : <p role="status" className="mt-3 rounded-lg border border-ok-edge bg-ok-soft p-3 text-sm text-ok">Đủ loại tài liệu bắt buộc: {kindList(review.coverage.required)}.</p>)}
        {review && review.coverage.expired_only.length > 0 && <p className="mt-2 text-xs text-warn">Chỉ còn bản hết hiệu lực tại ngày đã chọn: {kindList(review.coverage.expired_only)}.</p>}
        {review && review.coverage.upcoming_only.length > 0 && <p className="mt-2 text-xs text-warn">Chưa tới ngày hiệu lực: {kindList(review.coverage.upcoming_only)}.</p>}
        {review && Object.entries(review.coverage.unconfirmed ?? {}).map(([kind, ids]) =>
          <p key={`unconfirmed-${kind}`} className="mt-2 text-xs text-warn">Chưa tính «{kindLabel(kind)}»: {titles(ids)} đang gán loại này nhưng nội dung đáng ngờ — xem cảnh báo bên dưới.</p>)}
        {review && Object.entries(review.coverage.possibly_mislabeled ?? {}).map(([kind, ids]) =>
          <p key={`mislabeled-${kind}`} className="mt-2 text-xs text-warn">Có thể đã có «{kindLabel(kind)}» trong {titles(ids)} nhưng đang gán loại khác — nhờ quản trị công ty sửa loại.</p>)}
        {review && review.coverage.missing_recommended.length > 0 && <p className="mt-2 text-xs text-muted">Nên bổ sung: {kindList(review.coverage.missing_recommended)}.</p>}
        {review && docs.some(d => d.index_status === "processing") && <p role="status" className="mt-2 text-xs text-muted">Một số tài liệu đang xử lý, kết quả soát sẽ cập nhật khi hoàn tất. Tài liệu đang xử lý chưa dùng để kiểm chứng.</p>}
        <p className="my-3 text-xs text-muted">Chọn tài liệu đã xử lý và còn hiệu lực để đưa sang xưởng.</p>
        {!docs.length && <p className="py-6 text-sm text-muted">Dự án chưa có tài liệu.</p>}
        <div className="space-y-3">{docs.map(doc => {
          const usable = ready.some(d => d.id === doc.id);
          const found = reviewed.get(doc.id);
          return <div key={doc.id} className="rounded-lg border border-line p-3 text-sm">
            <label className="flex items-start gap-2"><input type="checkbox" disabled={!usable} checked={selectedReady.includes(doc.id)}
              onChange={e => setSelected(e.target.checked ? [...selectedReady, doc.id] : selectedReady.filter(id => id !== doc.id))} />
              <span className="font-semibold">{doc.title} · {doc.version}</span>
            </label>
            <p className="mt-1 text-xs text-ink2">{kindLabel(doc.kind)} · {doc.effective_from} → {doc.effective_to} · {doc.index_status === "processing" ? "Đang xử lý…" : doc.index_status === "error" ? "Lỗi xử lý" : `${doc.chunk_count} đoạn · Sẵn sàng`}{!usable && doc.index_status === "ready" ? " · Không hiệu lực tại ngày đã chọn" : ""}</p>
            {doc.index_error && <p className="mt-1 text-xs text-flag">{doc.index_error}</p>}
            {found?.kind_mismatch && <p className="mt-1 text-xs text-warn">Nội dung giống «{kindLabel(found.suggested_kind)}» hơn loại đã chọn «{kindLabel(doc.kind)}» — nhờ quản trị công ty sửa loại nếu chọn nhầm.</p>}
            {found && found.relevance.status !== "related" && <p className={`mt-1 text-xs ${found.relevance.status === "unrelated" ? "text-flag" : "text-warn"}`}>{found.relevance.status === "unrelated" ? "Có vẻ không liên quan đến dự án. " : ""}{found.relevance.reasons.join(" ")}</p>}
            <div className="mt-2 flex gap-3">
              <button className="text-blue" onClick={async () => {
                try { setPreview({ title: `${doc.title} · ${doc.version}`, content: (await documentRequest<{ content: string }>(`/${doc.project_id}/${doc.id}`)).content }); }
                catch (e) { setError(e instanceof Error ? e.message : "Không đọc được tài liệu"); }
              }}>Xem nội dung</button>
              {doc.has_original && <button className="text-blue" onClick={() => setViewing(doc)}>Xem file gốc</button>}
              {doc.index_status === "error" && <button className="text-blue" onClick={async () => {
                try { await documentRequest(`/${doc.project_id}/${doc.id}/retry`, { method: "POST" }); await refresh(); }
                catch (e) { setError(e instanceof Error ? e.message : "Không thử lại được"); }
              }}>Thử lại xử lý</button>}
            </div>
          </div>;
        })}</div>
        {selectedReady.length > 0 && <Link className="btn btn-primary mt-4" href={`/lead/kich-ban/xuong?project=${encodeURIComponent(projectId)}&documents=${selectedReady.join(",")}&on=${on}`}>Sinh cây từ {selectedReady.length} tài liệu đã chọn</Link>}
        {preview && <Dialog title={`Nội dung đã lưu · ${preview.title}`} onClose={() => setPreview(null)} full>
          <div className="relative min-h-0 flex-1 bg-mist"><div className="absolute inset-0 overflow-y-auto px-4 py-6 sm:px-6">
            <article className="mx-auto max-w-[78ch] rounded-xl border border-line bg-paper px-6 py-7 shadow-sm sm:px-10 sm:py-9">
              <p className="mb-5 rounded-lg bg-mist px-3 py-2 text-[16px] text-muted">Văn bản đã trích xuất và lập chỉ mục — nguồn hệ thống dùng để fact-check và dựng kịch bản.</p>
              {preview.content.trim() ? <DocText text={preview.content} /> : <p className="text-[16px] text-muted">Tài liệu chưa có nội dung.</p>}
            </article>
          </div></div>
        </Dialog>}
        {viewing && <FileViewer src={`/api/project-documents/${viewing.project_id}/${viewing.id}/original`} title={`${viewing.title} · ${viewing.version}`} onClose={() => setViewing(null)} />}
      </section>
    </div>
  </div>;
}
