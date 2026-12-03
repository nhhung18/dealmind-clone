import type { Metadata } from "next";
import dynamic from "next/dynamic";
const ScenariosView = dynamic(() => import("@/components/app/lead/ScenariosView"));
import type { LeadScenarios } from "@/lib/lead";
import { pageGet } from "@/lib/page-data.server";

export const metadata: Metadata = {
  title: "Tài liệu & kịch bản",
  robots: { index: false, follow: false },
};

export default async function Page() {
  const { data, error } = await pageGet<LeadScenarios>("/api/v1/lead/scenarios", "danh sách kịch bản");
  return <ScenariosView data={data} loadError={error} />;
}
