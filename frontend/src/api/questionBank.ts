// * ==============================================================================
// *                         API: Question Bank
// * ==============================================================================

import { apiRequest } from "./client";
import type {
  CorrectAnswer,
  Question,
  QuestionImage,
  QuestionType,
  Rubric,
} from "@/types/domain";

export interface QuestionBankItem {
  id: string;
  owner_teacher_id?: string | null;
  question_text: string;
  question_type: QuestionType;
  correct_answer: CorrectAnswer;
  max_score: number;
  numeric_tolerance?: number | null;
  rubric?: Rubric | null;
  options?: string[] | null;
  image?: QuestionImage | null;
  topic?: string | null;
  usage_count: number;
  created_at: string;
}

export interface QuestionBankCreatePayload {
  question_text: string;
  question_type: QuestionType;
  correct_answer: CorrectAnswer;
  max_score: number;
  numeric_tolerance?: number | null;
  rubric?: Rubric | null;
  options?: string[] | null;
  image?: QuestionImage | null;
  topic?: string | null;
}

export const questionBankApi = {
  list: (params?: { q?: string; question_type?: string; topic?: string }) => {
    const sp = new URLSearchParams();
    if (params?.q?.trim()) sp.set("q", params.q.trim());
    if (params?.question_type) sp.set("question_type", params.question_type);
    if (params?.topic?.trim()) sp.set("topic", params.topic.trim());
    const qs = sp.toString();
    return apiRequest<QuestionBankItem[]>(`/question-bank${qs ? `?${qs}` : ""}`);
  },

  create: (payload: QuestionBankCreatePayload) =>
    apiRequest<QuestionBankItem>("/question-bank", { method: "POST", body: payload }),

  remove: (itemId: string) =>
    apiRequest<void>(`/question-bank/${itemId}`, { method: "DELETE" }),

  addToExam: (itemId: string, examId: string) =>
    apiRequest<Question>(`/question-bank/${itemId}/add-to-exam/${examId}`, {
      method: "POST",
    }),
};
