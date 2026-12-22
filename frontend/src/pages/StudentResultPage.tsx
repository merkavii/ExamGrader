// * ==============================================================================
// *                           StudentResultPage
// * ==============================================================================

import { Link, useParams } from "react-router-dom";
import { ArrowRight } from "lucide-react";
import { PageHeader } from "@/components/common/PageHeader";
import { QuestionContentWithImage } from "@/components/common/QuestionImageBlock";
import { ErrorState, LoadingState } from "@/components/common/StateViews";
import { GradingStatusBadge, questionTypeLabel } from "@/components/common/StatusBadges";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useStudentResultDetail } from "@/hooks/useStudentPortal";
import type { AnswerContent } from "@/types/domain";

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
  return "بدون پاسخ";
}

export function StudentResultPage() {
  const { examId } = useParams<{ examId: string }>();
  const { data: detail, isLoading, isError, error } = useStudentResultDetail(examId);

  if (isLoading) return <LoadingState label="در حال بارگذاری کارنامه..." />;
  if (isError) return <ErrorState error={error} />;
  if (!detail) return null;

  return (
    <div className="space-y-6">
      <PageHeader
        title={`کارنامه: ${detail.exam_title}`}
        description={`معلم: ${detail.teacher_name}`}
        actions={
          <Button variant="outline" asChild>
            <Link to="/student/history">
              <ArrowRight className="h-4 w-4" />
              بازگشت به تاریخچه
            </Link>
          </Button>
        }
      />

      <Card>
        <CardContent className="flex flex-wrap items-center justify-between gap-4 p-5">
          <div>
            <p className="text-sm text-muted-foreground">نمره کل کسب‌شده</p>
            <p className="mt-1 text-2xl font-bold">
              {detail.total_score} از {detail.max_total_score}
            </p>
          </div>
          <Badge variant="success" className="px-4 py-1.5 text-base">
            {detail.percentage}%
          </Badge>
        </CardContent>
      </Card>

      <div className="space-y-3">
        {detail.items.map((item, idx) => (
          <Card key={item.question_id}>
            <CardHeader className="pb-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <CardTitle className="text-sm text-muted-foreground">
                  سؤال {idx + 1} ({questionTypeLabel(item.question_type)})
                </CardTitle>
                <div className="flex items-center gap-2">
                  <GradingStatusBadge status={item.status} />
                  <Badge variant="secondary">
                    {item.score} / {item.max_score}
                  </Badge>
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
    </div>
  );
}
