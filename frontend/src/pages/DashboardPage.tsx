// * ==============================================================================
// *                              DashboardPage
// * ==============================================================================

import { CheckCircle2, GraduationCap, ListChecks, School, Users, XCircle } from "lucide-react";
import { Link } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState, LoadingState } from "@/components/common/StateViews";
import { PageHeader } from "@/components/common/PageHeader";
import { useDashboardStats, useServicesHealth } from "@/hooks/useDashboardStats";

const STAT_CARDS = [
  { key: "class_count" as const, label: "تعداد کلاس‌ها", icon: School, href: "/classes" },
  { key: "student_count" as const, label: "تعداد دانش‌آموزان", icon: Users, href: "/students" },
  { key: "exam_count" as const, label: "تعداد آزمون‌ها", icon: GraduationCap, href: "/exams" },
  {
    key: "needs_review_count" as const,
    label: "نیازمند بازبینی",
    icon: ListChecks,
    href: "/review-queue",
    highlight: true,
  },
];

export function DashboardPage() {
  const { data: stats, isLoading, isError, error } = useDashboardStats();
  const { data: health } = useServicesHealth();

  return (
    <div className="space-y-6">
      <PageHeader
        title="داشبورد"
        description="نمای کلی سامانه تصحیح هوشمند آزمون"
        actions={
          <div className="flex gap-2">
            <Button variant="outline" asChild>
              <Link to="/review-queue">صف بازبینی</Link>
            </Button>
            <Button asChild>
              <Link to="/exams/new">آزمون جدید</Link>
            </Button>
          </div>
        }
      />

      {isLoading && <LoadingState />}
      {isError && <ErrorState error={error} />}

      {stats && (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {STAT_CARDS.map((card) => (
              <Link key={card.key} to={card.href}>
                <Card className="transition-shadow hover:shadow-md">
                  <CardContent className="flex items-center justify-between p-5">
                    <div>
                      <p className="text-sm text-muted-foreground">{card.label}</p>
                      <p
                        className={
                          card.highlight && stats[card.key] > 0
                            ? "mt-1 text-3xl font-bold text-warning"
                            : "mt-1 text-3xl font-bold"
                        }
                      >
                        {stats[card.key]}
                      </p>
                    </div>
                    <div className="flex h-11 w-11 items-center justify-center rounded-lg bg-primary/10 text-primary">
                      <card.icon className="h-5 w-5" />
                    </div>
                  </CardContent>
                </Card>
              </Link>
            ))}
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="text-base">وضعیت کلی تصحیح</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 text-sm text-muted-foreground">
                <p>
                  تا این لحظه{" "}
                  <span className="font-semibold text-foreground">{stats.graded_sheet_count}</span>{" "}
                  برگه (دانش‌آموز-آزمون) تصحیح و ذخیره شده است.
                </p>
                {stats.needs_review_count > 0 ? (
                  <p>
                    <span className="font-semibold text-warning">{stats.needs_review_count}</span>{" "}
                    پاسخ به‌دلیل اطمینان پایین یا خطای استخراج در{" "}
                    <Link to="/review-queue" className="text-primary hover:underline">
                      صف بازبینی معلم
                    </Link>{" "}
                    منتظر تأیید است.
                  </p>
                ) : (
                  <p>در حال حاضر مورد مشکوکی در صف بازبینی وجود ندارد.</p>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-base">وضعیت سرویس‌های پردازش (OCR و هوش مصنوعی)</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3 text-sm">
                {!health ? (
                  <p className="text-muted-foreground">در حال بررسی سرویس‌ها...</p>
                ) : (
                  <>
                    <div className="flex items-center justify-between">
                      <span className="text-muted-foreground">
                        Tesseract OCR ({health.tesseract.configured_language ?? "fas+eng"})
                      </span>
                      {health.tesseract.available ? (
                        <Badge variant="success" className="gap-1">
                          <CheckCircle2 className="h-3 w-3" />
                          فعال (v{health.tesseract.version})
                        </Badge>
                      ) : (
                        <Badge variant="destructive" className="gap-1">
                          <XCircle className="h-3 w-3" />
                          غیرفعال
                        </Badge>
                      )}
                    </div>

                    <div className="flex items-center justify-between">
                      <span className="text-muted-foreground">
                        Ollama ({health.ollama.configured_model})
                      </span>
                      {health.ollama.available && health.ollama.model_ready ? (
                        <Badge variant="success" className="gap-1">
                          <CheckCircle2 className="h-3 w-3" />
                          آماده
                        </Badge>
                      ) : health.ollama.available ? (
                        <Badge variant="warning">متصل (مدل یافت نشد)</Badge>
                      ) : (
                        <Badge variant="outline" className="gap-1 text-muted-foreground">
                          <XCircle className="h-3 w-3" />
                          در دسترس نیست
                        </Badge>
                      )}
                    </div>
                  </>
                )}
              </CardContent>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
