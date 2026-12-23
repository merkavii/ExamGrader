// * ==============================================================================
// *                       Hooks: Question Bank
// * ==============================================================================

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { questionBankApi } from "@/api/questionBank";
import type { QuestionBankCreatePayload } from "@/api/questionBank";

export function useQuestionBank(params?: { q?: string; question_type?: string; topic?: string }) {
  return useQuery({
    queryKey: ["question-bank", params?.q ?? "", params?.question_type ?? "", params?.topic ?? ""],
    queryFn: () => questionBankApi.list(params),
  });
}

export function useSaveToQuestionBank() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: QuestionBankCreatePayload) => questionBankApi.create(payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["question-bank"] });
    },
  });
}

export function useDeleteQuestionBankItem() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (itemId: string) => questionBankApi.remove(itemId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["question-bank"] });
    },
  });
}

export function useAddBankItemToExam() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ itemId, examId }: { itemId: string; examId: string }) =>
      questionBankApi.addToExam(itemId, examId),
    onSuccess: (_, { examId }) => {
      queryClient.invalidateQueries({ queryKey: ["question-bank"] });
      queryClient.invalidateQueries({ queryKey: ["exams", examId] });
      queryClient.invalidateQueries({ queryKey: ["exams"] });
    },
  });
}
