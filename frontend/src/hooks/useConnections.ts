// * ==============================================================================
// *                          Hooks: Connections & Users
// * ==============================================================================

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { authApi } from "@/api/auth";
import { connectionsApi } from "@/api/connections";
import type { UserRole } from "@/types/domain";

export function useConnections(enabled = true) {
  return useQuery({
    queryKey: ["connections"],
    queryFn: connectionsApi.list,
    enabled,
    refetchInterval: enabled ? 15_000 : false,
    refetchOnWindowFocus: true,
  });
}

export function useIncomingConnectionCount(userId?: string) {
  const { data: connections } = useConnections(Boolean(userId));
  if (!userId || !connections) return 0;
  return connections.filter(
    (c) => c.status === "pending" && c.requester_id !== userId
  ).length;
}

export function useUserSearch(q: string, role?: UserRole, enabled = true) {
  return useQuery({
    queryKey: ["users", "search", q, role ?? ""],
    queryFn: () => authApi.searchUsers(q, role),
    enabled: enabled && q.trim().length > 0,
  });
}

export function useRequestConnection() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (identifier: string) => connectionsApi.request({ identifier }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["connections"] });
    },
  });
}

export function useRespondConnection() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ connectionId, accept }: { connectionId: string; accept: boolean }) =>
      accept ? connectionsApi.accept(connectionId) : connectionsApi.reject(connectionId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["connections"] });
      queryClient.invalidateQueries({ queryKey: ["students"] });
      queryClient.invalidateQueries({ queryKey: ["student", "teachers"] });
      queryClient.invalidateQueries({ queryKey: ["student", "exams"] });
    },
  });
}
