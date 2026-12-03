import { pageGet } from "@/lib/page-data.server";
import SecurityView, { type SecurityFlags, type SecuritySession } from "./SecurityView";

export default async function SecurityPage() {
  const [flags, sessions] = await Promise.all([pageGet<SecurityFlags>("/api/v1/auth/security", "cấu hình bảo mật"), pageGet<SecuritySession[]>("/api/v1/auth/security/sessions", "phiên đăng nhập")]);
  return <SecurityView flags={flags.data} sessions={sessions.data ?? []} error={flags.error ?? sessions.error} />;
}
