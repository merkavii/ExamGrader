// * ==============================================================================
// *                       Persian Number Formatting
// * ==============================================================================

const PERSIAN_DIGITS = ["۰", "۱", "۲", "۳", "۴", "۵", "۶", "۷", "۸", "۹"];

export function toPersianDigits(value: string | number): string {
  return String(value).replace(/\d/g, (digit) => PERSIAN_DIGITS[Number(digit)]);
}

export function formatFaNumber(value: number | null | undefined, maxDecimals = 2): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  const rounded = Number.isInteger(value)
    ? String(value)
    : Number(value.toFixed(maxDecimals)).toString();
  return toPersianDigits(rounded);
}
