import type { Metadata } from "next";
import ScenarioPicker from "@/components/app/trainee/ScenarioPicker";
import { pageGet } from "@/lib/page-data.server";
import type { TraineeCatalog, TraineeProgress } from "@/lib/trainee";

export const metadata: Metadata = {
  title: "Kho kịch bản",
  robots: { index: false, follow: false },
};

export default async function Page() {
  const [catalog, progress] = await Promise.all([
    pageGet<TraineeCatalog>("/api/v1/trainee/catalog", "kho kịch bản"),
    pageGet<TraineeProgress>("/api/v1/trainee/progress", "điểm gần đây"),
  ]);
  const last = progress.data?.points.at(-1) ?? null;
  return <ScenarioPicker catalog={catalog.data} lastAxes={last?.axes ?? null} loadError={catalog.error} />;
}
