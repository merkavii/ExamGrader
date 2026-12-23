// * ==============================================================================
// *                Component: AI Model Selector (Icons & Plan Gating)
// * ==============================================================================

import { useEffect } from "react";
import { Cpu, Lock, RefreshCw, ShieldCheck, Sparkles, Zap } from "lucide-react";
import type { AIModelOption, AIPlanTier, AIProviderId } from "@/api/aiAssistant";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { useAuth } from "@/contexts/AuthContext";
import {
  getSavedTeacherPlan,
  useAiModels,
  useRefreshAiModels,
} from "@/hooks/useAiAssistant";
import { useSubscription } from "@/hooks/useSubscription";
import { formatFaNumber } from "@/lib/formatNumber";
import { cn } from "@/lib/utils";

const PLAN_LABELS: Record<AIPlanTier, string> = {
  free: "پایه",
  pro: "Pro",
  school: "مدرسه",
};

export function ProviderIcon({
  provider,
  className = "h-4 w-4",
}: {
  provider: AIProviderId;
  className?: string;
}) {
  switch (provider) {
    case "gemini":
      return (
        <svg
          viewBox="0 0 24 24"
          className={cn(className, "shrink-0 text-sky-400")}
          fill="currentColor"
          aria-hidden="true"
        >
          <path d="M12 2c.6 5.2 4.8 9.4 10 10-5.2.6-9.4 4.8-10 10-.6-5.2-4.8-9.4-10-10 5.2-.6 9.4-4.8 10-10Z" />
        </svg>
      );
    case "groq":
      return <Zap className={cn(className, "shrink-0 text-amber-400")} aria-hidden="true" />;
    case "kilo":
      return (
        <svg
          viewBox="0 0 24 24"
          className={cn(className, "shrink-0 text-emerald-400")}
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <polygon points="12 2 21 7 21 17 12 22 3 17 3 7 12 2" />
          <path d="M10 8v8M15 8l-5 4 5 4" />
        </svg>
      );
    case "deepseek":
      return (
        <svg
          viewBox="0 0 24 24"
          className={cn(className, "shrink-0 text-indigo-400")}
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <circle cx="12" cy="12" r="9" />
          <path d="M7.5 13c1.5-2.5 3.5-2.5 4.5 0s3 2.5 4.5 0" />
        </svg>
      );
    case "ollama":
    default:
      return <Cpu className={cn(className, "shrink-0 text-zinc-400")} aria-hidden="true" />;
  }
}

interface AiModelSelectorProps {
  value: string;
  onChange: (modelId: string) => void;
  compact?: boolean;
}

