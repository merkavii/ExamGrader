// * ==============================================================================
// *                          API: Sheets (Answers)
// * ==============================================================================

import { apiRequest, apiUpload } from "./client";
import type {
  AnswerSheetExtractionResult,
  CSVImportSummary,
  PDFExtractionResult,
  SheetStatus,
  StudentAnswer,
} from "@/types/domain";
import type { SheetSubmitRequest } from "@/types/requests";

export interface SheetQRDetectionResult {
  detected: boolean;
  exam_id: string | null;
  exam_title: string | null;
  student_id: string | null;
  student_full_name: string | null;
  message: string;
}

export const sheetsApi = {
  detectQr: (file: File) => {
    const formData = new FormData();
    formData.append("file", file);
    return apiUpload<SheetQRDetectionResult>("/sheets/detect-qr", formData);
  },

  submitAnswers: (examId: string, studentId: string, payload: SheetSubmitRequest) =>
    apiRequest<StudentAnswer[]>(`/exams/${examId}/students/${studentId}/answers`, {
      method: "POST",
      body: payload,
    }),

  getAnswers: (examId: string, studentId: string) =>
    apiRequest<StudentAnswer[]>(`/exams/${examId}/students/${studentId}/answers`),

  listStatuses: (examId: string) => apiRequest<SheetStatus[]>(`/exams/${examId}/sheets`),

  extractFromImage: (examId: string, studentId: string, imageFile: File) => {
    const formData = new FormData();
    formData.append("image", imageFile);
    return apiUpload<AnswerSheetExtractionResult>(
      `/exams/${examId}/students/${studentId}/answers/extract-from-image`,
      formData
    );
  },

  extractWithAi: (examId: string, studentId: string, imageFile: File) => {
    const formData = new FormData();
    formData.append("image", imageFile);
    return apiUpload<AnswerSheetExtractionResult>(
      `/exams/${examId}/students/${studentId}/answers/extract-with-ai`,
      formData
    );
  },

  extractWithAiMulti: (examId: string, studentId: string, imageFiles: File[]) => {
    const formData = new FormData();
    imageFiles.forEach((file) => formData.append("images", file));
    return apiUpload<AnswerSheetExtractionResult>(
      `/exams/${examId}/students/${studentId}/answers/extract-with-ai-multi`,
      formData
    );
  },

  extractFromPdf: (examId: string, studentId: string, pdfFile: File) => {
    const formData = new FormData();
    formData.append("pdf", pdfFile);
    return apiUpload<PDFExtractionResult>(
      `/exams/${examId}/students/${studentId}/answers/extract-from-pdf`,
      formData
    );
  },

  importCsv: (examId: string, csvFile: File) => {
    const formData = new FormData();
    formData.append("file", csvFile);
    return apiUpload<CSVImportSummary>(`/exams/${examId}/import-csv`, formData);
  },
};
