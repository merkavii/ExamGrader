// * ==============================================================================
// *                          API: Grade Objections
// * ==============================================================================

import { apiRequest } from "./client";
import type { GradeObjection } from "@/types/domain";

export const objectionsApi = {
  listForTeacher: (examId?: string) =>
    apiRequest<GradeObjection[]>("/objections", {
      params: { exam_id: examId },
    }),

  respond: (objectionId: string, payload: { status: "resolved" | "rejected"; teacher_note?: string | null }) =>
    apiRequest<GradeObjection>(`/objections/${objectionId}/respond`, {
      method: "POST",
      body: payload,
    }),

  listForStudentExam: (examId: string) =>
    apiRequest<GradeObjection[]>(`/student/history/${examId}/objections`),

  submitForStudentExam: (examId: string, payload: { question_id?: string | null; reason?: string | null }) =>
    apiRequest<GradeObjection>(`/student/history/${examId}/objections`, {
      method: "POST",
      body: payload,
    }),
};
