import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import vm from "node:vm";
import ts from "typescript";

const options = { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX };

test("upload proxy preserves multipart, keeps bearer server-side and checks role/origin/path", async () => {
  const source = readFileSync(new URL("../app/api/project-documents/[[...path]]/route.ts", import.meta.url), "utf8");
  let session = { role: "lead", token: "server-secret" };
  const calls = [];
  // Helper chuyển tiếp thật, chỉ thay fetch/backendUrl — route dùng chung nó với proxy admin.
  const helperSource = readFileSync(new URL("../lib/document-proxy.server.ts", import.meta.url), "utf8");
  const proxyHelper = { exports: {} };
  vm.runInNewContext(ts.transpileModule(helperSource, { compilerOptions: options }).outputText, {
    module: proxyHelper, exports: proxyHelper.exports, Response, Headers, URL, Uint8Array, AbortSignal,
    require(name) {
      if (name.includes("backend.server")) return { backendUrl: () => "http://backend", forwardedFor: () => ({}) };
      throw new Error(name);
    },
    fetch: async (url, init) => { calls.push({ url, ...init }); return Response.json({ index_status: "processing" }, { status: 202 }); },
  });
  const module = { exports: {} };
  vm.runInNewContext(ts.transpileModule(source, { compilerOptions: options }).outputText, {
    module, exports: module.exports, Response, Headers, URL, Uint8Array, AbortSignal,
    require(name) {
      if (name.includes("session.server")) return { getSession: async () => session };
      if (name.includes("document-proxy.server")) return proxyHelper.exports;
      throw new Error(name);
    },
  });
  async function call(path, method = "GET", body, headers = {}) {
    const req = new Request(`http://localhost:3000/api/project-documents/${path}`, { method, body,
      headers: { origin: "http://localhost:3000", ...headers } });
    return module.exports[method](req, { params: Promise.resolve({ path: path.split("?")[0].split("/").filter(Boolean) }) });
  }
  const form = new FormData(); form.append("file", new Blob(["policy"]), "policy.md");
  const response = await call("preview?project_id=P1", "POST", form);
  assert.equal(response.status, 202);
  assert.equal(calls[0].headers.get("Authorization"), "Bearer server-secret");
  assert.match(calls[0].headers.get("content-type"), /multipart\/form-data; boundary=/);
  assert.match(new TextDecoder().decode(calls[0].body), /policy.md/);
  assert.ok(!(await response.text()).includes("server-secret"));
  assert.equal(calls[0].url, "http://backend/api/v1/lead/documents/preview?project_id=P1");
  assert.equal((await call("review/P1?on=2026-06-01")).status, 202);
  assert.equal(calls[1].url, "http://backend/api/v1/lead/documents/review/P1?on=2026-06-01");
  assert.equal((await call("product/P1", "POST", JSON.stringify({ product_type: null }), { "content-type": "application/json" })).status, 202);
  assert.equal(calls[2].url, "http://backend/api/v1/lead/documents/product/P1");
  assert.equal(new TextDecoder().decode(calls[2].body), JSON.stringify({ product_type: null }));
  assert.equal((await call("product/P1", "POST", "x", { origin: "http://other" })).status, 403);
  assert.equal((await call("review/P1", "POST", "x")).status, 404);
  assert.equal((await call("preview", "POST", "x", { origin: "http://other" })).status, 403);
  assert.equal((await call("../auth/me")).status, 404);
  session = { role: "trainee" };
  assert.equal((await call("")).status, 403);
  session = null;
  assert.equal((await call("")).status, 401);
  assert.equal(calls.length, 3);
});

