// * ==============================================================================
// *                     Hooks: AI Exam & Question Assistant
// * ==============================================================================

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { aiAssistantApi } from "@/api/aiAssistant";
import type {
  AIGenerateExamPayload,
  AIGenerateQuestionPayload,
  AIImproveQuestionPayload,
  AIPlanTier,
} from "@/api/aiAssistant";

export function getSavedTeacherPlan(userId?: string): AIPlanTier {
  try {
    const raw = localStorage.getItem(`exam_grader_teacher_plan_${userId ?? "default"}`);
    if (raw === "free" || raw === "pro" || raw === "school") return raw;
  } catch {
    // ignore storage errors
  }
  return "free";
}

export function useAiModels(plan?: AIPlanTier | null, enabled = true) {
  return useQuery({
    queryKey: ["ai", "models", plan ?? "free"],
    queryFn: () => aiAssistantApi.listModels(plan, false),
    enabled,
    staleTime: 60_000,
  });
}

export function useRefreshAiModels(plan?: AIPlanTier | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => aiAssistantApi.listModels(plan, true),
    onSuccess: (data) => {
      queryClient.setQueryData(["ai", "models", plan ?? "free"], data);
    },
  });
}

export function useExtractAiSource() {
  return useMutation({
    mutationFn: (file: File) => aiAssistantApi.extractSource(file),
  });
}

export function useGenerateAiQuestion() {
  return useMutation({
    mutationFn: (payload: AIGenerateQuestionPayload) => aiAssistantApi.generateQuestion(payload),
  });
}

export function useImproveAiQuestion() {
  return useMutation({
    mutationFn: (payload: AIImproveQuestionPayload) => aiAssistantApi.improveQuestion(payload),
  });
}

export function useGenerateAiExam() {
  return useMutation({
    mutationFn: (payload: AIGenerateExamPayload) => aiAssistantApi.generateExam(payload),
  });
}
