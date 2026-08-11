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
      queryClient.invalidateQueries({
        queryKey: ["exams", examId, "students", studentId, "answers"],
      });
    },
  });
}

export function useExtractAnswersFromImage(examId: string, studentId: string) {
  // ? عمداً Mutation است نه Query - نتیجه استخراج به فایل آپلودشده وابسته است
  // ? و نباید کش/دوباره‌استفاده شود؛ هیچ داده‌ای هم در Backend تغییر نمی‌کند
  // ? پس invalidateQueries لازم نیست.
  return useMutation({
    mutationFn: (imageFile: File) => sheetsApi.extractFromImage(examId, studentId, imageFile),
  });
}
