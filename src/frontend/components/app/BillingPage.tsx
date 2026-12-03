import PageShell from "./PageShell";
import QuotaPanel from "./QuotaPanel";
import BillingView from "./BillingView";
import { LoadError } from "./admin/form";
import { pageGet } from "@/lib/page-data.server";
import { getSession } from "@/lib/session.server";
import type { QuotaSnapshot } from "@/lib/platform";
import type { BillingState } from "@/lib/billing";

export default async function BillingPage() {
  const session = await getSession();
  const [billing, quota] = await Promise.all([
    pageGet<BillingState>("/api/v1/billing", "gói dịch vụ"),
    pageGet<QuotaSnapshot>("/api/v1/auth/quota", "hạn mức công ty"),
  ]);
  return <PageShell title="Gói dịch vụ" desc="Gói đang dùng và hạn mức còn lại của toàn công ty. Hạn mức tháng được làm mới vào đầu tháng UTC.">
    <LoadError message={billing.error ?? quota.error} />
    {quota.data && <QuotaPanel data={quota.data} showInternalLimits={false} />}
    {billing.data && <BillingView data={billing.data} admin={session?.role === "company_admin"} />}
  </PageShell>;
}
