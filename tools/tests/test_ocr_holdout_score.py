"""Tests for tools/ocr_holdout_score.py. FAKE strings, plus the committed held-out files."""

from __future__ import annotations

import pytest

from tools.ocr_holdout_score import (
    HOLDOUT_DIR,
    score_folder,
    score_numbers,
    to_markdown,
)


def test_perfect_ocr() -> None:
    result = score_numbers("p", "ara", "1\n2", "a 1 b 2")
    assert result.recall == 1 and result.digit_cer == 0 and result.missing == []


def test_lost_leading_digit() -> None:
    result = score_numbers("p", "ara", "31\n20", "1 20")
    assert result.n_found == 1 and result.missing == ["31"] and result.digit_cer == 0.25


def test_repeated_number_counts_each_time() -> None:
    assert score_numbers("p", "ara", "5\n5", "5").recall == 0.5


def test_arabic_digits_equal_western() -> None:
    assert score_numbers("p", "ara", "12", "١٢").recall == 1


def test_slash_number_stays_one_token() -> None:
    assert score_numbers("p", "ara", "1/307", "1/307").recall == 1
    assert score_numbers("p", "ara", "307\n1", "1/307").recall == 0


def test_unresolved_question_mark_refused() -> None:
    with pytest.raises(ValueError):
        score_numbers("p", "ara", "7?", "70")


def test_committed_holdout_pages_are_scored() -> None:
    results = score_folder(HOLDOUT_DIR)
    assert {(r.page, r.lang) for r in results} == {
        ("A1990001_p004", "ara"),
        ("A1990001_p004", "ara_best"),
        ("A1990057_p005", "ara"),
        ("A1990057_p005", "ara_best"),
    }
    assert all(r.n_found + len(r.missing) == r.n_numbers for r in results)
    assert to_markdown(results).count("\n") == len(results) + 1
