import type { Metadata } from "next";
import { notFound } from "next/navigation";
import QuotaPanel from "@/components/app/QuotaPanel";
import type { QuotaSnapshot } from "@/lib/platform";
import CompanyDetailView from "@/components/app/admin/CompanyDetailView";
import CompanyProfilePanel from "@/components/app/admin/CompanyProfilePanel";
import { LoadError } from "@/components/app/admin/form";
import PageShell from "@/components/app/PageShell";
import type { AdminUser } from "@/lib/admin-users";
import { pageGet } from "@/lib/page-data.server";
import type { Company, CompanyProfile, Plan, Operator } from "@/lib/platform";

type Props = { params: Promise<{ company: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { company } = await params;
  return { title: `Công ty ${company}`, robots: { index: false, follow: false } };
}

export default async function Page({ params }: Props) {
  const { company } = await params;
  const base = `/api/v1/platform/tenants/${encodeURIComponent(company)}`;
  const [companies, admins, profile, plans, security, quota] = await Promise.all([
    pageGet<Company[]>("/api/v1/platform/tenants", "danh sách công ty"),
    pageGet<AdminUser[]>(`${base}/admins`, "tài khoản quản trị công ty"),
    pageGet<CompanyProfile>(`${base}/profile`, "hồ sơ công ty"),
    pageGet<Plan[]>("/api/v1/platform/plans", "gói dịch vụ"),
    pageGet<{ platform_access: Operator["access"] }>("/api/v1/auth/security", "quyền thao tác"),
    pageGet<QuotaSnapshot>(`${base}/quota`, "hạn mức đang sử dụng"),
  ]);
  const current = companies.data?.find((c) => c.id === company);
  if (companies.data && !current) notFound();
  if (!current) {
    return <PageShell title="Công ty" desc="Chưa tải được thông tin công ty."><LoadError message={companies.error} /></PageShell>;
  }
  return <CompanyDetailView company={current} admins={admins.data ?? []} loadError={admins.error} access={security.data?.platform_access ?? "viewer"}>
    <LoadError message={profile.error ?? plans.error ?? quota.error} />
    {quota.data && <QuotaPanel data={quota.data} />}
    {profile.data && <CompanyProfilePanel company={current} profile={profile.data} plans={plans.data ?? []} access={security.data?.platform_access ?? "viewer"} />}
  </CompanyDetailView>;
}
