// * ==============================================================================
// *                            ExamDetailPage
// * ==============================================================================

import { useRef, useState } from "react";
import type { ChangeEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { Download, FileSpreadsheet, UserPlus } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ApiError } from "@/api/client";
import { gradingApi } from "@/api/grading";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { EmptyState, ErrorState, LoadingState } from "@/components/common/StateViews";
import { PageHeader } from "@/components/common/PageHeader";
import {
  GradingMethodBadge,
  GradingStatusBadge,
  questionTypeLabel,
} from "@/components/common/StatusBadges";
import { useExam } from "@/hooks/useExams";
import { useStudents } from "@/hooks/useStudents";
import { useImportAnswersCsv, useSheetStatuses } from "@/hooks/useSheets";
import {
  useExamHistory,
  useExamProcessingStatus,
  useExamResults,
  useGradeAllSheets,
  useGradeSingleSheet,
} from "@/hooks/useGrading";
import { useExamAnalytics } from "@/hooks/useAnalytics";
import type { Question, SheetProcessingItem } from "@/types/domain";

export function ExamDetailPage() {
  const { examId } = useParams<{ examId: string }>();
  const { data: exam, isLoading, isError, error } = useExam(examId);

  if (isLoading) return <LoadingState />;
  if (isError) return <ErrorState error={error} />;
  if (!exam || !examId) return null;

  return (
    <div>
      <PageHeader title={exam.title} description={`${exam.questions.length} سؤال`} />

      <Tabs defaultValue="questions">
        <TabsList>
          <TabsTrigger value="questions">سؤال‌ها</TabsTrigger>
          <TabsTrigger value="sheets">برگه‌ها و وضعیت پردازش</TabsTrigger>
          <TabsTrigger value="results">نتایج</TabsTrigger>
          <TabsTrigger value="analytics">تحلیل آزمون</TabsTrigger>
          <TabsTrigger value="history">تاریخچه تصحیح</TabsTrigger>
        </TabsList>

        <TabsContent value="questions">
          <QuestionsTab questions={exam.questions} />
        </TabsContent>
        <TabsContent value="sheets">
          <SheetsTab examId={examId} />
        </TabsContent>
        <TabsContent value="results">
          <ResultsTab examId={examId} />
        </TabsContent>
        <TabsContent value="analytics">
          <AnalyticsTab examId={examId} />
        </TabsContent>
        <TabsContent value="history">
          <HistoryTab examId={examId} questions={exam.questions} />
        </TabsContent>
      </Tabs>
    </div>
  );
}

// * --------------------------------- تب سؤال‌ها ---------------------------------

