import type { Metadata } from "next";
import dynamic from "next/dynamic";
const PeopleView = dynamic(() => import("@/components/app/lead/PeopleView"));
import type { LeadTeam } from "@/lib/lead";
import { pageGet } from "@/lib/page-data.server";

export const metadata: Metadata = {
  title: "Danh sách nhân sự",
  robots: { index: false, follow: false },
};

export default async function Page() {
  const { data, error } = await pageGet<LeadTeam>("/api/v1/lead/team", "danh sách nhân sự");
  return <PeopleView team={data} loadError={error} />;
}