export function AiModelSelector({
  value,
  onChange,
  compact = false,
}: AiModelSelectorProps) {
  const { user } = useAuth();
  const { data: subStatus } = useSubscription(Boolean(user));
  const plan = subStatus?.plan ?? getSavedTeacherPlan(user?.id);
  const { data, isLoading, isError } = useAiModels(plan, true);
  const refreshModels = useRefreshAiModels(plan);

  useEffect(() => {
    if (!data) return;
    const current = data.models.find((m) => m.id === value);
    if (!current || !current.available || !current.allowed) {
      if (data.default_model_id && data.default_model_id !== value) {
        onChange(data.default_model_id);
      }
    }
  }, [data, value, onChange]);

  const selectedModel: AIModelOption | undefined = data?.models.find((m) => m.id === value);
  const readyCount = data?.models.filter((m) => m.available && m.allowed).length ?? 0;

  return (
    <div className={cn("space-y-1.5", compact && "space-y-1")}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5">
          <span className={cn("font-medium", compact ? "text-[11px] text-muted-foreground" : "text-xs")}>
            مدل هوش مصنوعی
          </span>
          {data?.is_unrestricted ? (
            <Badge
              variant="outline"
              className="gap-1 border-emerald-500/40 bg-emerald-500/10 px-1.5 py-0 text-[10px] text-emerald-400"
            >
              <ShieldCheck className="h-3 w-3" />
              دسترسی کامل
            </Badge>
          ) : data ? (
            <Badge variant="secondary" className="px-1.5 py-0 text-[10px]">
              پلن {PLAN_LABELS[data.effective_plan]}
            </Badge>
          ) : null}
          {subStatus && !subStatus.is_unrestricted && subStatus.limits.monthly_ai_questions !== null && (
            <span className="text-[10px] text-muted-foreground">
              ({formatFaNumber(subStatus.ai_questions_used)} /{" "}
              {formatFaNumber(subStatus.limits.monthly_ai_questions)})
            </span>
          )}
        </div>

        <button
          type="button"
          onClick={() => refreshModels.mutate()}
          disabled={refreshModels.isPending || isLoading}
          className="inline-flex items-center gap-1 text-[11px] text-muted-foreground transition-colors hover:text-foreground disabled:opacity-50"
          title="بررسی مجدد وضعیت سرویس‌های هوش مصنوعی"
        >
          <RefreshCw className={cn("h-3 w-3", refreshModels.isPending && "animate-spin")} />
          {!compact && "بررسی مجدد"}
        </button>
      </div>

      <div className="flex items-center gap-2">
        <Select
          value={value}
          onValueChange={onChange}
          disabled={isLoading || isError || !data || readyCount === 0}
        >
          <SelectTrigger className={cn(compact ? "h-8 text-xs" : "h-10", "bg-background")}>
            {selectedModel ? (
              <div className="flex min-w-0 items-center gap-2">
                <ProviderIcon provider={selectedModel.provider} className="h-4 w-4" />
                <span className="truncate font-medium">{selectedModel.label}</span>
                <span className="hidden text-xs text-muted-foreground sm:inline">
                  ({selectedModel.provider_label})
                </span>
              </div>
            ) : (
              <SelectValue
                placeholder={
                  isLoading
                    ? "در حال بررسی مدل‌های فعال..."
                    : isError
                      ? "خطا در دریافت لیست مدل‌ها"
                      : "مدل در دسترسی یافت نشد"
                }
              />
            )}
          </SelectTrigger>
          <SelectContent className="max-h-80">
            {data?.models.map((model) => {
              const disabled = !model.available || !model.allowed;
              return (
                <SelectItem
                  key={model.id}
                  value={model.id}
                  disabled={disabled}
                  className={cn(disabled && "opacity-55")}
                >
                  <div className="flex w-full min-w-[240px] items-center justify-between gap-3 py-0.5">
                    <div className="flex min-w-0 items-center gap-2">
                      <ProviderIcon provider={model.provider} className="h-4 w-4" />
                      <div className="min-w-0 text-right">
                        <div className="flex items-center gap-1.5">
                          <span className="truncate font-medium">{model.label}</span>
                          {model.min_plan !== "free" && (
                            <span className="rounded bg-secondary px-1 py-0 text-[9px] font-semibold text-muted-foreground">
                              {PLAN_LABELS[model.min_plan]}
                            </span>
                          )}
                        </div>
                        <p className="truncate text-[11px] text-muted-foreground">
                          {model.available && model.allowed
                            ? model.provider_label
                            : model.reason ?? "غیرفعال"}
                        </p>
                      </div>
                    </div>

                    <div className="flex shrink-0 items-center gap-1">
                      {!model.allowed && model.available ? (
                        <Lock className="h-3.5 w-3.5 text-amber-400" />
                      ) : model.available ? (
                        <span
                          className="h-2 w-2 rounded-full bg-emerald-500"
                          title="آنلاین و آماده"
                        />
                      ) : (
                        <span
                          className="h-2 w-2 rounded-full bg-zinc-500"
                          title={model.reason ?? "آفلاین"}
                        />
                      )}
                    </div>
                  </div>
                </SelectItem>
              );
            })}
          </SelectContent>
        </Select>

        {!compact && selectedModel && (
          <Button
            type="button"
            variant="ghost"
            size="icon"
            className="hidden shrink-0 sm:inline-flex"
            title={selectedModel.description}
            tabIndex={-1}
          >
            <Sparkles className="h-4 w-4 text-primary" />
          </Button>
        )}
      </div>

      {!compact && selectedModel && (
        <p className="text-[11px] text-muted-foreground">{selectedModel.description}</p>
      )}
    </div>
  );
}
