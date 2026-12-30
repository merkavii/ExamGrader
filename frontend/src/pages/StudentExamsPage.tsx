// * ==============================================================================
// *                           StudentExamsPage
// * ==============================================================================

import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowLeft, CalendarClock, Clock, Lock, Search, Users } from "lucide-react";
import { PageHeader } from "@/components/common/PageHeader";
import { EmptyState, ErrorState, LoadingState } from "@/components/common/StateViews";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useStudentExams } from "@/hooks/useStudentPortal";

function extractShareToken(raw: string): string {
  const trimmed = raw.trim();
  const marker = "/exam-portal/";
  const idx = trimmed.indexOf(marker);
  if (idx !== -1) {
    return trimmed.slice(idx + marker.length).split(/[?#]/)[0].trim();
  }
  return trimmed.replace(/^\/+|\/+$/g, "");
}

export function StudentExamsPage() {
  const [search, setSearch] = useState("");
  const [linkInput, setLinkInput] = useState("");
  const navigate = useNavigate();
  const { data: exams, isLoading, isError, error } = useStudentExams(search);

  function handleOpenToken(e: React.FormEvent) {
    e.preventDefault();
    const token = extractShareToken(linkInput);
    if (!token) return;
    navigate(`/exam-portal/${encodeURIComponent(token)}`);
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="آزمون‌های من"
        description="فقط آزمون‌های معلمان متصل‌شده و کلاس‌های شما در اینجا نمایش داده می‌شوند"
      />

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="relative w-full max-w-sm">
          <Search className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            placeholder="جست‌وجو در عنوان آزمون..."
            className="ps-9"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>

        <form onSubmit={handleOpenToken} className="flex w-full flex-col gap-2 sm:w-auto sm:flex-row">
          <Input
            dir="ltr"
            className="w-full sm:w-64"
            placeholder="ورود با لینک یا کد یکتای آزمون"
            value={linkInput}
            onChange={(e) => setLinkInput(e.target.value)}
          />
          <Button type="submit" variant="outline" className="shrink-0" disabled={!linkInput.trim()}>
            باز کردن
          </Button>
        </form>
      </div>

      {isLoading && <LoadingState />}
      {isError && <ErrorState error={error} />}

      {exams && exams.length === 0 && (
        <EmptyState
          title="آزمونی یافت نشد"
          description="یا معلم هنوز آزمونی منتشر نکرده است یا باید از بخش «معلمان و ارتباطات» به معلم خود متصل شوید."
        />
      )}

      {exams && exams.length > 0 && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {exams.map((exam) => (
            <Card key={exam.exam_id} className="flex flex-col justify-between">
              <CardContent className="space-y-3 p-5">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="font-semibold">{exam.title}</h3>
                    <p className="mt-0.5 text-xs text-muted-foreground">
                      معلم: {exam.teacher_name}{" "}
                      {exam.teacher_username ? `(@${exam.teacher_username})` : ""}
                    </p>
                  </div>
                  <Badge variant="secondary">{exam.question_count} سؤال</Badge>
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
                  {exam.target_class_name && (
                    <Badge variant="outline" className="gap-1">
                      <Users className="h-3 w-3" />
                      کلاس {exam.target_class_name}
                    </Badge>
                  )}
                  {exam.schedule_status === "upcoming" && (
                    <Badge variant="warning" className="gap-1">
                      <CalendarClock className="h-3 w-3" />
                      شروع: {exam.starts_at ? new Date(exam.starts_at).toLocaleString("fa-IR", { dateStyle: "short", timeStyle: "short" }) : "به‌زودی"}
                    </Badge>
                  )}
                  {exam.schedule_status === "ended" && (
                    <Badge variant="destructive" className="gap-1">
                      <CalendarClock className="h-3 w-3" />
                      مهلت پایان یافته
                    </Badge>
                  )}
                </div>

                <div className="flex items-center justify-between border-t pt-3">
                  {exam.is_graded ? (
                    <>
                      <Badge variant="success">
                        نمره: {exam.graded_score} / {exam.max_total_score}
                      </Badge>
                      <Button size="sm" variant="outline" asChild>
                        <Link to={`/student/history/${exam.exam_id}`}>مشاهده کارنامه</Link>
                      </Button>
                    </>
                  ) : exam.attempt_status === "submitted" ? (
                    <>
                      <Badge variant="secondary">ارسال‌شده (منتظر تصحیح)</Badge>
                      <Button size="sm" variant="ghost" asChild>
                        <Link to="/student/history">تاریخچه</Link>
                      </Button>
                    </>
                  ) : exam.schedule_status === "upcoming" ? (
                    <>
                      <span className="text-xs text-warning">هنوز باز نشده</span>
                      <Button size="sm" variant="secondary" disabled>
                        شروع نشده
                      </Button>
                    </>
                  ) : exam.schedule_status === "ended" ? (
                    <>
                      <span className="text-xs text-destructive">بسته‌شده</span>
                      <Button size="sm" variant="secondary" disabled>
                        پایان یافته
                      </Button>
                    </>
                  ) : (
                    <>
                      <span className="text-xs text-muted-foreground">
                        {exam.attempt_status === "in_progress" ? "در حال انجام" : "آماده شرکت"}
                      </span>
                      <Button size="sm" asChild className="gap-1">
                        <Link to={`/exam-portal/${exam.share_token}`}>
                          {exam.attempt_status === "in_progress" ? "ادامه آزمون" : "شروع آزمون"}
                          <ArrowLeft className="h-3.5 w-3.5" />
                        </Link>
                      </Button>
                    </>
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
