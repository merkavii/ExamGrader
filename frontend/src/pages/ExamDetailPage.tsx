// * ==============================================================================
// *                            ExamDetailPage
// * ==============================================================================

import { useRef, useState } from "react";
import type { ChangeEvent, FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import {
  BookmarkPlus,
  CalendarClock,
  ChevronDown,
  Clock,
  Copy,
  Download,
  Eye,
  FileArchive,
  FileSpreadsheet,
  FileText,
  HelpCircle,
  ImageIcon,
  Library,
  Lock,
  MoreVertical,
  Pencil,
  Plus,
  Printer,
  RefreshCw,
  Send,
  Settings,
  Trash2,
  UserPlus,
  Users,
} from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ApiError, apiDownloadBlob } from "@/api/client";
import { formatFaNumber } from "@/lib/formatNumber";
import { examsApi } from "@/api/exams";
import { gradingApi } from "@/api/grading";
import { sheetsApi } from "@/api/sheets";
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
  useAddBankItemToExam,
  useQuestionBank,
  useSaveToQuestionBank,
} from "@/hooks/useQuestionBank";
import {
  useDeleteExam,
  useDeleteQuestion,
  useExam,
  usePrintableExamPreview,
  usePublishExamResults,
  useUpdateExam,
  useUpdateQuestionImage,
} from "@/hooks/useExams";
import { useStudents } from "@/hooks/useStudents";
import { useImportAnswersCsv } from "@/hooks/useSheets";
import {
  useExamHistory,
  useExamProcessingStatus,
  useGradeAllSheets,
  useGradeSingleSheet,
  usePublishSelectedStudents,
} from "@/hooks/useGrading";
import { useExamAnalytics } from "@/hooks/useAnalytics";
import type { Exam, Question, QuestionImage, SheetProcessingItem } from "@/types/domain";

