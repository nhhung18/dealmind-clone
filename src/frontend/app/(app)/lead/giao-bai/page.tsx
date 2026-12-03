import type { Metadata } from "next";
import dynamic from "next/dynamic";
const AssignmentsView = dynamic(() => import("@/components/app/lead/AssignmentsView"));
import type { LeadAssignments, LeadTeam } from "@/lib/lead";
import { pageGet } from "@/lib/page-data.server";

export const metadata: Metadata = {
  title: "Giao bài luyện",
  robots: { index: false, follow: false },
};

export default async function Page({ searchParams }: { searchParams: Promise<{ trainee?: string }> }) {
  const [assignments, team] = await Promise.all([
    pageGet<LeadAssignments>("/api/v1/lead/assignments", "bài luyện đã giao"),
    pageGet<LeadTeam>("/api/v1/lead/team", "danh sách nhân sự"),
  ]);
  return (
    <AssignmentsView
      data={assignments.data}
      team={team.data}
      preselect={(await searchParams).trainee ?? null}
      loadError={assignments.error ?? team.error}
    />
  );
}
