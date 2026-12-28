// * ==============================================================================
// *                            ReviewQueuePage
// * ==============================================================================

import { useState } from "react";
import type { FormEvent } from "react";
import { toast } from "sonner";
import { ApiError } from "@/api/client";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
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
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { EmptyState, ErrorState } from "@/components/common/StateViews";
import { CardGridSkeleton } from "@/components/ui/skeleton";
import { PageHeader } from "@/components/common/PageHeader";
import { GradingMethodBadge } from "@/components/common/StatusBadges";
import { useExams } from "@/hooks/useExams";
import { useRespondObjection, useTeacherObjections } from "@/hooks/useObjections";
import { useOverrideGradeResult, useReviewQueue } from "@/hooks/useReview";
import { formatAnswerContent } from "@/lib/formatAnswer";
import { formatFaNumber } from "@/lib/formatNumber";
import type { AnswerContent, GradeObjection, ReviewQueueItem } from "@/types/domain";

const ALL_EXAMS_VALUE = "__all__";

export function ReviewQueuePage() {
  const [examFilter, setExamFilter] = useState<string | undefined>(undefined);
  const { data: exams } = useExams();
  const { data: items, isLoading, isError, error } = useReviewQueue(examFilter);
  const { data: objections, isLoading: objLoading } = useTeacherObjections(examFilter);
  const pendingObjections = (objections ?? []).filter((o) => o.status === "pending").length;

  return (
    <div>
      <PageHeader
        title="صف بازبینی و اعتراض‌ها"
        description="مواردی که نیاز به بررسی معلم دارند و اعتراض‌های ثبت‌شده توسط دانش‌آموزان"
      />

      <div className="mb-4 max-w-xs">
        <Select
          value={examFilter ?? ALL_EXAMS_VALUE}
          onValueChange={(v) => setExamFilter(v === ALL_EXAMS_VALUE ? undefined : v)}
        >
          <SelectTrigger>
            <SelectValue placeholder="همه آزمون‌ها" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value={ALL_EXAMS_VALUE}>همه آزمون‌ها</SelectItem>
            {exams?.map((exam) => (
              <SelectItem key={exam.id} value={exam.id}>
                {exam.title}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <Tabs defaultValue="queue" dir="rtl">
        <TabsList className="flex w-full flex-wrap justify-start gap-1 sm:w-fit">
          <TabsTrigger value="queue" className="gap-1.5">
            صف بازبینی ({formatFaNumber(items?.length ?? 0)})
          </TabsTrigger>
          <TabsTrigger value="objections" className="gap-1.5">
            اعتراض‌های دانش‌آموزان
            {pendingObjections > 0 ? (
              <span className="inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-destructive px-1.5 text-[10px] font-bold text-destructive-foreground">
                {formatFaNumber(pendingObjections)}
              </span>
            ) : (
              <span className="text-xs text-muted-foreground">
                ({formatFaNumber(objections?.length ?? 0)})
              </span>
            )}
          </TabsTrigger>
        </TabsList>

        <TabsContent value="queue" className="mt-4">
          {isLoading && <CardGridSkeleton count={4} cols={2} label="در حال بارگذاری صف بازبینی..." />}
          {isError && <ErrorState error={error} />}

          {items && items.length === 0 && (
            <EmptyState
              title="صف بازبینی خالی است"
              description="هیچ موردی نیازمند بررسی معلم نیست."
            />
          )}

          {items && items.length > 0 && (
            <div className="space-y-3">
              {items.map((item) => (
                <ReviewItemCard key={item.grade_result.id} item={item} />
              ))}
            </div>
          )}
        </TabsContent>

        <TabsContent value="objections" className="mt-4">
          {objLoading && <CardGridSkeleton count={2} cols={2} label="در حال بارگذاری اعتراض‌ها..." />}
          {!objLoading && (!objections || objections.length === 0) && (
            <EmptyState
              title="اعتراضی ثبت نشده است"
              description="هر زمان دانش‌آموزی به نمره خود اعتراض کند، اینجا نمایش داده می‌شود."
            />
          )}
          {objections && objections.length > 0 && (
            <div className="space-y-3">
              {objections.map((obj) => (
                <ObjectionCard key={obj.id} objection={obj} />
              ))}
            </div>
          )}
        </TabsContent>
      </Tabs>
    </div>
  );
}

function ObjectionCard({ objection }: { objection: GradeObjection }) {
  const [note, setNote] = useState(objection.teacher_note ?? "");
  const respond = useRespondObjection();

  const handleRespond = (status: "resolved" | "rejected") => {
    respond.mutate(
      { objectionId: objection.id, status, teacherNote: note },
      {
        onSuccess: () =>
          toast.success(status === "resolved" ? "اعتراض رسیدگی و تأیید شد" : "اعتراض رد شد"),
        onError: (err) => toast.error(err instanceof ApiError ? err.detail : "خطا در ثبت پاسخ"),
      }
    );
  };

  return (
    <Card className={objection.status === "pending" ? "border-warning/50" : undefined}>
      <CardContent className="space-y-3 p-5">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <p className="font-semibold">
              {objection.student_name} · {objection.exam_title}
            </p>
            <p className="mt-1 text-xs text-muted-foreground">
              {objection.question_text
                ? `سؤال: ${objection.question_text}`
                : "اعتراض به کل کارنامه"}
            </p>
          </div>
          {objection.status === "resolved" ? (
            <Badge variant="success">تأیید و رسیدگی شد</Badge>
          ) : objection.status === "rejected" ? (
            <Badge variant="destructive">رد شد</Badge>
          ) : (
            <Badge variant="warning">در انتظار پاسخ</Badge>
          )}
        </div>

        <div className="rounded-md bg-muted/50 p-3 text-sm">
          <span className="text-xs font-semibold text-muted-foreground">دلیل دانش‌آموز: </span>
          <span>{objection.reason || "دلیلی ذکر نشده است."}</span>
        </div>

        <div className="space-y-2">
          <Input
            placeholder="توضیح یا پاسخ معلم (اختیاری)..."
            value={note}
            onChange={(e) => setNote(e.target.value)}
          />
          <div className="flex flex-wrap justify-end gap-2">
            <Button
              size="sm"
              variant="outline"
              disabled={respond.isPending}
              onClick={() => handleRespond("rejected")}
            >
              رد اعتراض
            </Button>
            <Button
              size="sm"
              disabled={respond.isPending}
              onClick={() => handleRespond("resolved")}
            >
              تأیید و رسیدگی شد
            </Button>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

function ReviewItemCard({ item }: { item: ReviewQueueItem }) {
  const [dialogOpen, setDialogOpen] = useState(false);
  const { grade_result: result } = item;

  return (
    <Card>
      <CardContent className="space-y-3 p-5">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <p className="font-medium">{item.question_text}</p>
            <p className="mt-1 text-sm text-muted-foreground">
              {item.student_full_name}
              {item.student_code && ` (${item.student_code})`} · {item.exam_title}
              {item.question_topic && ` · ${item.question_topic}`}
            </p>
          </div>
          <div className="flex items-center gap-2">
            <GradingMethodBadge method={result.grading_method} />
            <Badge variant="warning">اطمینان {result.confidence.final_score}٪</Badge>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-2 rounded-md bg-muted/50 p-3 text-xs sm:grid-cols-2">
          <div>
            <span className="text-muted-foreground">پاسخ ثبت‌شده دانش‌آموز: </span>
            <span className="font-medium text-foreground">
              {item.student_answer ? formatAnswerContent(item.student_answer) : "—"}
            </span>
          </div>
          {item.correct_answer && (
            <div>
              <span className="text-muted-foreground">پاسخ مرجع: </span>
              <span className="font-medium text-foreground">
                {formatAnswerContent(item.correct_answer)}
              </span>
            </div>
          )}
          {item.extracted_text && (
            <div className="sm:col-span-2">
              <span className="text-muted-foreground">متن خام استخراج‌شده (OCR): </span>
              <span className="font-medium text-foreground">«{item.extracted_text}»</span>
            </div>
          )}
        </div>

        <p className="text-sm">{result.reasoning}</p>

        <div className="flex items-center justify-between border-t pt-3">
          <span className="text-sm text-muted-foreground">
            نمره پیشنهادی: <span className="font-semibold text-foreground">{result.score}</span> از{" "}
            {result.max_score}
          </span>

          <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
            <DialogTrigger asChild>
              <Button size="sm">بررسی و ثبت نظر</Button>
            </DialogTrigger>
            <OverrideDialogContent item={item} onDone={() => setDialogOpen(false)} />
          </Dialog>
        </div>
      </CardContent>
    </Card>
  );
}

function OverrideDialogContent({ item, onDone }: { item: ReviewQueueItem; onDone: () => void }) {
  const { grade_result: result } = item;
  const [score, setScore] = useState(String(result.score));
  const [reasoning, setReasoning] = useState(result.reasoning);
  const [correctedText, setCorrectedText] = useState(
    item.student_answer?.text ?? item.student_answer?.selected_option ?? ""
  );
  const [correctedNumeric, setCorrectedNumeric] = useState(
    item.student_answer?.numeric_value !== undefined && item.student_answer?.numeric_value !== null
      ? String(item.student_answer.numeric_value)
      : ""
  );
  const [correctedUnit, setCorrectedUnit] = useState(item.student_answer?.unit ?? "");
  const override = useOverrideGradeResult();

  const isOcrExtracted = Boolean(item.extracted_text);

  const buildCorrectedAnswer = (): AnswerContent | undefined => {
    if (!isOcrExtracted || !item.question_type) return undefined;
    if (item.question_type === "numeric") {
      if (correctedNumeric.trim() === "") return undefined;
      return {
        numeric_value: Number(correctedNumeric),
        unit: correctedUnit.trim() || undefined,
      };
    }
    if (item.question_type === "multiple_choice" || item.question_type === "true_false") {
      if (!correctedText.trim()) return undefined;
      return { selected_option: correctedText.trim() };
    }
    if (!correctedText.trim()) return undefined;
    return { text: correctedText.trim() };
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    override.mutate(
      {
        gradeResultId: result.id,
        payload: {
          final_score: Number(score),
          teacher_reasoning: reasoning,
          corrected_answer: buildCorrectedAnswer(),
        },
      },
      {
        onSuccess: () => {
          toast.success("تأیید و اصلاح معلم ثبت شد");
          onDone();
        },
        onError: (err) => toast.error(err instanceof ApiError ? err.detail : "خطا در ثبت نظر"),
      }
    );
  };

  return (
    <DialogContent>
      <DialogHeader>
        <DialogTitle>بررسی و اصلاح نتیجه تصحیح</DialogTitle>
      </DialogHeader>

      <div className="space-y-1 rounded-md bg-muted p-3 text-sm text-muted-foreground">
        <p>دلیل فعلی سیستم: {result.reasoning}</p>
        {item.extracted_text && <p>متن استخراج‌شده: «{item.extracted_text}»</p>}
        {!isOcrExtracted && (
          <p className="pt-1 text-xs font-medium text-amber-700 dark:text-amber-300">
            پاسخ دانش‌آموز غیرقابل ویرایش است؛ فقط می‌توانید نمره و توضیح معلم را اصلاح کنید.
          </p>
        )}
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        {isOcrExtracted &&
          (item.question_type === "numeric" ? (
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-2">
                <Label htmlFor="corrected-num">اصلاح متن خوانده‌شده عددی (OCR)</Label>
                <Input
                  id="corrected-num"
                  type="number"
                  step="any"
                  value={correctedNumeric}
                  onChange={(e) => setCorrectedNumeric(e.target.value)}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="corrected-unit">واحد (اختیاری)</Label>
                <Input
                  id="corrected-unit"
                  value={correctedUnit}
                  onChange={(e) => setCorrectedUnit(e.target.value)}
                />
              </div>
            </div>
          ) : (
            <div className="space-y-2">
              <Label htmlFor="corrected-answer">اصلاح متن خوانده‌شده از تصویر (OCR)</Label>
              <Input
                id="corrected-answer"
                value={correctedText}
                onChange={(e) => setCorrectedText(e.target.value)}
              />
            </div>
          ))}

        <div className="space-y-2">
          <Label htmlFor="override-score">نمره نهایی (حداکثر {result.max_score})</Label>
          <Input
            id="override-score"
            type="number"
            min={0}
            max={result.max_score}
            step="0.5"
            value={score}
            onChange={(e) => setScore(e.target.value)}
            required
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="override-reasoning">دلیل تصمیم معلم</Label>
          <Textarea
            id="override-reasoning"
            value={reasoning}
            onChange={(e) => setReasoning(e.target.value)}
            required
          />
        </div>
        <DialogFooter>
          <Button type="submit" disabled={override.isPending}>
            {override.isPending ? "در حال ثبت..." : "ثبت و تأیید نهایی"}
          </Button>
        </DialogFooter>
      </form>
    </DialogContent>
  );
}
