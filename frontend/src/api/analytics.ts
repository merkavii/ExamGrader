// * ==============================================================================
// *                          API: Analytics & Dashboard
// * ==============================================================================

import { apiRequest } from "./client";
import type {
  ClassComparison,
  DashboardSummary,
  ExamClassAnalytics,
  ServicesHealth,
  StudentAnalytics,
} from "@/types/domain";

export const analyticsApi = {
  getDashboardSummary: () => apiRequest<DashboardSummary>("/dashboard/summary"),

  getServicesHealth: () => apiRequest<ServicesHealth>("/health/services"),

  getExamAnalytics: (examId: string) =>
    apiRequest<ExamClassAnalytics>(`/exams/${examId}/analytics`),

  getStudentAnalytics: (studentId: string) =>
    apiRequest<StudentAnalytics>(`/students/${studentId}/analytics`),

  compareToClass: (studentId: string, examId: string) =>
    apiRequest<ClassComparison>(`/students/${studentId}/analytics/compare/${examId}`),
};
