// * ==============================================================================
// *                          Hooks: Exams / Questions
// * ==============================================================================

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { examsApi } from "@/api/exams";
import type { PrintableExamParams } from "@/api/exams";
import type {
  ExamCreateRequest,
  ExamUpdateRequest,
  QuestionCreateRequest,
  QuestionUpdateRequest,
} from "@/types/requests";
import type { QuestionImage } from "@/types/domain";

export function useExams(q?: string) {
  return useQuery({
    queryKey: ["exams", q ?? ""],
    queryFn: () => examsApi.list(q),
  });
}

export function useExam(examId: string | undefined) {
  return useQuery({
    queryKey: ["exams", examId],
    queryFn: () => examsApi.get(examId!),
    enabled: !!examId,
  });
}

export function useCreateExam() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: ExamCreateRequest) => examsApi.create(payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["exams"] });
    },
  });
}

export function useUpdateExam(examId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: ExamUpdateRequest) => examsApi.update(examId, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["exams"] });
      queryClient.invalidateQueries({ queryKey: ["exams", examId] });
    },
  });
}

export function usePublishExamResults(examId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (publish: boolean) => examsApi.publishResults(examId, publish),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["exams"] });
      queryClient.invalidateQueries({ queryKey: ["exams", examId] });
    },
  });
}

export function useAddQuestion(examId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: QuestionCreateRequest) => examsApi.addQuestion(examId, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["exams", examId] });
    },
  });
}

export function useUpdateQuestion(examId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      questionId,
      payload,
    }: {
      questionId: string;
      payload: QuestionUpdateRequest;
    }) => examsApi.updateQuestion(examId, questionId, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["exams", examId] });
      queryClient.invalidateQueries({ queryKey: ["exams", examId, "printable"] });
    },
  });
}

export function useDeleteQuestion(examId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (questionId: string) => examsApi.deleteQuestion(examId, questionId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["exams", examId] });
      queryClient.invalidateQueries({ queryKey: ["exams", examId, "printable"] });
    },
  });
}

export function useDeleteExam() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (examId: string) => examsApi.delete(examId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["exams"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-stats"] });
    },
  });
}

export function usePrintableExamPreview(
  examId: string | undefined,
  params: PrintableExamParams,
  enabled = true
) {
  return useQuery({
    queryKey: ["exams", examId, "printable", params],
    queryFn: () => examsApi.previewPrintable(examId!, params),
    enabled: !!examId && enabled,
  });
}

export function useUploadQuestionImage() {
  return useMutation({
    mutationFn: (imageFile: File) => examsApi.uploadQuestionImage(imageFile),
  });
}

export function useUpdateQuestionImage(examId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      questionId,
      image,
    }: {
      questionId: string;
      image: QuestionImage | null;
    }) => examsApi.updateQuestionImage(examId, questionId, image),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["exams", examId] });
      queryClient.invalidateQueries({ queryKey: ["exams", examId, "printable"] });
    },
  });
}
