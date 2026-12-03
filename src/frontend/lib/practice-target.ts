import type { TraineeCatalog } from "./trainee";

/** Resolve a visible choice; authorization and pinned versions are checked by backend. */
export function practiceTarget(catalog: TraineeCatalog | null, projectId: string, choice: string) {
  const assignment = catalog?.assignments?.find(a => a.project_id === projectId && `assignment:${a.id}` === choice);
  if (assignment) return { assignment_id: assignment.id };
  const scenarios = catalog?.projects?.find(p => p.id === projectId)?.scenarios ?? [];
  const scenario = scenarios.find(s => `scenario:${s.id}` === choice) ?? scenarios[0];
  return scenario ? { scenario_id: scenario.id } : {};
}
