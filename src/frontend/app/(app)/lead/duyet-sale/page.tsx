import type { Metadata } from "next";
import dynamic from "next/dynamic";
const CandidatesView = dynamic(() => import("@/components/app/lead/CandidatesView"));
import type { LeadCandidates } from "@/lib/lead";
import { pageGet } from "@/lib/page-data.server";

export const metadata: Metadata = {
  title: "Duyệt nhân sự sale",
  robots: { index: false, follow: false },
};

export default async function Page() {
  const { data, error } = await pageGet<LeadCandidates>("/api/v1/lead/candidates", "danh sách chờ duyệt");
  return <CandidatesView data={data} loadError={error} />;
}
