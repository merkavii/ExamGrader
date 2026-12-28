// * ==============================================================================
// *                            GradeResultPage
// * ==============================================================================
// ? Endpoint ها: GET /exams/{id}/students/{id}/results (فقط خواندن، بدون تصحیح
// ? مجدد) + GET /exams/{id} + GET /exams/{id}/students/{id}/answers + Override نمره.

import { useState } from "react";
import type { FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowRight, CheckCircle2, Lock, Pencil } from "lucide-react";
import { toast } from "sonner";
import { ApiError } from "@/api/client";
import { PageHeader } from "@/components/common/PageHeader";
import { QuestionContentWithImage } from "@/components/common/QuestionImageBlock";
import { EmptyState, ErrorState, LoadingState } from "@/components/common/StateViews";
import {
  GradingMethodBadge,
  GradingStatusBadge,
  questionTypeLabel,
} from "@/components/common/StatusBadges";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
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
import { Textarea } from "@/components/ui/textarea";
import { useExam } from "@/hooks/useExams";
import { useExamResults, useGradeSingleSheet, useStudentResults } from "@/hooks/useGrading";
import { useOverrideGradeResult } from "@/hooks/useReview";
import { useStudentAnswers } from "@/hooks/useSheets";
import { useStudent } from "@/hooks/useStudents";
import { formatAnswerContent } from "@/lib/formatAnswer";
import { formatFaNumber } from "@/lib/formatNumber";
import type { GradeResult } from "@/types/domain";

