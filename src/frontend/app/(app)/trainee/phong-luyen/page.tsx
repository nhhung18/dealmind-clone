import type { Metadata } from "next";
import PracticePage from "@/components/app/trainee/PracticePage";

export const metadata: Metadata = {
  title: "Phòng luyện tập",
  robots: { index: false, follow: false },
};

export default async function Page({
  searchParams,
}: {
  searchParams: Promise<{ project?: string; persona?: string; mode?: string; assignment?: string; scenario?: string }>;
}) {
  const params = await searchParams;
  const channel = params.mode === "voice" ? "voice" : "chat";
  return <PracticePage searchParams={Promise.resolve(params)} channel={channel} />;
}
