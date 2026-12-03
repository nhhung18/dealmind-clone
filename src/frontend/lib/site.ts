/**
 * Thông tin liên hệ hiển thị trên CTA và footer.
 *
 * TODO: thay bằng thông tin thật trước khi đưa trang lên production.
 * Để trống chuỗi nào thì phần tương ứng tự ẩn, không hiện nút chết.
 */
export const CONTACT = {
  /** Email nhận yêu cầu demo. Bỏ trống -> nút email tự ẩn. */
  email: "",
  /** Hotline kinh doanh. Bỏ trống -> số điện thoại tự ẩn. */
  phone: "",
  /** Link đặt lịch (Calendly, Google Form...). Bỏ trống -> nút tự ẩn. */
  bookingUrl: "",
};

export const PRODUCT = {
  name: "DealMind",
  fullName: "DealMind AI Agent",
  tagline: "Huấn luyện & kiểm tra năng lực đội sale O2O",
};

/** Đích của nút liên hệ: link đặt lịch, rồi email. Rỗng -> trang dùng nút «Đăng nhập dùng thử» về /login. */
export const CONTACT_HREF = CONTACT.bookingUrl || (CONTACT.email ? `mailto:${CONTACT.email}` : "");
