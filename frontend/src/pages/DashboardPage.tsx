// * ==============================================================================
// *                              DashboardPage
// * ==============================================================================

import { Link } from "react-router-dom";
import {
  ArrowLeft,
  CheckCircle2,
  Clock,
  FileText,
  GraduationCap,
  ListChecks,
  Lock,
  School,
  Sparkles,
  Users,
} from "lucide-react";
import { PageHeader } from "@/components/common/PageHeader";
import { EmptyState, ErrorState } from "@/components/common/StateViews";
import { DashboardSkeleton, ListRowsSkeleton } from "@/components/ui/skeleton";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useDashboardStats } from "@/hooks/useDashboardStats";
import { useExams } from "@/hooks/useExams";
import { useReviewQueue } from "@/hooks/useReview";
import { formatFaNumber } from "@/lib/formatNumber";
import { cn } from "@/lib/utils";

const STAT_CARDS = [
  { key: "class_count" as const, label: "تعداد کلاس‌ها", icon: School, href: "/classes" },
  { key: "student_count" as const, label: "تعداد دانش‌آموزان", icon: Users, href: "/students" },
  { key: "exam_count" as const, label: "تعداد آزمون‌ها", icon: GraduationCap, href: "/exams" },
  {
    key: "needs_review_count" as const,
    label: "نیازمند بازبینی",
    icon: ListChecks,
    href: "/review-queue",
    highlight: true,
  },
];

