// * ==============================================================================
// *                       Dialog: Create / Edit Question
// * ==============================================================================

import { useState } from "react";
import type { FormEvent } from "react";
import { Loader2, Plus, Sparkles, Trash2, Wand2 } from "lucide-react";
import { toast } from "sonner";
import { ApiError } from "@/api/client";
import type {
  AIDifficulty,
  AIQuestionDraft,
  AIQuestionImprovement,
} from "@/api/aiAssistant";
import { questionTypeLabel } from "@/components/common/StatusBadges";
import { QuestionImageEditor } from "@/components/common/QuestionImageBlock";
import { FillInBlankDisplay } from "@/components/common/FillInBlankText";
import { AiGeneratingLoader } from "@/components/ui/ai-generating-loader";
import { Button } from "@/components/ui/button";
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
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import {
  useGenerateAiQuestion,
  useImproveAiQuestion,
} from "@/hooks/useAiAssistant";
import { useSubscription } from "@/hooks/useSubscription";
import { AiModelSelector } from "@/components/exams/AiModelSelector";
import { useAuth } from "@/contexts/AuthContext";
import { useAddQuestion, useUpdateQuestion } from "@/hooks/useExams";
import { formatAnswerContent } from "@/lib/formatAnswer";
import type { CorrectAnswer, Question, QuestionImage, QuestionType } from "@/types/domain";
import { GRADABLE_QUESTION_TYPES } from "@/types/domain";
import type { QuestionCreateRequest } from "@/types/requests";

interface QuestionFormDialogProps {
  examId: string;
  question?: Question;
  trigger: React.ReactNode;
}

