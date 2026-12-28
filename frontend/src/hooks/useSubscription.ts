// * ==============================================================================
// *                       Hooks: Subscription (DB-Backed)
// * ==============================================================================

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { subscriptionApi } from "@/api/subscription";
import type { AIPlanTier } from "@/api/aiAssistant";

export function useSubscriptionPlans() {
  return useQuery({
    queryKey: ["subscription", "plans"],
    queryFn: subscriptionApi.getPlans,
    staleTime: 60_000,
  });
}

export function useSubscription(enabled = true) {
  return useQuery({
    queryKey: ["subscription", "me"],
    queryFn: subscriptionApi.getMe,
    enabled,
    staleTime: 30_000,
  });
}

export function useSelectSubscriptionPlan() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      plan,
      billingCycle = "monthly",
    }: {
      plan: AIPlanTier;
      billingCycle?: "monthly" | "yearly";
    }) => subscriptionApi.selectPlan(plan, billingCycle),
    onSuccess: (data) => {
      queryClient.setQueryData(["subscription", "me"], data);
      queryClient.invalidateQueries({ queryKey: ["ai", "models"] });
    },
  });
}
