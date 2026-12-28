// * ==============================================================================
// *                            ExamsListPage
// * ==============================================================================
// ? Endpoint: GET /exams, DELETE /exams/{id}

import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowLeft,
  Clock,
  Copy,
  Eye,
  EyeOff,
  FileText,
  Lock,
  Plus,
  Search,
  Sparkles,
  Trash2,
  Users,
} from "lucide-react";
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
import { formatFaNumber } from "@/lib/formatNumber";

type ExamFilter = "all" | "published" | "draft" | "timed" | "locked";

export function ExamsListPage() {
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState<ExamFilter>("all");
  const { data: exams, isLoading, isError, error } = useExams(search);
  const { data: classes } = useClasses();
  const deleteExam = useDeleteExam();

  const classMap = useMemo(() => {
    const map = new Map<string, string>();
    classes?.forEach((c) => map.set(c.id, c.name));
    return map;
  }, [classes]);

  const stats = useMemo(() => {
    const list = exams ?? [];
    return {
      total: list.length,
      published: list.filter((e) => e.results_published).length,
      draft: list.filter((e) => !e.results_published).length,
      timed: list.filter((e) => Boolean(e.duration_minutes)).length,
      locked: list.filter((e) => e.has_password).length,
    };
  }, [exams]);

  const filteredExams = useMemo(() => {
    const list = exams ?? [];
    switch (filter) {
      case "published":
        return list.filter((e) => e.results_published);
      case "draft":
        return list.filter((e) => !e.results_published);
      case "timed":
        return list.filter((e) => Boolean(e.duration_minutes));
      case "locked":
        return list.filter((e) => e.has_password);
      default:
        return list;
    }
  }, [exams, filter]);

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

  const filterChips: Array<{ id: ExamFilter; label: string; count: number; dot: string }> = [
    { id: "all", label: "همه آزمون‌ها", count: stats.total, dot: "bg-zinc-400" },
    { id: "published", label: "منتشرشده", count: stats.published, dot: "bg-emerald-500" },
    { id: "draft", label: "مخفی / پیش‌نویس", count: stats.draft, dot: "bg-zinc-500" },
    { id: "timed", label: "زمان‌دار", count: stats.timed, dot: "bg-sky-400" },
    { id: "locked", label: "رمزدار", count: stats.locked, dot: "bg-amber-400" },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        title="مدیریت آزمون‌ها"
        description="مرور سریع وضعیت انتشار، زمان، رمز و دسترسی یک‌کلیک به هر آزمون"
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button variant="outline" asChild className="gap-1.5 border-primary/35 hover:bg-primary/10">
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

      {/* نوار جست‌وجو + فیلترهای رنگی سریع */}
      <div className="flex flex-col gap-3 rounded-xl border border-border bg-card p-3.5 sm:flex-row sm:items-center sm:justify-between">
        <div className="relative w-full sm:max-w-xs">
          <Search className="pointer-events-none absolute start-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            placeholder="جست‌وجو در عنوان آزمون..."
            aria-label="جست‌وجو در عنوان آزمون"
            className="ps-9"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {filterChips.map((chip) => {
            const active = filter === chip.id;
            return (
              <button
                key={chip.id}
                type="button"
                aria-pressed={active}
                onClick={() => setFilter(chip.id)}
                className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs font-medium transition-colors ${
                  active
                    ? "border-primary/60 bg-primary/15 text-foreground shadow-sm"
                    : "border-border bg-secondary/50 text-muted-foreground hover:bg-accent hover:text-foreground"
                }`}
              >
                <span className={`h-2 w-2 rounded-full ${chip.dot}`} aria-hidden="true" />
                <span>{chip.label}</span>
                <span className="rounded bg-background/70 px-1.5 py-0.5 text-[10px] font-bold">
                  {formatFaNumber(chip.count)}
                </span>
              </button>
            );
          })}
        </div>
      </div>

      {isLoading && <CardGridSkeleton count={6} cols={3} label="در حال بارگذاری آزمون‌ها..." />}
      {isError && <ErrorState error={error} />}

      {exams && filteredExams.length === 0 && (
        <EmptyState
          title={search.trim() || filter !== "all" ? "آزمونی با این فیلتر یافت نشد" : "هنوز آزمونی ساخته نشده"}
          description={
            search.trim() || filter !== "all"
              ? "فیلتر یا عبارت جست‌وجو را تغییر دهید."
              : "اولین آزمون را با دکمه بالا بسازید."
          }
        />
      )}

      {exams && filteredExams.length > 0 && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {filteredExams.map((exam) => {
            const totalPoints = exam.questions.reduce((acc, q) => acc + (q.max_score || 0), 0);
            const stripeColor = exam.results_published
              ? "from-emerald-500 to-teal-400"
              : exam.has_password
                ? "from-amber-400 to-orange-500"
                : exam.duration_minutes
                  ? "from-sky-400 to-cyan-500"
                  : "from-zinc-600 to-zinc-700";

            return (
              <Card
                key={exam.id}
                className="group relative flex flex-col justify-between overflow-hidden border-border/90 bg-card transition-all duration-200 hover:-translate-y-0.5 hover:border-primary/50 hover:shadow-lg hover:shadow-black/25 focus-within:ring-2 focus-within:ring-ring"
              >
                {/* نوار وضعیت باریک بالای کارت */}
                <div className={`h-1 w-full bg-gradient-to-l ${stripeColor}`} aria-hidden="true" />

                <CardContent className="flex flex-1 flex-col gap-3.5 p-5">
                  <div className="flex items-start justify-between gap-2">
                    <Link
                      to={`/exams/${exam.id}`}
                      className="line-clamp-2 text-[15px] font-bold leading-snug text-foreground transition-colors after:absolute after:inset-0 group-hover:text-primary focus-visible:outline-none"
                    >
                      {exam.title}
                    </Link>

                    <Badge
                      variant={exam.results_published ? "success" : "outline"}
                      className="relative z-10 shrink-0 gap-1 text-[11px]"
                    >
                      {exam.results_published ? (
                        <>
                          <Eye className="h-3 w-3" />
                          منتشرشده
                        </>
                      ) : (
                        <>
                          <EyeOff className="h-3 w-3" />
                          مخفی
                        </>
                      )}
                    </Badge>
                  </div>

                  {/* آمار کلیدی آزمون با کنتراست واضح */}
                  <div className="grid grid-cols-2 gap-2">
                    <div className="flex items-center gap-1.5 rounded-md border border-border/70 bg-secondary/50 px-2.5 py-1.5 text-xs">
                      <FileText className="h-3.5 w-3.5 text-primary" />
                      <span className="font-semibold text-foreground">
                        {formatFaNumber(exam.questions.length)}
                      </span>
                      <span className="text-muted-foreground">سؤال</span>
                    </div>
                    <div className="flex items-center gap-1.5 rounded-md border border-border/70 bg-secondary/50 px-2.5 py-1.5 text-xs">
                      <span className="h-2 w-2 rounded-full bg-emerald-400" aria-hidden="true" />
                      <span className="font-semibold text-foreground">
                        {formatFaNumber(totalPoints)}
                      </span>
                      <span className="text-muted-foreground">نمره</span>
                    </div>
                  </div>

                  <div className="flex flex-wrap gap-1.5 text-xs">
                    {exam.duration_minutes && (
                      <Badge
                        variant="outline"
                        className="gap-1 border-sky-500/35 bg-sky-500/[0.08] text-sky-700 dark:text-sky-300"
                      >
                        <Clock className="h-3 w-3" />
                        {formatFaNumber(exam.duration_minutes)} دقیقه
                      </Badge>
                    )}
                    {exam.has_password && (
                      <Badge
                        variant="outline"
                        className="gap-1 border-amber-500/40 bg-amber-500/[0.1] text-amber-700 dark:text-amber-300"
                      >
                        <Lock className="h-3 w-3" />
                        رمزدار
                      </Badge>
                    )}
                    {exam.target_class_id && (
                      <Badge variant="outline" className="gap-1 bg-background/50">
                        <Users className="h-3 w-3" />
                        {classMap.get(exam.target_class_id) ?? "کلاس خاص"}
                      </Badge>
                    )}
                  </div>

                  <div className="mt-auto flex items-center justify-between gap-2 border-t border-border/80 pt-3">
                    <span className="text-[11px] text-muted-foreground">
                      {new Date(exam.created_at).toLocaleDateString("fa-IR")}
                    </span>

                    <div className="relative z-10 flex items-center gap-1">
                      <Button
                        variant="outline"
                        size="sm"
                        className="h-8 gap-1 px-2.5 text-xs"
                        onClick={() => copyShareLink(exam.share_token)}
                        title="کپی لینک یکتای آزمون"
                      >
                        <Copy className="h-3.5 w-3.5" />
                        لینک
                      </Button>
                      <Button
                        variant="ghost"
                        size="icon"
                        className="h-8 w-8 text-muted-foreground hover:bg-destructive/15 hover:text-destructive"
                        onClick={() => handleDelete(exam.id, exam.title)}
                        title="حذف آزمون"
                        aria-label={`حذف آزمون ${exam.title}`}
                      >
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    </div>
                  </div>

                  <div className="flex items-center justify-end gap-1 text-xs font-medium text-primary opacity-80 transition-opacity group-hover:opacity-100">
                    <span>مدیریت و نتایج</span>
                    <ArrowLeft className="h-3.5 w-3.5 transition-transform group-hover:-translate-x-0.5" />
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}
