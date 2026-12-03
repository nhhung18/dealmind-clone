import type { Metadata } from "next";
import dynamic from "next/dynamic";
const StudyView = dynamic(() => import("@/components/app/trainee/StudyView"));
import { pageGet } from "@/lib/page-data.server";
import type { StudyDocuments } from "@/lib/trainee";

export const metadata: Metadata = {
  title: "Tài liệu sản phẩm",
  robots: { index: false, follow: false },
};

export default async function Page() {
  const { data, error } = await pageGet<StudyDocuments>("/api/v1/trainee/documents", "tài liệu sản phẩm");
  return <StudyView data={data} loadError={error} />;
}
