import dynamic from "next/dynamic";
import type { ReactNode } from "react";
import CompanyOverview from "./CompanyOverview";
import { pageGet } from "@/lib/page-data.server";
import type { QuotaSnapshot } from "@/lib/platform";
import PageShell from "../PageShell";
import ProjectHub from "../ProjectHub";
import { StatTile } from "../ui";
import { LoadError } from "./form";
import type { AdminDocument, AdminPath, AdminPersona, AdminProject, AdminRubricState, AdminSettings, AdminTeam, AuditEntry, CompanyAnalytics } from "@/lib/admin";
import type { AdminUser } from "@/lib/admin-users";
import { adminGet, adminGetCached } from "@/lib/admin.server";
import { findNavItem } from "@/lib/app-nav";
import type { Company } from "@/lib/platform";
import { getSession } from "@/lib/session.server";

// View tương tác nạp theo từng màn, như các trang khác trong khu app.
const AuditView = dynamic(() => import("./AuditView"));
const DocsView = dynamic(() => import("./DocsView"));
const PathView = dynamic(() => import("./PathView"));
const PersonasView = dynamic(() => import("./PersonasView"));
const ProjectsView = dynamic(() => import("./ProjectsView"));
const RubricView = dynamic(() => import("./RubricView"));
const SettingsView = dynamic(() => import("./SettingsView"));
const TeamsView = dynamic(() => import("./TeamsView"));
const UsersView = dynamic(() => import("./UsersView"));

/**
 * Các màn quản trị nội bộ công ty ở khu `/cong-ty/…`. Công ty là công ty của tài khoản
 * quản trị công ty đang đăng nhập — backend suy ra từ token, frontend không gửi.
 */

const HOME = "/cong-ty";
const AUDIT_LIMIT = 300;

async function Overview() {
  const [company, analytics, quota] = await Promise.all([
    adminGet<Company>("/company", "thông tin công ty"),
    adminGet<CompanyAnalytics>("/analytics", "số liệu đào tạo của công ty"),
    pageGet<QuotaSnapshot>("/api/v1/auth/quota", "hạn mức đang sử dụng"),
  ]);
  return <CompanyOverview company={company.data} analytics={analytics.data} quota={quota.data}
    error={company.error ?? analytics.error} quotaError={quota.error} />;
}

async function Users() {
  const session = await getSession();
  const { data, error } = await adminGet<AdminUser[]>("/users", "danh sách tài khoản");
  // `now` lấy ở server để server và trình duyệt tính "x giờ trước" giống nhau.
  return <UsersView users={data ?? []} loadError={error} meEmail={session?.email ?? ""} now={Date.now()} />;
}

async function Teams() {
  const [teams, users, projects] = await Promise.all([
    adminGet<AdminTeam[]>("/teams", "danh sách nhóm"),
    adminGet<AdminUser[]>("/users", "danh sách tài khoản"),
    adminGetCached<AdminProject[]>("/projects", "dự án của công ty"),
  ]);
  return <TeamsView teams={teams.data ?? []} users={users.data ?? []} projects={projects.data ?? []} loadError={teams.error ?? users.error ?? projects.error} />;
}

async function Projects() {
  const { data, error } = await adminGet<AdminProject[]>("/projects", "danh sách dự án");
  return <ProjectsView projects={data ?? []} loadError={error} />;
}

async function Documents() {
  const [docs, projects] = await Promise.all([
    adminGet<AdminDocument[]>("/documents", "kho tài liệu"),
    adminGetCached<AdminProject[]>("/projects", "danh sách dự án"),
  ]);
  return <DocsView documents={docs.data ?? []} projects={projects.data ?? []} loadError={docs.error ?? projects.error} />;
}

async function Personas() {
  const [personas, projects] = await Promise.all([
    adminGet<AdminPersona[]>("/personas", "chân dung khách"),
    adminGetCached<AdminProject[]>("/projects", "danh sách dự án"),
  ]);
  return <PersonasView personas={personas.data ?? []} projects={projects.data ?? []} loadError={personas.error ?? projects.error} />;
}

