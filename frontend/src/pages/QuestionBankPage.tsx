// * ==============================================================================
// *                          QuestionBankPage
// * ==============================================================================

import { useState } from "react";
import { Library, Plus, Search, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { ApiError } from "@/api/client";
import { PageHeader } from "@/components/common/PageHeader";
import { QuestionContentWithImage } from "@/components/common/QuestionImageBlock";
import { EmptyState, ErrorState, LoadingState } from "@/components/common/StateViews";
import { questionTypeLabel } from "@/components/common/StatusBadges";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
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
import { useExams } from "@/hooks/useExams";
import {
  useAddBankItemToExam,
  useDeleteQuestionBankItem,
  useQuestionBank,
} from "@/hooks/useQuestionBank";
import { formatAnswerContent } from "@/lib/formatAnswer";
import { formatFaNumber } from "@/lib/formatNumber";
import { GRADABLE_QUESTION_TYPES } from "@/types/domain";

export function QuestionBankPage() {
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState("all");
  const [assignItemId, setAssignItemId] = useState<string | null>(null);
  const [targetExamId, setTargetExamId] = useState<string>("");

  const { data: items, isLoading, isError, error } = useQuestionBank({
    q: search,
    question_type: typeFilter !== "all" ? typeFilter : undefined,
  });
  const { data: exams } = useExams("");
  const deleteItem = useDeleteQuestionBankItem();
  const addToExam = useAddBankItemToExam();

  function handleDelete(id: string) {
    if (!window.confirm("آیا از حذف این سؤال از بانک سؤال مطمئن هستید؟")) return;
    deleteItem.mutate(id, {
      onSuccess: () => toast.success("سؤال از بانک حذف شد"),
      onError: (err) => toast.error(err instanceof ApiError ? err.detail : "خطا در حذف سؤال"),
    });
  }

  function handleAddToExam() {
    if (!assignItemId || !targetExamId) return;
    addToExam.mutate(
      { itemId: assignItemId, examId: targetExamId },
      {
        onSuccess: () => {
          toast.success("سؤال به آزمون انتخاب‌شده اضافه شد");
          setAssignItemId(null);
          setTargetExamId("");
        },
        onError: (err) =>
          toast.error(err instanceof ApiError ? err.detail : "خطا در افزودن سؤال به آزمون"),
      }
    );
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title="بانک سؤال"
        description="سؤالات پرکاربردتان را ذخیره کنید و در هر آزمونی با یک کلیک استفاده نمایید."
        actions={
          <Badge variant="outline" className="gap-1.5 px-3 py-1.5">
            <Library className="h-4 w-4 text-primary" />
            {formatFaNumber(items?.length ?? 0)} سؤال ذخیره‌شده
          </Badge>
        }
      />

      <div className="flex flex-col gap-3 sm:flex-row">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            placeholder="جست‌وجو در متن سؤال یا مبحث..."
            className="pr-9"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <Select value={typeFilter} onValueChange={setTypeFilter}>
          <SelectTrigger className="w-full sm:w-48">
            <SelectValue placeholder="همه انواع سؤال" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">همه انواع سؤال</SelectItem>
            {GRADABLE_QUESTION_TYPES.map((t) => (
              <SelectItem key={t} value={t}>
                {questionTypeLabel(t)}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      {isLoading && <LoadingState label="در حال بارگذاری بانک سؤال..." />}
      {isError && <ErrorState error={error} />}

      {!isLoading && items && items.length === 0 && (
        <EmptyState
          title="بانک سؤال فعلاً خالی است"
          description="از داخل صفحه هر آزمون می‌توانید کنار هر سؤال دکمه «ذخیره در بانک» را بزنید تا اینجا ذخیره شود."
        />
      )}

      {items && items.length > 0 && (
        <div className="grid gap-3">
          {items.map((item) => (
            <Card key={item.id}>
              <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2 pb-2">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant="outline">{questionTypeLabel(item.question_type)}</Badge>
                  <Badge variant="secondary">{formatFaNumber(item.max_score)} نمره</Badge>
                  {item.topic && <Badge variant="secondary">{item.topic}</Badge>}
                  {item.usage_count > 0 && (
                    <span className="text-xs text-muted-foreground">
                      استفاده: {formatFaNumber(item.usage_count)} بار
                    </span>
                  )}
                </div>
                <div className="flex items-center gap-1.5">
                  <Button
                    size="sm"
                    variant="outline"
                    className="h-8 gap-1 text-xs"
                    onClick={() => {
                      setAssignItemId(item.id);
                      setTargetExamId(exams?.[0]?.id ?? "");
                    }}
                  >
                    <Plus className="h-3.5 w-3.5" />
                    افزودن به آزمون
                  </Button>
                  <Button
                    size="icon"
                    variant="ghost"
                    className="h-8 w-8 text-muted-foreground hover:text-destructive"
                    onClick={() => handleDelete(item.id)}
                    title="حذف از بانک"
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
              </CardHeader>
              <CardContent className="space-y-2 text-sm">
                <QuestionContentWithImage questionText={item.question_text} image={item.image} />
                {item.options && item.options.length > 0 && (
                  <p className="text-xs text-muted-foreground">
                    گزینه‌ها: {item.options.join(" | ")}
                  </p>
                )}
                <p className="text-xs text-emerald-500">
                  پاسخ صحیح: {formatAnswerContent(item.correct_answer)}
                </p>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      <Dialog
        open={Boolean(assignItemId)}
        onOpenChange={(open) => {
          if (!open) setAssignItemId(null);
        }}
      >
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>افزودن سؤال به آزمون</DialogTitle>
          </DialogHeader>
          <div className="space-y-2 py-2">
            <Label>آزمون مقصد را انتخاب کنید</Label>
            <Select value={targetExamId} onValueChange={setTargetExamId}>
              <SelectTrigger>
                <SelectValue placeholder="انتخاب آزمون..." />
              </SelectTrigger>
              <SelectContent>
                {exams?.map((exam) => (
                  <SelectItem key={exam.id} value={exam.id}>
                    {exam.title}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <DialogFooter>
            <Button
              onClick={handleAddToExam}
              disabled={!targetExamId || addToExam.isPending}
            >
              {addToExam.isPending ? "در حال افزودن..." : "افزودن سؤال"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
