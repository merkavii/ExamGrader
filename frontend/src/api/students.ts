// * ==============================================================================
// *                          API: Students
// * ==============================================================================
// ? منطبق با app/routers/students.py

import { apiRequest } from "./client";
import type { Student } from "@/types/domain";
import type { StudentCreateRequest } from "@/types/requests";

export const studentsApi = {
  list: (q?: string) =>
    apiRequest<Student[]>("/students", {
      params: { q: q?.trim() ? q.trim() : undefined },
    }),

  get: (studentId: string) => apiRequest<Student>(`/students/${studentId}`),

  create: (payload: StudentCreateRequest) =>
    apiRequest<Student>("/students", { method: "POST", body: payload }),

  delete: (studentId: string) =>
    apiRequest<void>(`/students/${studentId}`, { method: "DELETE" }),
};
