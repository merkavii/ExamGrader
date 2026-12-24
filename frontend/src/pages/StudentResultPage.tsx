// * ==============================================================================
// *                           StudentResultPage
// * ==============================================================================

import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowRight, MessageSquareWarning, Printer } from "lucide-react";
import { toast } from "sonner";
import { ApiError } from "@/api/client";
import { PageHeader } from "@/components/common/PageHeader";
import { QuestionContentWithImage } from "@/components/common/QuestionImageBlock";
import { ErrorState, LoadingState } from "@/components/common/StateViews";
import { GradingStatusBadge, questionTypeLabel } from "@/components/common/StatusBadges";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useAuth } from "@/contexts/AuthContext";
import {
  useStudentExamObjections,
  useSubmitStudentObjection,
} from "@/hooks/useObjections";
import { useStudentResultDetail } from "@/hooks/useStudentPortal";
import { formatFaNumber } from "@/lib/formatNumber";
import type { AnswerContent, GradeObjection } from "@/types/domain";

function formatStudentAnswer(content?: AnswerContent | null): string {
  if (!content) return "بدون پاسخ";
  if (content.selected_option) {
    if (content.selected_option === "true") return "صحیح";
    if (content.selected_option === "false") return "غلط";
    return content.selected_option;
  }
  if (content.numeric_value !== null && content.numeric_value !== undefined) {
    return `${content.numeric_value}${content.unit ? ` ${content.unit}` : ""}`;
  }
  if (content.text) return content.text;
  if (content.matching_pairs && Object.keys(content.matching_pairs).length > 0) {
    return Object.entries(content.matching_pairs)
      .map(([k, v]) => `${k} → ${v}`)
      .join("، ");
  }
  return "بدون پاسخ";
}

function objectionStatusBadge(status: GradeObjection["status"]) {
  if (status === "resolved") return <Badge variant="success">بررسی و تأیید شد</Badge>;
  if (status === "rejected") return <Badge variant="destructive">رد شد</Badge>;
  return <Badge variant="warning">در انتظار بررسی معلم</Badge>;
}

