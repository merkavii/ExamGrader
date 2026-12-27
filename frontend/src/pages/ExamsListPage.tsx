// * ==============================================================================
// *                            ExamsListPage
// * ==============================================================================
// ? Endpoint: GET /exams, DELETE /exams/{id}

import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Clock, Copy, FileText, Lock, Plus, Search, Sparkles, Trash2, Users } from "lucide-react";
import { toast } from "sonner";
import { ApiError } from "@/api/client";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { PageHeader } from "@/components/common/PageHeader";
import { EmptyState, ErrorState } from "@/components/common/StateViews";
import { CardGridSkeleton } from "@/components/ui/skeleton";
import { useClasses } from "@/hooks/useClasses";
import { useDeleteExam, useExams } from "@/hooks/useExams";

export function ExamsListPage() {
  const [search, setSearch] = useState("");
  const { data: exams, isLoading, isError, error } = useExams(search);
  const { data: classes } = useClasses();
  const deleteExam = useDeleteExam();

  const classMap = useMemo(() => {
    const map = new Map<string, string>();
    classes?.forEach((c) => map.set(c.id, c.name));
    return map;
  }, [classes]);

  async function copyShareLink(shareToken: string) {
    const url = `${window.location.origin}/exam-portal/${shareToken}`;
    try {
      await navigator.clipboard.writeText(url);
      toast.success("لینک یکتای آزمون کپی شد");
    } catch {
      toast.info(url);
    }
  }

  function handleDelete(examId: string, title: string) {
    if (
      !window.confirm(
        `آیا از حذف آزمون «${title}» مطمئن هستید؟ (اگر دانش‌آموزی شرکت کرده باشد، تاریخچه او حفظ می‌شود.)`
      )
    ) {
      return;
    }
    deleteExam.mutate(examId, {
      onSuccess: () => toast.success("آزمون حذف شد"),
      onError: (err) => toast.error(err instanceof ApiError ? err.detail : "خطا در حذف آزمون"),
    });
  }

  return (
    <div>
      <PageHeader
        title="مدیریت آزمون‌ها"
        description="آزمون‌های ساخته‌شده، تنظیمات زمان/رمز، لینک یکتا و جست‌وجو"
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button variant="outline" asChild className="gap-1.5">
              <Link to="/exams/ai-builder">
                <Sparkles className="h-4 w-4 text-primary" />
                ساخت آزمون با AI
              </Link>
            </Button>
            <Button asChild>
              <Link to="/exams/new">
                <Plus className="h-4 w-4" />
                آزمون جدید
              </Link>
            </Button>
          </div>
        }
      />

      <div className="relative mb-4 max-w-sm">
        <Search className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
        <Input
          placeholder="جست‌وجو در عنوان آزمون..."
          className="pr-9"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </div>

      {isLoading && <CardGridSkeleton count={6} cols={3} label="در حال بارگذاری آزمون‌ها..." />}
      {isError && <ErrorState error={error} />}

      {exams && exams.length === 0 && (
        <EmptyState
          title={search.trim() ? "آزمونی یافت نشد" : "هنوز آزمونی ساخته نشده"}
          description={
            search.trim()
              ? "عبارت جست‌وجو را تغییر دهید."
              : "اولین آزمون را با دکمه بالا بسازید."
          }
        />
      )}

      {exams && exams.length > 0 && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {exams.map((exam) => (
            <Card
              key={exam.id}
              className="group relative flex flex-col justify-between transition-all hover:border-primary/50 hover:bg-accent/30 hover:shadow-md focus-within:ring-2 focus-within:ring-ring"
            >
              <CardContent className="space-y-3 p-5">
                <div className="flex items-start justify-between gap-2">
                  <Link
                    to={`/exams/${exam.id}`}
                    className="font-semibold text-foreground after:absolute after:inset-0 focus-visible:outline-none"
                  >
                    {exam.title}
                  </Link>
                  <Badge variant="secondary" className="relative z-10 flex shrink-0 items-center gap-1">
                    <FileText className="h-3 w-3" />
                    {exam.questions.length} سؤال
                  </Badge>
                </div>

                <div className="flex flex-wrap gap-1.5 text-xs">
                  {exam.duration_minutes && (
                    <Badge variant="outline" className="gap-1">
                      <Clock className="h-3 w-3" />
                      {exam.duration_minutes} دقیقه
                    </Badge>
                  )}
                  {exam.has_password && (
                    <Badge variant="outline" className="gap-1">
                      <Lock className="h-3 w-3" />
                      رمزدار
                    </Badge>
                  )}
                  {exam.target_class_id && (
                    <Badge variant="outline" className="gap-1">
                      <Users className="h-3 w-3" />
                      {classMap.get(exam.target_class_id) ?? "کلاس خاص"}
                    </Badge>
                  )}
                </div>

                <p className="text-xs text-muted-foreground">
                  {new Date(exam.created_at).toLocaleDateString("fa-IR")}
                </p>

                <div className="relative z-10 flex items-center justify-between gap-2 border-t pt-3">
                  <Button
                    variant="outline"
                    size="sm"
                    className="gap-1 text-xs"
                    onClick={() => copyShareLink(exam.share_token)}
                  >
                    <Copy className="h-3.5 w-3.5" />
                    کپی لینک آزمون
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="h-8 w-8 text-muted-foreground hover:text-destructive"
                    onClick={() => handleDelete(exam.id, exam.title)}
                    title="حذف آزمون"
                    aria-label={`حذف آزمون ${exam.title}`}
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
