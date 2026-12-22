// * ==============================================================================
// *                            ExamDetailPage
// * ==============================================================================

import { useRef, useState } from "react";
import type { ChangeEvent, FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import {
  Clock,
  Copy,
  Download,
  Eye,
  FileArchive,
  FileSpreadsheet,
  FileText,
  ImageIcon,
  Lock,
  Pencil,
  Plus,
  Printer,
  Settings,
  Trash2,
  UserPlus,
  Users,
} from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ApiError } from "@/api/client";
import { formatFaNumber } from "@/lib/formatNumber";
import { examsApi } from "@/api/exams";
import { gradingApi } from "@/api/grading";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { EmptyState, ErrorState, LoadingState } from "@/components/common/StateViews";
import { PageHeader } from "@/components/common/PageHeader";
import { QuestionContentWithImage, QuestionImageEditor } from "@/components/common/QuestionImageBlock";
import { QuestionFormDialog } from "@/components/exams/QuestionFormDialog";
import {
  GradingMethodBadge,
  GradingStatusBadge,
  questionTypeLabel,
} from "@/components/common/StatusBadges";
import { useClasses } from "@/hooks/useClasses";
import {
  useDeleteExam,
  useDeleteQuestion,
  useExam,
  usePrintableExamPreview,
  useUpdateExam,
  useUpdateQuestionImage,
} from "@/hooks/useExams";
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
import type { Exam, Question, QuestionImage, SheetProcessingItem } from "@/types/domain";