export function StudentResultPage() {
  const { examId } = useParams<{ examId: string }>();
  const { user } = useAuth();
  const { data: detail, isLoading, isError, error } = useStudentResultDetail(examId);
  const { data: objections } = useStudentExamObjections(examId);
  const submitObjection = useSubmitStudentObjection(examId ?? "");

  const [objectionTarget, setObjectionTarget] = useState<{
    questionId: string | null;
    label: string;
  } | null>(null);
  const [reason, setReason] = useState("");

  function handleSubmitObjection() {
    if (!objectionTarget) return;
    submitObjection.mutate(
      {
        question_id: objectionTarget.questionId,
        reason: reason.trim() || null,
      },
      {
        onSuccess: () => {
          toast.success("اعتراض شما ثبت شد و برای معلم ارسال گردید");
          setObjectionTarget(null);
          setReason("");
        },
        onError: (err) =>
          toast.error(err instanceof ApiError ? err.detail : "خطا در ثبت اعتراض"),
      }
    );
  }

  if (isLoading) return <LoadingState label="در حال بارگذاری کارنامه..." />;
  if (isError) return <ErrorState error={error} />;
  if (!detail) return null;

  return (
    <div className="space-y-6">
      <div className="no-print">
        <PageHeader
          title={`کارنامه: ${detail.exam_title}`}
          description={`معلم: ${detail.teacher_name}`}
          actions={
            <div className="flex flex-wrap items-center gap-2">
              <Button
                variant="outline"
                onClick={() =>
                  setObjectionTarget({ questionId: null, label: "کل کارنامه آزمون" })
                }
                className="gap-1.5"
              >
                <MessageSquareWarning className="h-4 w-4 text-warning" />
                اعتراض به نمره
              </Button>
              <Button variant="outline" onClick={() => window.print()} className="gap-1.5">
                <Printer className="h-4 w-4" />
                چاپ / ذخیره PDF کارنامه
              </Button>
              <Button variant="outline" asChild>
                <Link to="/student/history">
                  <ArrowRight className="h-4 w-4" />
                  بازگشت به تاریخچه
                </Link>
              </Button>
            </div>
          }
        />
      </div>

      {/* سربرگ مخصوص چاپ کارنامه PDF */}
      <div className="hidden border-b-2 border-zinc-800 pb-4 text-zinc-900 print:block">
        <h1 className="text-xl font-bold">کارنامه رسمی آزمون: {detail.exam_title}</h1>
        <div className="mt-2 flex flex-wrap justify-between gap-2 text-sm">
          <span>نام دانش‌آموز: {user?.full_name ?? "—"}</span>
          <span>معلم: {detail.teacher_name}</span>
          <span>تاریخ چاپ: {new Date().toLocaleDateString("fa-IR")}</span>
        </div>
      </div>

      <Card className="print:border-zinc-300 print:bg-white print:text-zinc-900">
        <CardContent className="flex flex-wrap items-center justify-between gap-4 p-5">
          <div>
            <p className="text-sm text-muted-foreground print:text-zinc-600">نمره کل کسب‌شده</p>
            <p className="mt-1 text-2xl font-bold">
              {formatFaNumber(detail.total_score)} از {formatFaNumber(detail.max_total_score)}
            </p>
          </div>
          <Badge
            variant="success"
            className="px-4 py-1.5 text-base print:border print:border-emerald-700 print:text-emerald-800"
          >
            {formatFaNumber(detail.percentage)}٪
          </Badge>
        </CardContent>
      </Card>

      {objections && objections.length > 0 && (
        <Card className="no-print border-warning/40 bg-warning/5">
          <CardHeader className="pb-2">
            <CardTitle className="flex items-center gap-2 text-sm">
              <MessageSquareWarning className="h-4 w-4 text-warning" />
              اعتراض‌های ثبت‌شده شما ({formatFaNumber(objections.length)})
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {objections.map((obj) => (
              <div key={obj.id} className="space-y-1 rounded-md border bg-card p-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-medium">
                    {obj.question_text ? `سؤال: ${obj.question_text}` : "اعتراض به کل کارنامه"}
                  </span>
                  {objectionStatusBadge(obj.status)}
                </div>
                {obj.reason && (
                  <p className="text-muted-foreground">دلیل شما: {obj.reason}</p>
                )}
                {obj.teacher_note && (
                  <p className="text-emerald-500">پاسخ معلم: {obj.teacher_note}</p>
                )}
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      <div className="space-y-3">
        {detail.items.map((item, idx) => (
          <Card key={item.question_id}>
            <CardHeader className="pb-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <CardTitle className="text-sm text-muted-foreground">
                  سؤال {formatFaNumber(idx + 1)} ({questionTypeLabel(item.question_type)})
                </CardTitle>
                <div className="flex flex-wrap items-center gap-2">
                  <GradingStatusBadge status={item.status} />
                  <Badge variant="secondary">
                    {formatFaNumber(item.score)} / {formatFaNumber(item.max_score)}
                  </Badge>
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    className="no-print h-7 gap-1 px-2 text-xs text-muted-foreground hover:text-warning"
                    onClick={() =>
                      setObjectionTarget({
                        questionId: item.question_id,
                        label: `سؤال ${formatFaNumber(idx + 1)}`,
                      })
                    }
                  >
                    <MessageSquareWarning className="h-3.5 w-3.5" />
                    اعتراض
                  </Button>
                </div>
              </div>
            </CardHeader>
            <CardContent className="space-y-3 text-sm">
              <QuestionContentWithImage questionText={item.question_text} image={item.image} />

              <div className="rounded-md bg-muted/50 p-3">
                <span className="text-xs font-semibold text-muted-foreground">پاسخ شما: </span>
                <span className="font-medium">{formatStudentAnswer(item.student_answer)}</span>
              </div>

              {item.reasoning && (
                <div className="rounded-md border p-3">
                  <span className="text-xs font-semibold text-muted-foreground">
                    توضیح تصحیح:{" "}
                  </span>
                  <span>{item.reasoning}</span>
                </div>
              )}
            </CardContent>
          </Card>
        ))}
      </div>

      <Dialog
        open={Boolean(objectionTarget)}
        onOpenChange={(open) => {
          if (!open) {
            setObjectionTarget(null);
            setReason("");
          }
        }}
      >
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>ثبت اعتراض به نمره</DialogTitle>
            <DialogDescription>
              موضوع: {objectionTarget?.label ?? "—"} — بیان دلیل اختیاری است.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-2 py-2">
            <Label htmlFor="objection-reason">دلیل اعتراض (اختیاری)</Label>
            <Textarea
              id="objection-reason"
              rows={4}
              placeholder="در صورت تمایل توضیح دهید چرا فکر می‌کنید نمره باید بازبینی شود..."
              value={reason}
              onChange={(e) => setReason(e.target.value)}
            />
          </div>
          <DialogFooter>
            <Button
              type="button"
              onClick={handleSubmitObjection}
              disabled={submitObjection.isPending}
            >
              {submitObjection.isPending ? "در حال ارسال..." : "ارسال اعتراض"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
