// * ==============================================================================
// *                         Hooks: Grade Objections
// * ==============================================================================

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { objectionsApi } from "@/api/objections";

export function useTeacherObjections(examId?: string) {
  return useQuery({
    queryKey: ["objections", examId ?? "all"],
    queryFn: () => objectionsApi.listForTeacher(examId),
  });
}

export function useRespondObjection() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      objectionId,
      status,
      teacherNote,
    }: {
      objectionId: string;
      status: "resolved" | "rejected";
      teacherNote?: string | null;
    }) =>
      objectionsApi.respond(objectionId, {
        status,
        teacher_note: teacherNote?.trim() || null,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["objections"] });
    },
  });
}

export function useStudentExamObjections(examId: string | undefined) {
  return useQuery({
    queryKey: ["student", "history", examId, "objections"],
    queryFn: () => objectionsApi.listForStudentExam(examId!),
    enabled: Boolean(examId),
  });
}

export function useSubmitStudentObjection(examId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: { question_id?: string | null; reason?: string | null }) =>
      objectionsApi.submitForStudentExam(examId, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["student", "history", examId, "objections"] });
      queryClient.invalidateQueries({ queryKey: ["objections"] });
    },
  });
}
