// * ==============================================================================
// *                          API: Grading
// * ==============================================================================

import { API_BASE_URL, apiRequest } from "./client";
import type {
  ExamProcessingStatus,
  ExamScoreSummary,
  GradeHistoryEntry,
  GradeResult,
} from "@/types/domain";

export interface GradeJobStatus {
  job_id: string;
  exam_id: string;
  status: "queued" | "running" | "completed" | "failed";
  total_students: number;
  completed_students: number;
  failed_students: number;
  error?: string | null;
}

export const gradingApi = {
  gradeSingleSheet: (examId: string, studentId: string) =>
    apiRequest<GradeResult[]>(`/exams/${examId}/students/${studentId}/grade`, {
      method: "POST",
    }),

  gradeAllSheets: (examId: string) =>
    apiRequest<Record<string, GradeResult[]>>(`/exams/${examId}/grade`, {
      method: "POST",
    }),

  startGradeAllAsync: (examId: string) =>
    apiRequest<GradeJobStatus>(`/exams/${examId}/grade-async`, {
      method: "POST",
    }),

  getGradeJobStatus: (examId: string, jobId: string) =>
    apiRequest<GradeJobStatus>(`/exams/${examId}/grade-jobs/${jobId}`),

  getStudentResults: (examId: string, studentId: string) =>
    apiRequest<GradeResult[]>(`/exams/${examId}/students/${studentId}/results`),

  getExamResults: (examId: string) =>
    apiRequest<ExamScoreSummary[]>(`/exams/${examId}/results`),

  getProcessingStatus: (examId: string) =>
    apiRequest<ExamProcessingStatus>(`/exams/${examId}/processing-status`),

  getHistory: (examId: string) =>
    apiRequest<GradeHistoryEntry[]>(`/exams/${examId}/history`),

  getReportCsvUrl: (examId: string) => `${API_BASE_URL}/exams/${examId}/report/csv`,

  publishStudents: (examId: string, studentIds: string[], publish: boolean) =>
    apiRequest<{ updated_count: number; publish: boolean }>(
      `/exams/${examId}/publish-students`,
      {
        method: "POST",
        body: { student_ids: studentIds, publish },
      }
    ),
};
