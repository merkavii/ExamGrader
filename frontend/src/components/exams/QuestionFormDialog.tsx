// * ==============================================================================
// *                       Dialog: Create / Edit Question
// * ==============================================================================

import { useState } from "react";
import type { FormEvent } from "react";
import { Plus, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { ApiError } from "@/api/client";
import { questionTypeLabel } from "@/components/common/StatusBadges";
import { QuestionImageEditor } from "@/components/common/QuestionImageBlock";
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
import { useAddQuestion, useUpdateQuestion } from "@/hooks/useExams";
import type { Question, QuestionImage, QuestionType } from "@/types/domain";
import { GRADABLE_QUESTION_TYPES } from "@/types/domain";
import type { QuestionCreateRequest } from "@/types/requests";

interface QuestionFormDialogProps {
  examId: string;
  question?: Question;
  trigger: React.ReactNode;
}

export function QuestionFormDialog({ examId, question, trigger }: QuestionFormDialogProps) {
  const isEdit = Boolean(question);
  const addQuestion = useAddQuestion(examId);
  const updateQuestion = useUpdateQuestion(examId);

  const [open, setOpen] = useState(false);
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
  // Short Answer
  const [shortAnswerText, setShortAnswerText] = useState(question?.correct_answer.text ?? "");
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
    if (next) resetFromProps();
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
    } else if (questionType === "short_answer") {
      if (!shortAnswerText.trim()) {
        toast.error("پاسخ مرجع کوتاه را وارد کنید");
        return;
      }
      payload.correct_answer = { text: shortAnswerText.trim() };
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

          {questionType === "short_answer" && (
            <div className="space-y-1.5">
              <Label>پاسخ مرجع کوتاه</Label>
              <Input
                value={shortAnswerText}
                onChange={(e) => setShortAnswerText(e.target.value)}
                required
              />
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