export function QuestionFormDialog({ examId, question, trigger }: QuestionFormDialogProps) {
  const isEdit = Boolean(question);
  const { user } = useAuth();
  const { data: subStatus } = useSubscription(Boolean(user));
  const addQuestion = useAddQuestion(examId);
  const updateQuestion = useUpdateQuestion(examId);
  const generateAiQuestion = useGenerateAiQuestion();
  const improveAiQuestion = useImproveAiQuestion();

  const [open, setOpen] = useState(false);
  const [selectedModelId, setSelectedModelId] = useState("");
  const [showAiGen, setShowAiGen] = useState(false);
  const [aiTopic, setAiTopic] = useState("");
  const [aiDifficulty, setAiDifficulty] = useState<AIDifficulty>("medium");
  const [aiImprovement, setAiImprovement] = useState<AIQuestionImprovement | null>(null);
  const [questionText, setQuestionText] = useState(question?.question_text ?? "");
  const [questionType, setQuestionType] = useState<QuestionType>(
    question?.question_type ?? "multiple_choice"
  );
  const [maxScore, setMaxScore] = useState(String(question?.max_score ?? 2));
  const [topic, setTopic] = useState(question?.topic ?? "");
  const [image, setImage] = useState<QuestionImage | null>(question?.image ?? null);

  // MC
  const [options, setOptions] = useState<string[]>(question?.options ?? ["", ""]);
  const [selectedOption, setSelectedOption] = useState(
    question?.correct_answer.selected_option ?? ""
  );
  // T/F
  const [tfAnswer, setTfAnswer] = useState<"true" | "false">(
    question?.correct_answer.selected_option === "false" ? "false" : "true"
  );
  // Numeric
  const [numericValue, setNumericValue] = useState(
    question?.correct_answer.numeric_value !== null &&
      question?.correct_answer.numeric_value !== undefined
      ? String(question.correct_answer.numeric_value)
      : ""
  );
  const [numericTolerance, setNumericTolerance] = useState(
    question?.numeric_tolerance !== null && question?.numeric_tolerance !== undefined
      ? String(question.numeric_tolerance)
      : "0"
  );
  const [numericUnit, setNumericUnit] = useState(question?.correct_answer.unit ?? "");
  // Short Answer / Fill in blank
  const [shortAnswerText, setShortAnswerText] = useState(question?.correct_answer.text ?? "");
  const [shortAnswerMode, setShortAnswerMode] = useState<"strict" | "partial">(
    question?.correct_answer.short_answer_mode === "strict" ? "strict" : "partial"
  );
  const [alternatives, setAlternatives] = useState<Array<{ text: string; score_ratio: string }>>(
    question?.correct_answer.accepted_alternatives?.map((a) => ({
      text: a.text,
      score_ratio: String(Math.round(a.score_ratio * 100)),
    })) ?? []
  );
  // Matching
  const [matchingPairs, setMatchingPairs] = useState<Array<{ left: string; right: string }>>(
    question?.correct_answer.matching_pairs
      ? Object.entries(question.correct_answer.matching_pairs).map(([left, right]) => ({
          left,
          right,
        }))
      : [
          { left: "", right: "" },
          { left: "", right: "" },
        ]
  );
  // Essay
  const [essayRef, setEssayRef] = useState(question?.correct_answer.essay_reference ?? "");
  const [criteria, setCriteria] = useState<Array<{ description: string; points: string }>>(
    question?.rubric?.criteria.map((c) => ({
      description: c.description,
      points: String(c.points),
    })) ?? [{ description: "پاسخ صحیح و کامل", points: String(question?.max_score ?? 2) }]
  );

  function resetFromProps() {
    setQuestionText(question?.question_text ?? "");
    setQuestionType(question?.question_type ?? "multiple_choice");
    setMaxScore(String(question?.max_score ?? 2));
    setTopic(question?.topic ?? "");
    setImage(question?.image ?? null);
    setOptions(question?.options ?? ["", ""]);
    setSelectedOption(question?.correct_answer.selected_option ?? "");
    setTfAnswer(question?.correct_answer.selected_option === "false" ? "false" : "true");
    setNumericValue(
      question?.correct_answer.numeric_value !== null &&
        question?.correct_answer.numeric_value !== undefined
        ? String(question.correct_answer.numeric_value)
        : ""
    );
    setNumericTolerance(
      question?.numeric_tolerance !== null && question?.numeric_tolerance !== undefined
        ? String(question.numeric_tolerance)
        : "0"
    );
    setNumericUnit(question?.correct_answer.unit ?? "");
    setShortAnswerText(question?.correct_answer.text ?? "");
    setShortAnswerMode(
      question?.correct_answer.short_answer_mode === "strict" ? "strict" : "partial"
    );
    setAlternatives(
      question?.correct_answer.accepted_alternatives?.map((a) => ({
        text: a.text,
        score_ratio: String(Math.round(a.score_ratio * 100)),
      })) ?? []
    );
    setMatchingPairs(
      question?.correct_answer.matching_pairs
        ? Object.entries(question.correct_answer.matching_pairs).map(([left, right]) => ({
            left,
            right,
          }))
        : [
            { left: "", right: "" },
            { left: "", right: "" },
          ]
    );
    setEssayRef(question?.correct_answer.essay_reference ?? "");
    setCriteria(
      question?.rubric?.criteria.map((c) => ({
        description: c.description,
        points: String(c.points),
      })) ?? [{ description: "پاسخ صحیح و کامل", points: String(question?.max_score ?? 2) }]
    );
  }

  function handleOpenChange(next: boolean) {
    setOpen(next);
    if (next) {
      resetFromProps();
      setShowAiGen(false);
      setAiTopic("");
      setAiImprovement(null);
    }
  }

  function applyDraftToForm(draft: AIQuestionDraft) {
    setQuestionText(draft.question_text);
    setQuestionType(draft.question_type);
    setMaxScore(String(draft.max_score));
    setTopic(draft.topic ?? "");
    if (draft.question_type === "multiple_choice") {
      const opts = draft.options && draft.options.length >= 2 ? draft.options : ["", ""];
      setOptions(opts);
      setSelectedOption(draft.correct_answer.selected_option ?? opts[0] ?? "");
    } else if (draft.question_type === "true_false") {
      setTfAnswer(draft.correct_answer.selected_option === "false" ? "false" : "true");
    } else if (draft.question_type === "numeric") {
      setNumericValue(
        draft.correct_answer.numeric_value !== null &&
          draft.correct_answer.numeric_value !== undefined
          ? String(draft.correct_answer.numeric_value)
          : ""
      );
      setNumericTolerance(String(draft.numeric_tolerance ?? 0));
      setNumericUnit(draft.correct_answer.unit ?? "");
    } else if (draft.question_type === "short_answer") {
      setShortAnswerText(draft.correct_answer.text ?? "");
    } else if (draft.question_type === "essay") {
      setEssayRef(draft.correct_answer.essay_reference ?? "");
      if (draft.rubric?.criteria.length) {
        setCriteria(
          draft.rubric.criteria.map((c) => ({
            description: c.description,
            points: String(c.points),
          }))
        );
      }
    }
    if (draft.warnings.length > 0) {
      toast.warning(draft.warnings[0]);
    }
  }

  function handleAiGenerate() {
    const clean = aiTopic.trim() || topic.trim();
    if (!clean) {
      toast.error("لطفاً موضوع یا متن کوتاه منبع را وارد کنید");
      return;
    }
    generateAiQuestion.mutate(
      {
        question_type: questionType,
        topic: clean,
        source_text: clean.length > 80 ? clean : null,
        difficulty: aiDifficulty,
        max_score: Number(maxScore) > 0 ? Number(maxScore) : null,
        model_id: selectedModelId || null,
        plan: subStatus?.plan ?? "free",
      },
      {
        onSuccess: (draft) => {
          applyDraftToForm(draft);
          setShowAiGen(false);
          toast.success("سؤال پیشنهادی در فرم قرار گرفت — پیش از ذخیره بررسی کنید");
        },
        onError: (err) =>
          toast.error(err instanceof ApiError ? err.detail : "خطا در تولید سؤال با AI"),
      }
    );
  }

  function handleAiImprove() {
    if (!questionText.trim()) {
      toast.error("ابتدا صورت سؤال را بنویسید");
      return;
    }
    let currentCa: CorrectAnswer = {};
    let currentOpts: string[] | undefined;
    let currentTol: number | undefined;
    let currentRubric = undefined;
    if (questionType === "multiple_choice") {
      currentOpts = options.map((o) => o.trim()).filter(Boolean);
      currentCa = { selected_option: selectedOption || currentOpts[0] || undefined };
    } else if (questionType === "true_false") {
      currentCa = { selected_option: tfAnswer };
    } else if (questionType === "numeric") {
      currentCa = {
        numeric_value: numericValue !== "" ? Number(numericValue) : undefined,
        unit: numericUnit.trim() || undefined,
      };
      currentTol = Number(numericTolerance || "0");
    } else if (questionType === "short_answer") {
      currentCa = { text: shortAnswerText.trim() || undefined };
    } else if (questionType === "essay") {
      currentCa = { essay_reference: essayRef.trim() || undefined };
      const cleanCriteria = criteria
        .map((c) => ({ description: c.description.trim(), points: Number(c.points) }))
        .filter((c) => c.description && Number.isFinite(c.points) && c.points > 0);
      if (cleanCriteria.length > 0) currentRubric = { criteria: cleanCriteria };
    }

    improveAiQuestion.mutate(
      {
        question_text: questionText.trim(),
        question_type: questionType,
        correct_answer: currentCa,
        max_score: Number(maxScore) > 0 ? Number(maxScore) : 2,
        options: currentOpts,
        numeric_tolerance: currentTol,
        rubric: currentRubric,
        topic: topic.trim() || null,
        model_id: selectedModelId || null,
        plan: subStatus?.plan ?? "free",
      },
      {
        onSuccess: (res) => {
          setAiImprovement(res);
          toast.success("پیشنهاد بهبود سؤال آماده شد");
        },
        onError: (err) =>
          toast.error(err instanceof ApiError ? err.detail : "خطا در بهبود سؤال با AI"),
      }
    );
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const scoreNum = Number(maxScore);
    if (!Number.isFinite(scoreNum) || scoreNum <= 0) {
      toast.error("بارم سؤال باید بزرگ‌تر از صفر باشد");
      return;
    }

    const payload: QuestionCreateRequest = {
      question_text: questionText.trim(),
      question_type: questionType,
      correct_answer: {},
      max_score: scoreNum,
      topic: topic.trim() || null,
      image,
    };

    if (questionType === "multiple_choice") {
      const cleanOpts = options.map((o) => o.trim()).filter(Boolean);
      if (cleanOpts.length < 2) {
        toast.error("سؤال تستی باید حداقل ۲ گزینه داشته باشد");
        return;
      }
      if (!selectedOption || !cleanOpts.includes(selectedOption)) {
        toast.error("لطفاً گزینه صحیح را انتخاب کنید");
        return;
      }
      payload.options = cleanOpts;
      payload.correct_answer = { selected_option: selectedOption };
    } else if (questionType === "true_false") {
      payload.correct_answer = { selected_option: tfAnswer };
    } else if (questionType === "numeric") {
      const numVal = Number(numericValue);
      const tolVal = Number(numericTolerance || "0");
      if (!Number.isFinite(numVal)) {
        toast.error("مقدار عددی صحیح را وارد کنید");
        return;
      }
      payload.numeric_tolerance = Number.isFinite(tolVal) && tolVal >= 0 ? tolVal : 0;
      payload.correct_answer = {
        numeric_value: numVal,
        unit: numericUnit.trim() || null,
      };
    } else if (questionType === "short_answer" || questionType === "fill_in_blank") {
      if (!shortAnswerText.trim()) {
        toast.error(
          questionType === "fill_in_blank"
            ? "پاسخ صحیح جای خالی را وارد کنید"
            : "پاسخ مرجع کوتاه را وارد کنید"
        );
        return;
      }
      const cleanAlts = alternatives
        .map((a) => ({
          text: a.text.trim(),
          score_ratio: Math.max(0, Math.min(1, (Number(a.score_ratio) || 0) / 100)),
        }))
        .filter((a) => a.text.length > 0);
      payload.correct_answer = {
        text: shortAnswerText.trim(),
        short_answer_mode: shortAnswerMode,
        accepted_alternatives: cleanAlts.length > 0 ? cleanAlts : undefined,
      };
    } else if (questionType === "matching") {
      const pairObj: Record<string, string> = {};
      for (const row of matchingPairs) {
        const l = row.left.trim();
        const r = row.right.trim();
        if (l && r) pairObj[l] = r;
      }
      if (Object.keys(pairObj).length < 2) {
        toast.error("سؤال وصل‌کردنی باید حداقل ۲ جفت کامل داشته باشد");
        return;
      }
      payload.correct_answer = { matching_pairs: pairObj };
    } else if (questionType === "essay") {
      const cleanCriteria = criteria
        .map((c) => ({ description: c.description.trim(), points: Number(c.points) }))
        .filter((c) => c.description && Number.isFinite(c.points) && c.points > 0);
      if (cleanCriteria.length === 0) {
        toast.error("حداقل یک معیار بارم‌بندی (Rubric) وارد کنید");
        return;
      }
      const sumPts = cleanCriteria.reduce((acc, c) => acc + c.points, 0);
      if (Math.abs(sumPts - scoreNum) > 0.01) {
        toast.error(`جمع امتیاز معیارها (${sumPts}) باید برابر بارم سؤال (${scoreNum}) باشد`);
        return;
      }
      payload.rubric = { criteria: cleanCriteria };
      payload.correct_answer = { essay_reference: essayRef.trim() || null };
    }

    if (isEdit && question) {
      updateQuestion.mutate(
        { questionId: question.id, payload },
        {
          onSuccess: () => {
            toast.success("سؤال به‌روزرسانی شد");
            setOpen(false);
          },
          onError: (err) => toast.error(err instanceof ApiError ? err.detail : "خطا در ویرایش سؤال"),
        }
      );
    } else {
      addQuestion.mutate(payload, {
        onSuccess: () => {
          toast.success("سؤال جدید به آزمون اضافه شد");
          setOpen(false);
        },
        onError: (err) => toast.error(err instanceof ApiError ? err.detail : "خطا در افزودن سؤال"),
      });
    }
  }

  const isPending = addQuestion.isPending || updateQuestion.isPending;

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogTrigger asChild>{trigger}</DialogTrigger>
      <DialogContent className="max-h-[90vh] max-w-2xl overflow-y-auto">
        <DialogHeader>
          <DialogTitle>{isEdit ? "ویرایش سؤال" : "افزودن سؤال جدید"}</DialogTitle>
        </DialogHeader>

        {/* نوار ابزار هوشمند AI */}
        <div className="space-y-3 rounded-lg border border-primary/20 bg-primary/5 p-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="flex items-center gap-1.5 text-xs font-semibold text-primary">
              <Sparkles className="h-4 w-4" />
              دستیار هوش مصنوعی سؤال
            </span>
            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                size="sm"
                variant="outline"
                className="h-7 gap-1 text-xs"
                onClick={() => setShowAiGen((prev) => !prev)}
                disabled={generateAiQuestion.isPending || improveAiQuestion.isPending}
              >
                <Sparkles className="h-3.5 w-3.5" />
                پیشنهاد سؤال با AI
              </Button>
              <Button
                type="button"
                size="sm"
                variant="outline"
                className="h-7 gap-1 text-xs"
                onClick={handleAiImprove}
                disabled={
                  !questionText.trim() ||
                  improveAiQuestion.isPending ||
                  generateAiQuestion.isPending
                }
              >
                {improveAiQuestion.isPending ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Wand2 className="h-3.5 w-3.5" />
                )}
                {improveAiQuestion.isPending ? "در حال بررسی..." : "تصحیح و بهبود با AI"}
              </Button>
            </div>
          </div>

          <AiModelSelector value={selectedModelId} onChange={setSelectedModelId} compact />

          {showAiGen && (
            <div className="flex flex-col gap-2 border-t border-primary/15 pt-2.5 sm:flex-row">
              <Input
                className="h-8 flex-1 bg-background text-xs"
                placeholder="موضوع یا متن کوتاه جزوه برای طرح سؤال..."
                value={aiTopic}
                onChange={(e) => setAiTopic(e.target.value)}
              />
              <Select
                value={aiDifficulty}
                onValueChange={(v) => setAiDifficulty(v as AIDifficulty)}
              >
                <SelectTrigger className="h-8 w-28 bg-background text-xs">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="easy">آسان</SelectItem>
                  <SelectItem value="medium">متوسط</SelectItem>
                  <SelectItem value="hard">سخت</SelectItem>
                </SelectContent>
              </Select>
              <Button
                type="button"
                size="sm"
                className="h-8 gap-1 text-xs"
                onClick={handleAiGenerate}
                disabled={generateAiQuestion.isPending}
              >
                {generateAiQuestion.isPending && (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                )}
                تولید
              </Button>
            </div>
          )}

          {(generateAiQuestion.isPending || improveAiQuestion.isPending) && (
            <div className="rounded-md border border-primary/30 bg-primary/5 p-3">
              <AiGeneratingLoader
                size="sm"
                label={
                  generateAiQuestion.isPending
                    ? "در حال تولید سؤال با هوش مصنوعی..."
                    : "در حال تصحیح و بهبود سؤال..."
                }
              />
            </div>
          )}

          {aiImprovement && (
            <div className="space-y-2 rounded-md border bg-background p-3 text-xs">
              <p className="font-semibold text-primary">پیشنهاد اصلاح‌شده هوش مصنوعی:</p>
              <p className="leading-relaxed text-foreground">
                {aiImprovement.improved.question_text}
              </p>
              {aiImprovement.improved.options && (
                <p className="text-muted-foreground">
                  گزینه‌ها: {aiImprovement.improved.options.join(" | ")}
                </p>
              )}
              <p className="text-emerald-700 dark:text-emerald-300">
                پاسخ: {formatAnswerContent(aiImprovement.improved.correct_answer)}
              </p>
              <ul className="list-disc space-y-0.5 pr-4 text-muted-foreground">
                {aiImprovement.changes_summary.map((c, idx) => (
                  <li key={idx}>{c}</li>
                ))}
              </ul>
              <div className="flex justify-end gap-2 pt-1">
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  className="h-7 text-xs"
                  onClick={() => setAiImprovement(null)}
                >
                  انصراف
                </Button>
                <Button
                  type="button"
                  size="sm"
                  className="h-7 text-xs"
                  onClick={() => {
                    applyDraftToForm(aiImprovement.improved);
                    setAiImprovement(null);
                    toast.success("اصلاحات AI روی فرم اعمال شد");
                  }}
                >
                  اعمال تغییرات
                </Button>
              </div>
            </div>
          )}
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="space-y-1.5">
              <Label>نوع سؤال</Label>
              <Select
                value={questionType}
                onValueChange={(v) => setQuestionType(v as QuestionType)}
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {GRADABLE_QUESTION_TYPES.map((t) => (
                    <SelectItem key={t} value={t}>
                      {questionTypeLabel(t)}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label>بارم (نمره)</Label>
              <Input
                type="number"
                step="0.25"
                min="0.25"
                value={maxScore}
                onChange={(e) => setMaxScore(e.target.value)}
                required
              />
            </div>
            <div className="space-y-1.5">
              <Label>موضوع / سرفصل (اختیاری)</Label>
              <Input value={topic} onChange={(e) => setTopic(e.target.value)} />
            </div>
          </div>

          <div className="space-y-1.5">
            <Label>صورت سؤال</Label>
            <Textarea
              rows={3}
              value={questionText}
              onChange={(e) => setQuestionText(e.target.value)}
              required
            />
          </div>

          {questionType === "multiple_choice" && (
            <div className="space-y-2 rounded-md border p-3">
              <div className="flex items-center justify-between">
                <Label>گزینه‌ها و گزینه صحیح</Label>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => setOptions((prev) => [...prev, ""])}
                >
                  <Plus className="h-3.5 w-3.5" />
                  گزینه
                </Button>
              </div>
              {options.map((opt, idx) => (
                <div key={idx} className="flex items-center gap-2">
                  <input
                    type="radio"
                    name="correct-mc-option"
                    checked={Boolean(opt.trim()) && selectedOption === opt.trim()}
                    onChange={() => setSelectedOption(opt.trim())}
                  />
                  <Input
                    value={opt}
                    placeholder={`گزینه ${idx + 1}`}
                    onChange={(e) => {
                      const val = e.target.value;
                      setOptions((prev) => prev.map((item, i) => (i === idx ? val : item)));
                    }}
                  />
                  {options.length > 2 && (
                    <Button
                      type="button"
                      size="icon"
                      variant="ghost"
                      onClick={() => setOptions((prev) => prev.filter((_, i) => i !== idx))}
                    >
                      <Trash2 className="h-4 w-4 text-destructive" />
                    </Button>
                  )}
                </div>
              ))}
            </div>
          )}

          {questionType === "true_false" && (
            <div className="space-y-1.5">
              <Label>پاسخ صحیح</Label>
              <Select value={tfAnswer} onValueChange={(v) => setTfAnswer(v as "true" | "false")}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="true">صحیح</SelectItem>
                  <SelectItem value="false">غلط</SelectItem>
                </SelectContent>
              </Select>
            </div>
          )}

          {questionType === "numeric" && (
            <div className="grid gap-3 sm:grid-cols-3">
              <div className="space-y-1.5">
                <Label>عدد صحیح</Label>
                <Input
                  type="number"
                  step="any"
                  value={numericValue}
                  onChange={(e) => setNumericValue(e.target.value)}
                  required
                />
              </div>
              <div className="space-y-1.5">
                <Label>تلورانس خطا (±)</Label>
                <Input
                  type="number"
                  step="any"
                  min="0"
                  value={numericTolerance}
                  onChange={(e) => setNumericTolerance(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label>واحد (اختیاری)</Label>
                <Input value={numericUnit} onChange={(e) => setNumericUnit(e.target.value)} />
              </div>
            </div>
          )}

          {(questionType === "short_answer" || questionType === "fill_in_blank") && (
            <div className="space-y-3 rounded-md border p-3">
              {questionType === "fill_in_blank" && (
                <div className="space-y-2 rounded-md border border-dashed border-primary/40 bg-primary/5 p-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-xs font-medium text-muted-foreground">
                      محل جای خالی را در متن سؤال با <code className="rounded bg-background px-1">____</code> مشخص کنید:
                    </span>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      className="h-7 gap-1 text-xs"
                      onClick={() =>
                        setQuestionText((prev) =>
                          prev.trim() ? `${prev.trimEnd()} ____ ` : "متن جمله ____ ادامه جمله"
                        )
                      }
                    >
                      <Plus className="h-3 w-3" />
                      درج جای خالی (____)
                    </Button>
                  </div>
                  {questionText.trim() && (
                    <div className="rounded bg-background/70 px-3 py-2 text-sm leading-8">
                      <FillInBlankDisplay text={questionText} />
                    </div>
                  )}
                </div>
              )}
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="space-y-1.5 sm:col-span-2">
                  <Label>
                    {questionType === "fill_in_blank"
                      ? "پاسخ صحیح جای خالی (چند جای خالی را با | جدا کنید)"
                      : "پاسخ مرجع کوتاه"}
                  </Label>
                  <Input
                    value={shortAnswerText}
                    placeholder={
                      questionType === "fill_in_blank"
                        ? "مثلاً تهران | ایران"
                        : "مثلاً <class 'float'>"
                    }
                    onChange={(e) => setShortAnswerText(e.target.value)}
                    required
                  />
                </div>
                <div className="space-y-1.5 sm:col-span-2">
                  <Label>روش تصحیح</Label>
                  <Select
                    value={shortAnswerMode}
                    onValueChange={(v) => setShortAnswerMode(v as "strict" | "partial")}
                  >
                    <SelectTrigger>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="partial">
                        مفهومی با نمره جزئی (پاسخ ناقص نمره جزئی بگیرد / غلط املایی بازبینی شود)
                      </SelectItem>
                      <SelectItem value="strict">
                        سخت‌گیرانه (مناسب خروجی دقیق کد و سینتکس)
                      </SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>

              <div className="space-y-2 border-t pt-2.5">
                <div className="flex items-center justify-between">
                  <Label className="text-xs text-muted-foreground">
                    پاسخ‌های جایگزین / جزئی دلخواه (اختیاری)
                  </Label>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    className="h-7 text-xs"
                    onClick={() =>
                      setAlternatives((prev) => [...prev, { text: "", score_ratio: "70" }])
                    }
                  >
                    <Plus className="h-3 w-3" />
                    افزودن پاسخ جایگزین
                  </Button>
                </div>
                {alternatives.map((alt, idx) => (
                  <div key={idx} className="flex items-center gap-2">
                    <Input
                      className="flex-1"
                      placeholder="مثلاً float"
                      value={alt.text}
                      onChange={(e) =>
                        setAlternatives((prev) =>
                          prev.map((item, i) =>
                            i === idx ? { ...item, text: e.target.value } : item
                          )
                        )
                      }
                    />
                    <Input
                      className="w-24"
                      type="number"
                      min={0}
                      max={100}
                      placeholder="درصد"
                      value={alt.score_ratio}
                      onChange={(e) =>
                        setAlternatives((prev) =>
                          prev.map((item, i) =>
                            i === idx ? { ...item, score_ratio: e.target.value } : item
                          )
                        )
                      }
                    />
                    <span className="text-xs text-muted-foreground">٪</span>
                    <Button
                      type="button"
                      size="icon"
                      variant="ghost"
                      onClick={() =>
                        setAlternatives((prev) => prev.filter((_, i) => i !== idx))
                      }
                    >
                      <Trash2 className="h-4 w-4 text-destructive" />
                    </Button>
                  </div>
                ))}
              </div>
            </div>
          )}

          {questionType === "matching" && (
            <div className="space-y-2 rounded-md border p-3">
              <div className="flex items-center justify-between">
                <Label>جفت‌های صحیح وصل‌کردنی</Label>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() =>
                    setMatchingPairs((prev) => [...prev, { left: "", right: "" }])
                  }
                >
                  <Plus className="h-3.5 w-3.5" />
                  افزودن جفت
                </Button>
              </div>
              {matchingPairs.map((pair, idx) => (
                <div key={idx} className="flex items-center gap-2">
                  <Input
                    className="flex-1"
                    placeholder="عبارت سمت راست (مثلاً پایتخت ایران)"
                    value={pair.left}
                    onChange={(e) =>
                      setMatchingPairs((prev) =>
                        prev.map((item, i) =>
                          i === idx ? { ...item, left: e.target.value } : item
                        )
                      )
                    }
                  />
                  <span className="text-xs text-muted-foreground">←</span>
                  <Input
                    className="flex-1"
                    placeholder="پاسخ متناظر (مثلاً تهران)"
                    value={pair.right}
                    onChange={(e) =>
                      setMatchingPairs((prev) =>
                        prev.map((item, i) =>
                          i === idx ? { ...item, right: e.target.value } : item
                        )
                      )
                    }
                  />
                  {matchingPairs.length > 2 && (
                    <Button
                      type="button"
                      size="icon"
                      variant="ghost"
                      onClick={() =>
                        setMatchingPairs((prev) => prev.filter((_, i) => i !== idx))
                      }
                    >
                      <Trash2 className="h-4 w-4 text-destructive" />
                    </Button>
                  )}
                </div>
              ))}
            </div>
          )}

          {questionType === "essay" && (
            <div className="space-y-3 rounded-md border p-3">
              <div className="space-y-1.5">
                <Label>پاسخ نمونه تشریحی (اختیاری)</Label>
                <Textarea
                  rows={2}
                  value={essayRef}
                  onChange={(e) => setEssayRef(e.target.value)}
                />
              </div>
              <div className="flex items-center justify-between">
                <Label>معیارهای بارم‌بندی (Rubric)</Label>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() =>
                    setCriteria((prev) => [...prev, { description: "", points: "1" }])
                  }
                >
                  <Plus className="h-3.5 w-3.5" />
                  معیار
                </Button>
              </div>
              {criteria.map((c, idx) => (
                <div key={idx} className="flex items-center gap-2">
                  <Input
                    className="flex-1"
                    placeholder="شرح معیار"
                    value={c.description}
                    onChange={(e) =>
                      setCriteria((prev) =>
                        prev.map((item, i) =>
                          i === idx ? { ...item, description: e.target.value } : item
                        )
                      )
                    }
                  />
                  <Input
                    className="w-24"
                    type="number"
                    step="0.25"
                    placeholder="نمره"
                    value={c.points}
                    onChange={(e) =>
                      setCriteria((prev) =>
                        prev.map((item, i) =>
                          i === idx ? { ...item, points: e.target.value } : item
                        )
                      )
                    }
                  />
                  {criteria.length > 1 && (
                    <Button
                      type="button"
                      size="icon"
                      variant="ghost"
                      onClick={() => setCriteria((prev) => prev.filter((_, i) => i !== idx))}
                    >
                      <Trash2 className="h-4 w-4 text-destructive" />
                    </Button>
                  )}
                </div>
              ))}
            </div>
          )}

          <div className="border-t pt-3">
            <Label className="mb-2 block text-xs text-muted-foreground">
              تصویر سؤال (اختیاری)
            </Label>
            <QuestionImageEditor
              value={image}
              onChange={setImage}
              previewQuestionText={questionText || "متن نمونه سؤال"}
            />
          </div>

          <DialogFooter>
            <Button type="submit" disabled={isPending}>
              {isPending ? "در حال ذخیره..." : isEdit ? "ذخیره تغییرات" : "افزودن سؤال"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
