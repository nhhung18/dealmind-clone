/**
 * Định nghĩa vai trò — an toàn để import ở bất cứ đâu, kể cả middleware.
 * Danh sách tài khoản nằm riêng ở lib/auth.ts và chỉ server action đụng tới.
 */

/** `admin` quản trị hệ thống (mọi công ty); `company_admin` quản trị nội bộ một công ty. */
export type Role = "trainee" | "lead" | "company_admin" | "admin";

export const ROLES: Role[] = ["trainee", "lead", "company_admin", "admin"];

/** Vai trò trong một công ty — quản trị công ty cấp được; quản trị hệ thống thì không. */
export type CompanyRole = Exclude<Role, "admin">;

export const COMPANY_ROLES: CompanyRole[] = ["trainee", "lead", "company_admin"];

export const ROLE_META: Record<
  Role,
  {
    label: string;
    /** Gốc khu vực của vai trò — dùng cho middleware (so khớp tiền tố route) và các link suy từ gốc (vd. trang bảo mật). KHÔNG đổi tuỳ ý, đổi sẽ phá match route. */
    home: string;
    /** Trang vào thẳng sau đăng nhập, nếu khác `home`. Mặc định dùng `home`. */
    landing?: string;
    blurb: string;
  }
> = {
  trainee: {
    label: "Sale tập sự",
    home: "/trainee",
    landing: "/trainee/phong-luyen",
    blurb: "Luyện hội thoại với khách hàng AI và xem đánh giá sau mỗi phiên.",
  },
  lead: {
    label: "Trưởng nhóm",
    home: "/lead",
    blurb: "Duyệt phiên luyện, góp ý cho nhân viên và theo dõi năng lực đội.",
  },
  company_admin: {
    label: "Quản trị công ty",
    home: "/cong-ty",
    blurb: "Quản lý tài khoản, đội nhóm, dự án, tài liệu và khung đánh giá của công ty mình.",
  },
  admin: {
    label: "Quản trị hệ thống",
    home: "/admin",
    blurb: "Quản lý các công ty dùng DealMind và tài khoản quản trị của từng công ty.",
  },
};

export function isRole(value: string): value is Role {
  return (ROLES as string[]).includes(value);
}
