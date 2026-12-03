import type { Role } from "./roles";

/**
 * TÀI KHOẢN DÙNG THỬ hiện trên trang đăng nhập để bấm điền sẵn.
 *
 * Mật khẩu không còn được kiểm ở frontend — đăng nhập đi qua backend
 * (`/api/v1/auth/login`). Các tài khoản này do `python -m backend.db.seed`
 * tạo trong database với mật khẩu đã băm; danh sách phải khớp `DEMO_USERS`
 * trong src/backend/db/seed.py. Xoá khi không còn chạy demo.
 */
export const DEMO_HINTS: { email: string; password: string; role: Role; name: string }[] = [
  { email: "trainee@dealmind.vn", password: "Trainee@123", role: "trainee", name: "Nguyễn Văn Minh" },
  { email: "lead@dealmind.vn", password: "Lead@123", role: "lead", name: "Trần Thị Lan" },
  { email: "quantri@dealmind.vn", password: "Quantri@123", role: "company_admin", name: "Lê Hoàng Nam" },
  { email: "admin@dealmind.vn", password: "Admin@123", role: "admin", name: "Phạm Quốc Tuấn" },
];
