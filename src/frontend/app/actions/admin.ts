"use server";

import type {
  DocKind,
  PathLessonInput,
  PathStageInput,
  PersonaTraits,
  ProjectStatus,
  RubricAxis,
  RubricPenalty,
  RubricSource,
  Sensitivity,
} from "@/lib/admin";
import type { ActionResult } from "@/lib/admin-users";
import { NOT_FOUND, backendWrite } from "@/lib/write.server";

const UUID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

/**
 * Thao tác quản trị danh mục của công ty người đăng nhập. `pages` là đường dẫn con trong
 * khu `/cong-ty`; mọi thao tác đều ghi nhật ký nên làm mới cả màn Nhật ký.
 */
function call(
  method: "POST" | "PATCH" | "DELETE" | "PUT",
  path: string,
  body: unknown,
  pages: string[],
  otherPages: string[] = [],
): Promise<ActionResult> {
  const scoped = [...pages, "/nhat-ky"].map((page) => `/cong-ty${page}`);
  return backendWrite("company_admin", method, `/api/v1/admin${path}`, body, [...scoped, ...otherPages]);
}

const seg = (value: string) => encodeURIComponent(value);

/* ---- Nhóm ---- */

const TEAM_PAGES = ["/doi-nhom", "/nguoi-dung"];

export async function createTeam(input: { name: string; lead_id: string | null }): Promise<ActionResult> {
  return call("POST", "/teams", input, TEAM_PAGES);
}

export async function updateTeam(id: string, patch: { name?: string; lead_id?: string | null }): Promise<ActionResult> {
  if (!UUID.test(id)) return NOT_FOUND;
  return call("PATCH", `/teams/${id}`, patch, TEAM_PAGES);
}

export async function deleteTeam(id: string): Promise<ActionResult> {
  if (!UUID.test(id)) return NOT_FOUND;
  return call("DELETE", `/teams/${id}`, undefined, TEAM_PAGES);
}

export async function addTeamMember(teamId: string, userId: string): Promise<ActionResult> {
  if (!UUID.test(teamId) || !UUID.test(userId)) return NOT_FOUND;
  return call("POST", `/teams/${teamId}/members`, { user_id: userId }, TEAM_PAGES);
}

export async function removeTeamMember(teamId: string, userId: string): Promise<ActionResult> {
  if (!UUID.test(teamId) || !UUID.test(userId)) return NOT_FOUND;
  return call("DELETE", `/teams/${teamId}/members/${userId}`, undefined, TEAM_PAGES);
}

export async function assignTeamProjects(teamId: string, projectIds: string[]): Promise<ActionResult> {
  if (!UUID.test(teamId)) return NOT_FOUND;
  return call("PUT", `/teams/${teamId}/projects`, { project_ids: projectIds }, [...TEAM_PAGES, "/du-an"], ["/trainee/kich-ban", "/lead"]);
}

/* ---- Dự án ---- */

const PROJECT_PAGES = ["/du-an", "/tai-lieu", "/kich-ban"];

export async function createProject(input: { id: string; name: string; status: ProjectStatus }): Promise<ActionResult> {
  return call("POST", "/projects", input, PROJECT_PAGES);
}

export async function updateProject(id: string, patch: { name?: string; status?: ProjectStatus }): Promise<ActionResult> {
  return call("PATCH", `/projects/${seg(id)}`, patch, PROJECT_PAGES);
}

export async function deleteProject(id: string): Promise<ActionResult> {
  return call("DELETE", `/projects/${seg(id)}`, undefined, PROJECT_PAGES);
}

/* ---- Tài liệu ---- */

const DOC_PAGES = ["/tai-lieu", "/du-an"];

export async function updateDocument(
  projectId: string,
  docId: string,
  patch: { kind?: DocKind; must_read?: boolean; read_minutes?: number | null; summary?: string | null },
): Promise<ActionResult> {
  return call("PATCH", `/documents/${seg(projectId)}/${seg(docId)}`, patch, DOC_PAGES);
}

export async function deleteDocument(projectId: string, docId: string): Promise<ActionResult> {
  return call("DELETE", `/documents/${seg(projectId)}/${seg(docId)}`, undefined, DOC_PAGES);
}

/* ---- Chân dung khách ---- */

export type PersonaInput = {
  project_id: string | null;
  name: string;
  description: string;
  difficulty: 1 | 2 | 3;
  traits: PersonaTraits;
  hidden_goal: string | null;
  is_active: boolean;
};

