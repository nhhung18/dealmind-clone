import dynamic from "next/dynamic";
import { pageGet } from "@/lib/page-data.server";
import { getSession } from "@/lib/session.server";
import type { TraineeCatalog } from "@/lib/trainee";
import PageSkeleton from "@/components/app/PageSkeleton";

const PracticeRoom = dynamic(() => import("@/components/app/trainee/PracticeRoom"), {
  loading: () => <PageSkeleton />,
});
const CallRoom = dynamic(() => import("./CallRoom"), {
  loading: () => <PageSkeleton />,
});

export default async function PracticePage({
  searchParams,
  channel,
}: {
  searchParams: Promise<{ project?: string; persona?: string; assignment?: string; scenario?: string; practice_mode?: string }>;
  channel: "chat" | "voice";
}) {
  const { project: queryProject, persona: queryPersona, assignment, scenario, practice_mode } = await searchParams;
  const [catalog, session] = await Promise.all([
    pageGet<TraineeCatalog>("/api/v1/trainee/catalog", "kho kịch bản và dự án"),
    getSession(),
  ]);

  let initialPersonaId: string | null = null;
  let initialProjectId: string | null = null;

  if (catalog.data) {
    if (queryPersona && catalog.data.personas.some((p) => p.id === queryPersona)) {
      initialPersonaId = queryPersona;
      const matchedPersona = catalog.data.personas.find((p) => p.id === queryPersona);
      if (matchedPersona?.project_id && catalog.data.projects?.some((p) => p.id === matchedPersona.project_id)) {
        initialProjectId = matchedPersona.project_id;
      }
    }

    if (!initialProjectId && queryProject) {
      const projectExists = catalog.data.projects?.some((p) => p.id === queryProject);
      if (projectExists) {
        initialProjectId = queryProject;
      }
    }
  }
  const assigned = catalog.data?.assignments.find(a => a.id === assignment);
  if (assigned) initialProjectId = assigned.project_id;
  const selectedScenario = catalog.data?.projects?.find(p => p.scenarios?.some(s => s.id === scenario));
  if (!assigned && selectedScenario) initialProjectId = selectedScenario.id;

  const Room = channel === "voice" ? CallRoom : PracticeRoom;
  return (
    <Room
      catalog={catalog.data}
      loadError={catalog.error}
      initialProjectId={initialProjectId}
      initialPersonaId={initialPersonaId}
      initialPracticeMode={practice_mode === "solo" ? "solo" : "guided"}
      initialTraining={assigned ? `assignment:${assigned.id}` : selectedScenario ? `scenario:${scenario}` : ""}
      userName={session?.name}
    />
  );
}
