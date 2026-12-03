import ProjectHub from "@/components/app/ProjectHub";
export default async function Page({
  params,
  searchParams,
}: {
  params: Promise<{ project: string }>;
  searchParams: Promise<{ tab?: string }>;
}) {
  const { project } = await params;
  const { tab } = await searchParams;
  return <ProjectHub projectId={project} tab={tab} />;
}
