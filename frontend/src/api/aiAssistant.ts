// * ==============================================================================
// *                     API: AI Exam & Question Assistant
// * ==============================================================================

import { apiRequest, apiUpload } from "./client";
import type { CorrectAnswer, QuestionType, Rubric } from "@/types/domain";

export type AIDifficulty = "easy" | "medium" | "hard";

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
}

export interface AIGenerateExamPayload {
  title?: string | null;
  topic?: string | null;
  source_text?: string | null;
  grade_level?: string | null;
  difficulty?: AIDifficulty;
  question_counts: Partial<Record<QuestionType, number>>;
}

export const aiAssistantApi = {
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
