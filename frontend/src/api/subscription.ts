// * ==============================================================================
// *                       API: Teacher Subscription
// * ==============================================================================

import { apiRequest } from "./client";
import type { AIPlanTier } from "./aiAssistant";

export interface SubscriptionLimits {
  max_classes: number | null;
  max_students: number | null;
  max_active_exams: number | null;
  monthly_ai_questions: number | null;
}

export interface SubscriptionStatus {
  plan: AIPlanTier;
  plan_label: string;
  is_unrestricted: boolean;
  expires_at?: string | null;
  usage_month: string;
  ai_questions_used: number;
  limits: SubscriptionLimits;
}

export const subscriptionApi = {
  getMe: () => apiRequest<SubscriptionStatus>("/subscription/me"),

  selectPlan: (plan: AIPlanTier, billing_cycle: "monthly" | "yearly" = "monthly") =>
    apiRequest<SubscriptionStatus>("/subscription/select-plan", {
      method: "POST",
      body: { plan, billing_cycle },
    }),
};
