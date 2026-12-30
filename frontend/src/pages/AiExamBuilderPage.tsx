// * ==============================================================================
// *                         AiExamBuilderPage
// * ==============================================================================

import { useRef, useState } from "react";
import type { ChangeEvent, FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  FileUp,
  Loader2,
  Sparkles,
  Trash2,
} from "lucide-react";
import { toast } from "sonner";
import { ApiError } from "@/api/client";
import type { AIDifficulty, AIExamDraft, AIQuestionDraft } from "@/api/aiAssistant";
import { examsApi } from "@/api/exams";
import { PageHeader } from "@/components/common/PageHeader";
import { FillInBlankDisplay } from "@/components/common/FillInBlankText";
import { questionTypeLabel } from "@/components/common/StatusBadges";
import { Badge } from "@/components/ui/badge";
import { AiGeneratingLoader } from "@/components/ui/ai-generating-loader";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { useExtractAiSource, useGenerateAiExam } from "@/hooks/useAiAssistant";
import { useSubscription } from "@/hooks/useSubscription";
import { AiModelSelector } from "@/components/exams/AiModelSelector";
import { useAuth } from "@/contexts/AuthContext";
import { useClasses } from "@/hooks/useClasses";
import { formatAnswerContent } from "@/lib/formatAnswer";
import { formatFaNumber } from "@/lib/formatNumber";
import type { QuestionType } from "@/types/domain";
import { GRADABLE_QUESTION_TYPES } from "@/types/domain";

const DEFAULT_COUNTS: Record<QuestionType, number> = {
  multiple_choice: 3,
  true_false: 1,
  numeric: 0,
  short_answer: 1,
  essay: 0,
  fill_in_blank: 0,
  matching: 0,
};

