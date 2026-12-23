// * ==============================================================================
// *                     API: AI Exam & Question Assistant
// * ==============================================================================

import { apiRequest, apiUpload } from "./client";
import type { CorrectAnswer, QuestionType, Rubric } from "@/types/domain";

export type AIDifficulty = "easy" | "medium" | "hard";
export type AIProviderId = "ollama" | "gemini" | "groq" | "deepseek" | "kilo";
export type AIPlanTier = "free" | "pro" | "school";

export interface AIModelOption {
  id: string;
  provider: AIProviderId;
  model_name: string;
  label: string;
  provider_label: string;
  description: string;
  min_plan: AIPlanTier;
  badge?: string | null;
  configured: boolean;
  available: boolean;
  allowed: boolean;
  reason?: string | null;
}

export interface AIModelsResponse {
  effective_plan: AIPlanTier;
  is_unrestricted: boolean;
  models: AIModelOption[];
  default_model_id?: string | null;
}

export interface ExtractedSourceText {
  text: string;
  source_type: "pdf" | "image";
  page_count: number;
  char_count: number;
  truncated: boolean;
}

export interface AIQuestionDraft {
  question_text: string;
  question_type: QuestionType;
  correct_answer: CorrectAnswer;
  max_score: number;
  numeric_tolerance?: number | null;
  rubric?: Rubric | null;
  options?: string[] | null;
  topic?: string | null;
  warnings: string[];
}

export interface AIQuestionImprovement {
  improved: AIQuestionDraft;
  changes_summary: string[];
}

export interface AIExamDraft {
  title: string;
  questions: AIQuestionDraft[];
  warnings: string[];
}

export interface AIGenerateQuestionPayload {
  question_type: QuestionType;
  topic?: string | null;
  source_text?: string | null;
  grade_level?: string | null;
  difficulty?: AIDifficulty;
  max_score?: number | null;
  model_id?: string | null;
  plan?: AIPlanTier | null;
}

export interface AIImproveQuestionPayload {
  question_text: string;
  question_type: QuestionType;
  correct_answer: CorrectAnswer;
  max_score: number;
  options?: string[] | null;
  numeric_tolerance?: number | null;
  rubric?: Rubric | null;
  topic?: string | null;
  instructions?: string | null;
  model_id?: string | null;
  plan?: AIPlanTier | null;
}

export interface AIGenerateExamPayload {
  title?: string | null;
  topic?: string | null;
  source_text?: string | null;
  grade_level?: string | null;
  difficulty?: AIDifficulty;
  question_counts: Partial<Record<QuestionType, number>>;
  model_id?: string | null;
  plan?: AIPlanTier | null;
}

export const aiAssistantApi = {
  listModels: (plan?: AIPlanTier | null, refresh = false) => {
    const params = new URLSearchParams();
    if (plan) params.set("plan", plan);
    if (refresh) params.set("refresh", "true");
    const qs = params.toString();
    return apiRequest<AIModelsResponse>(`/ai/models${qs ? `?${qs}` : ""}`);
  },

  extractSource: (file: File) => {
    const formData = new FormData();
    formData.append("file", file);
    return apiUpload<ExtractedSourceText>("/ai/extract-source", formData);
  },

  generateQuestion: (payload: AIGenerateQuestionPayload) =>
    apiRequest<AIQuestionDraft>("/ai/generate-question", { method: "POST", body: payload }),

  improveQuestion: (payload: AIImproveQuestionPayload) =>
    apiRequest<AIQuestionImprovement>("/ai/improve-question", { method: "POST", body: payload }),

  generateExam: (payload: AIGenerateExamPayload) =>
    apiRequest<AIExamDraft>("/ai/generate-exam", { method: "POST", body: payload }),
};
