// * ==============================================================================
// *                           StudentHistoryPage
// * ==============================================================================

import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Clock, Eye, Search, Shield } from "lucide-react";
import { PageHeader } from "@/components/common/PageHeader";
import { EmptyState, ErrorState, LoadingState } from "@/components/common/StateViews";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useStudentHistory } from "@/hooks/useStudentPortal";

export function StudentHistoryPage() {
  const { data: history, isLoading, isError, error } = useStudentHistory();
  const [search, setSearch] = useState("");

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return history ?? [];
    return (history ?? []).filter(
      (item) =>
        item.exam_title.toLowerCase().includes(q) ||
        item.teacher_name.toLowerCase().includes(q)
    );
  }, [history, search]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="تاریخچه دائمی آزمون‌ها"
        description="سوابق آزمون‌های شما همراه با نام معلم و وضعیت نمره به‌صورت دائمی نگهداری می‌شوند و قابل حذف نیستند."
        actions={
          <Badge variant="outline" className="gap-1.5">
            <Shield className="h-3.5 w-3.5 text-primary" />
            بایگانی غیرقابل حذف
          </Badge>
        }
      />

      {history && history.length > 0 && (
        <div className="relative max-w-sm">
          <Search className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            placeholder="جست‌وجو بر اساس عنوان آزمون یا نام معلم..."
            className="pr-9"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
      )}

      {isLoading && <LoadingState />}
      {isError && <ErrorState error={error} />}

      {!isLoading && (!history || history.length === 0) && (
        <EmptyState
          title="هنوز سابقه‌ای ثبت نشده"
          description="پس از شرکت در آزمون‌ها، سوابق و نتایج شما همیشه اینجا ثبت می‌ماند."
        />
      )}

      {filtered.length > 0 && (
        <div className="space-y-3">
          {filtered.map((item) => (
            <Card key={item.exam_id}>
              <CardContent className="flex flex-wrap items-center justify-between gap-4 p-4">
                <div className="space-y-1">
                  <h3 className="font-semibold">{item.exam_title}</h3>
                  <p className="text-sm text-muted-foreground">
                    معلم: <span className="font-medium text-foreground">{item.teacher_name}</span>
                  </p>
                  <p className="text-xs text-muted-foreground">
                    شروع: {new Date(item.started_at).toLocaleString("fa-IR")}
                    {item.submitted_at
                      ? ` • ثبت نهایی: ${new Date(item.submitted_at).toLocaleString("fa-IR")}`
                      : ""}
                  </p>
                </div>

                <div className="flex items-center gap-2">
                  {item.is_graded ? (
                    <>
                      {item.needs_review_count > 0 && (
                        <Badge variant="warning">در انتظار بازبینی معلم</Badge>
                      )}
                      <Badge variant="success">
                        نمره: {item.total_score} از {item.max_total_score} ({item.percentage}%)
                      </Badge>
                      <Button size="sm" variant="outline" asChild className="gap-1.5">
                        <Link to={`/student/history/${item.exam_id}`}>
                          <Eye className="h-4 w-4" />
                          مشاهده کارنامه و پاسخ‌ها
                        </Link>
                      </Button>
                    </>
                  ) : (
                    <Badge variant="secondary" className="gap-1">
                      <Clock className="h-3.5 w-3.5" />
                      {item.attempt_status === "submitted"
                        ? "ثبت‌شده — در انتظار انتشار کارنامه توسط معلم"
                        : "در حال انجام"}
                    </Badge>
                  )}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
