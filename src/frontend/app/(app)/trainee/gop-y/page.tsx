import type { Metadata } from "next";
import dynamic from "next/dynamic";
const InboxView = dynamic(() => import("@/components/app/trainee/InboxView"));
import { pageGet } from "@/lib/page-data.server";
import type { TraineeInbox } from "@/lib/trainee";

export const metadata: Metadata = {
  title: "Góp ý của trưởng nhóm",
  robots: { index: false, follow: false },
};

export default async function Page() {
  const { data, error } = await pageGet<TraineeInbox>("/api/v1/trainee/feedback", "góp ý");
  return <InboxView inbox={data} loadError={error} />;
}
