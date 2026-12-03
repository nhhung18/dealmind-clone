import type { Metadata } from "next";
import dynamic from "next/dynamic";
const QueueView = dynamic(() => import("@/components/app/lead/QueueView"));
import type { LeadQueue } from "@/lib/lead";
import { pageGet } from "@/lib/page-data.server";

export const metadata: Metadata = {
  title: "Thẩm định luyện tập",
  robots: { index: false, follow: false },
};

export default async function Page() {
  const { data, error } = await pageGet<LeadQueue>("/api/v1/lead/queue", "hàng đợi duyệt");
  // `now` lấy ở server để server và trình duyệt tính "chờ bao lâu" giống nhau.
  return <QueueView queue={data} loadError={error} now={Date.now()} />;
}