const PERSONA_PAGES = ["/kich-ban", "/du-an"];

export async function createPersona(input: PersonaInput): Promise<ActionResult> {
  return call("POST", "/personas", input, PERSONA_PAGES);
}

export async function updatePersona(id: string, patch: Partial<PersonaInput>): Promise<ActionResult> {
  if (!UUID.test(id)) return NOT_FOUND;
  return call("PATCH", `/personas/${id}`, patch, PERSONA_PAGES);
}

export async function deletePersona(id: string): Promise<ActionResult> {
  if (!UUID.test(id)) return NOT_FOUND;
  return call("DELETE", `/personas/${id}`, undefined, PERSONA_PAGES);
}

/* ---- Khung đánh giá ---- */

export async function saveRubric(input: {
  name?: string | null;
  pass_mark: number;
  total_scale?: number;
  axes: RubricAxis[];
  penalties: RubricPenalty[];
  source?: RubricSource | null;
}): Promise<ActionResult> {
  return call("POST", "/rubric", input, ["/khung-danh-gia", "/cau-hinh"]);
}

export async function activateRubric(id: string): Promise<ActionResult> {
  if (!UUID.test(id)) return NOT_FOUND;
  return call("POST", `/rubric/${id}/activate`, undefined, ["/khung-danh-gia", "/cau-hinh"]);
}

export async function deleteRubric(id: string): Promise<ActionResult> {
  if (!UUID.test(id)) return NOT_FOUND;
  return call("DELETE", `/rubric/${id}`, undefined, ["/khung-danh-gia", "/cau-hinh"]);
}

/* ---- Cấu hình chung ---- */

export async function updateSettings(patch: {
  max_session_minutes?: number;
  max_sessions_per_day?: number;
  max_turns_per_session?: number;
  review_margin?: number;
  review_sample_pct?: number;
  review_due_days?: number;
  factcheck_sensitivity?: Sensitivity;
  block_without_required_docs?: boolean;
  min_citations_per_comment?: number;
  hide_rubric_from_trainee?: boolean;
}): Promise<ActionResult> {
  return call("PATCH", "/settings", patch, ["/cau-hinh"]);
}

/* ---- Lộ trình huấn luyện ---- */

// Sale thấy lộ trình mới ngay ở trang lộ trình của mình.
const PATH_PAGES = ["/lo-trinh"];
const TRAINEE_PATH = ["/trainee/lo-trinh"];
const pathCall = (method: "POST" | "PATCH" | "DELETE", path: string, body: unknown) =>
  call(method, `/path${path}`, body, PATH_PAGES, TRAINEE_PATH);

export async function createStage(input: PathStageInput): Promise<ActionResult> {
  return pathCall("POST", "/stages", input);
}

export async function updateStage(id: string, patch: Partial<PathStageInput>): Promise<ActionResult> {
  if (!UUID.test(id)) return NOT_FOUND;
  return pathCall("PATCH", `/stages/${id}`, patch);
}

export async function deleteStage(id: string): Promise<ActionResult> {
  if (!UUID.test(id)) return NOT_FOUND;
  return pathCall("DELETE", `/stages/${id}`, undefined);
}

export async function moveStage(id: string, direction: "up" | "down"): Promise<ActionResult> {
  if (!UUID.test(id)) return NOT_FOUND;
  return pathCall("POST", `/stages/${id}/move`, { direction });
}

export async function createLesson(stageId: string, input: PathLessonInput): Promise<ActionResult> {
  if (!UUID.test(stageId)) return NOT_FOUND;
  return pathCall("POST", `/stages/${stageId}/lessons`, input);
}

export async function updateLesson(id: string, patch: Partial<PathLessonInput>): Promise<ActionResult> {
  if (!UUID.test(id)) return NOT_FOUND;
  return pathCall("PATCH", `/lessons/${id}`, patch);
}

export async function deleteLesson(id: string): Promise<ActionResult> {
  if (!UUID.test(id)) return NOT_FOUND;
  return pathCall("DELETE", `/lessons/${id}`, undefined);
}

export async function moveLesson(id: string, direction: "up" | "down"): Promise<ActionResult> {
  if (!UUID.test(id)) return NOT_FOUND;
  return pathCall("POST", `/lessons/${id}/move`, { direction });
}
