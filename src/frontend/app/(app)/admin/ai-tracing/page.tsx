import type { Metadata } from "next";
import Link from "next/link";
import { AiTracingView } from "@/components/app/admin/AiTracingView";
import { LoadError } from "@/components/app/admin/form";
import PageShell from "@/components/app/PageShell";
import { pageGet } from "@/lib/page-data.server";
import type { AiTraces } from "@/lib/ai-tracing";
import type { Company, Paged } from "@/lib/platform";

export const metadata: Metadata = { title: "AI Tracing", robots: { index: false, follow: false } };

export default async function Page({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const input = await searchParams;
  const filters: Record<string, string> = {};
  const query = new URLSearchParams();
  for (const key of ["tenant_id", "session_id", "request_id", "status", "since", "until", "limit", "page"]) {
    const value = input[key];
    if (typeof value !== "string" || !value) continue;
    filters[key] = value;
    if (key === "since" || key === "until") {
      if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) {
        return <PageShell title="AI Tracing" desc="Tra cứu luồng AI."><LoadError message="Ngày lọc không hợp lệ." /><Link className="underline" href="/admin/ai-tracing">Đặt lại bộ lọc</Link></PageShell>;
      }
      const date = key === "since"
        ? new Date(`${value}T00:00:00+07:00`)
        : new Date(`${value}T23:59:59.999+07:00`);
      if (!Number.isFinite(date.getTime())) {
        return <PageShell title="AI Tracing" desc="Tra cứu luồng AI."><LoadError message="Ngày lọc không hợp lệ." /><Link className="underline" href="/admin/ai-tracing">Đặt lại bộ lọc</Link></PageShell>;
      }
      query.set(key, date.toISOString());
    } else query.set(key, value);
  }
  const [r, companiesRes] = await Promise.all([
    pageGet<AiTraces>(`/api/v1/platform/traces?${query}`, "AI tracing (kiểm tra bộ lọc và khoảng tối đa 31 ngày)", { timeoutMs: 25000 }),
    pageGet<Paged<Company>>("/api/v1/platform/companies?limit=100", "danh sách công ty"),
  ]);
  const companies = companiesRes.data?.items ?? [];
  return r.data ? (
    <AiTracingView data={r.data} filters={filters} companies={companies} />
  ) : (
    <PageShell title="AI Tracing" desc="Tra cứu luồng AI."><LoadError message={r.error} /><Link className="underline" href="/admin/ai-tracing">Đặt lại bộ lọc</Link></PageShell>
  );
}
