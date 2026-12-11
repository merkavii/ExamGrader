// * ==============================================================================
// *                          Hook: Dashboard Stats
// * ==============================================================================

import { useQuery } from "@tanstack/react-query";
import { analyticsApi } from "@/api/analytics";

export function useDashboardStats() {
  return useQuery({
    queryKey: ["dashboard-stats"],
    queryFn: analyticsApi.getDashboardSummary,
  });
}

export function useServicesHealth() {
  return useQuery({
    queryKey: ["services-health"],
    queryFn: analyticsApi.getServicesHealth,
    staleTime: 30_000,
  });
}
