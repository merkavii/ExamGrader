// * ==============================================================================
// *                          API: Exams / Questions
// * ==============================================================================

import { API_BASE_URL, apiRequest, apiUpload } from "./client";
import type {
  Exam,
  PrintableExamPreview,
  Question,
  QuestionImage,
  UploadedQuestionImage,
} from "@/types/domain";
import type {
  ExamCreateRequest,
  ExamUpdateRequest,
  QuestionCreateRequest,
  QuestionUpdateRequest,
} from "@/types/requests";

export interface PrintableExamParams {
  pageSize?: "a4" | "a5" | "letter";
  targetPages?: number | null;
  dpi?: number;
  includeHeader?: boolean;
  includeAnswerBoxes?: boolean;
  includeQr?: boolean;
  studentId?: string | null;
}

function buildPrintableQuery(params: PrintableExamParams): string {
  const sp = new URLSearchParams();
  if (params.pageSize) sp.set("page_size", params.pageSize);
  if (params.targetPages !== undefined && params.targetPages !== null) {
    sp.set("target_pages", String(params.targetPages));
  }
  if (params.dpi) sp.set("dpi", String(params.dpi));
  if (params.includeHeader !== undefined) sp.set("include_header", String(params.includeHeader));
  if (params.includeAnswerBoxes !== undefined) {
    sp.set("include_answer_boxes", String(params.includeAnswerBoxes));
  }
  if (params.includeQr !== undefined) sp.set("include_qr", String(params.includeQr));
  if (params.studentId) sp.set("student_id", params.studentId);
  const qs = sp.toString();
  return qs ? `?${qs}` : "";
}

export const examsApi = {
  list: (q?: string) =>
    apiRequest<Exam[]>("/exams", {
      params: { q: q?.trim() ? q.trim() : undefined },
    }),

  get: (examId: string) => apiRequest<Exam>(`/exams/${examId}`),

  create: (payload: ExamCreateRequest) =>
    apiRequest<Exam>("/exams", { method: "POST", body: payload }),

  update: (examId: string, payload: ExamUpdateRequest) =>
    apiRequest<Exam>(`/exams/${examId}`, { method: "PATCH", body: payload }),

  publishResults: (examId: string, publish: boolean) =>
    apiRequest<Exam>(`/exams/${examId}/publish`, { method: "POST", body: { publish } }),

  delete: (examId: string) =>
    apiRequest<void>(`/exams/${examId}`, { method: "DELETE" }),

  listQuestions: (examId: string) =>
    apiRequest<Question[]>(`/exams/${examId}/questions`),

  addQuestion: (examId: string, payload: QuestionCreateRequest) =>
    apiRequest<Question>(`/exams/${examId}/questions`, {
      method: "POST",
      body: payload,
    }),

  updateQuestion: (examId: string, questionId: string, payload: QuestionUpdateRequest) =>
    apiRequest<Question>(`/exams/${examId}/questions/${questionId}`, {
      method: "PATCH",
      body: payload,
    }),

  deleteQuestion: (examId: string, questionId: string) =>
    apiRequest<void>(`/exams/${examId}/questions/${questionId}`, {
      method: "DELETE",
    }),

  uploadQuestionImage: (imageFile: File) => {
    const formData = new FormData();
    formData.append("image", imageFile);
    return apiUpload<UploadedQuestionImage>("/exams/upload-question-image", formData);
  },

  updateQuestionImage: (examId: string, questionId: string, image: QuestionImage | null) =>
    apiRequest<Question>(`/exams/${examId}/questions/${questionId}/image`, {
      method: "PATCH",
      body: { image },
    }),

  previewPrintable: (examId: string, params: PrintableExamParams = {}) =>
    apiRequest<PrintableExamPreview>(
      `/exams/${examId}/printable/preview${buildPrintableQuery(params)}`
    ),

  getPrintablePageUrl: (examId: string, pageNumber: number, params: PrintableExamParams = {}) =>
    `${API_BASE_URL}/exams/${examId}/printable/page/${pageNumber}.png${buildPrintableQuery(params)}`,

  getPrintableZipUrl: (examId: string, params: PrintableExamParams = {}) =>
    `${API_BASE_URL}/exams/${examId}/printable/images.zip${buildPrintableQuery(params)}`,

  getPrintablePdfUrl: (examId: string, params: PrintableExamParams = {}) =>
    `${API_BASE_URL}/exams/${examId}/printable/pdf${buildPrintableQuery(params)}`,
};
