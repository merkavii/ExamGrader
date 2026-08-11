// * ==============================================================================
// *                            AnswerEntryPage
// * ==============================================================================
// ? Endpoint ها: GET /exams/{id} (سؤال‌ها)، GET /exams/{id}/students/{id}/answers
// ? (پیش‌پرشدن با پاسخ قبلی در صورت وجود)، POST .../answers (ثبت)،
// ? POST .../answers/extract-from-image (پیشنهاد از روی عکس - اختیاری)
//
// ! پاسخ خالی یک حالت معتبر است: هیچ فیلدی required نیست و ارسال با مقدار خالی
// ! خطای Validation نمایش نمی‌دهد - دقیقاً طبق قانون صریح این صفحه.
// ! استخراج از عکس فقط همین فرم را از قبل پر می‌کند - چیزی خودکار ذخیره
// ! نمی‌شود؛ معلم همچنان باید «ثبت پاسخ‌ها» را بزند، درست مثل ورود کاملاً دستی.

import { useEffect, useRef, useState } from "react";
import type { ChangeEvent, FormEvent } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { ImagePlus, Sparkles } from "lucide-react";
import { ApiError } from "@/api/client";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import { ErrorState, LoadingState } from "@/components/common/StateViews";
import { PageHeader } from "@/components/common/PageHeader";
import { useExam } from "@/hooks/useExams";
import { useStudent } from "@/hooks/useStudents";
import { useExtractAnswersFromImage, useStudentAnswers, useSubmitAnswers } from "@/hooks/useSheets";
import type { AnswerContent, ExtractedAnswer } from "@/types/domain";

export function AnswerEntryPage() {
  const { examId, studentId } = useParams<{ examId: string; studentId: string }>();
  const { data: exam, isLoading: examLoading, isError, error } = useExam(examId);
  const { data: student } = useStudent(studentId);
  const { data: existingAnswers } = useStudentAnswers(examId, studentId);
  const submitAnswers = useSubmitAnswers(examId!, studentId!);
  const extractFromImage = useExtractAnswersFromImage(examId!, studentId!);
  const navigate = useNavigate();

  const [answersByQuestion, setAnswersByQuestion] = useState<Record<string, AnswerContent>>({});
  // ? اطلاعات کمکی استخراج (متن خام OCR + اطمینان) - جدا از answersByQuestion
  // ? نگه داشته می‌شود چون این‌ها فقط "راهنما" هستند، نه بخشی از داده‌ای که ثبت می‌شود.
  const [extractionHints, setExtractionHints] = useState<Record<string, ExtractedAnswer>>({});

  // ? پیش‌پرکردن فرم با پاسخ‌های قبلاً ثبت‌شده - فقط یک‌بار وقتی داده رسید
  useEffect(() => {
    if (!existingAnswers) return;
    const initial: Record<string, AnswerContent> = {};
    for (const answer of existingAnswers) {
      initial[answer.question_id] = answer.answer_content;
    }
    setAnswersByQuestion((prev) => ({ ...initial, ...prev }));
  }, [existingAnswers]);

  if (examLoading) return <LoadingState />;
  if (isError) return <ErrorState error={error} />;
  if (!exam || !examId || !studentId) return null;

  const updateAnswer = (questionId: string, content: AnswerContent) => {
    setAnswersByQuestion((prev) => ({ ...prev, [questionId]: content }));
  };

  const handleImageSelected = (file: File) => {
    extractFromImage.mutate(file, {
      onSuccess: (result) => {
        // ? دقیقاً همان state فرم دستی را پر می‌کند - معلم از همین‌جا می‌تواند
        // ? هرکدام را مثل حالت کاملاً دستی ویرایش کند، قبل از ثبت نهایی.
        const suggested: Record<string, AnswerContent> = {};
        const hints: Record<string, ExtractedAnswer> = {};
        for (const item of result.extracted_answers) {
          suggested[item.question_id] = item.suggested_answer;
          hints[item.question_id] = item;
        }
        setAnswersByQuestion((prev) => ({ ...prev, ...suggested }));
        setExtractionHints(hints);

        if (result.quality_issues.length > 0) {
          toast.warning(`کیفیت عکس مطلوب نیست: ${result.quality_issues.join("، ")}`);
        } else {
          toast.success("پاسخ‌ها از روی عکس پیشنهاد شدند - قبل از ثبت بررسی کنید");
        }
      },
      onError: (err) => toast.error(err instanceof ApiError ? err.detail : "خطا در پردازش عکس"),
    });
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    submitAnswers.mutate(
      {
        answers: exam.questions.map((q) => ({
          question_id: q.id,
          // ? اگر معلم چیزی برای این سؤال وارد نکرده، یک AnswerContent کاملاً
          // ? خالی ارسال می‌شود - Backend این را وضعیت معتبر "بدون پاسخ" می‌داند.
          answer_content: answersByQuestion[q.id] ?? {},
        })),
      },
      {
        onSuccess: () => {
          toast.success("پاسخ‌ها ثبت شد");
          navigate(`/exams/${examId}`);
        },
        onError: (err) => toast.error(err instanceof ApiError ? err.detail : "خطا در ثبت پاسخ‌ها"),
      }
    );
  };

  return (
    <div className="mx-auto max-w-2xl">
      <PageHeader
        title={`ثبت پاسخ - ${student?.full_name ?? "..."}`}
        description={exam.title}
      />

      <ImageUploadSection onImageSelected={handleImageSelected} isPending={extractFromImage.isPending} />

      <form onSubmit={handleSubmit} className="space-y-4">
        {exam.questions.map((question, index) => (
          <Card key={question.id}>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-medium">
                {index + 1}. {question.question_text}
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              <QuestionAnswerInput
                question={question}
                value={answersByQuestion[question.id] ?? {}}
                onChange={(content) => updateAnswer(question.id, content)}
              />
              <ExtractionHint hint={extractionHints[question.id]} />
            </CardContent>
          </Card>
        ))}

        <Button type="submit" className="w-full" disabled={submitAnswers.isPending}>
          {submitAnswers.isPending ? "در حال ثبت..." : "ثبت پاسخ‌ها"}
        </Button>
      </form>
    </div>
  );
}

