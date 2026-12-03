import type { Limits } from "./platform";

export type BillingState = {
  plans: { code: string; name: string; price_minor: number; currency: string; limits: Limits; self_service: boolean }[];
  plan_code: string | null;
  checkout_enabled: boolean;
  upgrade_plan_codes: string[];
  subscription: { status: string; paid_until: string | null; cancel_at_period_end: boolean; can_manage: boolean; has_subscription: boolean; price_minor: number; currency: string } | null;
};
