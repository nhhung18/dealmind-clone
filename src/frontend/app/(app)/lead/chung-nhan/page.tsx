import type { Metadata } from "next";
import dynamic from "next/dynamic";
const CertificationsView = dynamic(() => import("@/components/app/lead/CertificationsView"));
import type { LeadCertifications } from "@/lib/lead";
import { pageGet } from "@/lib/page-data.server";

export const metadata: Metadata = {
  title: "Tiến độ chứng nhận",
  robots: { index: false, follow: false },
};

export default async function Page() {
  const { data, error } = await pageGet<LeadCertifications>("/api/v1/lead/certifications", "tiến độ chứng nhận");
  return <CertificationsView data={data} loadError={error} />;
}
