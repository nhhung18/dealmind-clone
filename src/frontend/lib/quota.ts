export const QUOTA_EVENT = "dealmind:quota-exceeded";

// Chỉ các hạn mức gói; lỗi rate limit/provider hoặc đối soát không yêu cầu mua gói.
export function reportQuotaError(status: number | undefined, message: unknown): boolean {
  if (status !== 429 || typeof message !== "string" || ![
    "Đã hết hạn mức tài khoản hoạt động",
    "Đã hết dung lượng lưu trữ",
    "Đã hết hạn mức phiên luyện",
    "Đã hết hạn mức nhận dạng giọng nói",
    "Đã hết hạn mức tổng hợp giọng nói",
    "Đã hết hạn mức xử lý kịch bản",
    "Đã hết hạn mức nạp tài liệu",
  ].some(prefix => message.startsWith(prefix))) return false;
  if (typeof window !== "undefined") window.dispatchEvent(new CustomEvent(QUOTA_EVENT, { detail: message }));
  return true;
}
