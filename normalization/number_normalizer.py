# * ==============================================================================
# *                         Number Normalizer
# * ==============================================================================

import re

from normalization.text_normalizer import normalize_text

_PERSIAN_DIGITS = "۰۱۲۳۴۵۶۷۸۹"
_ARABIC_DIGITS = "٠١٢٣٤٥٦٧٨٩"
_ASCII_DIGITS = "0123456789"

_DIGIT_TRANSLATION_TABLE = str.maketrans(
    _PERSIAN_DIGITS + _ARABIC_DIGITS + "٫",
    _ASCII_DIGITS + _ASCII_DIGITS + ".",
)

_NUMBER_WITH_UNIT_RE = re.compile(
    r"^\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+))\s*(.*?)\s*$"
)

_UNIT_ALIASES = {
    "m": "m",
    "meter": "m",
    "meters": "m",
    "متر": "m",
    "cm": "cm",
    "سانتی متر": "cm",
    "سانتیمتر": "cm",
    "mm": "mm",
    "میلی متر": "mm",
    "میلیمتر": "mm",
    "km": "km",
    "کیلومتر": "km",
    "g": "g",
    "gr": "g",
    "گرم": "g",
    "kg": "kg",
    "کیلوگرم": "kg",
    "کیلو": "kg",
    "s": "s",
    "sec": "s",
    "ثانیه": "s",
    "min": "min",
    "دقیقه": "min",
    "h": "h",
    "hr": "h",
    "ساعت": "h",
    "m/s": "m/s",
    "m s": "m/s",
    "متر بر ثانیه": "m/s",
    "m/s2": "m/s2",
    "m/s^2": "m/s2",
    "n": "n",
    "نیوتن": "n",
    "j": "j",
    "ژول": "j",
    "c": "c",
    "درجه": "deg",
    "deg": "deg",
    "درصد": "%",
    "%": "%",
}


def normalize_numeric_string(raw_value: str) -> str:
    """Convert Persian/Arabic digits and decimal separator to ASCII."""
    return raw_value.translate(_DIGIT_TRANSLATION_TABLE)


def normalize_unit(raw_unit: str | None) -> str | None:
    """Normalize common Persian and English physical units for comparison."""
    if raw_unit is None:
        return None
    stripped = raw_unit.strip()
    if not stripped:
        return None
    cleaned = (
        normalize_text(stripped)
        .replace("\u200c", " ")
        .translate(_DIGIT_TRANSLATION_TABLE)
        .lower()
    )
    cleaned = " ".join(cleaned.split())
    return _UNIT_ALIASES.get(cleaned, cleaned)


def parse_number(raw_value: str) -> float:
    """Parse a numeric string (Persian/Arabic/ASCII digits) into a float."""
    normalized = normalize_numeric_string(raw_value).strip().replace(",", "")
    try:
        return float(normalized)
    except ValueError as error:
        raise ValueError(f"'{raw_value}' is not a valid number") from error


def parse_number_and_unit(raw_value: str) -> tuple[float, str | None]:
    """Parse a numeric string with an optional trailing unit (e.g. '9.81 m/s2')."""
    normalized = normalize_numeric_string(raw_value).strip()
    match = _NUMBER_WITH_UNIT_RE.match(normalized.replace(",", ""))
    if not match:
        raise ValueError(f"'{raw_value}' is not a valid number")
    number_part, unit_part = match.group(1), match.group(2)
    value = float(number_part)
    unit = normalize_unit(unit_part) if unit_part else None
    return value, unit
