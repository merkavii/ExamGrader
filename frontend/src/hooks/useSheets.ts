// * ==============================================================================
// *                          Hooks: Sheets (Answers)
// * ==============================================================================

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { sheetsApi } from "@/api/sheets";
import type { SheetSubmitRequest } from "@/types/requests";

export function useSheetStatuses(examId: string | undefined) {
  return useQuery({
    queryKey: ["exams", examId, "sheets"],
    queryFn: () => sheetsApi.listStatuses(examId!),
    enabled: !!examId,
  });
}

export function useStudentAnswers(examId: string | undefined, studentId: string | undefined) {
  return useQuery({
    queryKey: ["exams", examId, "students", studentId, "answers"],
    queryFn: () => sheetsApi.getAnswers(examId!, studentId!),
    enabled: !!examId && !!studentId,
  });
}

export function useSubmitAnswers(examId: string, studentId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: SheetSubmitRequest) =>
      sheetsApi.submitAnswers(examId, studentId, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["exams", examId, "sheets"] });
      queryClient.invalidateQueries({ queryKey: ["exams", examId, "processing-status"] });
      queryClient.invalidateQueries({
        queryKey: ["exams", examId, "students", studentId, "answers"],
      });
    },
  });
}

export function useExtractAnswersFromImage(examId: string, studentId: string) {
  return useMutation({
    mutationFn: (imageFile: File) => sheetsApi.extractFromImage(examId, studentId, imageFile),
  });
}

export function useExtractAnswersWithAi(examId: string, studentId: string) {
  return useMutation({
    mutationFn: (imageFile: File) => sheetsApi.extractWithAi(examId, studentId, imageFile),
  });
}

export function useExtractAnswersWithAiMulti(examId: string, studentId: string) {
  return useMutation({
    mutationFn: (imageFiles: File[]) =>
      sheetsApi.extractWithAiMulti(examId, studentId, imageFiles),
  });
}

export function useExtractAnswersFromPdf(examId: string, studentId: string) {
  return useMutation({
    mutationFn: (pdfFile: File) => sheetsApi.extractFromPdf(examId, studentId, pdfFile),
  });
}

export function useImportAnswersCsv(examId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (csvFile: File) => sheetsApi.importCsv(examId, csvFile),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["exams", examId, "sheets"] });
      queryClient.invalidateQueries({ queryKey: ["exams", examId, "processing-status"] });
    },
  });
}
