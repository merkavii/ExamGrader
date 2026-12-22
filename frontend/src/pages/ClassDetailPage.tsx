// * ==============================================================================
// *                            ClassDetailPage
// * ==============================================================================
// ? Endpoint ها: GET/PATCH/DELETE /classes/{id}, POST/DELETE /classes/{id}/students

import { useMemo, useState } from "react";
import type { FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Pencil, Search, Trash2, UserMinus, UserPlus } from "lucide-react";
import { toast } from "sonner";
import { ApiError } from "@/api/client";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { PageHeader } from "@/components/common/PageHeader";
import { EmptyState, ErrorState, LoadingState } from "@/components/common/StateViews";
import {
  useAssignStudentToClass,
  useClass,
  useClassStudents,
  useDeleteClass,
  useRemoveStudentFromClass,
  useUpdateClass,
} from "@/hooks/useClasses";
import { useStudents } from "@/hooks/useStudents";

export function ClassDetailPage() {
  const { classId } = useParams<{ classId: string }>();
  const navigate = useNavigate();

  const { data: schoolClass, isLoading: classLoading, isError: classError, error: classErr } =
    useClass(classId);
  const { data: members, isLoading: studentsLoading } = useClassStudents(classId);
  const { data: allStudents } = useStudents();

  const updateClass = useUpdateClass(classId ?? "");
  const deleteClass = useDeleteClass();
  const assignStudent = useAssignStudentToClass(classId ?? "");
  const removeStudent = useRemoveStudentFromClass(classId ?? "");

  const [editOpen, setEditOpen] = useState(false);
  const [editName, setEditName] = useState("");
  const [editYear, setEditYear] = useState("");
  const [studentSearch, setStudentSearch] = useState("");

  const memberIds = useMemo(() => new Set((members ?? []).map((s) => s.id)), [members]);

  const availableStudents = useMemo(() => {
    const query = studentSearch.trim().toLowerCase();
    return (allStudents ?? [])
      .filter((s) => !memberIds.has(s.id))
      .filter((s) => {
        if (!query) return true;
        return (
          s.full_name.toLowerCase().includes(query) ||
          (s.username ?? "").toLowerCase().includes(query) ||
          (s.student_code ?? "").toLowerCase().includes(query)
        );
      });
  }, [allStudents, memberIds, studentSearch]);

  if (classLoading) return <LoadingState />;
  if (classError) return <ErrorState error={classErr} />;
  if (!schoolClass || !classId) return null;

  function openEditDialog() {
    if (!schoolClass) return;
    setEditName(schoolClass.name);
    setEditYear(schoolClass.academic_year ?? "");
    setEditOpen(true);
  }

  function handleSaveEdit(e: FormEvent) {
    e.preventDefault();
    if (!editName.trim()) return;
    updateClass.mutate(
      { name: editName.trim(), academic_year: editYear.trim() || null },
      {
        onSuccess: () => {
          toast.success("مشخصات کلاس به‌روزرسانی شد");
          setEditOpen(false);
        },
        onError: (err) => toast.error(err instanceof ApiError ? err.detail : "خطا در ویرایش کلاس"),
      }
    );
  }

  function handleDeleteClass() {
    if (!schoolClass) return;
    if (!window.confirm(`آیا از حذف کلاس «${schoolClass.name}» مطمئن هستید؟`)) return;
    deleteClass.mutate(schoolClass.id, {
      onSuccess: () => {
        toast.success("کلاس حذف شد");
        navigate("/classes");
      },
      onError: (err) => toast.error(err instanceof ApiError ? err.detail : "خطا در حذف کلاس"),
    });
  }

  function handleAssign(studentId: string) {
    assignStudent.mutate(studentId, {
      onSuccess: () => toast.success("دانش‌آموز به کلاس اضافه شد"),
      onError: (err) => toast.error(err instanceof ApiError ? err.detail : "خطا در افزودن به کلاس"),
    });
  }

  function handleRemove(studentId: string) {
    removeStudent.mutate(studentId, {
      onSuccess: () => toast.success("دانش‌آموز از کلاس خارج شد"),
      onError: (err) => toast.error(err instanceof ApiError ? err.detail : "خطا در حذف از کلاس"),
    });
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={schoolClass.name}
        description={
          schoolClass.academic_year ? `سال تحصیلی ${schoolClass.academic_year}` : undefined
        }
        actions={
          <div className="flex items-center gap-2">
            <Dialog open={editOpen} onOpenChange={setEditOpen}>
              <DialogTrigger asChild>
                <Button variant="outline" size="sm" onClick={openEditDialog}>
                  <Pencil className="h-4 w-4" />
                  ویرایش کلاس
                </Button>
              </DialogTrigger>
              <DialogContent>
                <DialogHeader>
                  <DialogTitle>ویرایش کلاس</DialogTitle>
                </DialogHeader>
                <form onSubmit={handleSaveEdit} className="space-y-4">
                  <div className="space-y-2">
                    <Label htmlFor="edit-class-name">نام کلاس</Label>
                    <Input
                      id="edit-class-name"
                      value={editName}
                      onChange={(e) => setEditName(e.target.value)}
                      required
                    />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="edit-class-year">سال تحصیلی (اختیاری)</Label>
                    <Input
                      id="edit-class-year"
                      value={editYear}
                      onChange={(e) => setEditYear(e.target.value)}
                    />
                  </div>
                  <DialogFooter>
                    <Button type="submit" disabled={updateClass.isPending}>
                      {updateClass.isPending ? "در حال ذخیره..." : "ذخیره تغییرات"}
                    </Button>
                  </DialogFooter>
                </form>
              </DialogContent>
            </Dialog>

            <Button
              variant="destructive"
              size="sm"
              onClick={handleDeleteClass}
              disabled={deleteClass.isPending}
            >
              <Trash2 className="h-4 w-4" />
              حذف کلاس
            </Button>
          </div>
        }
      />

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-3 lg:col-span-2">
          <h2 className="text-sm font-semibold text-muted-foreground">
            دانش‌آموزان عضو کلاس ({members?.length ?? 0})
          </h2>

          {studentsLoading && <LoadingState />}

          {members && members.length === 0 && (
            <EmptyState
              title="هنوز دانش‌آموزی در این کلاس نیست"
              description="از کادر کنار می‌توانید دانش‌آموزان متصل‌شده را به این کلاس اضافه کنید."
            />
          )}

          {members && members.length > 0 && (
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              {members.map((student) => (
                <Card key={student.id}>
                  <CardContent className="flex items-center justify-between gap-2 p-4">
                    <div className="min-w-0">
                      <Link
                        to={`/students/${student.id}`}
                        className="block truncate font-medium hover:underline"
                      >
                        {student.full_name}
                      </Link>
                      <div className="mt-1 flex flex-wrap gap-1.5">
                        {student.username && (
                          <Badge variant="secondary" dir="ltr">
                            @{student.username}
                          </Badge>
                        )}
                        {student.student_code && (
                          <Badge variant="outline" dir="ltr">
                            {student.student_code}
                          </Badge>
                        )}
                      </div>
                    </div>
                    <Button
                      size="sm"
                      variant="ghost"
                      className="text-muted-foreground hover:text-destructive"
                      onClick={() => handleRemove(student.id)}
                      disabled={removeStudent.isPending}
                      title="حذف از کلاس"
                    >
                      <UserMinus className="h-4 w-4" />
                    </Button>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </div>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <UserPlus className="h-4 w-4 text-primary" />
              افزودن دانش‌آموز به کلاس
            </CardTitle>
            <CardDescription>
              دانش‌آموزان متصل‌شده به شما را جست‌وجو و به این کلاس اضافه کنید.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="relative">
              <Search className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                placeholder="نام، @username یا کد..."
                className="pr-9"
                value={studentSearch}
                onChange={(e) => setStudentSearch(e.target.value)}
              />
            </div>

            {availableStudents.length === 0 ? (
              <p className="text-xs text-muted-foreground">
                دانش‌آموز جدیدی برای افزودن وجود ندارد. ابتدا از بخش «ارتباطات» دانش‌آموزان را متصل کنید.
              </p>
            ) : (
              <div className="max-h-72 space-y-2 overflow-y-auto">
                {availableStudents.map((student) => (
                  <div
                    key={student.id}
                    className="flex items-center justify-between gap-2 rounded-md border p-2.5 text-sm"
                  >
                    <div className="min-w-0">
                      <p className="truncate font-medium">{student.full_name}</p>
                      <p className="text-xs text-muted-foreground" dir="ltr">
                        {student.username ? `@${student.username}` : ""}{" "}
                        {student.student_code ?? ""}
                      </p>
                    </div>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => handleAssign(student.id)}
                      disabled={assignStudent.isPending}
                    >
                      افزودن
                    </Button>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