for (const embedded of [false, true]) test(`reviewed text saves with metadata and ready documents open studio (${embedded ? "embedded" : "standalone"})`, async () => {
  const source = readFileSync(new URL("../components/app/lead/ProjectDocuments.tsx", import.meta.url), "utf8");
  const hooks = [], timers = [], calls = [], effects = [];
  let cursor = 0, tree;
  const react = {
    useState(initial) {
      const i = cursor++; hooks[i] ??= { value: typeof initial === "function" ? initial() : initial };
      return [hooks[i].value, value => { hooks[i].value = typeof value === "function" ? value(hooks[i].value) : value; }];
    },
    useEffect(fn, deps) {
      const i = cursor++, previous = hooks[i];
      if (!previous || deps.some((value, j) => value !== previous.deps[j])) {
        previous?.cleanup?.();
        hooks[i] = { deps };
        effects.push(() => { hooks[i].cleanup = fn(); });
      }
    },
  };
  const jsx = (type, props) => ({ type, props });
  const catalog = { projects: [{ id: "P1", name: "Real project" }], documents: [
    { id: "ready", title: "Policy", version: "v1", project_id: "P1", kind: "legal", index_status: "ready", chunk_count: 1, effective_from: "2020-01-01", effective_to: "2099-12-31", has_original: true },
    { id: "processing", title: "Pending", version: "v1", project_id: "P1", index_status: "processing", chunk_count: 0, effective_from: "2020-01-01", effective_to: "2099-12-31" },
    { id: "expired", title: "Old", version: "v1", project_id: "P1", index_status: "ready", chunk_count: 1, effective_from: "2020-01-01", effective_to: "2020-12-31" },
  ] };
  const labels = { other: "Khác", legal: "Tiến độ pháp lý", sales_policy: "Chính sách bán hàng", price_list: "Bảng hàng", loan_policy: "Chính sách vay", process: "Quy trình" };
  let previewInsights = { suggested_kind: "sales_policy", confidence: "high", signals: ["chiết khấu"], relevance: { status: "check", reasons: ["Nhắc dự án khác P2"] } };
  const vehicleLabels = { price_list: "Bảng giá xe", specs: "Thông số kỹ thuật" };
  const docKindLabel = (kind, product) => (product === "vehicle" && vehicleLabels[kind]) || labels[kind] || kind;
  const productLabels = { real_estate: "Bất động sản", vehicle: "Ô tô – xe máy", general: "Sản phẩm khác" };
  let productFail = false;
  let reviewResponse = { product: { type: "real_estate", source: "auto", signals: ["căn hộ"] }, coverage: { required: ["price_list", "sales_policy", "legal"], missing_required: ["price_list", "sales_policy", "legal"], missing_recommended: ["loan_policy"], expired_only: ["legal"], upcoming_only: ["price_list"], unconfirmed: { legal: ["ready"] }, possibly_mislabeled: { sales_policy: ["ready"] } },
    documents: [{ id: "ready", insights: { ...previewInsights, kind_mismatch: true } }] };
  let failReview = false, holdReview = false;
  const heldReviews = [];
  const module = { exports: {} };
  vm.runInNewContext(ts.transpileModule(source, { compilerOptions: options }).outputText, {
    module, exports: module.exports, FormData, setInterval: fn => timers.push(fn), clearInterval() {},
    require(name) {
      if (name === "react") return react;
      if (name === "@/lib/quota") return { reportQuotaError() {} };
      if (name === "react/jsx-runtime") return { jsx, jsxs: jsx, Fragment: "fragment" };
      if (name === "next/link") return { default: "a" };
      if (name === "../NotificationBell") return { PageNotifications: "notification-bell" };
      if (name.endsWith("KnowledgeTabs")) return { default: "nav" };
      if (name === "@/lib/admin") return { PRODUCT_TYPE_LABEL: productLabels, docKindLabel,
        docKindOptions: product => Object.keys(labels).map(value => ({ value, label: docKindLabel(value, product) })) };
      if (name === "../FileViewer") return { default: "file-viewer" };
      if (name === "../trainee/DocText") return { default: "doc-text" };
      if (name === "../admin/form") return { Dialog: "dialog" };
      if (name === "@/lib/quota") return { reportQuotaError() {} };
      throw new Error(name);
    },
    fetch: async (url, init) => {
      calls.push({ url, ...init });
      if (url.includes("/product/")) {
        return Response.json(productFail ? { detail: "Product unavailable" } : { type: JSON.parse(init.body).product_type, source: "lead", signals: [] },
          { status: productFail ? 503 : 200 });
      }
      if (url.includes("/review/")) {
        if (holdReview) return new Promise(resolve => heldReviews.push(resolve));
        return Response.json(failReview ? { detail: "Review unavailable" } : reviewResponse, { status: failReview ? 503 : 200 });
      }
      return Response.json(url.includes("/preview") ? { content: "Original policy", upload_id: "staged.txt", insights: previewInsights } : init?.method === "POST" ? { index_status: "processing" } : catalog);
    },
  });
  function render() {
    cursor = 0; tree = module.exports.default({ initial: catalog, embedded, fixedProjectId: embedded ? "P1" : undefined });
    effects.splice(0).forEach(fn => fn());
  }
  function nodes(node) {
    if (Array.isArray(node)) return node.flatMap(n => nodes(n));
    if (!node || typeof node !== "object") return [];
    return [node, ...nodes(node.props?.children ?? null)];
  }
  async function settle() { for (let i = 0; i < 5; i++) { await new Promise(setImmediate); render(); } }
  function text(node) {
    if (Array.isArray(node)) return node.map(text).join("");
    if (node && typeof node === "object") return text(node.props?.children ?? null);
    return typeof node === "string" || typeof node === "number" ? String(node) : "";
  }
  const kindSelect = () => nodes(tree).find(n => n.type === "select" && n.props.value in labels);
  const upload = async () => {
    const blob = new Blob(["text"]); blob.name = "new-policy.txt";
    nodes(tree).find(n => n.props?.type === "file").props.onChange({ target: { files: [blob] } }); await settle();
  };
  if (embedded) catalog.projects.unshift({ id: "P2", name: "Another project" });
  render();
  await settle();
  assert.match(text(tree), /Dự án còn thiếu tài liệu bắt buộc/);
  assert.match(text(tree), /Chỉ còn bản hết hiệu lực/);
  assert.match(text(tree), /Chưa tới ngày hiệu lực/);
  assert.match(text(tree), /Chưa tính «Tiến độ pháp lý»/);
  assert.match(text(tree), /Có thể đã có «Chính sách bán hàng»/);
  assert.match(text(tree), /Nội dung giống «Chính sách bán hàng»/);
  assert.match(text(tree), /Nên bổ sung: Chính sách vay/);
  assert.match(text(tree), /Nhắc dự án khác P2/);
  const initialReviews = calls.filter(c => c.url.includes("/review/")).length;
  timers[0](); await settle();
  assert.equal(calls.filter(c => c.url.includes("/review/")).length, initialReviews, "unchanged polling must not reread chunks");
  assert.equal(nodes(tree).some(n => n.type === "h1"), !embedded);
  assert.equal(nodes(tree).some(n => n.type === "notification-bell"), !embedded);
  assert.equal(nodes(tree).filter(n => n.type === "select").length, embedded ? 2 : 3);  // + loại sản phẩm của dự án
  // File gốc mở ngay trong trình xem của portal (route proxy trả inline), không còn link tải về.
  assert.ok(!nodes(tree).some(n => n.props?.href?.includes("/original")));
  nodes(tree).find(n => n.type === "button" && n.props.children === "Xem file gốc").props.onClick(); render();
  const viewer = nodes(tree).find(n => n.type === "file-viewer");
  assert.equal(viewer.props.src, "/api/project-documents/P1/ready/original");
  viewer.props.onClose(); render();
  assert.ok(!nodes(tree).some(n => n.type === "file-viewer"));
  assert.ok(!nodes(tree).some(n => n.props?.href?.includes("?project=")));
  const checks = nodes(tree).filter(n => n.type === "input" && n.props.type === "checkbox");
  assert.deepEqual(checks.map(n => n.props.disabled), [false, true, true]);
  checks[0].props.onChange({ target: { checked: true } }); render();
  assert.match(nodes(tree).find(n => n.props?.href?.includes("?project=")).props.href, /project=P1&documents=ready/);
  await upload();
  assert.equal(calls.find(c => c.url.includes("/preview")).url, "/api/project-documents/preview?project_id=P1");
  assert.equal(kindSelect().props.value, "sales_policy");
  assert.match(text(tree), /độ tin cậy cao/);
  assert.match(text(tree), /chiết khấu/);
  kindSelect().props.onChange({ target: { value: "legal" } }); render();
  assert.equal(kindSelect().props.value, "legal", "lead can override suggestion");
  previewInsights = { ...previewInsights, confidence: "medium", relevance: { status: "unrelated", reasons: ["Nội dung không thuộc dự án"] } };
  await upload();
  assert.equal(kindSelect().props.value, "sales_policy");
  assert.match(text(tree), /độ tin cậy vừa/);
  assert.match(text(tree), /Tài liệu có vẻ không liên quan đến dự án/);
  previewInsights = { ...previewInsights, confidence: "low", suggested_kind: "other" };
  await upload();
  assert.equal(kindSelect().props.value, "other", "low confidence must not keep previous file's category");
  assert.match(text(tree), /Chưa nhận ra loại tài liệu/);
  const textarea = nodes(tree).find(n => n.type === "textarea");
  assert.equal(textarea.props.value, "Original policy");
  textarea.props.onChange({ target: { value: "Reviewed discount is 8 percent" } }); render();
  assert.doesNotMatch(text(tree), /Chưa nhận ra loại tài liệu/, "editing extracted text clears stale insights");
  await nodes(tree).find(n => n.type === "form").props.onSubmit({ preventDefault() {} }); await settle();
  const saved = JSON.parse(calls.find(c => c.init !== null && c.method === "POST" && !c.url.includes("/preview")).body);
  assert.equal(saved.content, "Reviewed discount is 8 percent");
  assert.equal(saved.project_id, "P1");
  assert.equal(saved.title, "new-policy");
  assert.equal(saved.upload_id, "staged.txt");
  assert.equal(nodes(tree).find(n => n.type === "textarea").props.value, "");
  // Date changes invalidate old coverage immediately; late responses cannot overwrite newer results.
  holdReview = true;
  const dateInput = () => nodes(tree).filter(n => n.type === "input" && n.props.type === "date").at(-1);
  dateInput().props.onChange({ target: { value: "2027-06-01" } }); render();
  assert.doesNotMatch(text(tree), /Dự án còn thiếu tài liệu bắt buộc/);
  dateInput().props.onChange({ target: { value: "2028-06-01" } }); render();
  heldReviews[1](Response.json({ coverage: { ...reviewResponse.coverage, missing_required: [], expired_only: [], upcoming_only: [] }, documents: [] })); await settle();
  assert.match(text(tree), /Đủ loại tài liệu bắt buộc/);
  heldReviews[0](Response.json(reviewResponse)); await settle();
  assert.match(text(tree), /Đủ loại tài liệu bắt buộc/);
  holdReview = false; failReview = true;
  const refreshButton = () => nodes(tree).find(n => n.type === "button" && n.props.children === "Làm mới");
  refreshButton().props.onClick(); await settle();
  assert.match(text(tree), /Chưa soát được tài liệu: Review unavailable/);
  assert.doesNotMatch(text(tree), /Đủ loại tài liệu bắt buộc/);
  failReview = false;
  refreshButton().props.onClick(); await settle();
  assert.doesNotMatch(text(tree), /Chưa soát được tài liệu/);
  assert.match(text(tree), /Dự án còn thiếu tài liệu bắt buộc/);
  // Loại sản phẩm tự nhận sai thì lead sửa; chỉ báo «đã lưu» khi backend lưu thành công
  const productSelect = () => nodes(tree).find(n => n.type === "select" && nodes(n).some(o => o.props?.value === "vehicle"));
  assert.equal(productSelect().props.value, "");
  assert.match(text(tree), /Tự nhận: Bất động sản/);
  assert.match(text(tree), /«căn hộ»/);
  productFail = true;
  productSelect().props.onChange({ target: { value: "vehicle" } }); await settle();
  assert.match(text(tree), /Product unavailable/);
  assert.doesNotMatch(text(tree), /Đã lưu loại sản phẩm/);
  productFail = false;
  reviewResponse = { ...reviewResponse, product: { type: "vehicle", source: "lead", signals: [] },
    coverage: { ...reviewResponse.coverage, required: ["price_list", "sales_policy", "specs"], missing_required: ["specs"], expired_only: [], upcoming_only: [] } };
  productSelect().props.onChange({ target: { value: "vehicle" } }); await settle();
  const posted = calls.filter(c => c.url.includes("/product/")).at(-1);
  assert.equal(posted.url, "/api/project-documents/product/P1");
  assert.deepEqual(JSON.parse(posted.body), { product_type: "vehicle" });
  assert.match(text(tree), /Đã lưu loại sản phẩm: Ô tô – xe máy/);
  assert.match(text(tree), /thiếu tài liệu bắt buộc: Thông số kỹ thuật/);
  assert.equal(productSelect().props.value, "vehicle");
  catalog.documents[1].index_status = "ready"; catalog.documents[1].chunk_count = 2;
  const beforeReady = calls.filter(c => c.url.includes("/review/")).length;
  timers[0](); await settle();
  assert.equal(calls.filter(c => c.url.includes("/review/")).length, beforeReady + 1, "completed indexing refreshes coverage");
  if (!embedded) {
    await upload();
    nodes(tree).find(n => n.type === "select" && n.props.value === "P1").props.onChange({ target: { value: "P2" } }); render();
    assert.doesNotMatch(text(tree), /Dự án còn thiếu tài liệu bắt buộc|Chưa nhận ra loại tài liệu/);
    assert.equal(nodes(tree).find(n => n.type === "textarea").props.value, "");
    await settle();
    assert.ok(calls.some(c => c.url.includes("/review/P2?on=")));
  }
});
