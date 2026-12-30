// * ==============================================================================
// *                          Hook: Dashboard Stats
// * ==============================================================================

import { useQuery } from "@tanstack/react-query";
import { analyticsApi } from "@/api/analytics";

export function useDashboardStats(enabled = true) {
  return useQuery({
    queryKey: ["dashboard-stats"],
    queryFn: analyticsApi.getDashboardSummary,
    enabled,
    staleTime: 30_000,
  });
}

export function useServicesHealth() {
  return useQuery({
    queryKey: ["services-health"],
    queryFn: analyticsApi.getServicesHealth,
    staleTime: 30_000,
  });
}
