// * ==============================================================================
// *                       TeacherSubscriptionPage (UI Only)
// * ==============================================================================

import { useMemo, useState } from "react";
import { Check, Crown, ShieldCheck, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { ApiError } from "@/api/client";
import type { PublicSubscriptionPlan } from "@/api/subscription";
import { PageHeader } from "@/components/common/PageHeader";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { useAuth } from "@/contexts/AuthContext";
import {
  useSelectSubscriptionPlan,
  useSubscription,
  useSubscriptionPlans,
} from "@/hooks/useSubscription";
import { formatFaNumber, toPersianDigits } from "@/lib/formatNumber";
import { cn } from "@/lib/utils";

type PlanId = "free" | "pro" | "school";
type BillingCycle = "monthly" | "yearly";

interface SubscriptionPlan {
  id: PlanId;
  name: string;
  subtitle: string;
  monthlyPriceLabel: string;
  yearlyPriceLabel: string;
  badge?: string;
  featured?: boolean;
  ctaLabel: string;
  features: string[];
}

const PLANS: SubscriptionPlan[] = [
  {
    id: "free",
    name: "پایه (رایگان)",
    subtitle: "مناسب برای شروع و آزمایش سامانه با یک کلاس کوچک",
    monthlyPriceLabel: "رایگان",
    yearlyPriceLabel: "رایگان",
    ctaLabel: "انتخاب پلن پایه",
    features: [
      "ساخت تا ۲ کلاس و ۲۰ دانش‌آموز متصل",
      "حداکثر ۳ آزمون فعال همزمان",
      "تصحیح خودکار سؤالات تستی، صحیح/غلط و عددی",
      "برگزاری آزمون آنلاین با لینک یکتا، رمز و تایمر",
      "سهمیه آزمایشی تولید/بهبود سؤال با AI (تا ۵ سؤال در ماه)",
      "نمایش کارنامه و تاریخچه برای دانش‌آموزان",
    ],
  },
  {
    id: "pro",
    name: "حرفه‌ای (Pro)",
    subtitle: "پیشنهادی برای دبیران فعال، معلمان خصوصی و کلاس‌های پرتعداد",
    monthlyPriceLabel: "۲۹۰٬۰۰۰ تومان / ماه",
    yearlyPriceLabel: "۲۳۲٬۰۰۰ تومان / ماه",
    badge: "پیشنهادی",
    featured: true,
    ctaLabel: "ارتقا به پلن حرفه‌ای",
    features: [
      "ساخت تا ۱۰ کلاس و ۱۵۰ دانش‌آموز متصل",
      "آزمون نامحدود + اختصاص به کلاس خاص",
      "ساخت آزمون کامل با AI (بدون منبع و از روی متن/PDF/تصویر)",
      "پیشنهاد تک‌سؤال و ویرایش/بهبود صورت سؤال و گزینه‌ها با AI",
      "تصحیح تشریحی هوشمند با Rubric + استخراج OCR و CSV",
      "صف بازبینی انسانی + خروجی چاپی A4 و گزارش تحلیلی",
    ],
  },
  {
    id: "school",
    name: "مدرسه و آموزشگاه",
    subtitle: "مناسب مدارس، آموزشگاه‌ها و دبیران با ظرفیت بسیار بالا",
    monthlyPriceLabel: "۷۹۰٬۰۰۰ تومان / ماه",
    yearlyPriceLabel: "۶۳۲٬۰۰۰ تومان / ماه",
    ctaLabel: "انتخاب پلن سازمانی",
    features: [
      "کلاس و دانش‌آموز متصل نامحدود",
      "سهمیه نامحدود ساخت آزمون و بهبود سؤال با هوش مصنوعی",
      "پردازش دسته‌ای برگه‌ها و سهمیه نامحدود تصحیح AI / OCR",
      "آرشیو کامل آزمون‌ها و تحلیل مقایسه‌ای کلاس‌ها",
      "اولویت بالا در صف پردازش و تنظیم مدل زبانی اختصاصی",
    ],
  },
];

const CONFETTI_PIECES = [
  { left: "6%", delay: "0ms", duration: "2300ms", color: "hsl(189 92% 58%)" },
  { left: "13%", delay: "220ms", duration: "2600ms", color: "hsl(234 75% 65%)" },
  { left: "20%", delay: "120ms", duration: "2400ms", color: "hsl(162 72% 45%)" },
  { left: "28%", delay: "380ms", duration: "2100ms", color: "hsl(38 92% 55%)" },
  { left: "36%", delay: "180ms", duration: "2700ms", color: "hsl(189 92% 58%)" },
  { left: "44%", delay: "90ms", duration: "2250ms", color: "hsl(210 90% 62%)" },
  { left: "52%", delay: "310ms", duration: "2550ms", color: "hsl(162 72% 45%)" },
  { left: "60%", delay: "60ms", duration: "2350ms", color: "hsl(38 92% 55%)" },
  { left: "68%", delay: "260ms", duration: "2650ms", color: "hsl(189 92% 58%)" },
  { left: "76%", delay: "150ms", duration: "2200ms", color: "hsl(234 75% 65%)" },
  { left: "84%", delay: "340ms", duration: "2500ms", color: "hsl(162 72% 45%)" },
  { left: "92%", delay: "200ms", duration: "2400ms", color: "hsl(189 92% 58%)" },
];

function loadSavedPlan(userId?: string): PlanId {
  try {
    const raw = localStorage.getItem(`exam_grader_teacher_plan_${userId ?? "default"}`);
    if (raw === "free" || raw === "pro" || raw === "school") return raw;
  } catch {
    // ignore storage errors
  }
  return "free";
}

function formatPriceToman(amount: number): string {
  if (amount <= 0) return "رایگان";
  const withSeparators = amount.toLocaleString("en-US").replace(/,/g, "٬");
  return `${toPersianDigits(withSeparators)} تومان / ماه`;
}

function mergeLivePlan(
  fallback: SubscriptionPlan,
  live?: PublicSubscriptionPlan
): SubscriptionPlan {
  if (!live) return fallback;
  const classTxt =
    live.max_classes === null
      ? "کلاس نامحدود"
      : `ساخت تا ${formatFaNumber(live.max_classes)} کلاس`;
  const studentTxt =
    live.max_students === null
      ? "دانش‌آموز متصل نامحدود"
      : `${formatFaNumber(live.max_students)} دانش‌آموز متصل`;
  const examTxt =
    live.max_active_exams === null
      ? "آزمون فعال نامحدود"
      : `حداکثر ${formatFaNumber(live.max_active_exams)} آزمون فعال همزمان`;
  const aiTxt =
    live.monthly_ai_questions === null
      ? "سهمیه نامحدود تولید و بهبود سؤال با AI"
      : `سهمیه تولید/بهبود سؤال با AI (تا ${formatFaNumber(live.monthly_ai_questions)} سؤال در ماه)`;

  return {
    ...fallback,
    name: live.label_fa || fallback.name,
    subtitle: live.subtitle_fa || fallback.subtitle,
    monthlyPriceLabel: formatPriceToman(live.monthly_price_toman),
    yearlyPriceLabel: formatPriceToman(live.yearly_price_toman),
    featured: live.is_featured,
    features: [`${classTxt} و ${studentTxt}`, examTxt, aiTxt, ...fallback.features.slice(3)],
  };
}

export function TeacherSubscriptionPage() {
  const { user } = useAuth();
  const [billing, setBilling] = useState<BillingCycle>("monthly");
  const [celebratingPlan, setCelebratingPlan] = useState<SubscriptionPlan | null>(null);
  const { data: subStatus } = useSubscription(Boolean(user));
  const { data: livePlans } = useSubscriptionPlans();
  const selectPlan = useSelectSubscriptionPlan();

  const plans = useMemo(() => {
    const byId = new Map((livePlans ?? []).map((p) => [p.id, p]));
    return PLANS.map((p) => mergeLivePlan(p, byId.get(p.id)));
  }, [livePlans]);

  const activePlanId: PlanId = subStatus?.plan ?? loadSavedPlan(user?.id);
  const activePlan = plans.find((p) => p.id === activePlanId) ?? plans[0];

  function handleSelectPlan(plan: SubscriptionPlan) {
    selectPlan.mutate(
      { plan: plan.id, billingCycle: billing },
      {
        onSuccess: () => {
          try {
            localStorage.setItem(`exam_grader_teacher_plan_${user?.id ?? "default"}`, plan.id);
          } catch {
            // ignore storage errors
          }
          setCelebratingPlan(plan);
        },
        onError: (err) =>
          toast.error(err instanceof ApiError ? err.detail : "خطا در تغییر پلن اشتراک"),
      }
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="اشتراک و ارتقای پنل معلم"
        description="پلن اشتراک شما در دیتابیس ذخیره می‌شود و دسترسی به مدل‌های AI و سهمیه ماهانه را کنترل می‌کند"
        actions={
          subStatus?.is_unrestricted ? (
            <Badge
              variant="outline"
              className="gap-1.5 border-emerald-500/40 bg-emerald-500/10 px-3 py-1.5 text-emerald-400"
            >
              <ShieldCheck className="h-4 w-4" />
              دسترسی کامل و نامحدود (@{user?.username})
            </Badge>
          ) : (
            <Badge variant="outline" className="gap-1.5 px-3 py-1.5">
              <Crown className="h-4 w-4 text-sky-500" />
              بدون درگاه پرداخت (ذخیره واقعی در دیتابیس)
            </Badge>
          )
        }
      />

      {/* وضعیت اشتراک فعلی + انتخاب دوره ماهانه/سالانه */}
      <Card className="bg-muted/30">
        <CardContent className="flex flex-wrap items-center justify-between gap-4 p-4">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-sm font-semibold">پلن فعال فعلی شما:</span>
              <Badge variant={activePlan.id === "free" ? "secondary" : "default"}>
                {activePlan.name}
              </Badge>
              {subStatus && (
                <Badge variant="outline" className="text-[11px]">
                  مصرف AI این ماه: {formatFaNumber(subStatus.ai_questions_used)}
                  {subStatus.limits.monthly_ai_questions !== null && !subStatus.is_unrestricted
                    ? ` از ${formatFaNumber(subStatus.limits.monthly_ai_questions)}`
                    : " (نامحدود)"}
                </Badge>
              )}
            </div>
            <p className="text-xs text-muted-foreground">{activePlan.subtitle}</p>
          </div>

          <div className="flex items-center gap-1 rounded-lg border bg-background p-1">
            <button
              type="button"
              onClick={() => setBilling("monthly")}
              className={cn(
                "rounded-md px-3 py-1.5 text-xs font-medium transition-colors",
                billing === "monthly"
                  ? "bg-primary text-primary-foreground"
                  : "text-muted-foreground hover:text-foreground"
              )}
            >
              ماهانه
            </button>
            <button
              type="button"
              onClick={() => setBilling("yearly")}
              className={cn(
                "flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors",
                billing === "yearly"
                  ? "bg-primary text-primary-foreground"
                  : "text-muted-foreground hover:text-foreground"
              )}
            >
              <span>سالانه</span>
              <span className="rounded bg-emerald-500/20 px-1.5 py-0.5 text-[10px] font-bold text-emerald-600 dark:text-emerald-300">
                ۲۰٪ تخفیف
              </span>
            </button>
          </div>
        </CardContent>
      </Card>

      {/* گرید کارت‌های اشتراک */}
      <div className="grid gap-6 md:grid-cols-3">
        {plans.map((plan) => {
          const isActive = plan.id === activePlanId;
          const priceLabel =
            billing === "yearly" ? plan.yearlyPriceLabel : plan.monthlyPriceLabel;

          if (plan.featured) {
            return (
              <div
                key={plan.id}
                className="sub-card-featured flex flex-col justify-between gap-4 rounded-2xl p-6 text-white"
              >
                <div className="sub-card-border" />

                <div className="space-y-4">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <h3 className="text-lg font-bold text-white">{plan.name}</h3>
                      <p className="mt-1 text-xs leading-relaxed text-slate-300">
                        {plan.subtitle}
                      </p>
                    </div>
                    {plan.badge && (
                      <Badge className="shrink-0 border-0 bg-cyan-400/20 text-cyan-300">
                        <Sparkles className="ml-1 h-3 w-3" />
                        {plan.badge}
                      </Badge>
                    )}
                  </div>

                  <div className="pt-1">
                    <p className="text-2xl font-extrabold text-white">{priceLabel}</p>
                    {billing === "yearly" && plan.id !== "free" && (
                      <p className="mt-0.5 text-[11px] text-cyan-300/90">
                        صورتحساب سالانه با ۲۰٪ تخفیف ویژه معلمان
                      </p>
                    )}
                  </div>

                  <hr className="border-white/15" />

                  <ul className="space-y-2.5">
                    {plan.features.map((feat) => (
                      <li key={feat} className="flex items-start gap-2.5 text-xs">
                        <span className="mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-cyan-400 text-slate-950">
                          <Check className="h-3 w-3 stroke-[3]" />
                        </span>
                        <span className="leading-relaxed text-slate-100">{feat}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                <button
                  type="button"
                  disabled={isActive}
                  onClick={() => handleSelectPlan(plan)}
                  className={cn(
                    "sub-card-button mt-2 w-full rounded-full py-2.5 text-sm font-semibold text-white",
                    isActive && "cursor-default opacity-75"
                  )}
                >
                  {isActive ? "پلن فعلی شماست" : plan.ctaLabel}
                </button>
              </div>
            );
          }

          return (
            <Card
              key={plan.id}
              className={cn(
                "flex flex-col justify-between rounded-2xl p-6 transition-shadow hover:shadow-md",
                isActive && "border-primary/60 ring-1 ring-primary/30"
              )}
            >
              <div className="space-y-4">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="text-lg font-bold">{plan.name}</h3>
                    <p className="mt-1 text-xs leading-relaxed text-muted-foreground">
                      {plan.subtitle}
                    </p>
                  </div>
                  {isActive && <Badge variant="secondary">فعال</Badge>}
                </div>

                <div className="pt-1">
                  <p className="text-2xl font-extrabold">{priceLabel}</p>
                  {billing === "yearly" && plan.id !== "free" && (
                    <p className="mt-0.5 text-[11px] text-emerald-600 dark:text-emerald-400">
                      محاسبه با ۲۰٪ تخفیف سالانه
                    </p>
                  )}
                </div>

                <hr className="border-border" />

                <ul className="space-y-2.5">
                  {plan.features.map((feat) => (
                    <li key={feat} className="flex items-start gap-2.5 text-xs">
                      <span className="mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-primary/15 text-primary">
                        <Check className="h-3 w-3 stroke-[3]" />
                      </span>
                      <span className="leading-relaxed">{feat}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <Button
                type="button"
                variant={isActive ? "secondary" : "outline"}
                disabled={isActive}
                onClick={() => handleSelectPlan(plan)}
                className="mt-6 w-full rounded-full"
              >
                {isActive ? "پلن فعلی شماست" : plan.ctaLabel}
              </Button>
            </Card>
          );
        })}
      </div>

      {/* مودال تبریک فعال‌سازی اشتراک با کاغذرنگی هماهنگ */}
      <Dialog
        open={Boolean(celebratingPlan)}
        onOpenChange={(open) => {
          if (!open) setCelebratingPlan(null);
        }}
      >
        <DialogContent className="relative overflow-hidden border-cyan-500/30 bg-slate-950 text-white sm:max-w-md">
          <div className="sub-confetti" aria-hidden="true">
            {CONFETTI_PIECES.map((piece, idx) => (
              <div
                key={idx}
                className="sub-confetti-piece"
                style={{
                  left: piece.left,
                  animationDelay: piece.delay,
                  animationDuration: piece.duration,
                  backgroundColor: piece.color,
                }}
              />
            ))}
          </div>

          <DialogHeader className="relative z-20 items-center space-y-3 pt-2 text-center">
            <div className="flex h-24 w-24 flex-col items-center justify-center rounded-full bg-gradient-to-br from-cyan-400 via-sky-500 to-indigo-600 shadow-lg shadow-cyan-500/30">
              <Crown className="h-8 w-8 text-white" />
              <span className="mt-1 text-xs font-bold text-white">فعال شد</span>
            </div>

            <DialogTitle className="text-xl font-bold text-white">
              تبریک! اشتراک «{celebratingPlan?.name}» فعال شد
            </DialogTitle>
            <DialogDescription className="text-center text-xs leading-relaxed text-slate-300">
              {celebratingPlan?.id === "free"
                ? "حساب شما روی پلن پایه تنظیم شد و امکانات استاندارد برایتان فعال است."
                : "اکنون می‌توانید از تمام ظرفیت‌ها و قابلیت‌های هوشمند این پلن در پنل معلم استفاده کنید."}
            </DialogDescription>
          </DialogHeader>

          {celebratingPlan && (
            <div className="relative z-20 mt-2 space-y-3">
              <div className="rounded-xl border border-white/10 bg-white/5 p-3.5">
                <p className="mb-2 text-xs font-semibold text-cyan-300">
                  امکانات فعال‌شده برای شما:
                </p>
                <ul className="space-y-1.5">
                  {celebratingPlan.features.slice(0, 4).map((item) => (
                    <li key={item} className="flex items-center gap-2 text-xs text-slate-200">
                      <Check className="h-3.5 w-3.5 shrink-0 text-cyan-400" />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <button
                type="button"
                onClick={() => setCelebratingPlan(null)}
                className="sub-card-button w-full rounded-full py-2.5 text-sm font-semibold text-white"
              >
                شروع استفاده
              </button>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}