function QuestionsTab({ questions }: { questions: Question[] }) {
  if (questions.length === 0) {
    return <EmptyState title="هنوز سؤالی به این آزمون اضافه نشده" />;
  }
  return (
    <div className="space-y-3">
      {questions.map((question, index) => (
        <Card key={question.id}>
          <CardContent className="flex items-start justify-between gap-4 p-4">
            <div className="min-w-0 flex-1">
              <p className="font-medium">
                {index + 1}. {question.question_text}
              </p>
              {question.options && (
                <p className="mt-1 text-sm text-muted-foreground">
                  گزینه‌ها: {question.options.join("، ")}
                </p>
              )}
            </div>
            <div className="flex shrink-0 flex-col items-end gap-1">
              <Badge variant="outline">{questionTypeLabel(question.question_type)}</Badge>
              <Badge variant="secondary">{question.max_score} نمره</Badge>
              {question.topic && <Badge variant="success">{question.topic}</Badge>}
            </div>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}

// * ---------------------------------- تب برگه‌ها ----------------------------------

function SheetsTab({ examId }: { examId: string }) {
  const navigate = useNavigate();
  const csvInputRef = useRef<HTMLInputElement>(null);
  const [selectedStudentId, setSelectedStudentId] = useState<string>("");

  const { data: statusData, isLoading, isError, error } = useExamProcessingStatus(examId);
  const { data: students } = useStudents();
  const importCsv = useImportAnswersCsv(examId);

  const handleCsvChange = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    e.target.value = "";
    importCsv.mutate(file, {
      onSuccess: (summary) => {
        if (summary.skipped_count > 0) {
          toast.warning(
            `${summary.imported_count} پاسخ ثبت شد؛ ${summary.skipped_count} مورد خطا داشت`
          );
        } else {
          toast.success(`${summary.imported_count} پاسخ از فایل CSV با موفقیت وارد شد`);
        }
      },
      onError: (err) => toast.error(err instanceof ApiError ? err.detail : "خطا در وارد کردن CSV"),
    });
  };

  if (isLoading) return <LoadingState />;
  if (isError) return <ErrorState error={error} />;

  return (
    <div className="space-y-4">
      {statusData && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <StatBox label="برگه‌های ثبت‌شده" value={statusData.submitted_sheets_count} />
          <StatBox label="برگه‌های تصحیح‌شده" value={statusData.graded_sheets_count} />
          <StatBox label="پاسخ نیازمند بازبینی" value={statusData.needs_review_count} />
          <StatBox label="اصلاح‌شده توسط معلم" value={statusData.overridden_count} />
        </div>
      )}

      <Card>
        <CardContent className="flex flex-wrap items-center justify-between gap-3 p-4">
          <div className="flex flex-wrap items-center gap-2">
            <Select value={selectedStudentId} onValueChange={setSelectedStudentId}>
              <SelectTrigger className="w-56">
                <SelectValue placeholder="انتخاب دانش‌آموز برای ثبت برگه..." />
              </SelectTrigger>
              <SelectContent>
                {students?.map((s) => (
                  <SelectItem key={s.id} value={s.id}>
                    {s.full_name} {s.student_code ? `(${s.student_code})` : ""}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <Button
              variant="outline"
              disabled={!selectedStudentId}
              onClick={() => navigate(`/exams/${examId}/students/${selectedStudentId}/answer`)}
            >
              <UserPlus className="h-4 w-4" />
              ورود / آپلود برگه
            </Button>
          </div>

          <div className="flex items-center gap-2">
            <input
              ref={csvInputRef}
              type="file"
              accept=".csv,text/csv"
              className="hidden"
              onChange={handleCsvChange}
            />
            <Button
              variant="secondary"
              disabled={importCsv.isPending}
              onClick={() => csvInputRef.current?.click()}
            >
              <FileSpreadsheet className="h-4 w-4" />
              {importCsv.isPending ? "در حال ورود CSV..." : "ایمپورت دسته‌ای CSV"}
            </Button>
          </div>
        </CardContent>
      </Card>

      {(!statusData || statusData.sheets.length === 0) ? (
        <EmptyState
          title="هنوز هیچ دانش‌آموزی برای این آزمون پاسخ ثبت نکرده"
          description="از کادر بالا یک دانش‌آموز انتخاب کنید یا فایل CSV پاسخ‌ها را آپلود نمایید."
        />
      ) : (
        <div className="rounded-lg border">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>دانش‌آموز</TableHead>
                <TableHead>پاسخ‌ها</TableHead>
                <TableHead>وضعیت پردازش</TableHead>
                <TableHead>نمره</TableHead>
                <TableHead />
              </TableRow>
            </TableHeader>
            <TableBody>
              {statusData.sheets.map((sheet) => (
                <SheetRow key={sheet.student_id} examId={examId} sheet={sheet} />
              ))}
            </TableBody>
          </Table>
        </div>
      )}
    </div>
  );
}

function SheetRow({ examId, sheet }: { examId: string; sheet: SheetProcessingItem }) {
  const gradeSheet = useGradeSingleSheet(examId, sheet.student_id);
  const isComplete = sheet.answered_questions === sheet.total_questions;

  const handleGrade = () => {
    gradeSheet.mutate(undefined, {
      onSuccess: () => toast.success(`برگه ${sheet.student_full_name} تصحیح شد`),
      onError: (err) => toast.error(err instanceof ApiError ? err.detail : "خطا در تصحیح"),
    });
  };

  return (
    <TableRow>
      <TableCell className="font-medium">
        {sheet.student_full_name}
        {sheet.student_code && (
          <span className="mr-1 text-xs text-muted-foreground">({sheet.student_code})</span>
        )}
      </TableCell>
      <TableCell>
        <Badge variant={isComplete ? "success" : "warning"}>
          {sheet.answered_questions} از {sheet.total_questions}
        </Badge>
      </TableCell>
      <TableCell>
        <GradingStatusBadge status={sheet.overall_status} />
      </TableCell>
      <TableCell>
        {sheet.total_score !== null && sheet.total_score !== undefined
          ? `${sheet.total_score} / ${sheet.max_total_score}`
          : "—"}
      </TableCell>
      <TableCell>
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" asChild>
            <Link to={`/exams/${examId}/students/${sheet.student_id}/answer`}>ثبت/ویرایش پاسخ</Link>
          </Button>
          <Button size="sm" onClick={handleGrade} disabled={gradeSheet.isPending}>
            {gradeSheet.isPending ? "در حال تصحیح..." : "تصحیح این برگه"}
          </Button>
          <Button variant="ghost" size="sm" asChild>
            <Link to={`/exams/${examId}/students/${sheet.student_id}/result`}>مشاهده نتیجه</Link>
          </Button>
        </div>
      </TableCell>
    </TableRow>
  );
}

// * ---------------------------------- تب نتایج ----------------------------------

function ResultsTab({ examId }: { examId: string }) {
  const { data: results, isLoading, isError, error } = useExamResults(examId);
  const gradeAll = useGradeAllSheets(examId);

  const handleGradeAll = () => {
    gradeAll.mutate(undefined, {
      onSuccess: (data) => toast.success(`تصحیح ${Object.keys(data).length} برگه با موفقیت انجام شد`),
      onError: (err) => toast.error(err instanceof ApiError ? err.detail : "خطا در تصحیح دسته‌ای"),
    });
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap justify-end gap-2">
        {results && results.length > 0 && (
          <Button variant="outline" asChild>
            <a href={gradingApi.getReportCsvUrl(examId)} download>
              <Download className="h-4 w-4" />
              خروجی گزارش CSV
            </a>
          </Button>
        )}
        <Button onClick={handleGradeAll} disabled={gradeAll.isPending}>
          {gradeAll.isPending ? "در حال تصحیح همه برگه‌ها..." : "تصحیح همه برگه‌ها"}
        </Button>
      </div>

      {isLoading && <LoadingState />}
      {isError && <ErrorState error={error} />}

      {results && results.length === 0 && (
        <EmptyState
          title="هنوز نتیجه‌ای ثبت نشده"
          description="روی «تصحیح همه برگه‌ها» بزنید یا از تب برگه‌ها یک‌به‌یک تصحیح کنید."
        />
      )}

      {results && results.length > 0 && (
        <div className="rounded-lg border">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>دانش‌آموز</TableHead>
                <TableHead>نمره</TableHead>
                <TableHead>درصد</TableHead>
                <TableHead>نیازمند بازبینی</TableHead>
                <TableHead />
              </TableRow>
            </TableHeader>
            <TableBody>
              {results.map((summary) => (
                <ResultRow key={summary.student_id} examId={examId} summary={summary} />
              ))}
            </TableBody>
          </Table>
        </div>
      )}
    </div>
  );
}

function ResultRow({
  examId,
  summary,
}: {
  examId: string;
  summary: import("@/types/domain").ExamScoreSummary;
}) {
  const { data: sheets } = useSheetStatuses(examId);
  const studentName =
    sheets?.find((s) => s.student_id === summary.student_id)?.student_full_name ?? summary.student_id;

  return (
    <TableRow>
      <TableCell className="font-medium">{studentName}</TableCell>
      <TableCell>
        {summary.total_score} از {summary.max_total_score}
      </TableCell>
      <TableCell>
        <Badge variant={summary.percentage >= 50 ? "success" : "warning"}>{summary.percentage}٪</Badge>
      </TableCell>
      <TableCell>
        {summary.needs_review_question_count > 0 ? (
          <Badge variant="warning">{summary.needs_review_question_count} مورد</Badge>
        ) : (
          "—"
        )}
      </TableCell>
      <TableCell>
        <Link
          to={`/exams/${examId}/students/${summary.student_id}/result`}
          className="text-sm text-primary hover:underline"
        >
          مشاهده جزئیات
        </Link>
      </TableCell>
    </TableRow>
  );
}

// * --------------------------------- تب تحلیل آزمون ---------------------------------

function AnalyticsTab({ examId }: { examId: string }) {
  const { data: analytics, isLoading, isError, error } = useExamAnalytics(examId);

  if (isLoading) return <LoadingState />;
  if (isError) return <ErrorState error={error} />;
  if (!analytics) return null;

  if (analytics.participant_count === 0) {
    return <EmptyState title="هنوز داده‌ای برای تحلیل وجود ندارد" description="ابتدا حداقل یک برگه را تصحیح کنید." />;
  }

  const topicEntries = Object.entries(analytics.topic_breakdown);

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        <StatBox label="شرکت‌کننده" value={analytics.participant_count} />
        <StatBox label="میانگین درصد" value={`${analytics.average_percentage}٪`} />
        <StatBox label="بیشترین نمره" value={analytics.highest_score} />
        <StatBox label="کمترین نمره" value={analytics.lowest_score} />
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">سؤال‌های سخت (کمترین درصد پاسخ صحیح)</CardTitle>
        </CardHeader>
        <CardContent className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={analytics.question_analytics.slice(0, 6)} layout="vertical">
              <CartesianGrid strokeDasharray="3 3" className="stroke-border" />
              <XAxis type="number" domain={[0, 100]} tick={{ fontSize: 12 }} />
              <YAxis
                type="category"
                dataKey="question_text"
                width={160}
                tick={{ fontSize: 11 }}
                tickFormatter={(value: string) => (value.length > 22 ? value.slice(0, 22) + "…" : value)}
              />
              <Tooltip formatter={(value: number) => `${value}٪`} />
              <Bar dataKey="correct_percentage" radius={[0, 4, 4, 0]} className="fill-primary" />
            </BarChart>
          </ResponsiveContainer>
        </CardContent>
      </Card>

      {topicEntries.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">تحلیل موضوعی کلاس</CardTitle>
          </CardHeader>
          <CardContent className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={topicEntries.map(([topic, percentage]) => ({ topic, percentage }))}>
                <CartesianGrid strokeDasharray="3 3" className="stroke-border" />
                <XAxis dataKey="topic" tick={{ fontSize: 12 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} />
                <Tooltip formatter={(value: number) => `${value}٪`} />
                <Bar dataKey="percentage" radius={[4, 4, 0, 0]} className="fill-success" />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      )}
    </div>
  );
}

// * --------------------------------- تب تاریخچه تصحیح ---------------------------------

function HistoryTab({ examId, questions }: { examId: string; questions: Question[] }) {
  const { data: history, isLoading, isError, error } = useExamHistory(examId);
  const { data: students } = useStudents();

  if (isLoading) return <LoadingState />;
  if (isError) return <ErrorState error={error} />;
  if (!history || history.length === 0) {
    return <EmptyState title="تاریخچه‌ای ثبت نشده" description="پس از تصحیح برگه‌ها، تغییرات در اینجا ثبت می‌شود." />;
  }

  const questionMap = new Map(questions.map((q) => [q.id, q.question_text]));
  const studentMap = new Map(students?.map((s) => [s.id, s.full_name]));

  return (
    <div className="rounded-lg border">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>دانش‌آموز</TableHead>
            <TableHead>سؤال</TableHead>
            <TableHead>تغییر نمره</TableHead>
            <TableHead>منبع</TableHead>
            <TableHead>دلیل</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {history.map((entry) => (
            <TableRow key={entry.id}>
              <TableCell className="font-medium">
                {studentMap.get(entry.student_id) ?? entry.student_id}
              </TableCell>
              <TableCell className="max-w-xs truncate">
                {questionMap.get(entry.question_id) ?? entry.question_id}
              </TableCell>
              <TableCell>
                {entry.previous_score !== null && entry.previous_score !== undefined
                  ? `${entry.previous_score} ← ${entry.new_score}`
                  : String(entry.new_score)}
              </TableCell>
              <TableCell>
                <GradingMethodBadge method={entry.grading_method} />
              </TableCell>
              <TableCell className="max-w-sm truncate text-xs text-muted-foreground">
                {entry.reasoning}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
}

function StatBox({ label, value }: { label: string; value: string | number }) {
  return (
    <Card>
      <CardContent className="p-4">
        <p className="text-xs text-muted-foreground">{label}</p>
        <p className="mt-1 text-2xl font-bold">{value}</p>
      </CardContent>
    </Card>
  );
}