export function AiExamBuilderPage() {
  const navigate = useNavigate();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const { user } = useAuth();
  const { data: subStatus } = useSubscription(Boolean(user));
  const { data: classes } = useClasses();
  const extractSource = useExtractAiSource();
  const generateExam = useGenerateAiExam();
  const [selectedModelId, setSelectedModelId] = useState("");

  const [sourceMode, setSourceMode] = useState<"topic" | "source">("topic");
  const [title, setTitle] = useState("");
  const [topic, setTopic] = useState("");
  const [gradeLevel, setGradeLevel] = useState("");
  const [difficulty, setDifficulty] = useState<AIDifficulty>("medium");
  const [sourceText, setSourceText] = useState("");
  const [counts, setCounts] = useState<Record<QuestionType, number>>(DEFAULT_COUNTS);

  const [durationMinutes, setDurationMinutes] = useState("");
  const [targetClassId, setTargetClassId] = useState("all");
  const [accessPassword, setAccessPassword] = useState("");

  const [draft, setDraft] = useState<AIExamDraft | null>(null);
  const [saving, setSaving] = useState(false);

  const totalSelected = GRADABLE_QUESTION_TYPES.reduce((sum, t) => sum + (counts[t] || 0), 0);

  function handleFileSelected(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    e.target.value = "";
    extractSource.mutate(file, {
      onSuccess: (res) => {
        setSourceText(res.text);
        toast.success(
          `متن منبع با موفقیت استخراج شد (${formatFaNumber(res.char_count)} کاراکتر${
            res.truncated ? " - کوتاه‌شده" : ""
          })`
        );
      },
      onError: (err) => {
        toast.error(err instanceof ApiError ? err.detail : "خطا در استخراج متن فایل");
      },
    });
  }

  function handleGenerate(e: FormEvent) {
    e.preventDefault();
    if (totalSelected <= 0) {
      toast.error("حداقل تعداد یک نوع سؤال را بیشتر از صفر قرار دهید.");
      return;
    }
    if (totalSelected > 15) {
      toast.error("حداکثر ۱۵ سؤال در هر بار تولید مجاز است.");
      return;
    }
    if (sourceMode === "topic" && !topic.trim()) {
      toast.error("موضوع آزمون را وارد کنید.");
      return;
    }
    if (sourceMode === "source" && !sourceText.trim()) {
      toast.error("متن منبع را بنویسید یا فایل PDF / تصویر آپلود کنید.");
      return;
    }

    const activeCounts: Partial<Record<QuestionType, number>> = {};
    for (const qt of GRADABLE_QUESTION_TYPES) {
      if (counts[qt] > 0) activeCounts[qt] = counts[qt];
    }

    generateExam.mutate(
      {
        title: title.trim() || null,
        topic: topic.trim() || null,
        source_text: sourceMode === "source" ? sourceText.trim() : null,
        grade_level: gradeLevel.trim() || null,
        difficulty,
        question_counts: activeCounts,
        model_id: selectedModelId || null,
        plan: subStatus?.plan ?? "free",
      },
      {
        onSuccess: (res) => {
          setDraft(res);
          toast.success(`${formatFaNumber(res.questions.length)} سؤال پیشنهادی آماده بررسی است`);
        },
        onError: (err) => {
          toast.error(err instanceof ApiError ? err.detail : "خطا در تولید آزمون با AI");
        },
      }
    );
  }

  function updateDraftQuestion(index: number, patch: Partial<AIQuestionDraft>) {
    setDraft((prev) => {
      if (!prev) return prev;
      return {
        ...prev,
        questions: prev.questions.map((q, i) => (i === index ? { ...q, ...patch } : q)),
      };
    });
  }

  function removeDraftQuestion(index: number) {
    setDraft((prev) => {
      if (!prev) return prev;
      return {
        ...prev,
        questions: prev.questions.filter((_, i) => i !== index),
      };
    });
  }

  async function handleSaveExam() {
    if (!draft || draft.questions.length === 0) return;
    if (!draft.title.trim()) {
      toast.error("عنوان آزمون نمی‌تواند خالی باشد.");
      return;
    }

    setSaving(true);
    try {
      const parsedDuration = durationMinutes.trim() ? Number(durationMinutes) : null;
      const created = await examsApi.create({
        title: draft.title.trim(),
        duration_minutes:
          parsedDuration && Number.isFinite(parsedDuration) && parsedDuration > 0
            ? parsedDuration
            : null,
        target_class_id: targetClassId !== "all" ? targetClassId : null,
        access_password: accessPassword.trim() || null,
      });

      let addedCount = 0;
      for (const q of draft.questions) {
        try {
          await examsApi.addQuestion(created.id, {
            question_text: q.question_text.trim(),
            question_type: q.question_type,
            correct_answer: q.correct_answer,
            max_score: q.max_score,
            numeric_tolerance: q.numeric_tolerance ?? null,
            rubric: q.rubric ?? null,
            options: q.options ?? null,
            topic: q.topic ?? null,
          });
          addedCount += 1;
        } catch {
          // اگر یکی از سؤالات رد شد، بقیه ذخیره می‌شوند
        }
      }

      toast.success(
        `آزمون «${created.title}» با ${formatFaNumber(addedCount)} سؤال با موفقیت ساخته شد`
      );
      navigate(`/exams/${created.id}`);
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : "خطا در ذخیره آزمون");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <PageHeader
        title="ساخت آزمون هوشمند با AI"
        description="آزمون کامل را از روی موضوع یا متن/PDF/تصویر جزوه بسازید، بررسی و ویرایش کنید و با یک کلیک ذخیره نمایید."
        actions={
          <Button variant="outline" asChild>
            <Link to="/exams">
              <ArrowRight className="h-4 w-4" />
              بازگشت به آزمون‌ها
            </Link>
          </Button>
        }
      />

      {!draft ? (
        <form onSubmit={handleGenerate} className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <Sparkles className="h-5 w-5 text-primary" />
                روش طراحی آزمون
              </CardTitle>
              <CardDescription>
                می‌توانید فقط یک موضوع بدهید یا فایل جزوه (PDF / تصویر) را آپلود کنید تا سؤالات دقیقاً از همان منبع ساخته شوند.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Tabs
                value={sourceMode}
                onValueChange={(v) => setSourceMode(v as "topic" | "source")}
                dir="rtl"
              >
                <TabsList className="grid w-full grid-cols-1 gap-1 sm:grid-cols-2">
                  <TabsTrigger value="topic" className="w-full py-2">
                    بدون منبع (از روی موضوع)
                  </TabsTrigger>
                  <TabsTrigger value="source" className="w-full py-2">
                    با منبع (متن / PDF / تصویر)
                  </TabsTrigger>
                </TabsList>

                <TabsContent value="topic" className="space-y-4 pt-4">
                  <div className="space-y-2">
                    <Label htmlFor="ai-exam-topic">موضوع اصلی آزمون</Label>
                    <Input
                      id="ai-exam-topic"
                      placeholder="مثلاً فصل دوم علوم هشتم: تغییرهای شیمیایی"
                      value={topic}
                      onChange={(e) => setTopic(e.target.value)}
                    />
                  </div>
                </TabsContent>

                <TabsContent value="source" className="space-y-4 pt-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <Label htmlFor="ai-source-text">متن منبع / جزوه</Label>
                    <div>
                      <input
                        ref={fileInputRef}
                        type="file"
                        accept=".pdf,application/pdf,image/png,image/jpeg,image/webp"
                        className="hidden"
                        onChange={handleFileSelected}
                      />
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        disabled={extractSource.isPending}
                        onClick={() => fileInputRef.current?.click()}
                        className="gap-1.5"
                      >
                        {extractSource.isPending ? (
                          <Loader2 className="h-4 w-4 animate-spin" />
                        ) : (
                          <FileUp className="h-4 w-4" />
                        )}
                        {extractSource.isPending
                          ? "در حال استخراج متن..."
                          : "استخراج متن از PDF یا تصویر"}
                      </Button>
                    </div>
                  </div>
                  <Textarea
                    id="ai-source-text"
                    rows={7}
                    placeholder="متن درس یا جزوه را اینجا بچسبانید یا از دکمه بالا فایل PDF/تصویر آپلود کنید..."
                    value={sourceText}
                    onChange={(e) => setSourceText(e.target.value)}
                  />
                  <div className="space-y-2">
                    <Label htmlFor="ai-source-topic">موضوع / نام مبحث (اختیاری)</Label>
                    <Input
                      id="ai-source-topic"
                      placeholder="مثلاً حرکت و نیرو"
                      value={topic}
                      onChange={(e) => setTopic(e.target.value)}
                    />
                  </div>
                </TabsContent>
              </Tabs>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">تنظیمات سؤالات و مشخصات آزمون</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="rounded-lg border bg-secondary/30 p-3">
                <AiModelSelector value={selectedModelId} onChange={setSelectedModelId} />
              </div>

              <div className="grid gap-4 sm:grid-cols-3">
                <div className="space-y-1.5">
                  <Label>عنوان آزمون (اختیاری)</Label>
                  <Input
                    placeholder="خالی = پیشنهاد خودکار AI"
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label>پایه / مقطع (اختیاری)</Label>
                  <Input
                    placeholder="مثلاً نهم"
                    value={gradeLevel}
                    onChange={(e) => setGradeLevel(e.target.value)}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label>سطح دشواری</Label>
                  <Select
                    value={difficulty}
                    onValueChange={(v) => setDifficulty(v as AIDifficulty)}
                  >
                    <SelectTrigger>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="easy">آسان</SelectItem>
                      <SelectItem value="medium">متوسط</SelectItem>
                      <SelectItem value="hard">سخت و تحلیلی</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>

              <div className="space-y-2 border-t pt-4">
                <div className="flex items-center justify-between">
                  <Label>تعداد سؤالات از هر نوع</Label>
                  <Badge variant={totalSelected > 15 ? "destructive" : "secondary"}>
                    مجموع: {formatFaNumber(totalSelected)} سؤال (حداکثر ۱۵)
                  </Badge>
                </div>
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
                  {GRADABLE_QUESTION_TYPES.map((qt) => (
                    <div key={qt} className="space-y-1">
                      <Label className="text-xs text-muted-foreground">
                        {questionTypeLabel(qt)}
                      </Label>
                      <Input
                        type="number"
                        min={0}
                        max={10}
                        value={counts[qt]}
                        onChange={(e) =>
                          setCounts((prev) => ({
                            ...prev,
                            [qt]: Math.max(0, Math.min(10, Number(e.target.value) || 0)),
                          }))
                        }
                      />
                    </div>
                  ))}
                </div>
              </div>

              <div className="grid gap-4 border-t pt-4 sm:grid-cols-3">
                <div className="space-y-1.5">
                  <Label>زمان آزمون (دقیقه - اختیاری)</Label>
                  <Input
                    type="number"
                    min={1}
                    max={600}
                    placeholder="نامحدود"
                    value={durationMinutes}
                    onChange={(e) => setDurationMinutes(e.target.value)}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label>رمز ورود (اختیاری)</Label>
                  <Input
                    placeholder="بدون رمز"
                    value={accessPassword}
                    onChange={(e) => setAccessPassword(e.target.value)}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label>محدودیت کلاس</Label>
                  <Select value={targetClassId} onValueChange={setTargetClassId}>
                    <SelectTrigger>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="all">همه دانش‌آموزان متصل</SelectItem>
                      {classes?.map((c) => (
                        <SelectItem key={c.id} value={c.id}>
                          فقط کلاس: {c.name}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
              </div>
            </CardContent>
          </Card>

          {generateExam.isPending && (
            <Card className="border-primary/30 bg-card/90">
              <CardContent className="py-8">
                <AiGeneratingLoader
                  size="lg"
                  label="در حال طراحی آزمون با هوش مصنوعی..."
                  sublabel="ممکن است چند ثانیه طول بکشد؛ لطفاً این صفحه را نبندید."
                />
              </CardContent>
            </Card>
          )}

          <Button
            type="submit"
            size="lg"
            className="w-full gap-2"
            disabled={generateExam.isPending}
          >
            {generateExam.isPending ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                در حال طراحی آزمون با هوش مصنوعی... (ممکن است چند ثانیه طول بکشد)
              </>
            ) : (
              <>
                <Sparkles className="h-4 w-4" />
                تولید پیش‌نویس آزمون با AI
              </>
            )}
          </Button>
        </form>
      ) : (
        <div className="space-y-4">
          <Card className="border-primary/30 bg-primary/5">
            <CardContent className="space-y-3 p-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="min-w-0 flex-1 space-y-1">
                  <Label>عنوان آزمون</Label>
                  <Input
                    value={draft.title}
                    onChange={(e) =>
                      setDraft((prev) => (prev ? { ...prev, title: e.target.value } : prev))
                    }
                  />
                </div>
                <div className="flex flex-wrap shrink-0 items-center gap-2 pt-5">
                  <Button
                    type="button"
                    variant="ghost"
                    className="text-muted-foreground hover:text-destructive"
                    onClick={() => {
                      setDraft(null);
                      navigate("/exams");
                    }}
                    disabled={saving}
                  >
                    انصراف
                  </Button>
                  <Button variant="outline" onClick={() => setDraft(null)} disabled={saving}>
                    بازگشت و تولید مجدد
                  </Button>
                  <Button onClick={handleSaveExam} disabled={saving || draft.questions.length === 0}>
                    {saving ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <CheckCircle2 className="h-4 w-4" />
                    )}
                    {saving ? "در حال ذخیره..." : "تأیید و ساخت آزمون"}
                  </Button>
                </div>
              </div>

              {draft.warnings.length > 0 && (
                <div className="rounded-md border border-amber-500/40 bg-amber-500/10 p-3 text-xs text-amber-800 dark:text-amber-200">
                  <div className="mb-1 flex items-center gap-1.5 font-semibold">
                    <AlertTriangle className="h-3.5 w-3.5" />
                    یادداشت‌های هوش مصنوعی
                  </div>
                  <ul className="list-disc space-y-0.5 ps-4">
                    {draft.warnings.map((w, i) => (
                      <li key={i}>{w}</li>
                    ))}
                  </ul>
                </div>
              )}
            </CardContent>
          </Card>

          {draft.questions.map((q, idx) => (
            <Card key={idx}>
              <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2 pb-2">
                <div className="flex items-center gap-2">
                  <span className="text-sm font-semibold">سؤال {formatFaNumber(idx + 1)}</span>
                  <Badge variant="outline">{questionTypeLabel(q.question_type)}</Badge>
                </div>
                <div className="flex items-center gap-2">
                  <Label className="text-xs text-muted-foreground">بارم:</Label>
                  <Input
                    type="number"
                    step="0.25"
                    min="0.25"
                    className="h-8 w-20"
                    value={q.max_score}
                    onChange={(e) =>
                      updateDraftQuestion(idx, {
                        max_score: Math.max(0.25, Number(e.target.value) || 1),
                      })
                    }
                  />
                  <Button
                    type="button"
                    size="icon"
                    variant="ghost"
                    className="h-8 w-8 text-muted-foreground hover:text-destructive"
                    onClick={() => removeDraftQuestion(idx)}
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
              </CardHeader>
              <CardContent className="space-y-3 text-sm">
                <Textarea
                  rows={2}
                  value={q.question_text}
                  onChange={(e) => updateDraftQuestion(idx, { question_text: e.target.value })}
                />
                {q.options && (
                  <p className="text-xs text-muted-foreground">
                    گزینه‌ها: {q.options.join(" | ")}
                  </p>
                )}
                {q.question_type === "fill_in_blank" && (
                  <div className="rounded-md border border-dashed border-primary/40 bg-primary/5 px-3 py-2 text-xs">
                    <span className="mb-1 block font-medium text-muted-foreground">
                      پیش‌نمایش جای خالی:
                    </span>
                    <FillInBlankDisplay text={q.question_text} />
                  </div>
                )}
                {q.question_type === "matching" && q.correct_answer.matching_pairs && (
                  <div className="space-y-1 rounded-md border bg-muted/20 p-2.5 text-xs">
                    <p className="font-medium text-muted-foreground">جفت‌های وصل‌کردنی:</p>
                    {Object.entries(q.correct_answer.matching_pairs).map(([k, v]) => (
                      <p key={k}>
                        <span className="font-medium">{k}</span> ← {v}
                      </p>
                    ))}
                  </div>
                )}
                <div className="rounded-md bg-emerald-500/10 px-3 py-2 text-xs">
                  <span className="font-semibold text-emerald-700 dark:text-emerald-300">
                    پاسخ صحیح پیشنهادی:{" "}
                  </span>
                  <span>{formatAnswerContent(q.correct_answer)}</span>
                </div>
                {q.rubric && (
                  <div className="rounded-md border p-2.5 text-xs">
                    <p className="mb-1 font-semibold text-muted-foreground">معیارهای بارم‌بندی:</p>
                    <ul className="list-disc space-y-0.5 ps-4">
                      {q.rubric.criteria.map((c, ci) => (
                        <li key={ci}>
                          {c.description} ({formatFaNumber(c.points)} نمره)
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
                {q.warnings.length > 0 && (
                  <p className="text-xs text-amber-600 dark:text-amber-300">
                    توجه: {q.warnings.join(" · ")}
                  </p>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
