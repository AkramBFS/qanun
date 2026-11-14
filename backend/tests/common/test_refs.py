"""Tests for canonical article reference helpers (Feature X2)."""

import pytest

from app.common.refs import (
    REF_KEY_RE,
    SUFFIX_RANK,
    article_sort_key,
    format_article_ref,
    split_article_ref,
)


@pytest.mark.parametrize("number", ["33", "33 bis", "73-1"])
def test_round_trip_article_ref(number: str) -> None:
    """Formatting and splitting round-trips cleanly for standard, suffix, and sub numbers."""
    ref = format_article_ref("fake-law-90", number)
    assert ref == f"fake-law-90#{number}"
    assert split_article_ref(ref) == ("fake-law-90", number)


def test_ref_key_regex_and_suffix_rank() -> None:
    """Module constants match the documented pattern and suffix ordering."""
    assert REF_KEY_RE.fullmatch("fake-law-90") is not None
    assert SUFFIX_RANK["bis"] == 1
    assert SUFFIX_RANK["decies"] == 9
    assert len(SUFFIX_RANK) == 9


@pytest.mark.parametrize(
    "bad_ref",
    [
        "nohash",
        "#33",
        "Fake-law#33",
        "fake_law#33",
        "-leading-hyphen#33",
        "fake-law#",
        "fake-law# 5",
        "fake-law#5 ",
        "fake#law#5",
    ],
)
def test_split_article_ref_rejects_invalid(bad_ref: str) -> None:
    """Invalid refs raise ValueError."""
    with pytest.raises(ValueError):
        split_article_ref(bad_ref)


@pytest.mark.parametrize(
    ("ref_key", "number"),
    [
        ("", "1"),
        ("Fake", "1"),
        ("bad_key", "1"),
        ("fake-law", ""),
        ("fake-law", " 5"),
        ("fake-law", "5 "),
        ("fake-law", "5#1"),
    ],
)
def test_format_article_ref_rejects_invalid(ref_key: str, number: str) -> None:
    """Invalid ref_key or number raises ValueError in format_article_ref."""
    with pytest.raises(ValueError):
        format_article_ref(ref_key, number)


def test_article_sort_key_ordering() -> None:
    """Numbers sort cleanly by base, sub-number, and suffix rank."""
    unsorted = ["12 bis", "12", "73-2", "73-1", "9", "12 ter"]
    assert sorted(unsorted, key=article_sort_key) == [
        "9",
        "12",
        "12 bis",
        "12 ter",
        "73-1",
        "73-2",
    ]


@pytest.mark.parametrize(
    "bad_number",
    ["", "abc", "33 bis ter", "73-1 bis", "33  bis", " 33", "33 ", "33 unknown"],
)
def test_article_sort_key_rejects_invalid(bad_number: str) -> None:
    """Malformed article numbers raise ValueError."""
    with pytest.raises(ValueError):
        article_sort_key(bad_number)
