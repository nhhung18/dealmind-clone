import { pageGet } from "@/lib/page-data.server";
import type { Company, PlatformDashboard, RevenueReport, UsageReport } from "@/lib/platform";
import PlatformDashboardView from "@/components/app/admin/PlatformDashboardView";

export default async function Page({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const params = await searchParams;
  const revenueFilters: Record<string, string> = {};
  for (const key of ["tenant_id", "since", "until", "mode", "limit", "offset"]) {
    const value = params[`revenue_${key}`];
    if (typeof value === "string" && value) revenueFilters[key] = value;
  }
  const [dashboardRes, usageRes, revenueRes] = await Promise.all([
    pageGet<PlatformDashboard & {
      tenants: Company[];
      review_pending_count: number;
      override_count?: number;
      average_machine_score?: number | null;
      machine_final_mae?: number | null;
    }>("/api/v1/platform/dashboard", "tình trạng toàn hệ thống"),
    pageGet<UsageReport>("/api/v1/platform/usage", "thông tin chi phí & sử dụng AI"),
    pageGet<RevenueReport>(`/api/v1/platform/revenue?${new URLSearchParams(revenueFilters)}`, "doanh thu và giao dịch"),
  ]);

  return (
    <PlatformDashboardView
      dashboard={dashboardRes.data}
      usage={usageRes.data}
      error={dashboardRes.error ?? usageRes.error}
      revenue={revenueRes.data}
      revenueFilters={revenueFilters}
      revenueError={revenueRes.error}
    />
  );
}
