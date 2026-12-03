"use server";

import type { ProjectStatus } from "@/lib/admin";
import type { ActionResult } from "@/lib/admin-users";
import { backendWrite } from "@/lib/write.server";

/** Thao tác của trưởng nhóm; chỉnh điểm ảnh hưởng nhiều màn lead nên làm mới cả các màn đó. */
function call<T = unknown>(method: "POST" | "PATCH" | "DELETE", path: string, body: unknown, pages: string[]): Promise<ActionResult & { data?: T }> {
  return backendWrite<T>("lead", method, `/api/v1/lead${path}`, body, pages);
}

const REVIEW_PAGES = ["/lead", "/lead/hang-doi", "/lead/nhan-su", "/lead/tham-dinh", "/lead/gop-y"];

/** Giữ nguyên điểm máy cho các mục hàng đợi. */
export async function approveQueueItems(ids: number[]): Promise<ActionResult> {
  if (ids.length === 0 || ids.some((id) => !Number.isInteger(id) || id <= 0)) {
    return { ok: false, error: "Chưa chọn phiên nào để duyệt." };
  }
  return call("POST", "/queue/approve", { ids }, REVIEW_PAGES);
}

/** Chốt điểm phiên; `scores` chỉ gồm trục muốn đổi (bắt buộc `reason` khi có). */
export async function reviewSession(
  sessionId: number,
  input: { scores: Partial<Record<"need" | "objection" | "close" | "attitude", number>>; reason: string; feedback: string },
): Promise<ActionResult> {
  if (!Number.isInteger(sessionId) || sessionId <= 0) return { ok: false, error: "Không tìm thấy phiên này." };
  return call(
    "POST",
    `/sessions/${sessionId}/review`,
    { scores: input.scores, reason: input.reason.trim() || null, feedback: input.feedback.trim() || null },
    REVIEW_PAGES,
  );
}

const UUID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

/** Góp ý gửi một sale trong nhóm, có thể gắn với một phiên của chính người đó. */
export async function sendFeedback(input: { to_user: string; session_id: number | null; body: string }): Promise<ActionResult> {
  if (!UUID.test(input.to_user)) return { ok: false, error: "Chọn người nhận góp ý." };
  if (!input.body.trim()) return { ok: false, error: "Góp ý chưa có nội dung." };
  return call("POST", "/feedback", { ...input, body: input.body.trim() }, ["/lead/gop-y"]);
}

const ASSIGN_PAGES = ["/lead/giao-bai", "/lead"];

export async function createAssignments(input: {
  trainee_ids: string[];
  scenario_id: string;
  reason: string;
  target_sessions: number;
  due_on: string;
}): Promise<ActionResult> {
  if (input.trainee_ids.length === 0) return { ok: false, error: "Chọn ít nhất một người để giao bài." };
  if (!input.trainee_ids.every((id) => UUID.test(id)) || !UUID.test(input.scenario_id)) {
    return { ok: false, error: "Chọn người nhận và kịch bản." };
  }
  return call("POST", "/assignments", { ...input, reason: input.reason.trim() }, ASSIGN_PAGES);
}

export async function closeAssignment(id: string): Promise<ActionResult> {
  if (!UUID.test(id)) return { ok: false, error: "Không tìm thấy bài luyện này." };
  return call("POST", `/assignments/${id}/close`, undefined, ASSIGN_PAGES);
}

/** Lời nhắc được gửi thành một góp ý cho sale (chưa có kênh thông báo riêng). */
export async function remindAssignment(id: string): Promise<ActionResult> {
  if (!UUID.test(id)) return { ok: false, error: "Không tìm thấy bài luyện này." };
  return call("POST", `/assignments/${id}/remind`, undefined, [...ASSIGN_PAGES, "/lead/gop-y"]);
}

const CERT_PAGES = ["/lead/chung-nhan", "/lead/nhan-su", "/lead"];

/** Cấp chứng nhận dự án — backend chỉ cho khi đủ bốn điều kiện. */
export async function grantCertification(userId: string, projectId: string): Promise<ActionResult> {
  if (!UUID.test(userId)) return { ok: false, error: "Không tìm thấy người này." };
  return call("POST", "/certifications", { user_id: userId, project_id: projectId }, CERT_PAGES);
}

