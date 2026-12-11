# * ==============================================================================
# *                          Text Normalizer
# * ==============================================================================

from difflib import SequenceMatcher
import re

_ARABIC_TO_PERSIAN_CHARS = {
    "ي": "ی",
    "ى": "ی",
    "ك": "ک",
    "ة": "ه",
    "ۀ": "ه",
    "هٔ": "ه",
    "ؤ": "و",
    "إ": "ا",
    "أ": "ا",
    "آ": "ا",
}

_PERSIAN_ARABIC_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_DIACRITICS_AND_TATWEEL_RE = re.compile(r"[\u064b-\u065f\u0670\u0640]")
_PUNCTUATION_RE = re.compile(r"[.,،؛:!؟?\-_/\\()\[\]{}«»\"'`~]+")


def normalize_text(raw_text: str) -> str:
    """Standardize whitespace and Arabic/Persian character variants for storage/display."""
    normalized = raw_text.strip()
    normalized = _DIACRITICS_AND_TATWEEL_RE.sub("", normalized)
    for src, dst in _ARABIC_TO_PERSIAN_CHARS.items():
        if src == "آ":
            continue  # Preserve alef-madda in stored display text
        normalized = normalized.replace(src, dst)
    return " ".join(normalized.split())


def normalize_for_comparison(raw_text: str) -> str:
    """Aggressive normalization for deterministic answer matching and similarity scoring."""
    normalized = normalize_text(raw_text)
    normalized = normalized.replace("آ", "ا")
    normalized = normalized.replace("\u200c", " ")  # ZWNJ -> space
    normalized = normalized.translate(_PERSIAN_ARABIC_DIGITS)
    normalized = _PUNCTUATION_RE.sub(" ", normalized)
    return " ".join(normalized.lower().split())


def text_similarity(text_a: str, text_b: str) -> float:
    """Return a [0.0, 1.0] similarity score combining sequence ratio and token Jaccard."""
    norm_a = normalize_for_comparison(text_a)
    norm_b = normalize_for_comparison(text_b)
    if not norm_a or not norm_b:
        return 0.0
    if norm_a == norm_b:
        return 1.0

    seq_ratio = SequenceMatcher(None, norm_a, norm_b).ratio()
    tokens_a = set(norm_a.split())
    tokens_b = set(norm_b.split())
    union = tokens_a | tokens_b
    jaccard = len(tokens_a & tokens_b) / len(union) if union else 0.0
    return round(0.6 * seq_ratio + 0.4 * jaccard, 4)
