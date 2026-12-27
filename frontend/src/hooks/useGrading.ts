// * ==============================================================================
// *                          Hooks: Grading
// * ==============================================================================

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { gradingApi } from "@/api/grading";

export function useGradeSingleSheet(examId: string, studentId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => gradingApi.gradeSingleSheet(examId, studentId),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ["exams", examId, "students", studentId, "results"],
      });
      queryClient.invalidateQueries({ queryKey: ["exams", examId, "results"] });
      queryClient.invalidateQueries({ queryKey: ["exams", examId, "sheets"] });
      queryClient.invalidateQueries({ queryKey: ["exams", examId, "processing-status"] });
      queryClient.invalidateQueries({ queryKey: ["exams", examId, "history"] });
      queryClient.invalidateQueries({ queryKey: ["review-queue"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-stats"] });
      queryClient.invalidateQueries({ queryKey: ["exams", examId, "analytics"] });
    },
  });
}

async function pollGradeJobUntilDone(examId: string, jobId: string): Promise<void> {
  const maxPolls = 180; // ~3 minutes max
  for (let i = 0; i < maxPolls; i++) {
    const job = await gradingApi.getGradeJobStatus(examId, jobId);
    if (job.status === "completed") return;
    if (job.status === "failed") {
      throw new Error(job.error || "خطا در تصحیح غیرهمزمان برگه‌ها");
    }
    await new Promise((resolve) => window.setTimeout(resolve, 1000));
  }
  throw new Error("زمان انتظار برای تکمیل تصحیح به پایان رسید؛ لطفاً کمی بعد صفحه را بررسی کنید.");
}

export function useGradeAllSheets(examId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      const job = await gradingApi.startGradeAllAsync(examId);
      if (job.status === "queued" || job.status === "running") {
        await pollGradeJobUntilDone(examId, job.job_id);
      }
      return job;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["exams", examId, "results"] });
      queryClient.invalidateQueries({ queryKey: ["exams", examId, "sheets"] });
      queryClient.invalidateQueries({ queryKey: ["exams", examId, "processing-status"] });
      queryClient.invalidateQueries({ queryKey: ["exams", examId, "history"] });
      queryClient.invalidateQueries({ queryKey: ["review-queue"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-stats"] });
      queryClient.invalidateQueries({ queryKey: ["exams", examId, "analytics"] });
    },
  });
}

export function useStudentResults(examId: string | undefined, studentId: string | undefined) {
  return useQuery({
    queryKey: ["exams", examId, "students", studentId, "results"],
    queryFn: () => gradingApi.getStudentResults(examId!, studentId!),
    enabled: !!examId && !!studentId,
  });
}

export function useExamResults(examId: string | undefined) {
  return useQuery({
    queryKey: ["exams", examId, "results"],
    queryFn: () => gradingApi.getExamResults(examId!),
    enabled: !!examId,
  });
}

export function useExamProcessingStatus(examId: string | undefined) {
  return useQuery({
    queryKey: ["exams", examId, "processing-status"],
    queryFn: () => gradingApi.getProcessingStatus(examId!),
    enabled: !!examId,
  });
}

export function useExamHistory(examId: string | undefined) {
  return useQuery({
    queryKey: ["exams", examId, "history"],
    queryFn: () => gradingApi.getHistory(examId!),
    enabled: !!examId,
  });
}

export function usePublishSelectedStudents(examId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ studentIds, publish }: { studentIds: string[]; publish: boolean }) =>
      gradingApi.publishStudents(examId, studentIds, publish),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["exams", examId, "processing-status"] });
      queryClient.invalidateQueries({ queryKey: ["exams", examId] });
    },
  });
}