export async function revokeCertification(userId: string, projectId: string): Promise<ActionResult> {
  if (!UUID.test(userId)) return { ok: false, error: "Không tìm thấy người này." };
  return call("DELETE", `/certifications/${userId}/${encodeURIComponent(projectId)}`, undefined, CERT_PAGES);
}

const SCENARIO_PAGES = ["/lead/kich-ban", "/lead/giao-bai"];

/** Đổi tên hoặc phạm vi kịch bản; `team_id` null = dùng chung toàn công ty. */
export async function updateScenario(id: string, input: { name?: string; team_id?: string | null; briefing_mode?: "inherit" | "on" | "off" }): Promise<ActionResult> {
  if (!UUID.test(id)) return { ok: false, error: "Không tìm thấy kịch bản này." };
  if (input.name !== undefined && !input.name.trim()) return { ok: false, error: "Tên kịch bản không được để trống." };
  if (input.team_id && !UUID.test(input.team_id)) return { ok: false, error: "Chọn nhóm hợp lệ." };
  return call("PATCH", `/scenarios/${id}`, input.name === undefined ? input : { ...input, name: input.name.trim() }, SCENARIO_PAGES);
}

/** Bật/tắt tài liệu hỗ trợ mặc định của một dự án cho riêng nhóm mình; kịch bản có thể ghi đè. */
export async function setProjectBriefing(teamId: string, projectId: string, enabled: boolean): Promise<ActionResult> {
  if (!UUID.test(teamId) || !projectId.trim()) return { ok: false, error: "Không tìm thấy dự án này trong nhóm của bạn." };
  return call("PATCH", "/project-briefing", { team_id: teamId, project_id: projectId, enabled }, SCENARIO_PAGES);
}

export async function archiveScenario(id: string, archived: boolean): Promise<ActionResult> {
  if (!UUID.test(id)) return { ok: false, error: "Không tìm thấy kịch bản này." };
  return call("POST", `/scenarios/${id}/${archived ? "archive" : "restore"}`, undefined, SCENARIO_PAGES);
}

/** Nhận một sale chưa có nhóm vào nhóm mình; `hired_on` trống thì giữ nguyên. */
export async function approveCandidate(userId: string, input: { team_id: string; hired_on: string }): Promise<ActionResult> {
  if (!UUID.test(userId)) return { ok: false, error: "Không tìm thấy người này." };
  if (!UUID.test(input.team_id)) return { ok: false, error: "Chọn nhóm nhận sale." };
  return call(
    "POST",
    `/candidates/${userId}/approve`,
    { team_id: input.team_id, hired_on: input.hired_on || null },
    ["/lead/duyet-sale", "/lead/nhan-su", "/lead"],
  );
}

/* ---- Dự án của nhóm ---- */

const PROJECT_PAGES = ["/lead/du-an", "/lead"];

/**
 * Tạo dự án cho nhóm mình phụ trách. Bỏ trống `team_id` nếu chỉ phụ trách đúng một
 * nhóm — backend tự gán; phụ trách nhiều nhóm thì bắt buộc chọn `team_id`.
 */
export async function createLeadProject(input: { id: string; name: string; status: ProjectStatus; team_id?: string }): Promise<ActionResult> {
  if (input.team_id && !UUID.test(input.team_id)) return { ok: false, error: "Chọn nhóm hợp lệ." };
  return call("POST", "/projects", input, PROJECT_PAGES);
}

export async function updateLeadProject(id: string, patch: { name?: string; status?: ProjectStatus }): Promise<ActionResult> {
  return call("PATCH", `/projects/${encodeURIComponent(id)}`, patch, PROJECT_PAGES);
}

/**
 * Smart Hybrid Delete: backend tự xoá hẳn nếu dự án chưa có dữ liệu, hoặc chuyển
 * "Đã đóng" nếu còn tài liệu/kịch bản/phiên — `data.mode` cho biết đã xảy ra điều gì.
 */
export async function deleteLeadProject(id: string): Promise<ActionResult & { data?: { mode: "deleted" | "closed" } }> {
  return call<{ mode: "deleted" | "closed" }>("DELETE", `/projects/${encodeURIComponent(id)}`, undefined, PROJECT_PAGES);
}
