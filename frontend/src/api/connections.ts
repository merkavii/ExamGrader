// * ==============================================================================
// *                          API: Connections
// * ==============================================================================

import { apiRequest } from "./client";
import type { ConnectionSummary, TeacherStudentConnection } from "@/types/domain";
import type { ConnectionRequestBody } from "@/types/requests";

export const connectionsApi = {
  list: () => apiRequest<ConnectionSummary[]>("/connections"),

  request: (payload: ConnectionRequestBody) =>
    apiRequest<TeacherStudentConnection>("/connections/request", {
      method: "POST",
      body: payload,
    }),

  accept: (connectionId: string) =>
    apiRequest<TeacherStudentConnection>(`/connections/${connectionId}/accept`, {
      method: "POST",
    }),

  reject: (connectionId: string) =>
    apiRequest<TeacherStudentConnection>(`/connections/${connectionId}/reject`, {
      method: "POST",
    }),
};
