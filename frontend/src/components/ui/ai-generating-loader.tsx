// * ==============================================================================
// *                    Adaptive AI Generating Loader
// * ==============================================================================
// ? نسخه دسکتاپ: گوی درخشان چرخان (GPU-only، بدون Repaint روی box-shadow)
// ? نسخه گوشی/لمسی: حلقه ساده و بسیار سبک (کم‌مصرف برای باتری و CPU)

import { cn } from "@/lib/utils";

interface AiGeneratingLoaderProps {
  label?: string;
  sublabel?: string;
  size?: "sm" | "md" | "lg";
  className?: string;
}

const SIZE_CLASSES: Record<NonNullable<AiGeneratingLoaderProps["size"]>, string> = {
  sm: "h-12 w-12",
  md: "h-28 w-28",
  lg: "h-40 w-40",
};

export function AiGeneratingLoader({
  label = "در حال تولید...",
  sublabel,
  size = "md",
  className,
}: AiGeneratingLoaderProps) {
  return (
    <div
      role="status"
      aria-live="polite"
      aria-busy="true"
      className={cn(
        "flex flex-col items-center justify-center gap-3 text-center",
        size === "sm" && "flex-row gap-3 text-start",
        className
      )}
    >
      <div className={cn("ai-orb-wrapper shrink-0", SIZE_CLASSES[size])}>
        <div className="ai-orb-ring" aria-hidden="true" />
        <div className="ai-orb-glow" aria-hidden="true" />
        {size !== "sm" && (
          <span className="ai-orb-label text-xs font-medium tracking-wide text-zinc-100">
            AI
          </span>
        )}
      </div>

      <div className={cn("space-y-1", size === "sm" && "space-y-0.5")}>
        <p className="ai-orb-text text-sm font-medium text-foreground">{label}</p>
        {sublabel && (
          <p className="text-xs text-muted-foreground">{sublabel}</p>
        )}
      </div>
    </div>
  );
}
