import type { CompanyRole } from "./roles";

/** Một dòng của `GET /api/v1/admin/users`. */
export type AdminUser = {
  id: string;
  email: string;
  full_name: string;
  role: CompanyRole;
  team_id: string | null;
  team_name: string | null;
  is_active: boolean;
  last_login_at: string | null;
  created_at: string;
};

export type ActionResult = { ok: true } | { ok: false; error: string; status?: number };

export const MIN_PASSWORD = 8;
