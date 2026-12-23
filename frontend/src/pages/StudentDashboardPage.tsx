// * ==============================================================================
// *                         StudentDashboardPage
// * ==============================================================================

import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowLeft, BookOpenCheck, CheckCircle2, Clock, History, Link2, TrendingUp, Users } from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { PageHeader } from "@/components/common/PageHeader";
import { EmptyState, LoadingState } from "@/components/common/StateViews";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/contexts/AuthContext";
import { useStudentExams, useStudentHistory, useStudentTeachers } from "@/hooks/useStudentPortal";
import { formatFaNumber } from "@/lib/formatNumber";

function extractShareToken(raw: string): string {
  const trimmed = raw.trim();
  const marker = "/exam-portal/";
  const idx = trimmed.indexOf(marker);
  if (idx !== -1) {
    return trimmed.slice(idx + marker.length).split(/[?#]/)[0].trim();
  }
  return trimmed.replace(/^\/+|\/+$/g, "");
}

export function StudentDashboardPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [linkInput, setLinkInput] = useState("");

  const { data: teachers, isLoading: loadingTeachers } = useStudentTeachers(Boolean(user));
  const { data: exams, isLoading: loadingExams } = useStudentExams("", Boolean(user));
  const { data: history, isLoading: loadingHistory } = useStudentHistory(Boolean(user));

  if (!user) return null;

  const submittedCount = (history ?? []).filter((h) => h.attempt_status === "submitted").length;
  const gradedHistory = (history ?? []).filter((h) => h.is_graded && h.percentage !== null && h.percentage !== undefined);
  const gradedCount = gradedHistory.length;
  const chartData = [...gradedHistory]
    .reverse()
    .map((h) => ({
      name: h.exam_title.length > 14 ? `${h.exam_title.slice(0, 14)}…` : h.exam_title,
      percentage: Math.round(h.percentage ?? 0),
    }));

  function handleOpenLink(e: React.FormEvent) {
    e.preventDefault();
    const token = extractShareToken(linkInput);
    if (!token) return;
    navigate(`/exam-portal/${encodeURIComponent(token)}`);
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={`سلام ${user.full_name}`}
        description={`آیدی: @${user.username} | کد اختصاصی شما: ${user.user_code}`}
        actions={
          <Button variant="outline" asChild>
            <Link to="/connections">
              <Link2 className="h-4 w-4" />
              افزودن معلم جدید
            </Link>
          </Button>
        }
      />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardContent className="flex items-center justify-between p-5">
            <div>
              <p className="text-xs text-muted-foreground">معلمان متصل</p>
              <p className="mt-1 text-2xl font-bold">{teachers?.length ?? 0}</p>
            </div>
            <Users className="h-8 w-8 text-primary/70" />
          </CardContent>
        </Card>
        <Card>
          <CardContent className="flex items-center justify-between p-5">
            <div>
              <p className="text-xs text-muted-foreground">آزمون‌های فعال</p>
              <p className="mt-1 text-2xl font-bold">{exams?.length ?? 0}</p>
            </div>
            <BookOpenCheck className="h-8 w-8 text-primary/70" />
          </CardContent>
        </Card>
        <Card>
          <CardContent className="flex items-center justify-between p-5">
            <div>
              <p className="text-xs text-muted-foreground">آزمون‌های داده‌شده</p>
              <p className="mt-1 text-2xl font-bold">{submittedCount}</p>
            </div>
            <History className="h-8 w-8 text-primary/70" />
          </CardContent>
        </Card>
        <Card>
          <CardContent className="flex items-center justify-between p-5">
            <div>
              <p className="text-xs text-muted-foreground">کارنامه‌های آماده</p>
              <p className="mt-1 text-2xl font-bold">{gradedCount}</p>
            </div>
            <CheckCircle2 className="h-8 w-8 text-emerald-600/80" />
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <TrendingUp className="h-4 w-4 text-primary" />
            نمودار پیشرفت شما
          </CardTitle>
          <CardDescription>روند درصد نمرات شما در آزمون‌های تصحیح‌شده</CardDescription>
        </CardHeader>
        <CardContent>
          {chartData.length === 0 ? (
            <p className="py-6 text-center text-sm text-muted-foreground">
              پس از تصحیح حداقل یک آزمون، نمودار پیشرفت شما اینجا نمایش داده می‌شود.
            </p>
          ) : (
            <div className="h-56 w-full" dir="ltr">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={chartData} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
                  <defs>
                    <linearGradient id="studentProgressGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#10B981" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#10B981" stopOpacity={0.02} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" className="stroke-border" />
                  <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#A1A1AA" }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: "#A1A1AA" }} unit="%" />
                  <Tooltip
                    formatter={(val: number) => [`${formatFaNumber(val)}٪`, "درصد"]}
                    contentStyle={{
                      backgroundColor: "#121215",
                      borderColor: "#27272A",
                      borderRadius: "8px",
                      fontSize: "12px",
                    }}
                  />
                  <Area
                    type="monotone"
                    dataKey="percentage"
                    stroke="#10B981"
                    strokeWidth={2.5}
                    fill="url(#studentProgressGrad)"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">ورود مستقیم با لینک یکتای آزمون</CardTitle>
          <CardDescription>
            اگر معلم شما لینک یا کد یکتای آزمون را برایتان فرستاده، اینجا وارد کنید تا وارد جلسه آزمون شوید.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleOpenLink} className="flex flex-col gap-2 sm:flex-row">
            <Input
              dir="ltr"
              placeholder="لینک کامل آزمون یا توکن (مثلاً http://.../exam-portal/xxxx)"
              value={linkInput}
              onChange={(e) => setLinkInput(e.target.value)}
            />
            <Button type="submit" disabled={!linkInput.trim()} className="shrink-0 gap-1.5">
              ورود به آزمون
              <ArrowLeft className="h-4 w-4" />
            </Button>
          </form>
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle className="text-base">آزمون‌های در دسترس</CardTitle>
            <Button variant="ghost" size="sm" asChild>
              <Link to="/student/exams">مشاهده همه</Link>
            </Button>
          </CardHeader>
          <CardContent>
            {loadingExams && <LoadingState />}
            {!loadingExams && (!exams || exams.length === 0) && (
              <EmptyState title="فعلاً آزمونی از معلمان متصل‌شدۀ شما در دسترس نیست." />
            )}
            {exams && exams.length > 0 && (
              <div className="space-y-3">
                {exams.slice(0, 4).map((exam) => (
                  <div
                    key={exam.exam_id}
                    className="flex items-center justify-between gap-3 rounded-md border p-3"
                  >
                    <div className="min-w-0">
                      <p className="truncate font-medium">{exam.title}</p>
                      <p className="text-xs text-muted-foreground">
                        معلم: {exam.teacher_name} • {exam.question_count} سؤال
                        {exam.duration_minutes ? ` • ${exam.duration_minutes} دقیقه` : ""}
                      </p>
                    </div>
                    <Button size="sm" asChild>
                      <Link to={`/exam-portal/${exam.share_token}`}>
                        {exam.attempt_status === "submitted" ? "مشاهده" : "شرکت"}
                      </Link>
                    </Button>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle className="text-base">معلمان من ({teachers?.length ?? 0})</CardTitle>
            <Button variant="ghost" size="sm" asChild>
              <Link to="/connections">مدیریت</Link>
            </Button>
          </CardHeader>
          <CardContent>
            {loadingTeachers && <LoadingState />}
            {!loadingTeachers && (!teachers || teachers.length === 0) && (
              <EmptyState title="هنوز به هیچ معلمی متصل نشده‌اید." />
            )}
            {teachers && teachers.length > 0 && (
              <div className="space-y-2">
                {teachers.map((t) => (
                  <div
                    key={t.id}
                    className="flex items-center justify-between rounded-md border p-3 text-sm"
                  >
                    <div>
                      <p className="font-medium">{t.full_name}</p>
                      {t.bio && <p className="text-xs text-muted-foreground">{t.bio}</p>}
                    </div>
                    <Badge variant="outline" dir="ltr">
                      @{t.username}
                    </Badge>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle className="text-base">آخرین تاریخچه آزمون‌ها</CardTitle>
          <Button variant="ghost" size="sm" asChild>
            <Link to="/student/history">تاریخچه کامل</Link>
          </Button>
        </CardHeader>
        <CardContent>
          {loadingHistory && <LoadingState />}
          {!loadingHistory && (!history || history.length === 0) && (
            <EmptyState title="هنوز در هیچ آزمونی شرکت نکرده‌اید." />
          )}
          {history && history.length > 0 && (
            <div className="space-y-2">
              {history.slice(0, 5).map((item) => (
                <div
                  key={item.exam_id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-md border p-3 text-sm"
                >
                  <div>
                    <p className="font-medium">{item.exam_title}</p>
                    <p className="text-xs text-muted-foreground">معلم: {item.teacher_name}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    {item.is_graded ? (
                      <>
                        <Badge variant="success">
                          {item.total_score} / {item.max_total_score} ({item.percentage}%)
                        </Badge>
                        <Button size="sm" variant="outline" asChild>
                          <Link to={`/student/history/${item.exam_id}`}>کارنامه</Link>
                        </Button>
                      </>
                    ) : (
                      <Badge variant="secondary" className="gap-1">
                        <Clock className="h-3 w-3" />
                        در انتظار تصحیح
                      </Badge>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