export function GradeResultPage() {
  const { examId, studentId } = useParams<{ examId: string; studentId: string }>();
  const { data: results, isLoading, isError, error } = useStudentResults(examId, studentId);
  const { data: exam } = useExam(examId);
  const { data: student } = useStudent(studentId);
  const { data: answers } = useStudentAnswers(examId, studentId);
  const { data: examResults } = useExamResults(examId);
  const gradeSheet = useGradeSingleSheet(examId ?? "", studentId ?? "");

  if (isLoading) return <LoadingState />;
  if (isError) return <ErrorState error={error} />;

  const answerByQuestion = new Map(answers?.map((a) => [a.question_id, a]));
  const questionById = new Map(exam?.questions.map((q) => [q.id, q]));
  const isOnlineSubmission = Boolean(answers?.some((a) => a.source === "api"));

  if (!results || results.length === 0) {
    if (exam && answers && answers.length > 0) {
      return (
        <div className="mx-auto max-w-4xl space-y-6">
          <PageHeader
            title={`پاسخ‌های ثبت‌شده ${student?.full_name ?? ""}`}
            description={`${exam.title} · این برگه هنوز تصحیح نشده است`}
            actions={
              <div className="flex flex-wrap items-center gap-2">
                <Button
                  size="sm"
                  disabled={gradeSheet.isPending}
                  onClick={() =>
                    gradeSheet.mutate(undefined, {
                      onSuccess: () => toast.success("تصحیح برگه با موفقیت انجام شد"),
                      onError: (err) =>
                        toast.error(err instanceof ApiError ? err.detail : "خطا در تصحیح برگه"),
                    })
                  }
                >
                  {gradeSheet.isPending ? "در حال تصحیح..." : "تصحیح این برگه"}
                </Button>
                {examId && (
                  <Button variant="outline" size="sm" asChild>
                    <Link to={`/exams/${examId}`}>
                      <ArrowRight className="h-4 w-4" />
                      بازگشت به آزمون
                    </Link>
                  </Button>
                )}
              </div>
            }
          />
          <div className="space-y-3">
            {exam.questions.map((q, idx) => {
              const ans = answerByQuestion.get(q.id);
              return (
                <Card key={q.id}>
                  <CardHeader className="pb-2">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-semibold">
                          سؤال {formatFaNumber(idx + 1)}
                        </span>
                        <Badge variant="outline">{questionTypeLabel(q.question_type)}</Badge>
                      </div>
                      <Badge variant="secondary">تصحیح‌نشده</Badge>
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-2 text-sm">
                    <QuestionContentWithImage questionText={q.question_text} image={q.image} />
                    <div className="rounded-md border bg-muted/30 p-3">
                      <p className="mb-1 text-xs font-medium text-muted-foreground">
                        پاسخ دانش‌آموز:
                      </p>
                      <p dir="auto">
                        {ans ? formatAnswerContent(ans.answer_content) : "پاسخی ثبت نشده"}
                      </p>
                    </div>
                  </CardContent>
                </Card>
              );
            })}
          </div>
        </div>
      );
    }

    return (
      <EmptyState
        title="هنوز نتیجه‌ای برای این دانش‌آموز ثبت نشده"
        description="ابتدا از صفحه آزمون، این برگه را تصحیح کنید."
        action={
          examId && (
            <Button asChild variant="outline">
              <Link to={`/exams/${examId}`}>بازگشت به آزمون</Link>
            </Button>
          )
        }
      />
    );
  }

  const summary = examResults?.find((s) => s.student_id === studentId);
  const pct = summary?.percentage ?? 0;
  const barColor =
    pct >= 70 ? "bg-emerald-500" : pct >= 50 ? "bg-sky-500" : "bg-amber-500";

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <PageHeader
        title={`کارنامه و پاسخ‌های ${student?.full_name ?? ""}`}
        description={
          [exam?.title, student?.username ? `@${student.username}` : null, student?.student_code]
            .filter(Boolean)
            .join(" · ") || undefined
        }
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {isOnlineSubmission && (
              <Badge variant="outline" className="gap-1.5 border-amber-500/40 text-amber-700 dark:text-amber-300">
                <Lock className="h-3.5 w-3.5" />
                پاسخ دانش‌آموز غیرقابل ویرایش است
              </Badge>
            )}
            {examId && (
              <Button variant="outline" size="sm" asChild>
                <Link to={`/exams/${examId}`}>
                  <ArrowRight className="h-4 w-4" />
                  بازگشت به آزمون
                </Link>
              </Button>
            )}
          </div>
        }
      />

      {summary && (
        <Card className="border-primary/20 bg-gradient-to-l from-primary/5 via-card to-card">
          <CardContent className="flex flex-wrap items-center justify-between gap-4 p-5">
            <div className="space-y-2">
              <p className="text-xs font-medium text-muted-foreground">جمع نمره کسب‌شده</p>
              <div className="flex items-baseline gap-2">
                <span className="text-3xl font-extrabold text-foreground">
                  {formatFaNumber(summary.total_score)}
                </span>
                <span className="text-sm text-muted-foreground">
                  از {formatFaNumber(summary.max_total_score)} نمره
                </span>
              </div>
              <div className="h-2.5 w-52 overflow-hidden rounded-full bg-muted">
                <div
                  className={`h-full rounded-full transition-all ${barColor}`}
                  style={{ width: `${Math.min(100, Math.max(0, pct))}%` }}
                />
              </div>
            </div>

            <div className="flex items-center gap-3">
              <div className="text-left">
                <p className="text-xs text-muted-foreground">درصد کل</p>
                <Badge
                  variant={pct >= 50 ? "success" : "warning"}
                  className="mt-1 px-3 py-1 text-base font-bold"
                >
                  {formatFaNumber(pct)}٪
                </Badge>
              </div>
              <div className="text-left">
                <p className="text-xs text-muted-foreground">سؤالات نیازمند بازبینی</p>
                <p className="mt-1 text-center text-sm font-semibold">
                  {summary.needs_review_question_count > 0
                    ? `${formatFaNumber(summary.needs_review_question_count)} مورد`
                    : "ندارد"}
                </p>
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      <div className="space-y-4">
        {results.map((result, idx) => {
          const question = questionById.get(result.question_id);
          const studentAnswer = answerByQuestion.get(result.question_id);
          const isFull = result.score >= result.max_score && result.max_score > 0;
          const isZero = result.score === 0;

          return (
            <Card key={result.id}>
              <CardHeader className="flex flex-row flex-wrap items-start justify-between gap-3 pb-3">
                <div className="min-w-0 flex-1 space-y-1">
                  <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                    <span>سؤال {formatFaNumber(idx + 1)}</span>
                    {question && (
                      <Badge variant="outline">{questionTypeLabel(question.question_type)}</Badge>
                    )}
                    <GradingStatusBadge status={result.status} />
                    <GradingMethodBadge method={result.grading_method} />
                  </div>
                  <QuestionContentWithImage
                    questionText={question?.question_text ?? "سؤال"}
                    image={question?.image}
                    className="pt-1 text-sm font-semibold"
                  />
                </div>

                <div className="flex shrink-0 flex-col items-end gap-1.5">
                  <Badge
                    variant={isFull ? "success" : isZero ? "destructive" : "warning"}
                    className="px-3 py-1 text-sm font-bold"
                  >
                    {formatFaNumber(result.score)} از {formatFaNumber(result.max_score)}
                  </Badge>
                  <OverrideScoreDialog result={result} />
                </div>
              </CardHeader>

              <CardContent className="space-y-3 text-sm">
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div className="rounded-lg border bg-muted/40 p-3">
                    <div className="flex items-center justify-between gap-2 text-xs text-muted-foreground">
                      <span>پاسخ ثبت‌شدهٔ دانش‌آموز</span>
                      <span className="inline-flex items-center gap-1 text-[11px]">
                        <Lock className="h-3 w-3" />
                        غیرقابل تغییر
                      </span>
                    </div>
                    <p className="mt-1.5 font-medium text-foreground">
                      {studentAnswer ? formatAnswerContent(studentAnswer.answer_content) : "پاسخی ثبت نشده"}
                    </p>
                  </div>

                  {question && (
                    <div className="rounded-lg border border-emerald-500/25 bg-emerald-500/5 p-3">
                      <div className="flex items-center gap-1 text-xs text-emerald-700 dark:text-emerald-300">
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        <span>پاسخ مرجع صحیح</span>
                      </div>
                      <p className="mt-1.5 font-medium">
                        {formatAnswerContent(question.correct_answer)}
                      </p>
                    </div>
                  )}
                </div>

                <div className="rounded-lg border p-3">
                  <p className="text-xs text-muted-foreground">توضیح و دلیل نمره‌دهی</p>
                  <p className="mt-1 leading-relaxed">{result.reasoning}</p>
                </div>

                <div className="flex items-center justify-between text-xs text-muted-foreground">
                  <span>اطمینان سیستم در تصحیح: {formatFaNumber(result.confidence.final_score)}٪</span>
                </div>
              </CardContent>
            </Card>
          );
        })}
      </div>
    </div>
  );
}

