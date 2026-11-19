"""Tests for Arabic/French OCR normalization, edit distance, and metrics (Feature F1.3)."""

from __future__ import annotations

import random
import time

import pytest

from app.f1_collect.ocr_metrics import (
    OcrScores,
    levenshtein,
    mean_scores,
    normalize_for_eval,
    numeric_tokens,
    score_pair,
)


def test_levenshtein_strings_word_lists_and_performance() -> None:
    """Verify exact edit distance on strings, word lists, and 1500-char speed guard."""
    assert levenshtein("kitten", "sitting") == 3
    assert levenshtein("", "abc") == 3
    assert levenshtein("abc", "abc") == 0
    assert levenshtein("flaw", "lawn") == 2
    assert levenshtein(["a", "b", "c"], ["a", "x", "c", "d"]) == 2

    rng = random.Random(42)
    alphabet = "abcde01234 "
    s1 = "".join(rng.choice(alphabet) for _ in range(1500))
    s2 = "".join(rng.choice(alphabet) for _ in range(1500))
    t0 = time.perf_counter()
    dist = levenshtein(s1, s2)
    elapsed = time.perf_counter() - t0
    assert dist > 0
    assert elapsed < 5.0


def test_normalize_for_eval_and_idempotence() -> None:
    """Strip marks, tatweel, bidi/ZW controls, map Arabic/extended digits, collapse spaces."""
    # Arabic text with fatha (\u064e), sukun (\u0652), tatweel (\u0640), alef superscript (\u0670),
    # bidi RLM (\u200f), BOM (\ufeff), Arabic-Indic digits (\u0669\u0660), extended digits (\u06f1).
    raw = (
        "\ufeff  \u0627\u0644\u0645\u064e\u0627\u062f\u0652\u0629\u0640\u0670  "
        "\u200f\u0669\u0660-\u06f1\u06f1\n\t "
        "\u202a\u2066\u062c\u0632\u0627\u0626\u0631\u2069\u202c  "
    )
    norm = normalize_for_eval(raw)
    assert norm == "\u0627\u0644\u0645\u0627\u062f\u0629 90-11 \u062c\u0632\u0627\u0626\u0631"
    assert normalize_for_eval(norm) == norm


def test_numeric_tokens_mixed_arabic_indic_and_western() -> None:
    """Verify compound numbers and mixed Arabic-Indic + Western digits extraction."""
    # "رقم ٩٠-١١ المؤرخ في 21 أبريل 1990" written using \u escapes
    sample = (
        "\u0631\u0642\u0645 \u0669\u0660-\u0661\u0661 "
        "\u0627\u0644\u0645\u0624\u0631\u062e \u0641\u064a 21 "
        "\u0623\u0628\u0631\u064a\u0644 1990 \u0648 3,5"
    )
    assert numeric_tokens(sample) == ["90-11", "21", "1990", "3,5"]


def test_score_pair_cases() -> None:
    """Verify CER, WER, number recall/precision, and digit CER on concrete examples."""
    # Exact match
    exact = score_pair(
        "\u0642\u0627\u0646\u0648\u0646 \u0669\u0660-\u0661\u0661",
        "\u0642\u0627\u0646\u0648\u0646 90-11",
    )
    assert exact == OcrScores(0.0, 0.0, 1.0, 1.0, 0.0, 11, 1)

    # Single digit substitution: '1990' -> '1996' across 8 total digits ('90111990')
    ref = "\u0631\u0642\u0645 \u0669\u0660-\u0661\u0661 \u0633\u0646\u0629 1990"
    hyp = "\u0631\u0642\u0645 90-11 \u0633\u0646\u0629 1996"
    digit_err = score_pair(ref, hyp)
    assert digit_err.number_recall == pytest.approx(0.5)
    assert digit_err.number_precision == pytest.approx(0.5)
    assert digit_err.digit_cer == pytest.approx(1 / 8)
    assert digit_err.n_ref_numbers == 2

    # Missing whole word out of 3 words
    missing_word = score_pair("alpha beta gamma", "alpha gamma")
    assert missing_word.wer == pytest.approx(1 / 3)
    assert missing_word.number_recall == 1.0
    assert missing_word.number_precision == 1.0

    # Empty hypothesis vs non-empty reference
    empty_hyp = score_pair("abcd", "")
    assert empty_hyp.cer == 1.0
    assert empty_hyp.wer == 1.0


def test_mean_scores_and_empty_error() -> None:
    """Verify unweighted arithmetic mean of rates and summation of reference counts."""
    s1 = OcrScores(0.1, 0.2, 1.0, 0.8, 0.0, 100, 4)
    s2 = OcrScores(0.3, 0.4, 0.5, 1.0, 0.2, 50, 2)
    agg = mean_scores([s1, s2])
    assert agg.cer == pytest.approx(0.2)
    assert agg.wer == pytest.approx(0.3)
    assert agg.number_recall == pytest.approx(0.75)
    assert agg.number_precision == pytest.approx(0.9)
    assert agg.digit_cer == pytest.approx(0.1)
    assert agg.n_ref_chars == 150
    assert agg.n_ref_numbers == 6

    with pytest.raises(ValueError):
        mean_scores([])
