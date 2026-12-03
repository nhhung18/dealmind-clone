import { reportQuotaError } from "@/lib/quota";

export async function studioRequest<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`/api/scenario-studio/scenario${path}`, {
    ...(body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
    signal, cache: "no-store",
  });
  const data = await response.json().catch(() => null);
  reportQuotaError(response.status, data?.detail);
  if (!response.ok) {
    const error = new Error(typeof data?.detail === "string" ? data.detail : "Kiểm tra thông tin kịch bản và thử lại.");
    Object.assign(error, { status: response.status });
    throw error;
  }
  return data as T;
}
