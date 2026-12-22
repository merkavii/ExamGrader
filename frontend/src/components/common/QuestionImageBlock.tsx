// * ==============================================================================
// *                    QuestionImageBlock & QuestionImageEditor
// * ==============================================================================

import { useRef } from "react";
import type { ChangeEvent } from "react";
import { ImagePlus, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { ApiError } from "@/api/client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useUploadQuestionImage } from "@/hooks/useExams";
import type { QuestionImage, QuestionImagePlacement } from "@/types/domain";

const PLACEMENT_OPTIONS: Array<{ value: QuestionImagePlacement; label: string }> = [
  { value: "below", label: "زیر متن سؤال" },
  { value: "above", label: "بالای متن سؤال" },
  { value: "left", label: "سمت چپ متن سؤال (کنار هم)" },
  { value: "right", label: "سمت راست متن سؤال (کنار هم)" },
];

export function QuestionContentWithImage({
  questionText,
  image,
  prefix,
  className = "font-medium",
}: {
  questionText: string;
  image?: QuestionImage | null;
  prefix?: string;
  className?: string;
}) {
  const fullText = prefix ? `${prefix} ${questionText}` : questionText;

  if (!image) {
    return <p className={className}>{fullText}</p>;
  }

  const imgStyle: React.CSSProperties = {
    width: `${image.width_percent}%`,
    maxHeight: image.max_height_px ? `${image.max_height_px}px` : undefined,
  };

  const imgEl = (
    <img
      src={image.image_data_url}
      alt="تصویر سؤال"
      style={imgStyle}
      className="rounded-md border bg-white object-contain"
    />
  );

  if (image.placement === "above") {
    return (
      <div className="space-y-2">
        {imgEl}
        <p className={className}>{fullText}</p>
      </div>
    );
  }

  if (image.placement === "left") {
    return (
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <p className={`${className} min-w-0 flex-1`}>{fullText}</p>
        <div
          className="shrink-0"
          style={{ width: `${Math.min(image.width_percent, 65)}%` }}
        >
          <img
            src={image.image_data_url}
            alt="تصویر سؤال"
            style={{
              width: "100%",
              maxHeight: image.max_height_px ? `${image.max_height_px}px` : undefined,
            }}
            className="rounded-md border bg-white object-contain"
          />
        </div>
      </div>
    );
  }

  if (image.placement === "right") {
    return (
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start">
        <div
          className="shrink-0"
          style={{ width: `${Math.min(image.width_percent, 65)}%` }}
        >
          <img
            src={image.image_data_url}
            alt="تصویر سؤال"
            style={{
              width: "100%",
              maxHeight: image.max_height_px ? `${image.max_height_px}px` : undefined,
            }}
            className="rounded-md border bg-white object-contain"
          />
        </div>
        <p className={`${className} min-w-0 flex-1`}>{fullText}</p>
      </div>
    );
  }

  // default: "below"
  return (
    <div className="space-y-2">
      <p className={className}>{fullText}</p>
      {imgEl}
    </div>
  );
}

export function QuestionImageEditor({
  value,
  onChange,
  previewQuestionText,
}: {
  value: QuestionImage | null;
  onChange: (next: QuestionImage | null) => void;
  previewQuestionText?: string;
}) {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const uploadMutation = useUploadQuestionImage();

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;

    uploadMutation.mutate(file, {
      onSuccess: (res) => {
        onChange({
          image_data_url: res.image_data_url,
          placement: value?.placement ?? "below",
          width_percent: value?.width_percent ?? 60,
          max_height_px: value?.max_height_px ?? null,
        });
        toast.success("تصویر سؤال بارگذاری شد");
      },
      onError: (err) => {
        toast.error(err instanceof ApiError ? err.detail : "خطا در بارگذاری تصویر");
      },
    });
  };

  return (
    <div className="space-y-3 rounded-lg border border-dashed p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Label className="text-sm font-medium">تصویر داخل صورت سؤال (اختیاری)</Label>
        <div className="flex items-center gap-2">
          <input
            ref={fileInputRef}
            type="file"
            accept="image/*"
            className="hidden"
            onChange={handleFileChange}
          />
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={uploadMutation.isPending}
            onClick={() => fileInputRef.current?.click()}
          >
            <ImagePlus className="h-4 w-4" />
            {uploadMutation.isPending
              ? "در حال آپلود..."
              : value
                ? "تغییر تصویر"
                : "انتخاب تصویر"}
          </Button>
          {value && (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => onChange(null)}
            >
              <Trash2 className="h-4 w-4 text-destructive" />
              حذف تصویر
            </Button>
          )}
        </div>
      </div>

      {value && (
        <div className="space-y-3 border-t pt-3">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div className="space-y-1.5">
              <Label className="text-xs">جایگاه تصویر نسبت به متن</Label>
              <Select
                value={value.placement}
                onValueChange={(p) =>
                  onChange({ ...value, placement: p as QuestionImagePlacement })
                }
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {PLACEMENT_OPTIONS.map((opt) => (
                    <SelectItem key={opt.value} value={opt.value}>
                      {opt.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label className="text-xs">عرض تصویر ({value.width_percent}٪)</Label>
              <div className="flex items-center gap-2">
                <input
                  type="range"
                  min={15}
                  max={100}
                  step={5}
                  value={value.width_percent}
                  onChange={(e) =>
                    onChange({ ...value, width_percent: Number(e.target.value) })
                  }
                  className="w-full accent-primary"
                />
              </div>
              <div className="flex gap-1">
                {[25, 45, 65, 85, 100].map((pct) => (
                  <button
                    key={pct}
                    type="button"
                    onClick={() => onChange({ ...value, width_percent: pct })}
                    className={`rounded border px-1.5 py-0.5 text-[11px] ${
                      value.width_percent === pct
                        ? "border-primary bg-primary text-primary-foreground"
                        : "text-muted-foreground hover:bg-muted"
                    }`}
                  >
                    {pct}٪
                  </button>
                ))}
              </div>
            </div>

            <div className="space-y-1.5">
              <Label className="text-xs">حداکثر ارتفاع (px - اختیاری)</Label>
              <Input
                type="number"
                min={40}
                max={1200}
                placeholder="خودکار"
                value={value.max_height_px ?? ""}
                onChange={(e) =>
                  onChange({
                    ...value,
                    max_height_px:
                      e.target.value === ""
                        ? null
                        : Math.max(40, Math.min(1200, Number(e.target.value))),
                  })
                }
              />
            </div>
          </div>

          <div className="rounded-md bg-muted/40 p-3">
            <p className="mb-2 text-[11px] text-muted-foreground">پیش‌نمایش چیدمان در صورت سؤال:</p>
            <QuestionContentWithImage
              questionText={previewQuestionText?.trim() || "نمونه متن صورت سؤال شما اینجا نمایش داده می‌شود."}
              image={value}
              className="text-sm font-medium"
            />
          </div>
        </div>
      )}
    </div>
  );
}
