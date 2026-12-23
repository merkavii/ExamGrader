// * ==============================================================================
// *                     Hooks: AI Exam & Question Assistant
// * ==============================================================================

import { useMutation } from "@tanstack/react-query";
import { aiAssistantApi } from "@/api/aiAssistant";
import type {
  AIGenerateExamPayload,
  AIGenerateQuestionPayload,
  AIImproveQuestionPayload,
} from "@/api/aiAssistant";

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