function OverrideScoreDialog({ result }: { result: GradeResult }) {
  const [open, setOpen] = useState(false);
  const [score, setScore] = useState(String(result.score));
  const [reasoning, setReasoning] = useState(result.reasoning);
  const overrideGrade = useOverrideGradeResult();

  function handleOpenChange(next: boolean) {
    setOpen(next);
    if (next) {
      setScore(String(result.score));
      setReasoning(result.reasoning);
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const numeric = Number(score);
    if (!Number.isFinite(numeric) || numeric < 0 || numeric > result.max_score) {
      toast.error(`نمره باید بین ۰ تا ${formatFaNumber(result.max_score)} باشد`);
      return;
    }
    if (!reasoning.trim()) {
      toast.error("دلیل تغییر نمره را وارد کنید");
      return;
    }

    overrideGrade.mutate(
      {
        gradeResultId: result.id,
        payload: {
          final_score: numeric,
          teacher_reasoning: reasoning.trim(),
        },
      },
      {
        onSuccess: () => {
          toast.success("نمره و نظر معلم ثبت شد (پاسخ دانش‌آموز بدون تغییر باقی ماند)");
          setOpen(false);
        },
        onError: (err) => toast.error(err instanceof ApiError ? err.detail : "خطا در اصلاح نمره"),
      }
    );
  }

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogTrigger asChild>
        <Button variant="ghost" size="sm" className="h-7 px-2 text-xs">
          <Pencil className="h-3.5 w-3.5" />
          تغییر نمره
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>اصلاح نمره توسط معلم</DialogTitle>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor={`override-score-${result.id}`}>
              نمره نهایی (حداکثر {formatFaNumber(result.max_score)})
            </Label>
            <Input
              id={`override-score-${result.id}`}
              type="number"
              step="0.25"
              min={0}
              max={result.max_score}
              value={score}
              onChange={(e) => setScore(e.target.value)}
              required
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor={`override-reason-${result.id}`}>توضیح معلم</Label>
            <Textarea
              id={`override-reason-${result.id}`}
              rows={3}
              value={reasoning}
              onChange={(e) => setReasoning(e.target.value)}
              required
            />
          </div>
          <DialogFooter>
            <Button type="submit" disabled={overrideGrade.isPending}>
              {overrideGrade.isPending ? "در حال ذخیره..." : "ثبت نمره نهایی"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
