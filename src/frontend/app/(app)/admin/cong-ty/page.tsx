import dynamic from "next/dynamic";
const CompaniesView = dynamic(() => import("@/components/app/admin/CompaniesView"));
import { pageGet } from "@/lib/page-data.server";
import type { Company, CompanyProfile, Operator, Paged } from "@/lib/platform";

export default async function Page({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const filters = await searchParams;
  const q = new URLSearchParams();
  for (const key of ["q", "status", "offset"]) if (typeof filters[key] === "string" && filters[key]) q.set(key, filters[key]);
  const [result, security] = await Promise.all([pageGet<Paged<Company & { profile: CompanyProfile }>>(`/api/v1/platform/companies?${q}`, "danh sách công ty"), pageGet<{ platform_access: Operator["access"] }>("/api/v1/auth/security", "quyền thao tác")]);
  return <CompaniesView companies={result.data?.items ?? []} loadError={result.error} paging={result.data ?? undefined} access={security.data?.platform_access ?? "viewer"} />;
}
