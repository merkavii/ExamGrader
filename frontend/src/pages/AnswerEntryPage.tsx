// * ==============================================================================
// *                            AnswerEntryPage
// * ==============================================================================

import { useEffect, useRef, useState } from "react";
import type { ChangeEvent, FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { FileText, ImagePlus, Lock, Sparkles } from "lucide-react";
import { ApiError } from "@/api/client";
import { sheetsApi } from "@/api/sheets";
import { Button } from "@/components/ui/button";
import { AiGeneratingLoader } from "@/components/ui/ai-generating-loader";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import { ErrorState, LoadingState } from "@/components/common/StateViews";
import { PageHeader } from "@/components/common/PageHeader";
import { QuestionContentWithImage } from "@/components/common/QuestionImageBlock";
import { useExam } from "@/hooks/useExams";
import { useGradeSingleSheet } from "@/hooks/useGrading";
import { useStudent } from "@/hooks/useStudents";
import {
  useExtractAnswersFromImage,
  useExtractAnswersFromPdf,
  useExtractAnswersWithAi,
  useExtractAnswersWithAiMulti,
  useStudentAnswers,
  useSubmitAnswers,
} from "@/hooks/useSheets";
import type { AnswerContent, AnswerSource, ExtractedAnswer, Question } from "@/types/domain";

export function AnswerEntryPage() {
  const { examId, studentId } = useParams<{ examId: string; studentId: string }>();
  const { data: exam, isLoading: examLoading, isError, error } = useExam(examId);
  const { data: student } = useStudent(studentId);
  const { data: existingAnswers } = useStudentAnswers(examId, studentId);
  const submitAnswers = useSubmitAnswers(examId!, studentId!);
  const gradeSheet = useGradeSingleSheet(examId!, studentId!);
  const extractFromImage = useExtractAnswersFromImage(examId!, studentId!);
  const extractWithAi = useExtractAnswersWithAi(examId!, studentId!);
  const extractWithAiMulti = useExtractAnswersWithAiMulti(examId!, studentId!);
  const extractFromPdf = useExtractAnswersFromPdf(examId!, studentId!);
  const navigate = useNavigate();

  const [answersByQuestion, setAnswersByQuestion] = useState<Record<string, AnswerContent>>({});
  const [extractionHints, setExtractionHints] = useState<Record<string, ExtractedAnswer>>({});
  const [activeSource, setActiveSource] = useState<AnswerSource>("manual");
  const [imageQualityScore, setImageQualityScore] = useState<number | null>(null);
  const [previewUrls, setPreviewUrls] = useState<string[]>([]);
  const [qrMatchNotice, setQrMatchNotice] = useState<{
    kind: "match" | "mismatch";
    message: string;
    targetExamId?: string | null;
    targetStudentId?: string | null;
  } | null>(null);

  const checkQrCode = (file: File) => {
    setQrMatchNotice(null);
    void sheetsApi
      .detectQr(file)
      .then((res) => {
        if (!res.detected || !res.exam_id) return;
        const examMismatch = res.exam_id !== examId;
        const studentMismatch = Boolean(res.student_id && res.student_id !== studentId);
        if (examMismatch || studentMismatch) {
          setQrMatchNotice({
            kind: "mismatch",
            message: `هشدار QR: این برگه متعلق به «${res.exam_title ?? res.exam_id}»${
              res.student_full_name ? ` — ${res.student_full_name}` : ""
            } است!`,
            targetExamId: res.exam_id,
            targetStudentId: res.student_id,
          });
          toast.warning("کد QR این برگه با آزمون یا دانش‌آموز فعلی مطابقت ندارد!");
        } else {
          setQrMatchNotice({
            kind: "match",
            message: `کد QR تأیید شد: ${res.exam_title ?? ""}${
              res.student_full_name ? ` — ${res.student_full_name}` : ""
            }`,
          });
        }
      })
      .catch(() => {
        // ignore QR scan errors during normal upload flow
      });
  };

  useEffect(() => {
    return () => {
      previewUrls.forEach((u) => URL.revokeObjectURL(u));
    };
  }, [previewUrls]);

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

  const isOnlineSubmission = Boolean(existingAnswers?.some((a) => a.source === "api"));

  if (isOnlineSubmission) {
    return (
      <div className="mx-auto max-w-2xl space-y-6">
        <PageHeader
          title={`برگه آنلاین - ${student?.full_name ?? "..."}`}
          description={exam.title}
        />
        <Card className="border-amber-500/40 bg-amber-500/5">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base text-amber-700 dark:text-amber-300">
              <Lock className="h-5 w-5" />
              پاسخ‌های ثبت‌شدهٔ آنلاین غیرقابل ویرایش هستند
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4 text-sm">
            <p className="text-muted-foreground">
              این دانش‌آموز آزمون را به‌صورت آنلاین حل و ارسال کرده است. برای حفظ صحت سوابق، معلم امکان تغییر دادن پاسخِ ثبت‌شدهٔ دانش‌آموز را ندارد و فقط می‌تواند نمره یا دلیل تصحیح را در صفحه نتایج اصلاح کند.
            </p>
            <div className="flex flex-wrap gap-2">
              <Button asChild>
                <Link to={`/exams/${examId}/students/${studentId}/result`}>
                  مشاهده پاسخ‌ها و کارنامه
                </Link>
              </Button>
              <Button variant="outline" asChild>
                <Link to={`/exams/${examId}`}>بازگشت به آزمون</Link>
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>
    );
  }

  const updateAnswer = (questionId: string, content: AnswerContent) => {
    setAnswersByQuestion((prev) => ({ ...prev, [questionId]: content }));
  };

  const applyExtractionResult = (
    extractedAnswers: ExtractedAnswer[],
    qualityScore: number,
    qualityIssues: string[],
    source: AnswerSource
  ) => {
    const suggested: Record<string, AnswerContent> = {};
    const hints: Record<string, ExtractedAnswer> = {};
    for (const item of extractedAnswers) {
      suggested[item.question_id] = item.suggested_answer;
      hints[item.question_id] = item;
    }
    setAnswersByQuestion((prev) => ({ ...prev, ...suggested }));
    setExtractionHints(hints);
    setActiveSource(source);
    setImageQualityScore(qualityScore);

    if (qualityIssues.length > 0) {
      toast.warning(`کیفیت فایل مطلوب نیست: ${qualityIssues.join("، ")}`);
    } else {
      toast.success("پاسخ‌ها استخراج شدند — قبل از ثبت نهایی بررسی و در صورت نیاز اصلاح کنید");
    }
  };

  const replacePreviews = (files: File[]) => {
    setPreviewUrls((prev) => {
      prev.forEach((u) => URL.revokeObjectURL(u));
      return files.map((f) => URL.createObjectURL(f));
    });
  };

  const handleImageSelected = (file: File) => {
    replacePreviews([file]);
    checkQrCode(file);

    extractFromImage.mutate(file, {
      onSuccess: (result) =>
        applyExtractionResult(
          result.extracted_answers,
          result.image_quality_score,
          result.quality_issues,
          "image"
        ),
      onError: (err) => toast.error(err instanceof ApiError ? err.detail : "خطا در پردازش عکس"),
    });
  };

  const handleAiImagesSelected = (files: File[]) => {
    if (files.length === 0) return;
    replacePreviews(files);
    checkQrCode(files[0]);

    const onSuccess = (result: {
      extracted_answers: ExtractedAnswer[];
      image_quality_score: number;
      quality_issues: string[];
    }) =>
      applyExtractionResult(
        result.extracted_answers,
        result.image_quality_score,
        result.quality_issues,
        "image"
      );
    const onError = (err: unknown) =>
      toast.error(err instanceof ApiError ? err.detail : "خطا در استخراج هوشمند دست‌خط");

    if (files.length === 1) {
      extractWithAi.mutate(files[0], { onSuccess, onError });
    } else {
      extractWithAiMulti.mutate(files, { onSuccess, onError });
    }
  };

  const handlePdfSelected = (file: File) => {
    replacePreviews([]);
    checkQrCode(file);

    extractFromPdf.mutate(file, {
      onSuccess: (result) => {
        applyExtractionResult(
          result.extraction.extracted_answers,
          result.extraction.image_quality_score,
          result.extraction.quality_issues,
          "pdf"
        );
        toast.info(
          `فایل PDF (${result.page_count} صفحه · حالت ${
            result.extraction_mode === "text" ? "متن دیجیتال" : "OCR تصویر"
          }) پردازش شد`
        );
      },
      onError: (err) => toast.error(err instanceof ApiError ? err.detail : "خطا در پردازش PDF"),
    });
  };

  const submitAndOptionallyGrade = (autoGrade: boolean) => {
    submitAnswers.mutate(
      {
        source: activeSource,
        answers: exam.questions.map((q) => {
          const hint = extractionHints[q.id];
          return {
            question_id: q.id,
            answer_content: answersByQuestion[q.id] ?? {},
            extraction_confidence: hint ? hint.extraction_confidence : undefined,
            image_quality:
              hint?.image_quality ?? (hint ? imageQualityScore ?? undefined : undefined),
            extracted_text: hint ? hint.raw_text : undefined,
          };
        }),
      },
      {
        onSuccess: () => {
          if (autoGrade) {
            gradeSheet.mutate(undefined, {
              onSuccess: () => {
                toast.success("پاسخ‌ها ثبت و بلافاصله تصحیح شدند");
                navigate(`/exams/${examId}/students/${studentId}/result`);
              },
              onError: (err) => {
                toast.error(
                  err instanceof ApiError ? err.detail : "پاسخ‌ها ثبت شد اما خطا در تصحیح رخ داد"
                );
                navigate(`/exams/${examId}`);
              },
            });
          } else {
            toast.success("پاسخ‌ها با موفقیت ثبت شد");
            navigate(`/exams/${examId}`);
          }
        },
        onError: (err) => toast.error(err instanceof ApiError ? err.detail : "خطا در ثبت پاسخ‌ها"),
      }
    );
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    submitAndOptionallyGrade(false);
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <PageHeader
        title={`ثبت پاسخ - ${student?.full_name ?? "..."}`}
        description={exam.title}
      />

      <SheetUploadSection
        onAiImagesSelected={handleAiImagesSelected}
        onImageSelected={handleImageSelected}
        onPdfSelected={handlePdfSelected}
        isAiPending={extractWithAi.isPending || extractWithAiMulti.isPending}
        isImagePending={extractFromImage.isPending}
        isPdfPending={extractFromPdf.isPending}
      />

      {qrMatchNotice && (
        <div
          className={`flex flex-wrap items-center justify-between gap-2 rounded-lg border px-4 py-2.5 text-xs ${
            qrMatchNotice.kind === "mismatch"
              ? "border-amber-500/50 bg-amber-500/10 text-amber-200"
              : "border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
          }`}
        >
          <span>{qrMatchNotice.message}</span>
          {qrMatchNotice.kind === "mismatch" &&
            qrMatchNotice.targetExamId &&
            qrMatchNotice.targetStudentId && (
              <Button size="sm" variant="outline" asChild className="h-7 text-xs">
                <Link
                  to={`/exams/${qrMatchNotice.targetExamId}/students/${qrMatchNotice.targetStudentId}/answer`}
                >
                  انتقال به برگه درست
                </Link>
              </Button>
            )}
        </div>
      )}

      {(extractWithAi.isPending || extractWithAiMulti.isPending) && (
        <Card className="border-primary/30 bg-card/90">
          <CardContent className="py-7">
            <AiGeneratingLoader
              size="md"
              label="در حال خواندن و استخراج هوشمند پاسخ‌ها از برگه..."
              sublabel="تصاویر به‌صورت موازی توسط Gemini Vision پردازش می‌شوند."
            />
          </CardContent>
        </Card>
      )}

      <div className={previewUrls.length > 0 ? "grid grid-cols-1 gap-6 lg:grid-cols-12" : ""}>
        {previewUrls.length > 0 && (
          <div className="lg:col-span-5">
            <Card className="sticky top-4">
              <CardHeader className="pb-2">
                <CardTitle className="text-sm">
                  پیش‌نمایش برگه‌های آپلودشده ({previewUrls.length} صفحه)
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                {previewUrls.map((url, idx) => (
                  <div key={url} className="space-y-1">
                    {previewUrls.length > 1 && (
                      <p className="text-[11px] text-muted-foreground">صفحه {idx + 1}</p>
                    )}
                    <img
                      src={url}
                      alt={`پیش‌نمایش صفحه ${idx + 1}`}
                      className="max-h-[60vh] w-full rounded-md border object-contain"
                    />
                  </div>
                ))}
              </CardContent>
            </Card>
          </div>
        )}

        <form onSubmit={handleSubmit} className={previewUrls.length > 0 ? "space-y-4 lg:col-span-7" : "mx-auto max-w-2xl space-y-4"}>
          {exam.questions.map((question, index) => (
            <Card key={question.id}>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm font-medium">
                  <QuestionContentWithImage
                    questionText={question.question_text}
                    image={question.image}
                    prefix={`${index + 1}.`}
                    className="text-sm font-medium"
                  />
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

          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              className="flex-1"
              disabled={submitAnswers.isPending || gradeSheet.isPending}
              onClick={() => submitAndOptionallyGrade(true)}
            >
              <Sparkles className="h-4 w-4" />
              {submitAnswers.isPending || gradeSheet.isPending
                ? "در حال ثبت و تصحیح..."
                : "ثبت و تصحیح فوری"}
            </Button>
            <Button
              type="submit"
              variant="outline"
              disabled={submitAnswers.isPending || gradeSheet.isPending}
            >
              {submitAnswers.isPending ? "در حال ثبت..." : "فقط ثبت پاسخ‌ها"}
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}

function QuestionAnswerInput({
  question,
  value,
  onChange,
}: {
  question: Question;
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
        <div className="space-y-1">
          <div className="flex max-w-sm gap-2">
            <Input
              type="number"
              step="any"
              placeholder="مقدار عددی (بدون پاسخ)"
              value={value.numeric_value ?? ""}
              onChange={(e) =>
                onChange({
                  ...value,
                  numeric_value: e.target.value === "" ? null : Number(e.target.value),
                })
              }
            />
            {question.correct_answer.unit && (
              <Input
                placeholder={`واحد (${question.correct_answer.unit})`}
                className="w-32"
                value={value.unit ?? ""}
                onChange={(e) =>
                  onChange({
                    ...value,
                    unit: e.target.value || null,
                  })
                }
              />
            )}
          </div>
          <Label className="text-xs font-normal text-muted-foreground">
            نمره کامل: {question.correct_answer.numeric_value}
            {question.correct_answer.unit ? ` ${question.correct_answer.unit}` : ""} (خطای مجاز: ±
            {question.numeric_tolerance})
          </Label>
        </div>
      );

    case "short_answer":
    case "fill_in_blank":
      return (
        <Input
          placeholder={
            question.question_type === "fill_in_blank"
              ? "پاسخ جای خالی (چندتایی با | جدا شود)"
              : "بدون پاسخ"
          }
          value={value.text ?? ""}
          onChange={(e) => onChange({ text: e.target.value })}
        />
      );

    case "matching": {
      const pairs = question.correct_answer.matching_pairs ?? {};
      const leftItems = Object.keys(pairs);
      const rightItems = Array.from(new Set(Object.values(pairs)));
      const currentMap = value.matching_pairs ?? {};
      return (
        <div className="space-y-2 rounded-md border p-3">
          {leftItems.map((left) => (
            <div key={left} className="flex flex-wrap items-center justify-between gap-2 text-sm">
              <span className="font-medium">{left}</span>
              <select
                value={currentMap[left] ?? ""}
                onChange={(e) => {
                  const nextMap = { ...currentMap };
                  if (e.target.value) nextMap[left] = e.target.value;
                  else delete nextMap[left];
                  onChange({ matching_pairs: nextMap });
                }}
                className="h-8 rounded-md border border-input bg-background px-2 text-xs sm:w-48"
              >
                <option value="">انتخاب کنید...</option>
                {rightItems.map((r) => (
                  <option key={r} value={r}>
                    {r}
                  </option>
                ))}
              </select>
            </div>
          ))}
        </div>
      );
    }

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

function SheetUploadSection({
  onAiImagesSelected,
  onImageSelected,
  onPdfSelected,
  isAiPending,
  isImagePending,
  isPdfPending,
}: {
  onAiImagesSelected: (files: File[]) => void;
  onImageSelected: (file: File) => void;
  onPdfSelected: (file: File) => void;
  isAiPending: boolean;
  isImagePending: boolean;
  isPdfPending: boolean;
}) {
  const aiInputRef = useRef<HTMLInputElement>(null);
  const imageInputRef = useRef<HTMLInputElement>(null);
  const pdfInputRef = useRef<HTMLInputElement>(null);
  const busy = isAiPending || isImagePending || isPdfPending;

  const handleAiChange = (e: ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files ? Array.from(e.target.files) : [];
    if (files.length > 0) onAiImagesSelected(files);
    e.target.value = "";
  };

  const handleImageChange = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) onImageSelected(file);
    e.target.value = "";
  };

  const handlePdfChange = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) onPdfSelected(file);
    e.target.value = "";
  };

  return (
    <Card className="border-primary/30 bg-primary/5">
      <CardContent className="flex flex-col items-center gap-3 p-5 text-center">
        <Sparkles className="h-6 w-6 text-primary" />
        <div>
          <p className="text-sm font-semibold">
            آپلود عکس برگه امتحانی (حضوری) و استخراج خودکار پاسخ‌ها
          </p>
          <p className="mt-1 text-xs text-muted-foreground">
            برای دست‌خط فارسی، گزینه <strong>استخراج هوشمند با AI</strong> دقت بسیار بالاتری دارد. پیش از ثبت نهایی، پاسخ‌ها را بررسی کنید.
          </p>
        </div>
        <input
          ref={aiInputRef}
          type="file"
          accept="image/*"
          multiple
          className="hidden"
          onChange={handleAiChange}
        />
        <input
          ref={imageInputRef}
          type="file"
          accept="image/*"
          className="hidden"
          onChange={handleImageChange}
        />
        <input
          ref={pdfInputRef}
          type="file"
          accept="application/pdf,.pdf"
          className="hidden"
          onChange={handlePdfChange}
        />
        <div className="flex flex-wrap justify-center gap-2">
          <Button
            type="button"
            onClick={() => aiInputRef.current?.click()}
            disabled={busy}
          >
            <Sparkles className="h-4 w-4" />
            {isAiPending ? "در حال خواندن برگه‌ها با AI..." : "استخراج هوشمند دست‌خط (۱ یا چند صفحه)"}
          </Button>
          <Button
            type="button"
            variant="outline"
            onClick={() => imageInputRef.current?.click()}
            disabled={busy}
          >
            <ImagePlus className="h-4 w-4" />
            {isImagePending ? "در حال پردازش OCR..." : "تصویر با Tesseract OCR"}
          </Button>
          <Button
            type="button"
            variant="outline"
            onClick={() => pdfInputRef.current?.click()}
            disabled={busy}
          >
            <FileText className="h-4 w-4" />
            {isPdfPending ? "در حال پردازش PDF..." : "آپلود فایل PDF"}
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}

function ExtractionHint({ hint }: { hint: ExtractedAnswer | undefined }) {
  if (!hint) return null;
  return (
    <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
      <Sparkles className="h-3 w-3 shrink-0" />
      <span>متن استخراج‌شده: «{hint.raw_text || "—"}»</span>
      <Badge variant={hint.extraction_confidence >= 70 ? "success" : "warning"}>
        اطمینان {hint.extraction_confidence}٪
      </Badge>
    </div>
  );
}
