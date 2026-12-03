import type { Metadata } from "next";
import { notFound, redirect } from "next/navigation";
import { AuditView, NoticesView, OperationsView, OperatorsView, PlansView, UsageView } from "@/components/app/admin/PlatformViews";
import { LoadError } from "@/components/app/admin/form";
import PageShell from "@/components/app/PageShell";
import { pageGet } from "@/lib/page-data.server";
import type { AuditRow, Notice, Operations, Operator, Paged, Plan, Rate, UsageReport } from "@/lib/platform";
import { findNavItem } from "@/lib/app-nav";
import { getSession } from "@/lib/session.server";

const ROLE = "admin" as const;

type Props = { params: Promise<{ slug: string[] }>; searchParams: Promise<Record<string, string | string[] | undefined>> };

/** Tiêu đề tab lấy từ chính cấu hình sidebar, khỏi khai báo hai nơi. */
export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params;
  const item = findNavItem(ROLE, `/${ROLE}/${slug.join("/")}`);
  return {
    title: item?.label ?? "Không tìm thấy",
    robots: { index: false, follow: false },
  };
}

export default async function Page({ params, searchParams }: Props) {
  const session = await getSession();
  if (!session) redirect("/login");

  const { slug } = await params;
  if (slug.join("/") === "doanh-thu") {
    const filters = await searchParams;
    const query = new URLSearchParams();
    for (const key of ["tenant_id", "since", "until", "mode", "limit", "offset"]) {
      if (typeof filters[key] === "string" && filters[key]) query.set(`revenue_${key}`, filters[key]);
    }
    redirect(`/admin${query.size ? `?${query}` : ""}#doanh-thu`);
  }
  const item = findNavItem(ROLE, `/${ROLE}/${slug.join("/")}`);
  if (!item) notFound();

  const key = slug.join("/");
  const endpoints: Record<string, string> = { "su-dung": "usage", "goi-dich-vu": "plans", "van-hanh": "operations", "nhat-ky": "audit", "thong-bao": "notices", "quan-tri-vien": "operators" };
  if (!endpoints[key]) notFound();
  const query = new URLSearchParams();
  const filters = await searchParams;
  for (const name of ["tenant_id", "operator_id", "action", "offset"]) {
    if (typeof filters[name] === "string" && filters[name]) query.set(name, filters[name]);
  }
  if (key === "su-dung") for (const name of ["since", "until"]) {
    const value = filters[name];
    if (typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value)) {
      const date = name === "since"
        ? new Date(`${value}T00:00:00+07:00`)
        : new Date(`${value}T23:59:59.999+07:00`);
      if (Number.isFinite(date.getTime())) query.set(name, date.toISOString());
    }
  }
  const [r, security] = await Promise.all([pageGet<unknown>(`/api/v1/platform/${endpoints[key]}?${query}`, item.label), pageGet<{ platform_access: string }>("/api/v1/auth/security", "quyền thao tác")]);
  const access = security.data?.platform_access ?? "viewer";
  if (!r.data) return <PageShell title={item.label} desc={item.desc}><LoadError message={r.error} /></PageShell>;
  if (key === "su-dung") return <UsageView data={r.data as UsageReport} filters={Object.fromEntries(Object.entries(filters).filter((entry): entry is [string, string] => typeof entry[1] === "string"))} />;
  if (key === "van-hanh") return <OperationsView data={r.data as Operations} access={access} />;
  if (key === "nhat-ky") return <AuditView data={r.data as Paged<AuditRow>} />;
  if (key === "thong-bao") return <NoticesView notices={r.data as Notice[]} access={access} />;
  if (key === "quan-tri-vien") return <OperatorsView operators={r.data as Operator[]} />;
  const rates = await pageGet<Rate[]>("/api/v1/platform/rates", "bảng giá AI");
  return <><LoadError message={rates.error} /><PlansView plans={r.data as Plan[]} rates={rates.data ?? []} access={access} /></>;
}