async function Rubric() {
  const { data, error } = await adminGet<AdminRubricState>("/rubric", "khung đánh giá");
  return <RubricView state={data} loadError={error} />;
}

async function TrainingPath() {
  const { data, error } = await adminGet<AdminPath>("/path", "lộ trình huấn luyện");
  return <PathView path={data} loadError={error} />;
}

async function Quality() {
  const { data: d, error } = await adminGet<CompanyAnalytics>("/analytics", "chất lượng chấm điểm của công ty");
  return <PageShell title="Chất lượng chấm điểm của công ty" desc="Thống kê từ phiên luyện và lần duyệt thực trong công ty của bạn.">
    <LoadError message={error} />
    {d && <><div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      <StatTile label="Phiên đã có điểm" value={String(d.scored_count)} hint={`${d.session_count} phiên đã lưu`} />
      <StatTile label="Điểm đã chốt" value={String(d.finalized_count)} hint="Dữ liệu đã lưu" />
      <StatTile label="Chờ lead duyệt" value={String(d.review_pending_count)} hint="Dữ liệu đã lưu" tone={d.review_pending_count > 0 ? "warn" : "plain"} />
      <StatTile label="Lần chỉnh điểm" value={String(d.override_count)} hint="Dữ liệu đã lưu" />
      <StatTile label="Điểm máy trung bình" value={d.average_machine_score?.toFixed(1) ?? "—"} hint="Quy đổi /100, chỉ rubric đang dùng" />
      <StatTile label="Sai lệch tuyệt đối máy–người" value={d.machine_final_mae?.toFixed(1) ?? "—"} hint="Chỉ tính phiên đã có người duyệt" />
    </div><p className="mt-5 text-sm text-muted">Dấu — nghĩa là chưa có đủ dữ liệu. Chưa có bộ đánh giá độc lập để công bố kappa hay độ chính xác trích dẫn.</p></>}
  </PageShell>;
}

async function Audit() {
  const { data, error } = await adminGet<AuditEntry[]>(`/audit?limit=${AUDIT_LIMIT}`, "nhật ký hệ thống");
  return <AuditView entries={data ?? []} limit={AUDIT_LIMIT} loadError={error} />;
}

async function Settings() {
  const [settings, rubric] = await Promise.all([
    adminGetCached<AdminSettings>("/settings", "cấu hình chung"),
    adminGetCached<AdminRubricState>("/rubric", "khung đánh giá"),
  ]);
  return <SettingsView settings={settings.data} passMark={rubric.data?.active?.pass_mark ?? null} loadError={settings.error} />;
}

const PAGES: Record<string, () => Promise<ReactNode>> = {
  "": Overview,
  "nguoi-dung": Users,
  "doi-nhom": Teams,
  "du-an": Projects,
  "tai-lieu": Documents,
  "kich-ban": Personas,
  "khung-danh-gia": Rubric,
  "lo-trinh": TrainingPath,
  "chat-luong": Quality,
  "nhat-ky": Audit,
  "cau-hinh": Settings,
};

/** Tên mục theo điều hướng, dùng làm tiêu đề tab; `null` khi đường dẫn không có trong khu. */
export function companyPageLabel(slug: string[]): string | null {
  if (slug.length === 2 && slug[0] === "du-an") return "Tổng quan dự án";
  if (slug.length > 1) return null;
  return findNavItem("company_admin", slug.length ? `${HOME}/${slug[0]}` : HOME)?.label ?? null;
}

/** Màn ứng với đường dẫn con `slug` dưới `/cong-ty`; `null` khi không có. */
export function renderCompanyPage(slug: string[]): ReactNode {
  if (slug.length === 2 && slug[0] === "du-an") return <ProjectHub projectId={slug[1]} />;
  if (companyPageLabel(slug) === null) return null;
  const Page = PAGES[slug[0] ?? ""];
  return <Page />;
}
