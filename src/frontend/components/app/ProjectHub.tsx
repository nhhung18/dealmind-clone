import Link from "next/link";
import { notFound } from "next/navigation";
import PageShell from "./PageShell";
import { StatTile } from "./ui";
import { LoadError } from "./admin/form";
import ProjectDocuments, { type DocumentCatalog } from "./lead/ProjectDocuments";
import LeadProjectsView from "./lead/ProjectsView";
import { pageGet } from "@/lib/page-data.server";
import { getSession } from "@/lib/session.server";

type Project = { id: string; name: string; status: string };
type Overview = Project & {
  documents: { id: string; title: string; version: string; index_status: string; must_read: boolean }[];
  scenarios: { id: string; name: string; version_id: string }[];
  teams: { id: string; name: string }[];
  session_count: number; scored_count: number; review_pending_count: number; assignment_count: number;
};

export async function ProjectList() {
  const session = await getSession();
  const result = await pageGet<Project[]>("/api/v1/projects", "dự án được phân công");

  if (session?.role === "lead") {
    return <PageShell title="Dự án của nhóm" desc="Tài liệu, kịch bản và tiến độ đào tạo trong các dự án nhóm bạn phụ trách. Thêm, sửa hoặc xoá dự án ngay tại đây.">
      <LoadError message={result.error} />
      <LeadProjectsView projects={result.data ?? []} loadError={result.error} />
    </PageShell>;
  }

  return <PageShell title="Dự án của bạn" desc="Tài liệu, kịch bản và tiến độ đào tạo trong các dự án bạn được phép truy cập.">
    <LoadError message={result.error} />
    <div className="grid gap-4 sm:grid-cols-2">{result.data?.map(p => <Link key={p.id} href={`/${session?.role}/du-an/${encodeURIComponent(p.id)}`} className="card p-5 no-underline hover:border-blue"><h2 className="text-lg font-bold">{p.name}</h2><p className="mt-1 text-xs text-muted">{p.id} · {p.status === "selling" ? "Đang mở bán" : p.status === "closed" ? "Đã đóng" : "Chuẩn bị"}</p><p className="mt-4 text-sm text-blue font-medium">Mở tổng quan dự án →</p></Link>)}</div>
    {result.data?.length === 0 && <p className="text-sm text-muted">Bạn chưa được phân công vào dự án nào. Liên hệ người phụ trách công ty.</p>}
  </PageShell>;
}

export default async function ProjectHub({ projectId, tab }: { projectId: string; tab?: string }) {
  const session = await getSession();
  const result = await pageGet<Overview>(`/api/v1/projects/${encodeURIComponent(projectId)}/overview`, "tổng quan dự án");
  if (!result.data && !result.error) notFound();
  const p = result.data;
  const sale = session?.role === "trainee";
  const isLead = session?.role === "lead";
  const showDocsTab = isLead && tab === "tai-lieu";
  const docs = showDocsTab
    ? await pageGet<DocumentCatalog>("/api/v1/lead/documents", "tài liệu dự án")
    : null;

  return <PageShell title={p?.name ?? "Tổng quan dự án"} desc={sale ? "Tài liệu và bài luyện của dự án; tiến độ bên dưới là của riêng bạn." : "Kho tài liệu, kịch bản và tiến độ của nhân sự trong phạm vi bạn quản lý."}>
    <LoadError message={result.error} />
    {p && isLead && (
      <nav aria-label="Phần của dự án" className="mb-5 inline-flex list-none gap-1 rounded-lg border border-gray-200 bg-gray-100 p-1">
        <Link href={`/lead/du-an/${encodeURIComponent(p.id)}`} aria-current={!showDocsTab ? "page" : undefined}
          className={`rounded-md px-4 py-1.5 text-[14px] font-semibold no-underline transition-colors ${!showDocsTab ? "bg-blue text-white shadow-sm" : "text-ink hover:text-ink/80"}`}>
          Tổng quan
        </Link>
        <Link href={`/lead/du-an/${encodeURIComponent(p.id)}?tab=tai-lieu`} aria-current={showDocsTab ? "page" : undefined}
          className={`rounded-md px-4 py-1.5 text-[14px] font-semibold no-underline transition-colors ${showDocsTab ? "bg-blue text-white shadow-sm" : "text-ink hover:text-ink/80"}`}>
          Tài liệu
        </Link>
      </nav>
    )}
    {p && showDocsTab && (
      <>
        <LoadError message={docs?.error} />
        <ProjectDocuments initial={docs?.data ?? null} loadError={docs?.error} fixedProjectId={p.id} embedded />
      </>
    )}
    {p && !showDocsTab && <>
      <div className="mb-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <StatTile label="Phiên luyện" value={String(p.session_count)} hint="Hội thoại đã lưu" />
        <StatTile label="Phiên đã có điểm" value={String(p.scored_count)} hint="Có kết quả chấm thực" />
        <StatTile label="Chờ lead review" value={String(p.review_pending_count)} hint="Mục đang mở" />
        <StatTile label="Bài được giao" value={String(p.assignment_count)} hint="Bài còn đang mở" />
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <section className="card p-5"><h2 className="mb-3 text-lg font-bold">Tài liệu dự án</h2>
          {p.documents.map(d => <div key={d.id} className="border-b border-line-soft py-3 last:border-0"><p className="text-sm font-semibold">{sale ? <Link className="text-blue hover:underline" href={`/trainee/tai-lieu/${encodeURIComponent(p.id)}/${encodeURIComponent(d.id)}`}>{d.title}</Link> : d.title}</p><p className="text-xs text-muted">Phiên bản {d.version}{d.must_read ? " · Bắt buộc đọc" : ""} · {d.index_status === "ready" ? "Đã xử lý" : d.index_status === "error" ? "Lỗi xử lý" : "Đang xử lý"}</p></div>)}
          {!p.documents.length && <p className="text-sm text-muted">Chưa có tài liệu trong phạm vi được hiển thị.</p>}
          {!sale && (
            <Link className="mt-3 inline-block text-sm text-blue font-medium hover:underline"
              href={session?.role === "company_admin" ? "/cong-ty/tai-lieu" : `/lead/du-an/${encodeURIComponent(p.id)}?tab=tai-lieu`}>
              Quản lý tài liệu →
            </Link>
          )}
        </section>
        <section className="card p-5"><h2 className="mb-3 text-lg font-bold">Kịch bản đã công bố</h2>
          {p.scenarios.map(s => <div key={s.id} className="border-b border-line-soft py-3 last:border-0"><p className="text-sm font-semibold">{s.name}</p>{sale && <Link className="text-sm text-blue font-medium hover:underline" href={{ pathname: "/trainee/phong-luyen", query: { project: p.id, scenario: s.id } }}>Luyện kịch bản này →</Link>}</div>)}
          {!p.scenarios.length && <p className="text-sm text-muted">Chưa có kịch bản được duyệt.</p>}
          {!sale && session?.role === "lead" && <Link href="/lead/giao-bai" className="mt-3 inline-block text-sm text-blue font-medium hover:underline">Giao bài luyện →</Link>}
          <p className="mt-4 text-xs text-muted">Nhóm phụ trách: {p.teams.map(t => t.name).join(", ") || "Chưa phân công"}</p>
        </section>
      </div>
    </>}
  </PageShell>;
}
