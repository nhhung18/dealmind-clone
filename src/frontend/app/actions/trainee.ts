"use server";

import type { ActionResult } from "@/lib/admin-users";
import { backendWrite } from "@/lib/write.server";

/** Thao tác của sale tập sự trên dữ liệu của chính mình. */
function call(method: "POST" | "PATCH" | "DELETE", path: string, body: unknown, pages: string[]): Promise<ActionResult> {
  return backendWrite("trainee", method, `/api/v1/trainee${path}`, body, pages);
}

const FEEDBACK_PAGES = ["/trainee/gop-y", "/trainee"];

export async function markFeedbackRead(id: number | "all"): Promise<ActionResult> {
  if (id !== "all" && (!Number.isInteger(id) || id <= 0)) return { ok: false, error: "Không tìm thấy góp ý này." };
  return call("POST", id === "all" ? "/feedback/read-all" : `/feedback/${id}/read`, undefined, FEEDBACK_PAGES);
}

/** Đánh dấu đã đọc một tài liệu — tính vào điều kiện chứng nhận dự án. */
export async function markDocumentRead(projectId: string, documentId: string): Promise<ActionResult> {
  const path = `/documents/${encodeURIComponent(projectId)}/${encodeURIComponent(documentId)}/read`;
  return call("POST", path, undefined, [
    "/trainee/tai-lieu",
    `/trainee/tai-lieu/${encodeURIComponent(projectId)}/${encodeURIComponent(documentId)}`,
    "/trainee/chung-nhan",
    "/trainee",
  ]);
}

/** Khiếu nại điểm một phiên — vào hàng đợi duyệt của trưởng nhóm. */
export async function appealSession(sessionId: number, note: string): Promise<ActionResult> {
  if (!Number.isInteger(sessionId) || sessionId <= 0) return { ok: false, error: "Không tìm thấy phiên này." };
  if (note.trim().length < 10) return { ok: false, error: "Viết rõ lý do khiếu nại (ít nhất 10 ký tự)." };
  return call("POST", `/sessions/${sessionId}/appeal`, { note: note.trim() }, ["/trainee/bao-cao", "/trainee"]);
}

const UUID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

/** Đánh dấu xong một bài học trong lộ trình (chặng phải đang mở). */
export async function completeLesson(lessonId: string): Promise<ActionResult> {
  if (!UUID.test(lessonId)) return { ok: false, error: "Không tìm thấy bài học này." };
  return call("POST", `/lessons/${lessonId}/complete`, undefined, ["/trainee/lo-trinh", "/trainee/tai-lieu", "/trainee"]);
}
