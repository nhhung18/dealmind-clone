import type { Metadata } from "next";
import dynamic from "next/dynamic";
const FeedbackView = dynamic(() => import("@/components/app/lead/FeedbackView"));
import type { LeadFeedback, LeadTeam, SessionRow } from "@/lib/lead";
import { pageGet } from "@/lib/page-data.server";

export const metadata: Metadata = {
  title: "Góp ý & chỉnh điểm",
  robots: { index: false, follow: false },
};

export default async function Page() {
  const [feedback, team, sessions] = await Promise.all([
    pageGet<LeadFeedback>("/api/v1/lead/feedback", "góp ý đã gửi"),
    pageGet<LeadTeam>("/api/v1/lead/team", "danh sách nhân sự"),
    pageGet<SessionRow[]>("/api/v1/lead/sessions", "phiên gần đây"),
  ]);
  return (
    <FeedbackView
      feedback={feedback.data}
      members={team.data?.members ?? []}
      sessions={sessions.data ?? []}
      loadError={feedback.error ?? team.error}
    />
  );
}
