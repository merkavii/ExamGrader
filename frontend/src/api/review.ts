// * ==============================================================================
// *                          API: Review Queue
// * ==============================================================================

import { apiRequest } from "./client";
import type { GradeHistoryEntry, GradeResult, ReviewQueueItem } from "@/types/domain";
import type { TeacherOverrideRequest } from "@/types/requests";

export const reviewApi = {
  list: (examId?: string) =>
    apiRequest<ReviewQueueItem[]>("/review-queue", { params: { exam_id: examId } }),

  listHistory: (examId?: string, studentId?: string) =>
    apiRequest<GradeHistoryEntry[]>("/review-queue/history", {
      params: { exam_id: examId, student_id: studentId },
    }),

  override: (gradeResultId: string, payload: TeacherOverrideRequest) =>
    apiRequest<GradeResult>(`/review-queue/${gradeResultId}/override`, {
      method: "POST",
      body: payload,
    }),
};