function QuestionAnswerInput({
  question,
  value,
  onChange,
}: {
  question: import("@/types/domain").Question;
  value: AnswerContent;
  onChange: (content: AnswerContent) => void;
}) {
  switch (question.question_type) {
    case "multiple_choice":
      return (
        <Select
          value={value.selected_option ?? undefined}
          onValueChange={(v) => onChange({ selected_option: v })}
        >
          <SelectTrigger>
            {/* ? بدون پاسخ = معتبر - جای‌نگهدار فقط نمایشی است، هیچ اجباری وجود ندارد */}
            <SelectValue placeholder="بدون پاسخ" />
          </SelectTrigger>
          <SelectContent>
            {question.options?.map((option) => (
              <SelectItem key={option} value={option}>
                {option}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      );

    case "true_false":
      return (
        <Select
          value={value.selected_option ?? undefined}
          onValueChange={(v) => onChange({ selected_option: v })}
        >
          <SelectTrigger>
            <SelectValue placeholder="بدون پاسخ" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="true">درست</SelectItem>
            <SelectItem value="false">غلط</SelectItem>
          </SelectContent>
        </Select>
      );

    case "numeric":
      return (
        <div className="max-w-xs space-y-1">
          <Input
            type="number"
            step="any"
            placeholder="بدون پاسخ"
            value={value.numeric_value ?? ""}
            onChange={(e) =>
              onChange({
                numeric_value: e.target.value === "" ? null : Number(e.target.value),
              })
            }
          />
          <Label className="text-xs font-normal text-muted-foreground">
            نمره کامل: {question.correct_answer.numeric_value} (خطای مجاز: ±{question.numeric_tolerance})
          </Label>
        </div>
      );

    case "short_answer":
      return (
        <Input
          placeholder="بدون پاسخ"
          value={value.text ?? ""}
          onChange={(e) => onChange({ text: e.target.value })}
        />
      );

    case "essay":
      return (
        <Textarea
          placeholder="بدون پاسخ"
          rows={4}
          value={value.text ?? ""}
          onChange={(e) => onChange({ text: e.target.value })}
        />
      );

    default:
      return <p className="text-sm text-muted-foreground">این نوع سؤال هنوز در فرم پشتیبانی نمی‌شود.</p>;
  }
}

// * ------------------------------ بخش آپلود عکس ------------------------------

function ImageUploadSection({
  onImageSelected,
  isPending,
}: {
  onImageSelected: (file: File) => void;
  isPending: boolean;
}) {
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) onImageSelected(file);
    // ? خالی کردن input تا اگر معلم همان فایل را دوباره انتخاب کرد، رویداد change دوباره فعال شود
    e.target.value = "";
  };

  return (
    <Card className="mb-4 border-dashed">
      <CardContent className="flex flex-col items-center gap-3 p-5 text-center">
        <Sparkles className="h-6 w-6 text-primary" />
        <div>
          <p className="text-sm font-medium">پیشنهاد پاسخ از روی عکس برگه (اختیاری)</p>
          <p className="mt-1 text-xs text-muted-foreground">
            بعد از آپلود، فرم زیر با پاسخ‌های پیشنهادی پر می‌شود - قبل از ثبت، حتماً بررسی و در صورت نیاز اصلاح کنید.
          </p>
        </div>
        <input
          ref={fileInputRef}
          type="file"
          accept="image/*"
          className="hidden"
          onChange={handleFileChange}
        />
        <Button
          type="button"
          variant="outline"
          onClick={() => fileInputRef.current?.click()}
          disabled={isPending}
        >
          <ImagePlus className="h-4 w-4" />
          {isPending ? "در حال پردازش عکس..." : "انتخاب عکس"}
        </Button>
      </CardContent>
    </Card>
  );
}

function ExtractionHint({ hint }: { hint: ExtractedAnswer | undefined }) {
  if (!hint) return null;
  return (
    <div className="flex items-center gap-2 text-xs text-muted-foreground">
      <Sparkles className="h-3 w-3 shrink-0" />
      <span>متن خوانده‌شده از عکس: «{hint.raw_text || "—"}»</span>
      <Badge variant={hint.extraction_confidence >= 70 ? "success" : "warning"}>
        اطمینان {hint.extraction_confidence}٪
      </Badge>
    </div>
  );
}
