// * ==============================================================================
// *                          Hooks: Student Portal
// * ==============================================================================

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { studentPortalApi } from "@/api/studentPortal";
import type { ExamUnlockRequest, StudentExamSubmitRequest } from "@/types/requests";

export function useStudentTeachers(enabled = true) {
  return useQuery({
    queryKey: ["student", "teachers"],
    queryFn: studentPortalApi.listTeachers,
    enabled,
  });
}

export function useStudentExams(q?: string, enabled = true) {
  return useQuery({
    queryKey: ["student", "exams", q ?? ""],
    queryFn: () => studentPortalApi.listExams(q),
    enabled,
  });
}

export function useUnlockStudentExam() {
  return useMutation({
    mutationFn: ({
      shareToken,
      payload,
    }: {
      shareToken: string;
      payload?: ExamUnlockRequest;
    }) => studentPortalApi.unlockByLink(shareToken, payload ?? {}),
  });
}

export function useSubmitStudentExam(examId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: StudentExamSubmitRequest) =>
      studentPortalApi.submitExam(examId, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["student", "exams"] });
      queryClient.invalidateQueries({ queryKey: ["student", "history"] });
    },
  });
}

export function useExtractStudentAnswerPhoto(examId: string) {
  return useMutation({
    mutationFn: ({ imageFile, questionId }: { imageFile: File; questionId?: string }) =>
      studentPortalApi.extractAnswerPhoto(examId, imageFile, questionId),
  });
}

export function useStudentHistory(enabled = true) {
  return useQuery({
    queryKey: ["student", "history"],
    queryFn: studentPortalApi.listHistory,
    enabled,
  });
}

export function useStudentResultDetail(examId: string | undefined) {
  return useQuery({
    queryKey: ["student", "history", examId, "result"],
    queryFn: () => studentPortalApi.getResultDetail(examId!),
    enabled: !!examId,
  });
}