export function ExamDetailPage() {
  const { examId } = useParams<{ examId: string }>();
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState("questions");
  const { data: exam, isLoading, isError, error } = useExam(examId);
  const { data: statusData } = useExamProcessingStatus(examId);
  const { data: resultsData } = useExamResults(examId);
  const { data: classes } = useClasses();
  const deleteExam = useDeleteExam();

  if (isLoading) return <LoadingState />;
  if (isError) return <ErrorState error={error} />;
  if (!exam || !examId) return null;

  const targetClassName = exam.target_class_id
    ? classes?.find((c) => c.id === exam.target_class_id)?.name
    : null;

  async function copyShareLink() {
    if (!exam) return;
    const url = `${window.location.origin}/exam-portal/${exam.share_token}`;
    try {
      await navigator.clipboard.writeText(url);
      toast.success("لینک یکتای آزمون برای دانش‌آموزان کپی شد");
    } catch {
      toast.info(url);
    }
  }

  function handleDeleteExam() {
    if (!exam) return;
    if (
      !window.confirm(
        `آیا از حذف آزمون «${exam.title}» مطمئن هستید؟ (اگر دانش‌آموزی در این آزمون شرکت کرده باشد، تاریخچه او حفظ می‌شود.)`
      )
    ) {
      return;
    }
    deleteExam.mutate(exam.id, {
      onSuccess: () => {
        toast.success("آزمون حذف شد");
        navigate("/exams");
      },
      onError: (err) => toast.error(err instanceof ApiError ? err.detail : "خطا در حذف آزمون"),
    });
  }

  return (
    <div>
      <div className="no-print">
        <PageHeader
          title={exam.title}
          description={`${exam.questions.length} سؤال`}
          actions={
            <div className="flex flex-wrap items-center gap-2">
              <Button variant="outline" size="sm" onClick={copyShareLink}>
                <Copy className="h-4 w-4" />
                کپی لینک یکتا
              </Button>
              <ExamSettingsDialog exam={exam} />
              <Button
                variant="destructive"
                size="sm"
                onClick={handleDeleteExam}
                disabled={deleteExam.isPending}
              >
                <Trash2 className="h-4 w-4" />
                حذف آزمون
              </Button>
            </div>
          }
        />

        <div className="mb-4 flex flex-wrap gap-2">
          {exam.duration_minutes && (
            <Badge variant="outline" className="gap-1">
              <Clock className="h-3.5 w-3.5" />
              زمان: {exam.duration_minutes} دقیقه
            </Badge>
          )}
          {exam.has_password ? (
            <Badge variant="outline" className="gap-1">
              <Lock className="h-3.5 w-3.5" />
              محافظت‌شده با رمز
            </Badge>
          ) : (
            <Badge variant="secondary">بدون رمز ورود</Badge>
          )}
          {targetClassName ? (
            <Badge variant="outline" className="gap-1">
              <Users className="h-3.5 w-3.5" />
              مخصوص کلاس: {targetClassName}
            </Badge>
          ) : (
            <Badge variant="secondary">آزاد برای همه دانش‌آموزان متصل‌شده</Badge>
          )}
        </div>

        {statusData && statusData.submitted_sheets_count > 0 && activeTab !== "results" && (
          <Card className="mb-4 border-primary/30 bg-primary/5">
            <CardContent className="flex flex-wrap items-center justify-between gap-3 p-4">
              <div className="space-y-0.5">
                <p className="text-sm font-semibold">
                  {formatFaNumber(statusData.submitted_sheets_count)} برگه از دانش‌آموزان برای این آزمون ثبت شده است
                </p>
                <p className="text-xs text-muted-foreground">
                  {formatFaNumber(statusData.graded_sheets_count)} برگه تصحیح‌شده
                  {statusData.needs_review_count > 0
                    ? ` · ${formatFaNumber(statusData.needs_review_count)} پاسخ نیازمند بازبینی`
                    : ""}
                </p>
              </div>
              <Button size="sm" onClick={() => setActiveTab("results")} className="gap-1.5">
                <Eye className="h-4 w-4" />
                مشاهده پاسخ‌ها و نمرات
              </Button>
            </CardContent>
          </Card>
        )}
      </div>

      <Tabs value={activeTab} onValueChange={setActiveTab}>
        <TabsList className="no-print">
          <TabsTrigger value="questions">
            سؤال‌ها ({formatFaNumber(exam.questions.length)})
          </TabsTrigger>
          <TabsTrigger value="printable">برگه چاپی (A4)</TabsTrigger>
          <TabsTrigger value="sheets">
            برگه‌ها ({formatFaNumber(statusData?.submitted_sheets_count ?? 0)})
          </TabsTrigger>
          <TabsTrigger value="results">
            نتایج و پاسخ‌ها ({formatFaNumber(resultsData?.length ?? 0)})
          </TabsTrigger>
          <TabsTrigger value="analytics">تحلیل آزمون</TabsTrigger>
          <TabsTrigger value="history">تاریخچه تصحیح</TabsTrigger>
        </TabsList>

        <TabsContent value="questions">
          <QuestionsTab examId={examId} questions={exam.questions} />
        </TabsContent>
        <TabsContent value="printable">
          <PrintableTab examId={examId} hasQuestions={exam.questions.length > 0} />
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

function ExamSettingsDialog({ exam }: { exam: Exam }) {
  const { data: classes } = useClasses();
  const updateExam = useUpdateExam(exam.id);
  const [open, setOpen] = useState(false);
  const [title, setTitle] = useState(exam.title);
  const [durationMinutes, setDurationMinutes] = useState(
    exam.duration_minutes ? String(exam.duration_minutes) : ""
  );
  const [targetClassId, setTargetClassId] = useState(exam.target_class_id ?? "all");
  const [accessPassword, setAccessPassword] = useState("");
  const [clearPassword, setClearPassword] = useState(false);

  function handleOpenChange(next: boolean) {
    setOpen(next);
    if (next) {
      setTitle(exam.title);
      setDurationMinutes(exam.duration_minutes ? String(exam.duration_minutes) : "");
      setTargetClassId(exam.target_class_id ?? "all");
      setAccessPassword("");
      setClearPassword(false);
    }
  }

  function handleSave(e: FormEvent) {
    e.preventDefault();
    const parsedDur = durationMinutes.trim() ? Number(durationMinutes) : null;
    updateExam.mutate(
      {
        title: title.trim() || undefined,
        duration_minutes: parsedDur && Number.isFinite(parsedDur) ? parsedDur : null,
        clear_duration: !durationMinutes.trim(),
        target_class_id: targetClassId !== "all" ? targetClassId : null,
        clear_target_class: targetClassId === "all",
        access_password: accessPassword.trim() ? accessPassword.trim() : null,
        clear_password: clearPassword,
      },
      {
        onSuccess: () => {
          toast.success("تنظیمات آزمون به‌روزرسانی شد");
          setOpen(false);
        },
        onError: (err) => toast.error(err instanceof ApiError ? err.detail : "خطا در ویرایش آزمون"),
      }
    );
  }

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogTrigger asChild>
        <Button variant="outline" size="sm">
          <Settings className="h-4 w-4" />
          ویرایش آزمون
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>ویرایش و تنظیمات دسترسی آزمون</DialogTitle>
        </DialogHeader>
        <form onSubmit={handleSave} className="space-y-4">
          <div className="space-y-1.5">
            <Label>عنوان آزمون</Label>
            <Input value={title} onChange={(e) => setTitle(e.target.value)} required />
          </div>
          <div className="space-y-1.5">
            <Label>زمان آزمون (دقیقه - خالی بگذارید تا نامحدود شود)</Label>
            <Input
              type="number"
              min={1}
              max={600}
              value={durationMinutes}
              onChange={(e) => setDurationMinutes(e.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label>محدودیت کلاس</Label>
            <Select value={targetClassId} onValueChange={setTargetClassId}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">همه دانش‌آموزان متصل‌شده</SelectItem>
                {classes?.map((c) => (
                  <SelectItem key={c.id} value={c.id}>
                    فقط کلاس: {c.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label>رمز ورود جدید (خالی = بدون تغییر)</Label>
            <Input
              value={accessPassword}
              onChange={(e) => {
                setAccessPassword(e.target.value);
                if (e.target.value) setClearPassword(false);
              }}
              placeholder={exam.has_password ? "برای تغییر رمز، رمز جدید بنویسید" : "افزودن رمز جدید"}
            />
            {exam.has_password && (
              <label className="flex items-center gap-2 pt-1 text-xs text-muted-foreground">
                <input
                  type="checkbox"
                  checked={clearPassword}
                  onChange={(e) => setClearPassword(e.target.checked)}
                />
                حذف رمز فعلی آزمون
              </label>
            )}
          </div>
          <DialogFooter>
            <Button type="submit" disabled={updateExam.isPending}>
              {updateExam.isPending ? "در حال ذخیره..." : "ذخیره تغییرات"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

// * --------------------------------- تب سؤال‌ها ---------------------------------

function QuestionsTab({ examId, questions }: { examId: string; questions: Question[] }) {
  const deleteQuestion = useDeleteQuestion(examId);

  function handleDeleteQuestion(questionId: string) {
    if (!window.confirm("آیا از حذف این سؤال مطمئن هستید؟")) return;
    deleteQuestion.mutate(questionId, {
      onSuccess: () => toast.success("سؤال حذف شد"),
      onError: (err) => toast.error(err instanceof ApiError ? err.detail : "خطا در حذف سؤال"),
    });
  }

  return (
    <div className="space-y-3">
      <div className="flex justify-end">
        <QuestionFormDialog
          examId={examId}
          trigger={
            <Button size="sm">
              <Plus className="h-4 w-4" />
              افزودن سؤال جدید
            </Button>
          }
        />
      </div>

      {questions.length === 0 ? (
        <EmptyState title="هنوز سؤالی به این آزمون اضافه نشده" />
      ) : (
        questions.map((question, index) => (
          <Card key={question.id}>
            <CardContent className="flex items-start justify-between gap-4 p-4">
              <div className="min-w-0 flex-1 space-y-2">
                <QuestionContentWithImage
                  questionText={question.question_text}
                  image={question.image}
                  prefix={`${index + 1}.`}
                />
                {question.options && (
                  <p className="text-sm text-muted-foreground">
                    گزینه‌ها: {question.options.join("، ")}
                  </p>
                )}
              </div>
              <div className="flex shrink-0 flex-col items-end gap-1.5">
                <Badge variant="outline">{questionTypeLabel(question.question_type)}</Badge>
                <Badge variant="secondary">{question.max_score} نمره</Badge>
                {question.topic && <Badge variant="success">{question.topic}</Badge>}
                <div className="flex flex-wrap items-center justify-end gap-1">
                  <QuestionImageDialog examId={examId} question={question} />
                  <QuestionFormDialog
                    examId={examId}
                    question={question}
                    trigger={
                      <Button variant="ghost" size="sm" className="h-7 px-2 text-xs">
                        <Pencil className="h-3.5 w-3.5" />
                        ویرایش
                      </Button>
                    }
                  />
                  <Button
                    variant="ghost"
                    size="sm"
                    className="h-7 px-2 text-xs text-destructive hover:text-destructive"
                    onClick={() => handleDeleteQuestion(question.id)}
                    disabled={deleteQuestion.isPending}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    حذف
                  </Button>
                </div>
              </div>
            </CardContent>
          </Card>
        ))
      )}
    </div>
  );
}

function QuestionImageDialog({ examId, question }: { examId: string; question: Question }) {
  const [open, setOpen] = useState(false);
  const [draftImage, setDraftImage] = useState<QuestionImage | null>(question.image ?? null);
  const updateImage = useUpdateQuestionImage(examId);

  const handleOpenChange = (nextOpen: boolean) => {
    setOpen(nextOpen);
    if (nextOpen) {
      setDraftImage(question.image ?? null);
    }
  };

  const handleSave = () => {
    updateImage.mutate(
      { questionId: question.id, image: draftImage },
      {
        onSuccess: () => {
          toast.success("تصویر سؤال به‌روزرسانی شد");
          setOpen(false);
        },
        onError: (err) => toast.error(err instanceof ApiError ? err.detail : "خطا در ذخیره تصویر"),
      }
    );
  };

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogTrigger asChild>
        <Button variant="ghost" size="sm" className="h-7 px-2 text-xs">
          <ImageIcon className="h-3.5 w-3.5" />
          {question.image ? "ویرایش تصویر" : "افزودن تصویر"}
        </Button>
      </DialogTrigger>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>تنظیم تصویر صورت سؤال</DialogTitle>
        </DialogHeader>
        <QuestionImageEditor
          value={draftImage}
          onChange={setDraftImage}
          previewQuestionText={question.question_text}
        />
        <DialogFooter>
          <Button type="button" onClick={handleSave} disabled={updateImage.isPending}>
            {updateImage.isPending ? "در حال ذخیره..." : "ذخیره تصویر"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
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
          {formatFaNumber(sheet.answered_questions)} از {formatFaNumber(sheet.total_questions)}
        </Badge>
      </TableCell>
      <TableCell>
        <div className="flex flex-wrap items-center gap-1.5">
          <GradingStatusBadge status={sheet.overall_status} />
          {sheet.is_online_submission && (
            <Badge variant="outline" className="gap-1 text-xs">
              <Lock className="h-3 w-3" />
              آنلاین
            </Badge>
          )}
        </div>
      </TableCell>
      <TableCell>
        {sheet.total_score !== null && sheet.total_score !== undefined ? (
          <span className="font-semibold">
            {formatFaNumber(sheet.total_score)} از {formatFaNumber(sheet.max_total_score)}
          </span>
        ) : (
          "—"
        )}
      </TableCell>
      <TableCell>
        <div className="flex flex-wrap items-center gap-2">
          <Button size="sm" variant="default" asChild className="gap-1">
            <Link to={`/exams/${examId}/students/${sheet.student_id}/result`}>
              <Eye className="h-3.5 w-3.5" />
              مشاهده پاسخ‌ها و کارنامه
            </Link>
          </Button>
          {!sheet.is_online_submission && (
            <Button variant="outline" size="sm" asChild>
              <Link to={`/exams/${examId}/students/${sheet.student_id}/answer`}>
                ثبت/ویرایش پاسخ
              </Link>
            </Button>
          )}
          <Button variant="outline" size="sm" onClick={handleGrade} disabled={gradeSheet.isPending}>
            {gradeSheet.isPending ? "در حال تصحیح..." : "تصحیح مجدد"}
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
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <StatBox label="تعداد شرکت‌کنندگان" value={formatFaNumber(results.length)} />
            <StatBox
              label="میانگین درصد نمرات"
              value={`${formatFaNumber(
                results.reduce((acc, r) => acc + r.percentage, 0) / results.length,
                1
              )}٪`}
            />
            <StatBox
              label="بالاترین نمره"
              value={formatFaNumber(Math.max(...results.map((r) => r.total_score)))}
            />
          </div>

          <div className="rounded-lg border">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>دانش‌آموز</TableHead>
                  <TableHead>نمره</TableHead>
                  <TableHead>درصد</TableHead>
                  <TableHead>وضعیت بازبینی</TableHead>
                  <TableHead className="text-left">پاسخ‌ها و جزئیات</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {results.map((summary) => (
                  <ResultRow key={summary.student_id} examId={examId} summary={summary} />
                ))}
              </TableBody>
            </Table>
          </div>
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
  const pct = Math.min(100, Math.max(0, summary.percentage));
  const barColor =
    pct >= 70 ? "bg-emerald-500" : pct >= 50 ? "bg-sky-500" : "bg-amber-500";

  return (
    <TableRow>
      <TableCell className="font-semibold">{studentName}</TableCell>
      <TableCell>
        <div className="space-y-1.5">
          <div className="flex items-center gap-1.5 font-semibold">
            <span>{formatFaNumber(summary.total_score)}</span>
            <span className="text-xs font-normal text-muted-foreground">
              از {formatFaNumber(summary.max_total_score)}
            </span>
          </div>
          <div className="h-2 w-28 overflow-hidden rounded-full bg-muted">
            <div className={`h-full rounded-full ${barColor}`} style={{ width: `${pct}%` }} />
          </div>
        </div>
      </TableCell>
      <TableCell>
        <Badge variant={pct >= 70 ? "success" : pct >= 50 ? "secondary" : "warning"}>
          {formatFaNumber(summary.percentage)}٪
        </Badge>
      </TableCell>
      <TableCell>
        {summary.needs_review_question_count > 0 ? (
          <Badge variant="warning">
            {formatFaNumber(summary.needs_review_question_count)} مورد نیازمند بازبینی
          </Badge>
        ) : (
          <Badge variant="outline">تصحیح‌شده</Badge>
        )}
      </TableCell>
      <TableCell className="text-left">
        <Button size="sm" asChild className="gap-1.5">
          <Link to={`/exams/${examId}/students/${summary.student_id}/result`}>
            <Eye className="h-3.5 w-3.5" />
            مشاهده پاسخ‌ها و جزئیات
          </Link>
        </Button>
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

// * --------------------------------- تب برگه چاپی A4 ---------------------------------

function PrintableTab({ examId, hasQuestions }: { examId: string; hasQuestions: boolean }) {
  const [pageSize, setPageSize] = useState<"a4" | "a5" | "letter">("a4");
  const [pageMode, setPageMode] = useState<string>("auto");
  const [customPages, setCustomPages] = useState<string>("2");
  const [dpi, setDpi] = useState<string>("150");
  const [includeHeader, setIncludeHeader] = useState<boolean>(true);
  const [includeAnswerBoxes, setIncludeAnswerBoxes] = useState<boolean>(true);

  if (!hasQuestions) {
    return (
      <EmptyState
        title="هنوز سؤالی برای این آزمون ثبت نشده"
        description="برای تولید برگه چاپی A4 ابتدا حداقل یک سؤال به آزمون اضافه کنید."
      />
    );
  }

  const parsedCustom = Math.max(1, Math.min(20, Number(customPages) || 1));
  const targetPages =
    pageMode === "auto" ? null : pageMode === "custom" ? parsedCustom : Number(pageMode);

  const params = {
    pageSize,
    targetPages,
    dpi: Number(dpi),
    includeHeader,
    includeAnswerBoxes,
  };

  return (
    <PrintablePreviewBody
      examId={examId}
      params={params}
      pageSize={pageSize}
      setPageSize={setPageSize}
      pageMode={pageMode}
      setPageMode={setPageMode}
      customPages={customPages}
      setCustomPages={setCustomPages}
      dpi={dpi}
      setDpi={setDpi}
      includeHeader={includeHeader}
      setIncludeHeader={setIncludeHeader}
      includeAnswerBoxes={includeAnswerBoxes}
      setIncludeAnswerBoxes={setIncludeAnswerBoxes}
    />
  );
}

function PrintablePreviewBody({
  examId,
  params,
  pageSize,
  setPageSize,
  pageMode,
  setPageMode,
  customPages,
  setCustomPages,
  dpi,
  setDpi,
  includeHeader,
  setIncludeHeader,
  includeAnswerBoxes,
  setIncludeAnswerBoxes,
}: {
  examId: string;
  params: import("@/api/exams").PrintableExamParams;
  pageSize: "a4" | "a5" | "letter";
  setPageSize: (v: "a4" | "a5" | "letter") => void;
  pageMode: string;
  setPageMode: (v: string) => void;
  customPages: string;
  setCustomPages: (v: string) => void;
  dpi: string;
  setDpi: (v: string) => void;
  includeHeader: boolean;
  setIncludeHeader: (v: boolean) => void;
  includeAnswerBoxes: boolean;
  setIncludeAnswerBoxes: (v: boolean) => void;
}) {
  const { data: preview, isLoading, isError, error } = usePrintableExamPreview(examId, params);

  return (
    <div className="space-y-6">
      <Card className="no-print">
        <CardHeader>
          <CardTitle className="text-base">تنظیمات چاپ و خروجی عکس برگه آزمون</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="space-y-2">
              <Label>اندازه برگه</Label>
              <Select value={pageSize} onValueChange={(v) => setPageSize(v as "a4" | "a5" | "letter")}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="a4">A4 استاندارد</SelectItem>
                  <SelectItem value="a5">A5</SelectItem>
                  <SelectItem value="letter">Letter</SelectItem>
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-2">
              <Label>تعداد صفحات خروجی</Label>
              <Select value={pageMode} onValueChange={setPageMode}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="auto">خودکار (متناسب با محتوا)</SelectItem>
                  <SelectItem value="1">۱ صفحه (فشرده در یک برگه)</SelectItem>
                  <SelectItem value="2">۲ صفحه</SelectItem>
                  <SelectItem value="3">۳ صفحه</SelectItem>
                  <SelectItem value="custom">تعداد دلخواه (N صفحه)...</SelectItem>
                </SelectContent>
              </Select>
            </div>

            {pageMode === "custom" && (
              <div className="space-y-2">
                <Label>تعداد دقیق صفحات (۱ تا ۲۰)</Label>
                <Input
                  type="number"
                  min={1}
                  max={20}
                  value={customPages}
                  onChange={(e) => setCustomPages(e.target.value)}
                />
              </div>
            )}

            <div className="space-y-2">
              <Label>کیفیت تصویر (DPI)</Label>
              <Select value={dpi} onValueChange={setDpi}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="150">۱۵۰ DPI (سریع و استاندارد چاپ)</SelectItem>
                  <SelectItem value="200">۲۰۰ DPI (کیفیت بالا)</SelectItem>
                  <SelectItem value="300">۳۰۰ DPI (چاپ حرفه‌ای)</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-6 text-sm">
            <label className="flex cursor-pointer items-center gap-2">
              <input
                type="checkbox"
                checked={includeHeader}
                onChange={(e) => setIncludeHeader(e.target.checked)}
                className="h-4 w-4 rounded border-input"
              />
              سربرگ مشخصات دانش‌آموز
            </label>
            <label className="flex cursor-pointer items-center gap-2">
              <input
                type="checkbox"
                checked={includeAnswerBoxes}
                onChange={(e) => setIncludeAnswerBoxes(e.target.checked)}
                className="h-4 w-4 rounded border-input"
              />
              کادر پاسخ دانش‌آموز (مناسب پرینت و اسکن مجدد)
            </label>
          </div>

          <div className="flex flex-wrap gap-2 border-t pt-4">
            <Button type="button" onClick={() => window.print()} disabled={!preview}>
              <Printer className="h-4 w-4" />
              پرینت مستقیم
            </Button>
            <Button variant="outline" asChild>
              <a href={examsApi.getPrintableZipUrl(examId, params)} download>
                <FileArchive className="h-4 w-4" />
                دانلود همه عکس‌ها (ZIP)
              </a>
            </Button>
            <Button variant="outline" asChild>
              <a href={examsApi.getPrintablePdfUrl(examId, params)} download>
                <FileText className="h-4 w-4" />
                دانلود PDF آماده چاپ
              </a>
            </Button>
          </div>
        </CardContent>
      </Card>

      {isLoading && <LoadingState />}
      {isError && <ErrorState error={error} />}

      {preview && (
        <div className="space-y-6">
          <p className="no-print text-sm text-muted-foreground">
            خروجی آماده شد: {preview.page_count} صفحه ({preview.page_size.toUpperCase()} · {preview.dpi} DPI)
          </p>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            {preview.pages.map((page) => (
              <div key={page.page_number} className="space-y-2">
                <div className="no-print flex items-center justify-between">
                  <span className="text-sm font-medium">
                    صفحه {page.page_number} از {preview.page_count} ({page.width}×{page.height}px)
                  </span>
                  <Button size="sm" variant="ghost" asChild>
                    <a href={examsApi.getPrintablePageUrl(examId, page.page_number, params)} download>
                      <Download className="h-4 w-4" />
                      دانلود PNG
                    </a>
                  </Button>
                </div>
                <img
                  src={page.image_data_url}
                  alt={`صفحه ${page.page_number} آزمون`}
                  className="print-page-img w-full rounded-lg border bg-white shadow-sm"
                />
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
