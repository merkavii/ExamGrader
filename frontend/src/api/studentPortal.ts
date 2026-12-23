// * ==============================================================================
// *                          API: Student Portal
// * ==============================================================================

import { apiRequest, apiUpload } from "./client";
import type {
  StudentExamListItem,
  StudentExamResultDetail,
  StudentHistoryItem,
  UnlockedExam,
  UserProfile,
} from "@/types/domain";
import type { ExamUnlockRequest, StudentExamSubmitRequest } from "@/types/requests";

export const studentPortalApi = {
  listTeachers: () => apiRequest<UserProfile[]>("/student/teachers"),

  listExams: (q?: string) =>
    apiRequest<StudentExamListItem[]>("/student/exams", {
      params: { q: q?.trim() ? q.trim() : undefined },
    }),

  unlockByLink: (shareToken: string, payload: ExamUnlockRequest = {}) =>
    apiRequest<UnlockedExam>(`/student/exams/access/${encodeURIComponent(shareToken)}/unlock`, {
      method: "POST",
      body: payload,
    }),

  submitExam: (examId: string, payload: StudentExamSubmitRequest) =>
    apiRequest<StudentHistoryItem>(`/student/exams/${examId}/submit`, {
      method: "POST",
      body: payload,
    }),

  extractAnswerPhoto: (examId: string, imageFile: File, questionId?: string) => {
    const formData = new FormData();
    formData.append("image", imageFile);
    if (questionId) formData.append("question_id", questionId);
    return apiUpload<{ text: string; confidence: number; question_id?: string | null }>(
      `/student/exams/${examId}/extract-answer-photo`,
      formData
    );
  },

  listHistory: () => apiRequest<StudentHistoryItem[]>("/student/history"),

  getResultDetail: (examId: string) =>
    apiRequest<StudentExamResultDetail>(`/student/history/${examId}/result`),
};
