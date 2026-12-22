// * ==============================================================================
// *                          API: Classes
// * ==============================================================================
// ? منطبق با app/routers/classes.py - هر تابع دقیقاً یک Endpoint واقعی است.

import { apiRequest } from "./client";
import type { SchoolClass, Student } from "@/types/domain";
import type {
  ClassStudentAssignRequest,
  SchoolClassCreateRequest,
  SchoolClassUpdateRequest,
} from "@/types/requests";

export const classesApi = {
  list: (q?: string) =>
    apiRequest<SchoolClass[]>("/classes", {
      params: { q: q?.trim() ? q.trim() : undefined },
    }),

  get: (classId: string) => apiRequest<SchoolClass>(`/classes/${classId}`),

  create: (payload: SchoolClassCreateRequest) =>
    apiRequest<SchoolClass>("/classes", { method: "POST", body: payload }),

  update: (classId: string, payload: SchoolClassUpdateRequest) =>
    apiRequest<SchoolClass>(`/classes/${classId}`, { method: "PATCH", body: payload }),

  delete: (classId: string) =>
    apiRequest<void>(`/classes/${classId}`, { method: "DELETE" }),

  listStudents: (classId: string) =>
    apiRequest<Student[]>(`/classes/${classId}/students`),

  assignStudent: (classId: string, payload: ClassStudentAssignRequest) =>
    apiRequest<Student[]>(`/classes/${classId}/students`, { method: "POST", body: payload }),

  removeStudent: (classId: string, studentId: string) =>
    apiRequest<void>(`/classes/${classId}/students/${studentId}`, { method: "DELETE" }),
};
