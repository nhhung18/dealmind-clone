import { NextResponse } from "next/server";
import { createHash } from "node:crypto";
import { backendFetch, backendUrl, forwardedFor } from "@/lib/backend.server";
import { getSession } from "@/lib/session.server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

type Context = { params: Promise<{ path?: string[] }> };

// Only expose the endpoints used by the scenario studio, never an arbitrary proxy.
const GET_PATH = /^scenario\/(sample|build\/jobs\/[A-Za-z0-9_-]+|store\/projects(?:\/[A-Za-z0-9_-]+(?:\/trees\/[A-Za-z0-9_-]+)?)?)$/;
const POST_PATH = /^scenario\/(extract|build(?:\/jobs)?|evaluate|store\/projects\/[A-Za-z0-9_-]+\/trees(?:\/[A-Za-z0-9_-]+\/approve)?)$/;

async function proxy(request: Request, context: Context) {
  const path = ((await context.params).path ?? []).join("/");
  const page = request.method === "GET" && path === "";
  function fail(detail: string, status: number) {
    return page
      ? new Response(`<!doctype html><html lang="vi"><meta charset="utf-8"><title>Xưởng kịch bản</title><body><h1>Không mở được xưởng kịch bản</h1><p>${detail}</p><button onclick="location.reload()">Thử lại</button></body></html>`, {
          status, headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store" },
        })
      : NextResponse.json({ detail }, { status, headers: { "Cache-Control": "no-store" } });
  }
  if (!page && !(request.method === "GET" ? GET_PATH : POST_PATH).test(path)) {
    return fail("Không có chức năng này trong xưởng kịch bản.", 404);
  }
  // ponytail: legacy file store is shared; add backend tenant/RBAC support before public deployment.
  if (process.env.NODE_ENV === "production" && process.env.DEALMIND_OPEN_ALL_FEATURES !== "1") {
    return fail("Xưởng kịch bản hiện chỉ dùng trong môi trường thử nghiệm; kho backend chưa cô lập tenant.", 503);
  }
  if (request.method === "POST" && request.headers.get("origin") !== new URL(request.url).origin) {
    return fail("Nguồn yêu cầu không hợp lệ.", 403);
  }
  const session = await getSession();
  if (!session) return fail("Bạn cần đăng nhập bằng tài khoản trưởng nhóm.", 401);
  if (session.role !== "lead") return fail("Chỉ trưởng nhóm được sử dụng xưởng kịch bản.", 403);

  // Check revocation and role changes for every request, including an already-open iframe.
  const auth = await backendFetch("/api/v1/auth/me", { token: session.token, timeoutMs: 4000 });
  if (!auth) return fail("Không kết nối được backend để kiểm tra phiên đăng nhập.", 503);
  if (!auth.ok) return fail("Phiên đăng nhập không còn hợp lệ hoặc backend chưa sẵn sàng.", auth.status);
  const user = await auth.json().catch(() => null);
  if (user?.role !== "lead" || user?.email !== session.email) {
    return fail("Tài khoản không còn quyền trưởng nhóm. Vui lòng đăng nhập lại.", 403);
  }
  const namespace = `u-${createHash("sha256").update(user.tenant_id || "").digest("hex").slice(0, 16)}-`;
   const owns = (id: unknown) => {
     if (typeof id !== "string") return true;
     const key = id.replace(/[^a-zA-Z0-9_.-]/g, "_").replace(/^[._]+|[._]+$/g, "");
     return !key.startsWith("u-") || key.startsWith(namespace);
   };
  const pathProject = path.match(/(?:build\/jobs|store\/projects)\/([^/]+)/)?.[1];
  if (!owns(pathProject)) return fail("Không tìm thấy dự án trong tenant này.", 404);

  try {
    const headers = new Headers();
    headers.set("Authorization", `Bearer ${session.token}`);
    for (const [key, value] of Object.entries(forwardedFor(request.headers))) headers.set(key, value);
    const contentType = request.headers.get("content-type");
    if (contentType) headers.set("Content-Type", contentType);
    let body: ArrayBuffer | string | undefined;
    if (request.method === "POST") {
      body = await request.arrayBuffer();
      let payload;
      try { payload = JSON.parse(new TextDecoder().decode(body)); }
      catch { return fail("Nội dung không phải JSON hợp lệ.", 400); }
      if (!owns(payload?.project_id) || !owns(payload?.tree?.project_id)) return fail("Dự án không thuộc tenant này.", 404);
      if (path.endsWith("/approve")) {
        let approval;
        try { approval = JSON.parse(new TextDecoder().decode(body)); }
        catch { return fail("Nội dung duyệt không phải JSON hợp lệ.", 400); }
        if (!approval || typeof approval !== "object" || Array.isArray(approval)) {
          return fail("Nội dung duyệt không hợp lệ.", 400);
        }
        body = JSON.stringify({ ...approval, approved_by: (user.full_name || session.name).slice(0, 80) });
        headers.set("Content-Type", "application/json");
      }
    }
    const response = await fetch(`${backendUrl()}${page ? "/scenario/" : `/api/${path}`}${new URL(request.url).search}`, {
      method: request.method, headers, body, cache: "no-store", redirect: "error",
      // Match the original studio: model retries/repair rounds have no browser time limit.
      signal: page ? AbortSignal.timeout(10000) : request.signal,
    });
    if (page) {
      if (!response.ok) return fail("Backend chưa phục vụ được xưởng kịch bản.", response.status);
      let html = (await response.text())
        .replaceAll("/api/scenario/", "/api/scenario-studio/scenario/");
      const params = new URL(request.url).searchParams;
      const project = params.get("project");
      if (project) {
        const query = new URLSearchParams({ ids: params.get("documents") || "", ...(params.get("on") ? { on: params.get("on")! } : {}) });
        const source = await backendFetch(`/api/v1/lead/documents/source/${encodeURIComponent(project)}?${query}`, { token: session.token });
        if (!source?.ok) return fail("Chưa tải được tài liệu đã chọn. Kiểm tra dự án, ngày hiệu lực và trạng thái xử lý ở trang Tài liệu dự án.", source?.status || 503);
        const payload = JSON.stringify(await source.json()).replaceAll("<", "\\u003c");
        html = html.replace('<script type="module">', `<script>globalThis.__PROJECT_SOURCE__=${payload};</script><script type="module">`);
      }
      return new Response(html, {
        headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store", "X-Frame-Options": "SAMEORIGIN" },
      });
    }
    if (path === "scenario/store/projects" && response.ok) {
      const payload = await response.json();
      payload.projects = payload.projects.filter((p: { id: string }) => owns(p.id));
      return NextResponse.json(payload, { headers: { "Cache-Control": "no-store" } });
    }
    return new Response(response.body, {
      status: response.status,
      headers: { "Content-Type": response.headers.get("content-type") || "application/json", "Cache-Control": "no-store" },
    });
  } catch {
    return fail("Không kết nối được dịch vụ kịch bản hoặc dịch vụ đã quá thời gian phản hồi. Thử tải lại kho để kiểm tra kết quả trước khi gửi lại.", 503);
  }
}

export const GET = proxy;
export const POST = proxy;