export function ExamDetailPage() {
  const { examId } = useParams<{ examId: string }>();
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState("questions");
  const [menuOpen, setMenuOpen] = useState(false);
  const { data: exam, isLoading, isError, error } = useExam(examId);
  const { data: statusData } = useExamProcessingStatus(examId);
  const { data: classes } = useClasses();
  const deleteExam = useDeleteExam();
  const publishResults = usePublishExamResults(examId ?? "");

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
          description={`${formatFaNumber(exam.questions.length)} سؤال`}
          actions={
            <div className="flex flex-wrap items-center gap-2">
              <Button variant="outline" size="sm" onClick={copyShareLink}>
                <Copy className="h-4 w-4" />
                کپی لینک یکتا
              </Button>
              <Button
                variant={exam.results_published ? "outline" : "default"}
                size="sm"
                className="gap-1.5"
                disabled={publishResults.isPending}
                onClick={() => {
                  const next = !exam.results_published;
                  publishResults.mutate(next, {
                    onSuccess: () =>
                      toast.success(
                        next
                          ? "کارنامه‌های این آزمون برای دانش‌آموزان منتشر شد"
                          : "کارنامه‌ها از دید دانش‌آموزان مخفی شد"
                      ),
                    onError: (err) =>
                      toast.error(err instanceof ApiError ? err.detail : "خطا در تغییر وضعیت انتشار"),
                  });
                }}
              >
                <Send className="h-3.5 w-3.5" />
                {exam.results_published ? "مخفی کردن همه کارنامه‌ها" : "انتشار همه کارنامه‌ها"}
              </Button>
              <ExamSettingsDialog exam={exam} />

              <div className="relative">
                <Button
                  variant="ghost"
                  size="icon"
                  className="h-9 w-9 text-muted-foreground hover:text-foreground"
                  onClick={() => setMenuOpen((prev) => !prev)}
                  aria-label="گزینه‌های بیشتر"
                >
                  <MoreVertical className="h-4 w-4" />
                </Button>
                {menuOpen && (
                  <>
                    <div
                      className="fixed inset-0 z-40"
                      onClick={() => setMenuOpen(false)}
                    />
                    <div className="absolute end-0 top-10 z-50 w-44 rounded-lg border bg-popover p-1 shadow-lg">
                      <button
                        type="button"
                        disabled={deleteExam.isPending}
                        onClick={() => {
                          setMenuOpen(false);
                          handleDeleteExam();
                        }}
                        className="flex w-full items-center gap-2 rounded-md px-3 py-2 text-start text-sm text-muted-foreground transition-colors hover:bg-destructive/10 hover:text-destructive disabled:opacity-50"
                      >
                        <Trash2 className="h-4 w-4" />
                        حذف آزمون
                      </button>
                    </div>
                  </>
                )}
              </div>
            </div>
          }
        />

        <div className="mb-4 flex flex-wrap gap-2">
          {exam.duration_minutes && (
            <Badge variant="outline" className="gap-1">
              <Clock className="h-3.5 w-3.5" />
              زمان: {formatFaNumber(exam.duration_minutes)} دقیقه
            </Badge>
          )}
          {exam.starts_at && (
            <Badge variant="outline" className="gap-1">
              <CalendarClock className="h-3.5 w-3.5" />
              شروع: {new Date(exam.starts_at).toLocaleString("fa-IR", { dateStyle: "short", timeStyle: "short" })}
            </Badge>
          )}
          {exam.ends_at && (
            <Badge variant="outline" className="gap-1">
              <CalendarClock className="h-3.5 w-3.5" />
              پایان: {new Date(exam.ends_at).toLocaleString("fa-IR", { dateStyle: "short", timeStyle: "short" })}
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
          <Badge variant={exam.results_published ? "success" : "warning"}>
            {exam.results_published ? "کارنامه منتشرشده" : "کارنامه مخفی (در انتظار انتشار شما)"}
          </Badge>
          {exam.allow_student_photo_upload && (
            <Badge variant="outline" className="gap-1">
              <ImageIcon className="h-3.5 w-3.5" />
              ارسال عکس توسط دانش‌آموز فعال
            </Badge>
          )}
        </div>
      </div>

      <Tabs value={activeTab} onValueChange={setActiveTab} dir="rtl">
        <TabsList className="no-print flex w-full flex-wrap justify-start gap-1 sm:w-fit">
          <TabsTrigger value="questions">
            سؤال‌ها ({formatFaNumber(exam.questions.length)})
          </TabsTrigger>
          <TabsTrigger value="printable">برگه چاپی (A4)</TabsTrigger>
          <TabsTrigger value="sheets-results">
            برگه‌ها و نتایج ({formatFaNumber(statusData?.submitted_sheets_count ?? 0)})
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
        <TabsContent value="sheets-results">
          <SheetsAndResultsTab examId={examId} />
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

function toDatetimeLocalValue(iso?: string | null): string {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function ExamSettingsDialog({ exam }: { exam: Exam }) {
  const { data: classes } = useClasses();
  const updateExam = useUpdateExam(exam.id);
  const [open, setOpen] = useState(false);
  const [title, setTitle] = useState(exam.title);
  const [durationMinutes, setDurationMinutes] = useState(
    exam.duration_minutes ? String(exam.duration_minutes) : ""
  );
  const [startsAt, setStartsAt] = useState(toDatetimeLocalValue(exam.starts_at));
  const [endsAt, setEndsAt] = useState(toDatetimeLocalValue(exam.ends_at));
  const [targetClassId, setTargetClassId] = useState(exam.target_class_id ?? "all");
  const [accessPassword, setAccessPassword] = useState("");
  const [clearPassword, setClearPassword] = useState(false);
  const [autoGradeAndPublish, setAutoGradeAndPublish] = useState(
    Boolean(exam.auto_grade_and_publish)
  );
  const [allowStudentPhotoUpload, setAllowStudentPhotoUpload] = useState(
    Boolean(exam.allow_student_photo_upload)
  );
  const [shuffleQuestions, setShuffleQuestions] = useState(
    Boolean(exam.shuffle_questions)
  );
  const [shuffleOptions, setShuffleOptions] = useState(
    Boolean(exam.shuffle_options)
  );
  const [trackTabSwitches, setTrackTabSwitches] = useState(
    exam.track_tab_switches ?? true
  );

  function handleOpenChange(next: boolean) {
    setOpen(next);
    if (next) {
      setTitle(exam.title);
      setDurationMinutes(exam.duration_minutes ? String(exam.duration_minutes) : "");
      setStartsAt(toDatetimeLocalValue(exam.starts_at));
      setEndsAt(toDatetimeLocalValue(exam.ends_at));
      setTargetClassId(exam.target_class_id ?? "all");
      setAccessPassword("");
      setClearPassword(false);
      setAutoGradeAndPublish(Boolean(exam.auto_grade_and_publish));
      setAllowStudentPhotoUpload(Boolean(exam.allow_student_photo_upload));
      setShuffleQuestions(Boolean(exam.shuffle_questions));
      setShuffleOptions(Boolean(exam.shuffle_options));
      setTrackTabSwitches(exam.track_tab_switches ?? true);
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
        starts_at: startsAt ? new Date(startsAt).toISOString() : null,
        clear_starts_at: !startsAt,
        ends_at: endsAt ? new Date(endsAt).toISOString() : null,
        clear_ends_at: !endsAt,
        target_class_id: targetClassId !== "all" ? targetClassId : null,
        clear_target_class: targetClassId === "all",
        access_password: accessPassword.trim() ? accessPassword.trim() : null,
        clear_password: clearPassword,
        auto_grade_and_publish: autoGradeAndPublish,
        allow_student_photo_upload: allowStudentPhotoUpload,
        shuffle_questions: shuffleQuestions,
        shuffle_options: shuffleOptions,
        track_tab_switches: trackTabSwitches,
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
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label>شروع باز شدن (اختیاری)</Label>
              <Input
                type="datetime-local"
                dir="ltr"
                value={startsAt}
                onChange={(e) => setStartsAt(e.target.value)}
              />
            </div>
            <div className="space-y-1.5">
              <Label>مهلت پایان (اختیاری)</Label>
              <Input
                type="datetime-local"
                dir="ltr"
                value={endsAt}
                onChange={(e) => setEndsAt(e.target.value)}
              />
            </div>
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
          <label className="flex cursor-pointer items-start gap-2 rounded-md border bg-secondary/30 p-2.5 text-xs">
            <input
              type="checkbox"
              checked={autoGradeAndPublish}
              onChange={(e) => setAutoGradeAndPublish(e.target.checked)}
              className="mt-0.5 h-4 w-4 rounded border-input"
            />
            <span className="flex items-center gap-1.5 font-medium">
              تصحیح و ارسال خودکار کارنامه (در صورت نبود سؤال نیازمند بازبینی)
              <span
                className="text-muted-foreground"
                title="پس از ارسال پاسخ توسط دانش‌آموز، سیستم آزمون را تصحیح می‌کند و اگر نیاز به بازبینی انسانی نباشد، نتیجه را فوراً منتشر می‌کند."
              >
                <HelpCircle className="h-3.5 w-3.5" />
              </span>
            </span>
          </label>
          <label className="flex cursor-pointer items-start gap-2 rounded-md border bg-secondary/30 p-2.5 text-xs">
            <input
              type="checkbox"
              checked={allowStudentPhotoUpload}
              onChange={(e) => setAllowStudentPhotoUpload(e.target.checked)}
              className="mt-0.5 h-4 w-4 rounded border-input"
            />
            <span className="flex items-center gap-1.5 font-medium">
              اجازه ارسال عکس پاسخ دست‌نویس توسط دانش‌آموز
              <span
                className="text-muted-foreground"
                title="اگر فعال باشد، دانش‌آموز روی سؤالات عددی، پاسخ کوتاه و تشریحی می‌تواند عکس پاسخ خود را برای تبدیل به متن با AI ارسال کند."
              >
                <HelpCircle className="h-3.5 w-3.5" />
              </span>
            </span>
          </label>
          <div className="space-y-1.5 rounded-md border bg-secondary/30 p-2.5 text-xs">
            <p className="font-medium">ضدتقلب و تصادفی‌سازی آزمون آنلاین</p>
            <label className="flex cursor-pointer items-center gap-2">
              <input
                type="checkbox"
                checked={shuffleQuestions}
                onChange={(e) => setShuffleQuestions(e.target.checked)}
                className="h-3.5 w-3.5 rounded border-input"
              />
              ترتیب تصادفی سؤال‌ها برای هر دانش‌آموز
            </label>
            <label className="flex cursor-pointer items-center gap-2">
              <input
                type="checkbox"
                checked={shuffleOptions}
                onChange={(e) => setShuffleOptions(e.target.checked)}
                className="h-3.5 w-3.5 rounded border-input"
              />
              ترتیب تصادفی گزینه‌های سؤالات تستی
            </label>
            <label className="flex cursor-pointer items-center gap-2">
              <input
                type="checkbox"
                checked={trackTabSwitches}
                onChange={(e) => setTrackTabSwitches(e.target.checked)}
                className="h-3.5 w-3.5 rounded border-input"
              />
              ثبت خروج از تب/فوکوس و زمان هر سؤال
            </label>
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
  const saveToBank = useSaveToQuestionBank();

  function handleDeleteQuestion(questionId: string) {
    if (!window.confirm("آیا از حذف این سؤال مطمئن هستید؟")) return;
    deleteQuestion.mutate(questionId, {
      onSuccess: () => toast.success("سؤال حذف شد"),
      onError: (err) => toast.error(err instanceof ApiError ? err.detail : "خطا در حذف سؤال"),
    });
  }

  function handleSaveToBank(question: Question) {
    saveToBank.mutate(
      {
        question_text: question.question_text,
        question_type: question.question_type,
        correct_answer: question.correct_answer,
        max_score: question.max_score,
        numeric_tolerance: question.numeric_tolerance ?? null,
        rubric: question.rubric ?? null,
        options: question.options ?? null,
        image: question.image ?? null,
        topic: question.topic ?? null,
      },
      {
        onSuccess: () => toast.success("سؤال در بانک سؤال ذخیره شد"),
        onError: (err) =>
          toast.error(err instanceof ApiError ? err.detail : "خطا در ذخیره سؤال در بانک"),
      }
    );
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap justify-end gap-2">
        <PickFromBankDialog examId={examId} />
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
                  <Button
                    variant="ghost"
                    size="sm"
                    className="h-7 px-2 text-xs text-muted-foreground hover:text-primary"
                    onClick={() => handleSaveToBank(question)}
                    disabled={saveToBank.isPending}
                    title="ذخیره برای استفاده مجدد در آزمون‌های دیگر"
                  >
                    <BookmarkPlus className="h-3.5 w-3.5" />
                    ذخیره در بانک
                  </Button>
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

function PickFromBankDialog({ examId }: { examId: string }) {
  const [open, setOpen] = useState(false);
  const { data: bankItems, isLoading } = useQuestionBank();
  const addFromBank = useAddBankItemToExam();

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button size="sm" variant="outline" className="gap-1.5">
          <Library className="h-4 w-4" />
          افزودن از بانک سؤال
        </Button>
      </DialogTrigger>
      <DialogContent className="max-h-[80vh] max-w-xl overflow-y-auto">
        <DialogHeader>
          <DialogTitle>انتخاب سؤال از بانک سؤال</DialogTitle>
        </DialogHeader>
        {isLoading && <LoadingState label="در حال بارگذاری بانک سؤال..." />}
        {!isLoading && (!bankItems || bankItems.length === 0) && (
          <EmptyState
            title="بانک سؤال خالی است"
            description="ابتدا چند سؤال را با دکمه «ذخیره در بانک» ذخیره کنید."
          />
        )}
        <div className="space-y-2 py-2">
          {bankItems?.map((item) => (
            <div
              key={item.id}
              className="flex items-start justify-between gap-3 rounded-lg border p-3 text-sm"
            >
              <div className="min-w-0 flex-1 space-y-1">
                <p className="line-clamp-2 font-medium">{item.question_text}</p>
                <div className="flex flex-wrap gap-1.5">
                  <Badge variant="outline" className="text-[10px]">
                    {questionTypeLabel(item.question_type)}
                  </Badge>
                  <Badge variant="secondary" className="text-[10px]">
                    {formatFaNumber(item.max_score)} نمره
                  </Badge>
                  {item.topic && (
                    <Badge variant="secondary" className="text-[10px]">
                      {item.topic}
                    </Badge>
                  )}
                </div>
              </div>
              <Button
                size="sm"
                className="shrink-0"
                disabled={addFromBank.isPending}
                onClick={() => {
                  addFromBank.mutate(
                    { itemId: item.id, examId },
                    {
                      onSuccess: () => toast.success("سؤال به آزمون اضافه شد"),
                      onError: (err) =>
                        toast.error(err instanceof ApiError ? err.detail : "خطا در افزودن سؤال"),
                    }
                  );
                }}
              >
                <Plus className="h-3.5 w-3.5" />
                افزودن
              </Button>
            </div>
          ))}
        </div>
      </DialogContent>
    </Dialog>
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

// * -------------------------- تب یکپارچه برگه‌ها و نتایج --------------------------

function SheetsAndResultsTab({ examId }: { examId: string }) {
  const navigate = useNavigate();
  const csvInputRef = useRef<HTMLInputElement>(null);
  const qrInputRef = useRef<HTMLInputElement>(null);
  const [qrScanning, setQrScanning] = useState(false);

  function handleQrFileChange(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setQrScanning(true);
    void sheetsApi
      .detectQr(file)
      .then((res) => {
        if (!res.detected || !res.exam_id) {
          toast.warning(res.message || "کد QR معتبری شناسایی نشد.");
          return;
        }
        if (res.student_id) {
          toast.success(res.message);
          navigate(`/exams/${res.exam_id}/students/${res.student_id}/answer`);
        } else {
          toast.info(`${res.message} — لطفاً دانش‌آموز را انتخاب کنید.`);
        }
      })
      .catch((err) => {
        toast.error(err instanceof ApiError ? err.detail : "خطا در اسکن کد QR برگه");
      })
      .finally(() => setQrScanning(false));
  }
  const [selectedStudentId, setSelectedStudentId] = useState<string>("");
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [csvMenuOpen, setCsvMenuOpen] = useState(false);

  const { data: statusData, isLoading, isError, error } = useExamProcessingStatus(examId);
  const { data: students } = useStudents();
  const importCsv = useImportAnswersCsv(examId);
  const gradeAll = useGradeAllSheets(examId);
  const publishSelected = usePublishSelectedStudents(examId);

  const handleCsvChange = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    e.target.value = "";
    importCsv.mutate(file, {
      onSuccess: (summary) => {
        if (summary.skipped_count > 0) {
          toast.warning(
            `${formatFaNumber(summary.imported_count)} پاسخ ثبت شد؛ ${formatFaNumber(
              summary.skipped_count
            )} مورد خطا داشت`
          );
        } else {
          toast.success(
            `${formatFaNumber(summary.imported_count)} پاسخ از فایل CSV با موفقیت وارد شد`
          );
        }
      },
      onError: (err) => toast.error(err instanceof ApiError ? err.detail : "خطا در وارد کردن CSV"),
    });
  };

  const handleGradeAll = () => {
    gradeAll.mutate(undefined, {
      onSuccess: (data) =>
        toast.success(`تصحیح ${formatFaNumber(Object.keys(data).length)} برگه با موفقیت انجام شد`),
      onError: (err) => toast.error(err instanceof ApiError ? err.detail : "خطا در تصحیح دسته‌ای"),
    });
  };

  if (isLoading) return <LoadingState />;
  if (isError) return <ErrorState error={error} />;

  const toggleSelect = (sid: string) => {
    setSelectedIds((prev) =>
      prev.includes(sid) ? prev.filter((id) => id !== sid) : [...prev, sid]
    );
  };

  const handlePublishSelected = (publish: boolean) => {
    if (selectedIds.length === 0) return;
    publishSelected.mutate(
      { studentIds: selectedIds, publish },
      {
        onSuccess: (res) => {
          toast.success(
            publish
              ? `کارنامه ${formatFaNumber(res.updated_count)} دانش‌آموز انتخاب‌شده منتشر شد`
              : `کارنامه ${formatFaNumber(res.updated_count)} دانش‌آموز مخفی شد`
          );
          setSelectedIds([]);
        },
        onError: (err) =>
          toast.error(err instanceof ApiError ? err.detail : "خطا در تغییر وضعیت انتشار"),
      }
    );
  };

  const allSheets = statusData?.sheets ?? [];
  const gradedSheets = allSheets.filter(
    (s) => s.percentage !== null && s.percentage !== undefined
  );
  const selectableIds = allSheets
    .filter((s) => s.answered_questions > 0 || s.graded_questions > 0)
    .map((s) => s.student_id);
  const allSelected =
    selectableIds.length > 0 && selectableIds.every((id) => selectedIds.includes(id));

  const avgPercentage =
    gradedSheets.length > 0
      ? gradedSheets.reduce((acc, s) => acc + (s.percentage ?? 0), 0) / gradedSheets.length
      : null;

  return (
    <div className="space-y-4">
      {/* نوار ابزار واحد */}
      <Card>
        <CardContent className="flex flex-col gap-3 p-3.5 sm:flex-row sm:flex-wrap sm:items-center sm:justify-between">
          <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center">
            <Select value={selectedStudentId} onValueChange={setSelectedStudentId}>
              <SelectTrigger className="w-full sm:w-56">
                <SelectValue placeholder="انتخاب دانش‌آموز..." />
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
              disabled={!selectedStudentId}
              onClick={() => navigate(`/exams/${examId}/students/${selectedStudentId}/answer`)}
            >
              <UserPlus className="h-4 w-4" />
              ورود / آپلود برگه
            </Button>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="outline"
              onClick={handleGradeAll}
              disabled={gradeAll.isPending || !statusData || statusData.sheets.length === 0}
            >
              <RefreshCw className={`h-4 w-4 ${gradeAll.isPending ? "animate-spin" : ""}`} />
              {gradeAll.isPending ? "در حال تصحیح..." : "تصحیح همه برگه‌ها"}
            </Button>

            <input
              ref={qrInputRef}
              type="file"
              accept="image/*,application/pdf,.pdf"
              className="hidden"
              onChange={handleQrFileChange}
            />
            <Button
              variant="outline"
              disabled={qrScanning}
              onClick={() => qrInputRef.current?.click()}
              className="gap-1.5"
            >
              <ImageIcon className="h-4 w-4" />
              {qrScanning ? "در حال اسکن..." : "اسکن برگه با QR"}
            </Button>

            <input
              ref={csvInputRef}
              type="file"
              accept=".csv,text/csv"
              className="hidden"
              onChange={handleCsvChange}
            />
            <div className="relative">
              <Button
                variant="secondary"
                disabled={importCsv.isPending}
                onClick={() => setCsvMenuOpen((prev) => !prev)}
                className="gap-1.5"
              >
                <FileSpreadsheet className="h-4 w-4" />
                {importCsv.isPending ? "در حال ورود..." : "CSV"}
                <ChevronDown className="h-3.5 w-3.5" />
              </Button>
              {csvMenuOpen && (
                <>
                  <div
                    className="fixed inset-0 z-40"
                    onClick={() => setCsvMenuOpen(false)}
                  />
                  <div className="absolute end-0 top-11 z-50 w-52 rounded-lg border bg-popover p-1 shadow-lg">
                    <button
                      type="button"
                      onClick={() => {
                        setCsvMenuOpen(false);
                        csvInputRef.current?.click();
                      }}
                      className="flex w-full items-center gap-2 rounded-md px-3 py-2 text-start text-sm text-foreground transition-colors hover:bg-accent"
                    >
                      <FileSpreadsheet className="h-4 w-4 text-primary" />
                      ایمپورت پاسخ‌ها (CSV)
                    </button>
                    {gradedSheets.length > 0 && (
                      <button
                        type="button"
                        onClick={() => {
                          setCsvMenuOpen(false);
                          apiDownloadBlob(
                            gradingApi.getReportCsvUrl(examId),
                            `exam-${examId}-report.csv`
                          ).catch((err) =>
                            toast.error(err instanceof Error ? err.message : "خطا در دانلود گزارش")
                          );
                        }}
                        className="flex w-full items-center gap-2 rounded-md px-3 py-2 text-start text-sm text-foreground transition-colors hover:bg-accent"
                      >
                        <Download className="h-4 w-4 text-primary" />
                        اکسپورت گزارش نمرات (CSV)
                      </button>
                    )}
                  </div>
                </>
              )}
            </div>
          </div>
        </CardContent>
      </Card>

      {/* نوار آمار خلاصه */}
      {statusData && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <StatBox label="ثبت‌شده" value={formatFaNumber(statusData.submitted_sheets_count)} />
          <StatBox label="تصحیح‌شده" value={formatFaNumber(statusData.graded_sheets_count)} />
          <StatBox
            label="نیازمند بازبینی"
            value={formatFaNumber(statusData.needs_review_count)}
            highlight={statusData.needs_review_count > 0}
          />
          <StatBox
            label="میانگین درصد"
            value={avgPercentage !== null ? `${formatFaNumber(avgPercentage, 1)}٪` : "—"}
          />
        </div>
      )}

      {/* نوار انتخاب و انتشار فردی کارنامه‌ها */}
      {selectedIds.length > 0 && (
        <Card className="border-primary/40 bg-primary/5">
          <CardContent className="flex flex-wrap items-center justify-between gap-2 p-3">
            <span className="text-sm font-medium">
              {formatFaNumber(selectedIds.length)} دانش‌آموز انتخاب شده‌اند
            </span>
            <div className="flex flex-wrap items-center gap-2">
              <Button
                size="sm"
                className="gap-1.5"
                disabled={publishSelected.isPending}
                onClick={() => handlePublishSelected(true)}
              >
                <Send className="h-3.5 w-3.5" />
                انتشار کارنامه انتخاب‌شده‌ها
              </Button>
              <Button
                size="sm"
                variant="outline"
                disabled={publishSelected.isPending}
                onClick={() => handlePublishSelected(false)}
              >
                مخفی کردن انتخاب‌شده‌ها
              </Button>
              <Button
                size="sm"
                variant="ghost"
                onClick={() => setSelectedIds([])}
              >
                لغو انتخاب
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {/* جدول جامع (روشن برای پاسخ‌داده‌شده، خاموش برای بدون پاسخ) */}
      {!statusData || statusData.sheets.length === 0 ? (
        <EmptyState
          title="دانش‌آموزی برای این آزمون ثبت نشده"
          description="دانش‌آموزان متصل یا اعضای کلاس هدف به‌طور خودکار اینجا نمایش داده می‌شوند."
        />
      ) : (
        <div className="min-w-0 overflow-hidden rounded-lg border bg-card">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="w-10 text-start">
                  <input
                    type="checkbox"
                    aria-label="انتخاب همه دانش‌آموزان پاسخ‌داده"
                    checked={allSelected}
                    disabled={selectableIds.length === 0}
                    onChange={() =>
                      setSelectedIds(allSelected ? [] : selectableIds)
                    }
                    className="h-4 w-4 rounded border-input"
                  />
                </TableHead>
                <TableHead className="text-start">دانش‌آموز</TableHead>
                <TableHead className="text-start">تعداد پاسخ‌ها</TableHead>
                <TableHead className="text-start">وضعیت پردازش / انتشار</TableHead>
                <TableHead className="text-start">نمره</TableHead>
                <TableHead className="text-start">درصد</TableHead>
                <TableHead className="text-start">عملیات</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {statusData.sheets.map((sheet) => (
                <SheetResultRow
                  key={sheet.student_id}
                  examId={examId}
                  sheet={sheet}
                  selected={selectedIds.includes(sheet.student_id)}
                  onToggleSelect={() => toggleSelect(sheet.student_id)}
                />
              ))}
            </TableBody>
          </Table>
        </div>
      )}
    </div>
  );
}

function SheetResultRow({
  examId,
  sheet,
  selected,
  onToggleSelect,
}: {
  examId: string;
  sheet: SheetProcessingItem;
  selected: boolean;
  onToggleSelect: () => void;
}) {
  const gradeSheet = useGradeSingleSheet(examId, sheet.student_id);
  const publishSingle = usePublishSelectedStudents(examId);
  const hasParticipated = sheet.answered_questions > 0 || sheet.graded_questions > 0;
  const isComplete = sheet.answered_questions === sheet.total_questions && sheet.total_questions > 0;
  const hasScore = sheet.total_score !== null && sheet.total_score !== undefined;
  const pct = Math.min(100, Math.max(0, sheet.percentage ?? 0));
  const barColor =
    pct >= 70 ? "bg-emerald-500" : pct >= 50 ? "bg-amber-500" : "bg-red-500";

  const handleGrade = () => {
    gradeSheet.mutate(undefined, {
      onSuccess: () => toast.success(`برگه ${sheet.student_full_name} تصحیح شد`),
      onError: (err) => toast.error(err instanceof ApiError ? err.detail : "خطا در تصحیح"),
    });
  };

  const handleTogglePublish = () => {
    const next = !sheet.results_published;
    publishSingle.mutate(
      { studentIds: [sheet.student_id], publish: next },
      {
        onSuccess: () =>
          toast.success(
            next
              ? `کارنامه ${sheet.student_full_name} منتشر شد`
              : `کارنامه ${sheet.student_full_name} مخفی شد`
          ),
        onError: (err) =>
          toast.error(err instanceof ApiError ? err.detail : "خطا در تغییر وضعیت انتشار"),
      }
    );
  };

  return (
    <TableRow className={!hasParticipated ? "opacity-50" : selected ? "bg-primary/5" : undefined}>
      <TableCell className="text-start">
        <input
          type="checkbox"
          disabled={!hasParticipated}
          checked={selected}
          onChange={onToggleSelect}
          className="h-4 w-4 rounded border-input disabled:opacity-30"
          aria-label={`انتخاب ${sheet.student_full_name}`}
        />
      </TableCell>
      <TableCell className="text-start font-medium">
        <Link
          to={
            hasParticipated
              ? `/exams/${examId}/students/${sheet.student_id}/result`
              : `/exams/${examId}/students/${sheet.student_id}/answer`
          }
          className="inline-flex items-center gap-2 hover:underline"
        >
          <span
            className={`h-2 w-2 shrink-0 rounded-full ${
              hasParticipated ? "bg-emerald-500" : "bg-zinc-600"
            }`}
            title={hasParticipated ? "پاسخ ثبت کرده" : "هنوز پاسخ نداده"}
          />
          <div>
            <div>{sheet.student_full_name}</div>
            {sheet.student_code && (
              <div className="text-xs font-normal text-muted-foreground" dir="ltr">
                {sheet.student_code}
              </div>
            )}
          </div>
        </Link>
      </TableCell>
      <TableCell className="text-start">
        {hasParticipated ? (
          <Badge variant={isComplete ? "success" : "warning"}>
            {formatFaNumber(sheet.answered_questions)} از {formatFaNumber(sheet.total_questions)}
          </Badge>
        ) : (
          <span className="text-xs text-muted-foreground">بدون پاسخ</span>
        )}
      </TableCell>
      <TableCell className="text-start">
        {hasParticipated ? (
          <div className="flex flex-wrap items-center gap-1.5">
            <Badge variant="outline" className="gap-1 text-xs">
              {sheet.is_online_submission ? (
                <>
                  <Lock className="h-3 w-3" />
                  آنلاین
                </>
              ) : (
                "آپلودی / دستی"
              )}
            </Badge>
            <GradingStatusBadge status={sheet.overall_status} />
            {sheet.results_published ? (
              <Badge variant="success" className="text-[10px]">
                منتشرشده
              </Badge>
            ) : (
              <Badge variant="secondary" className="text-[10px]">
                مخفی
              </Badge>
            )}
            {sheet.is_flagged ? (
              <Badge
                variant="destructive"
                className="text-[10px]"
                title={`خروج از تب: ${formatFaNumber(sheet.tab_switch_count ?? 0)} بار | خروج از فوکوس: ${formatFaNumber(sheet.blur_count ?? 0)} بار`}
              >
                مشکوک ({formatFaNumber(sheet.tab_switch_count ?? 0)} خروج تب)
              </Badge>
            ) : (sheet.tab_switch_count ?? 0) > 0 ? (
              <Badge
                variant="warning"
                className="text-[10px]"
                title={`خروج از تب: ${formatFaNumber(sheet.tab_switch_count ?? 0)} بار | خروج از فوکوس: ${formatFaNumber(sheet.blur_count ?? 0)} بار`}
              >
                {formatFaNumber(sheet.tab_switch_count ?? 0)} خروج تب
              </Badge>
            ) : null}
          </div>
        ) : (
          <span className="text-xs text-muted-foreground">شرکت نکرده</span>
        )}
      </TableCell>
      <TableCell className="text-start">
        {hasScore ? (
          <div className="space-y-1.5">
            <div className="flex items-center gap-1.5 font-semibold">
              <span>{formatFaNumber(sheet.total_score)}</span>
              <span className="text-xs font-normal text-muted-foreground">
                از {formatFaNumber(sheet.max_total_score)}
              </span>
            </div>
            <div className="h-1.5 w-24 overflow-hidden rounded-full bg-secondary">
              <div className={`h-full rounded-full ${barColor}`} style={{ width: `${pct}%` }} />
            </div>
          </div>
        ) : (
          <span className="text-muted-foreground">—</span>
        )}
      </TableCell>
      <TableCell className="text-start">
        {hasScore ? (
          <Badge variant={pct >= 70 ? "success" : pct >= 50 ? "warning" : "destructive"}>
            {formatFaNumber(sheet.percentage)}٪
          </Badge>
        ) : (
          <span className="text-muted-foreground">—</span>
        )}
      </TableCell>
      <TableCell className="text-start">
        <div className="flex flex-wrap items-center gap-1.5">
          {hasParticipated ? (
            <>
              <Button size="sm" asChild className="gap-1">
                <Link to={`/exams/${examId}/students/${sheet.student_id}/result`}>
                  <Eye className="h-3.5 w-3.5" />
                  پاسخ‌ها
                </Link>
              </Button>
              {hasScore && (
                <Button
                  size="sm"
                  variant={sheet.results_published ? "secondary" : "outline"}
                  onClick={handleTogglePublish}
                  disabled={publishSingle.isPending}
                >
                  <Send className="h-3 w-3" />
                  {sheet.results_published ? "مخفی" : "انتشار"}
                </Button>
              )}
              {!sheet.is_online_submission && (
                <Button variant="ghost" size="sm" asChild className="text-muted-foreground">
                  <Link to={`/exams/${examId}/students/${sheet.student_id}/answer`}>
                    ویرایش
                  </Link>
                </Button>
              )}
              <Button
                variant="outline"
                size="sm"
                onClick={handleGrade}
                disabled={gradeSheet.isPending}
              >
                <RefreshCw className={`h-3.5 w-3.5 ${gradeSheet.isPending ? "animate-spin" : ""}`} />
                {gradeSheet.isPending ? "تصحیح..." : hasScore ? "مجدد" : "تصحیح"}
              </Button>
            </>
          ) : (
            <Button variant="outline" size="sm" asChild>
              <Link to={`/exams/${examId}/students/${sheet.student_id}/answer`}>
                <UserPlus className="h-3.5 w-3.5" />
                آپلود برگه
              </Link>
            </Button>
          )}
        </div>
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
        <StatBox label="شرکت‌کننده" value={formatFaNumber(analytics.participant_count)} />
        <StatBox label="میانگین درصد" value={`${formatFaNumber(analytics.average_percentage, 1)}٪`} />
        <StatBox label="بیشترین نمره" value={formatFaNumber(analytics.highest_score)} />
        <StatBox label="کمترین نمره" value={formatFaNumber(analytics.lowest_score)} />
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">سؤال‌های سخت (کمترین درصد پاسخ صحیح)</CardTitle>
        </CardHeader>
        <CardContent className="h-64" dir="ltr">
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
          <CardContent className="h-64" dir="ltr">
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
    <div className="rounded-lg border bg-card">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead className="text-start">دانش‌آموز</TableHead>
            <TableHead className="text-start">سؤال</TableHead>
            <TableHead className="text-start">تغییر نمره</TableHead>
            <TableHead className="text-start">منبع</TableHead>
            <TableHead className="text-start">دلیل</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {history.map((entry) => (
            <TableRow key={entry.id}>
              <TableCell className="text-start font-medium">
                {studentMap.get(entry.student_id) ?? entry.student_id}
              </TableCell>
              <TableCell
                dir="rtl"
                className="rtl-ellipsis max-w-xs text-start"
                style={{ unicodeBidi: "plaintext" }}
              >
                {questionMap.get(entry.question_id) ?? entry.question_id}
              </TableCell>
              <TableCell className="text-start font-medium">
                {entry.previous_score !== null && entry.previous_score !== undefined
                  ? `${formatFaNumber(entry.previous_score)} ← ${formatFaNumber(entry.new_score)}`
                  : formatFaNumber(entry.new_score)}
              </TableCell>
              <TableCell className="text-start">
                <GradingMethodBadge method={entry.grading_method} />
              </TableCell>
              <TableCell
                dir="rtl"
                className="rtl-ellipsis max-w-sm text-start text-xs text-muted-foreground"
                style={{ unicodeBidi: "plaintext" }}
              >
                {entry.reasoning}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
}

function StatBox({
  label,
  value,
  highlight = false,
}: {
  label: string;
  value: string | number;
  highlight?: boolean;
}) {
  return (
    <Card className={highlight ? "border-warning/60" : undefined}>
      <CardContent className="p-4">
        <p className="text-xs text-muted-foreground">{label}</p>
        <p className={`mt-1 text-2xl font-bold ${highlight ? "text-warning" : ""}`}>{value}</p>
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
  const [includeQr, setIncludeQr] = useState<boolean>(true);
  const [qrStudentId, setQrStudentId] = useState<string>("none");
  const { data: students } = useStudents();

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
    includeQr,
    studentId: qrStudentId !== "none" ? qrStudentId : null,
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
      includeQr={includeQr}
      setIncludeQr={setIncludeQr}
      qrStudentId={qrStudentId}
      setQrStudentId={setQrStudentId}
      students={students ?? []}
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
  includeQr,
  setIncludeQr,
  qrStudentId,
  setQrStudentId,
  students,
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
  includeQr: boolean;
  setIncludeQr: (v: boolean) => void;
  qrStudentId: string;
  setQrStudentId: (v: string) => void;
  students: import("@/types/domain").Student[];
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

          <div className="flex flex-wrap items-center gap-3 text-sm sm:gap-6">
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
            <label className="flex cursor-pointer items-center gap-2">
              <input
                type="checkbox"
                checked={includeQr}
                onChange={(e) => setIncludeQr(e.target.checked)}
                className="h-4 w-4 rounded border-input"
              />
              کد QR شناسایی خودکار روی برگه
            </label>
          </div>

          {includeQr && (
            <div className="max-w-xs space-y-1.5">
              <Label className="text-xs">صدور برگه اختصاصی برای دانش‌آموز (اختیاری)</Label>
              <Select value={qrStudentId} onValueChange={setQrStudentId}>
                <SelectTrigger className="h-9 text-xs">
                  <SelectValue placeholder="عمومی (فقط شناسه آزمون)" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="none">عمومی (فقط شناسه آزمون)</SelectItem>
                  {students.map((st) => (
                    <SelectItem key={st.id} value={st.id}>
                      {st.full_name}
                      {st.student_code ? ` (${st.student_code})` : ""}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          )}

          <div className="flex flex-wrap gap-2 border-t pt-4">
            <Button type="button" onClick={() => window.print()} disabled={!preview}>
              <Printer className="h-4 w-4" />
              پرینت مستقیم
            </Button>
            <Button
              type="button"
              variant="outline"
              onClick={() =>
                apiDownloadBlob(
                  examsApi.getPrintableZipUrl(examId, params),
                  `exam-${examId}-pages.zip`
                ).catch((err) =>
                  toast.error(err instanceof Error ? err.message : "خطا در دانلود ZIP")
                )
              }
            >
              <FileArchive className="h-4 w-4" />
              دانلود همه عکس‌ها (ZIP)
            </Button>
            <Button
              type="button"
              variant="outline"
              onClick={() =>
                apiDownloadBlob(
                  examsApi.getPrintablePdfUrl(examId, params),
                  `exam-${examId}.pdf`
                ).catch((err) =>
                  toast.error(err instanceof Error ? err.message : "خطا در دانلود PDF")
                )
              }
            >
              <FileText className="h-4 w-4" />
              دانلود PDF آماده چاپ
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
                  <Button
                    type="button"
                    size="sm"
                    variant="ghost"
                    onClick={() =>
                      apiDownloadBlob(
                        examsApi.getPrintablePageUrl(examId, page.page_number, params),
                        `exam-${examId}-page-${page.page_number}.png`
                      ).catch((err) =>
                        toast.error(err instanceof Error ? err.message : "خطا در دانلود PNG")
                      )
                    }
                  >
                    <Download className="h-4 w-4" />
                    دانلود PNG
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
