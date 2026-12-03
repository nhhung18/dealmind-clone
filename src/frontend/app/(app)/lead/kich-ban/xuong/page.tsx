import type { Metadata } from "next";
import ScenarioStudio from "@/components/app/lead/ScenarioStudio";
import type { DocumentCatalog } from "@/components/app/lead/ProjectDocuments";
import { pageGet } from "@/lib/page-data.server";

export const metadata: Metadata = {
  title: "Xưởng kịch bản",
  robots: { index: false, follow: false },
};

export default async function Page({
  searchParams,
}: {
  searchParams: Promise<{ project?: string; documents?: string; on?: string }>;
}) {
  const { data, error } = await pageGet<DocumentCatalog>(
    "/api/v1/lead/documents",
    "dự án và tài liệu"
  );
  return (
    <ScenarioStudio
      catalog={data}
      loadError={error}
      initial={await searchParams}
    />
  );
}
