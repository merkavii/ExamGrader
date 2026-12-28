// * ==============================================================================
// *                    Fill-in-the-Blank Inline Renderer & Inputs
// * ==============================================================================
// ? تشخیص نشانگرهای جای خالی (____ ، [___] ، [جای خالی] ، ...) و نمایش
// ? نقطه‌چین/خط‌تیره واضح داخل جمله یا فیلدهای تعاملی درون‌خطی.

import { Fragment } from "react";

export const BLANK_MARKER_REGEX = /(?:_{2,}|\[_{2,}\]|\[جای\s*خالی\]|\.{3,}|…)/g;

export function splitBlankSegments(text: string): string[] {
  return text.split(BLANK_MARKER_REGEX);
}

export function countBlanks(text: string): number {
  const matches = text.match(BLANK_MARKER_REGEX);
  return matches ? matches.length : 0;
}

export function parseBlankValues(raw: string | null | undefined, expectedCount: number): string[] {
  const safeCount = Math.max(1, expectedCount);
  if (!raw) return Array(safeCount).fill("");
  const parts = raw.split(/\s*\|\s*/);
  return Array.from({ length: safeCount }, (_, idx) => parts[idx] ?? "");
}

export function joinBlankValues(values: string[]): string {
  return values.map((v) => v.trim()).join(" | ");
}

/** نمایش فقط‌خواندنی سؤال جای خالی با خط‌چین واضح */
export function FillInBlankDisplay({
  text,
  answers,
  className = "",
}: {
  text: string;
  answers?: string[];
  className?: string;
}) {
  const segments = splitBlankSegments(text);
  const blankCount = segments.length - 1;

  if (blankCount <= 0) {
    return (
      <span className={className} dir="auto">
        {text}{" "}
        <span className="inline-block min-w-[6rem] border-b-2 border-dotted border-primary/70 px-2 text-center text-xs text-primary">
          {answers?.[0] || "\u00A0"}
        </span>
      </span>
    );
  }

  return (
    <span className={className} dir="auto">
      {segments.map((seg, idx) => (
        <Fragment key={idx}>
          <span>{seg}</span>
          {idx < blankCount && (
            <span className="mx-1 inline-block min-w-[5.5rem] rounded-sm border-b-2 border-dotted border-primary/80 bg-primary/5 px-2 py-0.5 text-center text-xs font-medium text-primary">
              {answers?.[idx] || "............"}
            </span>
          )}
        </Fragment>
      ))}
    </span>
  );
}

/** نمایش تعاملی جای خالی با کادر تایپ مستقیم داخل جمله */
export function FillInBlankInputs({
  text,
  value,
  onChange,
  disabled = false,
}: {
  text: string;
  value: string;
  onChange: (joinedValue: string) => void;
  disabled?: boolean;
}) {
  const segments = splitBlankSegments(text);
  const blankCount = Math.max(1, segments.length - 1);
  const values = parseBlankValues(value, blankCount);

  function updateSlot(slotIdx: number, nextText: string) {
    const next = [...values];
    next[slotIdx] = nextText;
    onChange(next.join(" | "));
  }

  if (segments.length <= 1) {
    return (
      <div className="space-y-2">
        <p className="text-sm leading-8" dir="auto">
          {text}{" "}
          <input
            type="text"
            disabled={disabled}
            aria-label="پاسخ جای خالی"
            placeholder="اینجا بنویسید..."
            value={values[0] ?? ""}
            onChange={(e) => updateSlot(0, e.target.value)}
            className="mx-1 inline-block h-8 w-44 rounded-sm border-b-2 border-dotted border-primary bg-primary/5 px-2 text-center text-sm text-foreground outline-none transition-colors placeholder:text-muted-foreground/70 focus:border-solid focus:bg-primary/10"
          />
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-2">
      <div className="text-sm leading-10" dir="auto">
        {segments.map((seg, idx) => (
          <Fragment key={idx}>
            <span>{seg}</span>
            {idx < blankCount && (
              <input
                type="text"
                disabled={disabled}
                aria-label={`جای خالی ${idx + 1}`}
                placeholder={`(${idx + 1})`}
                value={values[idx] ?? ""}
                onChange={(e) => updateSlot(idx, e.target.value)}
                className="mx-1 inline-block h-8 w-36 rounded-sm border-b-2 border-dotted border-primary bg-primary/5 px-2 text-center text-sm font-medium text-foreground outline-none transition-colors placeholder:text-muted-foreground/70 focus:border-solid focus:bg-primary/10"
              />
            )}
          </Fragment>
        ))}
      </div>
      {blankCount > 1 && (
        <p className="text-[11px] text-muted-foreground">
          این سؤال دارای {blankCount} جای خالی است؛ هر کادر را در محل خودش پر کنید.
        </p>
      )}
    </div>
  );
}
