// * ==============================================================================
// *                          Hooks: Classes
// * ==============================================================================
// ? هر Hook فقط api/classes.ts را با TanStack Query بسته‌بندی می‌کند - هیچ
// ? منطق تجاری (محاسبه/تصمیم) اینجا نیست، فقط کش و وضعیت درخواست.

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { classesApi } from "@/api/classes";
import type {
  SchoolClassCreateRequest,
  SchoolClassUpdateRequest,
} from "@/types/requests";

export function useClasses(q?: string) {
  return useQuery({
    queryKey: ["classes", q ?? ""],
    queryFn: () => classesApi.list(q),
  });
}

export function useClass(classId: string | undefined) {
  return useQuery({
    queryKey: ["classes", classId],
    queryFn: () => classesApi.get(classId!),
    enabled: !!classId,
  });
}

export function useClassStudents(classId: string | undefined) {
  return useQuery({
    queryKey: ["classes", classId, "students"],
    queryFn: () => classesApi.listStudents(classId!),
    enabled: !!classId,
  });
}

export function useCreateClass() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: SchoolClassCreateRequest) => classesApi.create(payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["classes"] });
    },
  });
}

export function useUpdateClass(classId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: SchoolClassUpdateRequest) => classesApi.update(classId, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["classes"] });
      queryClient.invalidateQueries({ queryKey: ["classes", classId] });
    },
  });
}

export function useDeleteClass() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (classId: string) => classesApi.delete(classId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["classes"] });
      queryClient.invalidateQueries({ queryKey: ["exams"] });
    },
  });
}

export function useAssignStudentToClass(classId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (studentId: string) =>
      classesApi.assignStudent(classId, { student_id: studentId }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["classes", classId, "students"] });
      queryClient.invalidateQueries({ queryKey: ["students"] });
    },
  });
}

export function useRemoveStudentFromClass(classId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (studentId: string) => classesApi.removeStudent(classId, studentId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["classes", classId, "students"] });
      queryClient.invalidateQueries({ queryKey: ["students"] });
    },
  });
}
