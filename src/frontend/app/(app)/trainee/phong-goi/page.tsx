import { redirect } from "next/navigation";

export default async function Page({
  searchParams,
}: {
  searchParams: Promise<{ project?: string; persona?: string; assignment?: string; scenario?: string }>;
}) {
  const params = await searchParams;
  const qs = new URLSearchParams({ mode: "voice" });
  if (params.project) qs.set("project", params.project);
  if (params.persona) qs.set("persona", params.persona);
  if (params.assignment) qs.set("assignment", params.assignment);
  if (params.scenario) qs.set("scenario", params.scenario);
  redirect(`/trainee/phong-luyen?${qs}`);
}