export function DashboardPage() {
  const { data: stats, isLoading, isError, error } = useDashboardStats();
  const { data: exams, isLoading: examsLoading } = useExams();
  const { data: reviewItems, isLoading: reviewLoading } = useReviewQueue();

  const recentExams = (exams ?? []).slice(0, 5);
  const urgentReviews = (reviewItems ?? []).slice(0, 4);

  return (
    <div className="space-y-6">
      <PageHeader
        title="داشبورد"
        description="نمای کلی آزمون‌ها، برگه‌های دریافت‌شده و موارد نیازمند بازبینی"
        actions={
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" asChild className="gap-1.5">
              <Link to="/exams/ai-builder">
                <Sparkles className="h-4 w-4 text-primary" />
                ساخت آزمون با AI
              </Link>
            </Button>
            <Button asChild>
              <Link to="/exams/new">آزمون جدید</Link>
            </Button>
          </div>
        }
      />

      {isLoading && <DashboardSkeleton />}
      {isError && <ErrorState error={error} />}

      {stats && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {STAT_CARDS.map((card) => {
            const value = stats[card.key];
            const isAlert = Boolean(card.highlight && value > 0);
            return (
              <Link key={card.key} to={card.href}>
                <Card
                  className={cn(
                    "transition-colors hover:bg-accent/50",
                    isAlert && "border-warning/60"
                  )}
                >
                  <CardContent className="flex items-center justify-between p-5">
                    <div>
                      <p className="text-sm text-muted-foreground">{card.label}</p>
                      <p
                        className={cn(
                          "mt-1 text-3xl font-bold",
                          isAlert && "text-warning"
                        )}
                      >
                        {formatFaNumber(value)}
                      </p>
                    </div>
                    <div
                      className={cn(
                        "flex h-11 w-11 items-center justify-center rounded-lg",
                        isAlert
                          ? "bg-warning/15 text-warning"
                          : "bg-primary/10 text-primary"
                      )}
                    >
                      <card.icon className="h-5 w-5" />
                    </div>
                  </CardContent>
                </Card>
              </Link>
            );
          })}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {/* آزمون‌های اخیر */}
        <Card className="lg:col-span-2">
          <CardHeader className="flex flex-row items-center justify-between pb-3">
            <CardTitle className="text-base">آزمون‌های اخیر</CardTitle>
            <Button variant="ghost" size="sm" asChild className="gap-1 text-xs">
              <Link to="/exams">
                مشاهده همه
                <ArrowLeft className="h-3.5 w-3.5" />
              </Link>
            </Button>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {examsLoading && <ListRowsSkeleton rows={3} label="در حال بارگذاری آزمون‌های اخیر..." />}
            {!examsLoading && recentExams.length === 0 && (
              <EmptyState
                title="هنوز آزمونی نساخته‌اید"
                description="اولین آزمون خود را دستی یا با کمک هوش مصنوعی بسازید."
                action={
                  <Button size="sm" asChild>
                    <Link to="/exams/ai-builder">ساخت آزمون با AI</Link>
                  </Button>
                }
              />
            )}
            {recentExams.map((exam) => (
              <div
                key={exam.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-lg border bg-secondary/40 px-4 py-3 transition-colors hover:bg-secondary"
              >
                <div className="min-w-0 flex-1 space-y-1">
                  <Link
                    to={`/exams/${exam.id}`}
                    className="block truncate font-medium text-foreground hover:text-primary"
                  >
                    {exam.title}
                  </Link>
                  <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                    <span className="inline-flex items-center gap-1">
                      <FileText className="h-3 w-3" />
                      {formatFaNumber(exam.questions.length)} سؤال
                    </span>
                    {exam.duration_minutes && (
                      <span className="inline-flex items-center gap-1">
                        <Clock className="h-3 w-3" />
                        {formatFaNumber(exam.duration_minutes)} دقیقه
                      </span>
                    )}
                    {exam.has_password && (
                      <span className="inline-flex items-center gap-1">
                        <Lock className="h-3 w-3" />
                        رمزدار
                      </span>
                    )}
                    <span>{new Date(exam.created_at).toLocaleDateString("fa-IR")}</span>
                  </div>
                </div>
                <Button variant="outline" size="sm" asChild className="shrink-0 gap-1">
                  <Link to={`/exams/${exam.id}`}>
                    ورود سریع
                    <ArrowLeft className="h-3.5 w-3.5" />
                  </Link>
                </Button>
              </div>
            ))}
          </CardContent>
        </Card>

        {/* صف بازبینی فوری */}
        <Card className={cn(urgentReviews.length > 0 && "border-warning/50")}>
          <CardHeader className="flex flex-row items-center justify-between pb-3">
            <CardTitle className="flex items-center gap-2 text-base">
              <ListChecks
                className={cn(
                  "h-4 w-4",
                  urgentReviews.length > 0 ? "text-warning" : "text-primary"
                )}
              />
              صف بازبینی فوری
            </CardTitle>
            {reviewItems && reviewItems.length > 0 && (
              <Badge variant="warning">{formatFaNumber(reviewItems.length)}</Badge>
            )}
          </CardHeader>
          <CardContent className="space-y-3">
            {reviewLoading && <ListRowsSkeleton rows={3} label="در حال بارگذاری صف بازبینی..." />}
            {!reviewLoading && urgentReviews.length === 0 && (
              <div className="flex flex-col items-center justify-center rounded-lg border border-dashed py-8 text-center">
                <CheckCircle2 className="mb-2 h-8 w-8 text-primary" />
                <p className="text-sm font-medium">همه برگه‌ها بررسی شده‌اند</p>
                <p className="mt-1 text-xs text-muted-foreground">
                  مورد مشکوکی در صف بازبینی وجود ندارد.
                </p>
              </div>
            )}
            {urgentReviews.map((item) => (
              <div
                key={item.grade_result.id}
                className="space-y-1 rounded-lg border bg-secondary/40 p-3 text-xs"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate font-semibold text-foreground">
                    {item.student_full_name}
                  </span>
                  <Badge variant="warning" className="shrink-0">
                    اطمینان {formatFaNumber(item.grade_result.confidence.final_score)}٪
                  </Badge>
                </div>
                <p className="rtl-ellipsis text-muted-foreground">{item.exam_title}</p>
                <p className="rtl-ellipsis text-muted-foreground">{item.question_text}</p>
              </div>
            ))}
            {reviewItems && reviewItems.length > 0 && (
              <Button variant="outline" size="sm" asChild className="w-full gap-1.5">
                <Link to="/review-queue">
                  رفتن به صف بازبینی
                  <ArrowLeft className="h-3.5 w-3.5" />
                </Link>
              </Button>
            )}
            {stats && stats.graded_sheet_count > 0 && (
              <p className="border-t pt-2.5 text-center text-xs text-muted-foreground">
                مجموع برگه‌های تصحیح‌شده:{" "}
                <span className="font-semibold text-foreground">
                  {formatFaNumber(stats.graded_sheet_count)}
                </span>
              </p>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
