# * ==============================================================================
# *                     Tests: Text & Number Normalizers
# * ==============================================================================

import pytest

from normalization.number_normalizer import (
    normalize_numeric_string,
    normalize_unit,
    parse_number,
    parse_number_and_unit,
)
from normalization.text_normalizer import (
    normalize_for_comparison,
    normalize_text,
    text_similarity,
)


def test_normalize_text_unifies_arabic_and_persian_variants():
    assert normalize_text("  كتاب   عربي  ") == "کتاب عربی"
    assert normalize_text("مدرسة\u0640") == "مدرسه"


def test_normalize_for_comparison_strips_punctuation_zwnj_and_digits():
    assert normalize_for_comparison("می‌خواهم، ۱۲!") == "می خواهم 12"


def test_text_similarity_scores_equivalent_and_different_texts():
    assert text_similarity("می‌خواهم!", "می خواهم") == 1.0
    assert text_similarity("فتوسنتز در گیاهان", "گیاهان فتوسنتز") > 0.5
    assert text_similarity("تهران", "اصفهان") < 0.5


def test_parse_number_handles_persian_and_arabic_digits():
    assert normalize_numeric_string("۹٫۸۱") == "9.81"
    assert parse_number("۹.۸۱") == pytest.approx(9.81)
    assert parse_number("٩٫٥") == pytest.approx(9.5)
    with pytest.raises(ValueError):
        parse_number("نامعتبر")


def test_parse_number_and_unit_extracts_and_normalizes_units():
    val, unit = parse_number_and_unit("۱۰ سانتی‌متر")
    assert val == pytest.approx(10.0)
    assert unit == "cm"

    val2, unit2 = parse_number_and_unit("9.81 m/s2")
    assert val2 == pytest.approx(9.81)
    assert unit2 == "m/s2"
    assert normalize_unit("کیلوگرم") == "kg"
