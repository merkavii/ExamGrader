// * ==============================================================================
// *                          API: Sheets (Answers)
// * ==============================================================================
// ? منطبق با app/routers/sheets.py

import { apiRequest, apiUpload } from "./client";
import type { AnswerSheetExtractionResult, SheetStatus, StudentAnswer } from "@/types/domain";
import type { SheetSubmitRequest } from "@/types/requests";

export const sheetsApi = {
  submitAnswers: (examId: string, studentId: string, payload: SheetSubmitRequest) =>
    apiRequest<StudentAnswer[]>(`/exams/${examId}/students/${studentId}/answers`, {
      method: "POST",
      body: payload,
    }),

  getAnswers: (examId: string, studentId: string) =>
    apiRequest<StudentAnswer[]>(`/exams/${examId}/students/${studentId}/answers`),

  listStatuses: (examId: string) => apiRequest<SheetStatus[]>(`/exams/${examId}/sheets`),

  // ? فقط پیشنهاد برمی‌گرداند - هیچ‌چیز در Backend ذخیره نمی‌شود (طبق طراحی
  // ! endpoint واقعی). ثبت نهایی همچنان با submitAnswers بالا انجام می‌شود.
  extractFromImage: (examId: string, studentId: string, imageFile: File) => {
    const formData = new FormData();
    formData.append("image", imageFile);
    return apiUpload<AnswerSheetExtractionResult>(
      `/exams/${examId}/students/${studentId}/answers/extract-from-image`,
      formData
    );
  },
};
