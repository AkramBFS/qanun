"""Tests for F5.3 number and date extraction. All sentences are invented."""

import pytest

from app.f5_reasoning.number_extraction import extract_numbers

_UNITS = ["", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf", "dix"]
_UNITS += ["onze", "douze", "treize", "quatorze", "quinze", "seize", "dix-sept", "dix-huit"]
_UNITS += ["dix-neuf"]
_TENS = {2: "vingt", 3: "trente", 4: "quarante", 5: "cinquante", 6: "soixante", 7: "soixante"}


def _below_hundred(value: int) -> str:
    """Spell an integer from 0 to 99 in French."""
    if value < 20:
        return _UNITS[value]
    if value >= 80:
        return "quatre-vingts" if value == 80 else f"quatre-vingt-{_UNITS[value - 80]}"
    ten = value // 10
    rest = value - 60 if ten == 7 else value % 10
    if rest == 0:
        return _TENS[ten]
    link = " et " if rest in (1, 11) else "-"
    return f"{_TENS[ten]}{link}{_UNITS[rest]}"


def _spell(value: int) -> str:
    """Spell an integer from 1 to 9999 in French."""
    parts = []
    if value >= 1000:
        parts.append("mille" if value < 2000 else f"{_UNITS[value // 1000]} mille")
    hundreds = value % 1000 // 100
    if hundreds:
        parts.append("cent" if hundreds == 1 else f"{_UNITS[hundreds]} cents")
    if value % 100:
        parts.append(_below_hundred(value % 100))
    return " ".join(parts)


@pytest.mark.parametrize("hyphens", [False, True])
def test_every_french_number_up_to_9999(hyphens: bool) -> None:
    for value in range(1, 10000):
        words = _spell(value)
        words = words.replace(" ", "-") if hyphens else words
        assert extract_numbers(f"soit {words} jours") == [str(value)], words


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("quinze (15) jours", ["15", "15"]),
        ("2,5 jours", ["2.5"]),
        ("2.5 jours", ["2.5"]),
        ("2,50 jours", ["2.5"]),
        ("1 000 dinars, 1.000 dinars et 1000", ["1000", "1000", "1000"]),
        ("12 500,75 dinars", ["12500.75"]),
        ("20% et 50 %", ["20", "50"]),
        ("le 2ème mois", ["2"]),
        ("articles 73-1 et 90-11", ["73-1", "90-11"]),
        ("articles 73‑1", ["73-1"]),
        ("deux jours et demi", ["2.5"]),
        ("2 jours et demi", ["2.5"]),
        ("deux et demi", ["2.5"]),
        ("une demi-journée", ["0.5"]),
        ("trois ou quatre mois", ["3", "4"]),
        ("trois quatre", ["3", "4"]),
        ("Trente Jours", ["30"]),
        ("un mois", ["1"]),
        ("une seule journée", ["1"]),
        ("un employeur et une règle", []),
        ("aucun nombre", []),
        ("", []),
        ("dixième, centre, unique, sixte, milieu", []),
        ("٣ و ١٥ و ٢٫٥", ["3", "15", "2.5"]),
        ("۱۲", ["12"]),
        ("15 jours", ["15"]),
    ],
)
def test_numbers(text: str, expected: list[str]) -> None:
    assert sorted(extract_numbers(text)) == sorted(expected)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("le 11 janvier 1997", "date:1997-01-11"),
        ("le 1er août 1990", "date:1990-08-01"),
        ("le 11/01/1997", "date:1997-01-11"),
        ("le 11.01.1997", "date:1997-01-11"),
        ("le 1997-01-11", "date:1997-01-11"),
        ("le 1997-1-11", "date:1997-01-11"),
        ("au 30 juin", "date:06-30"),
        ("en juin 1990", "date:1990-06"),
        ("في 11 جانفي 1997", "date:1997-01-11"),
        ("في ١١ يناير ١٩٩٧", "date:1997-01-11"),
        ("في 21 أفريل 1990", "date:1990-04-21"),
    ],
)
def test_dates(text: str, expected: str) -> None:
    assert extract_numbers(text) == [expected]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("ثلاثة أشهر", ["3"]),
        ("لثلاثة أشهر", ["3"]),
        ("عشرة أيام", ["10"]),
        ("أحد عشر يوما", ["11"]),
        ("اثنا عشر شهرا", ["12"]),
        ("خمسة عشر يوما", ["15"]),
        ("خَمْسَةَ عَشَرَ يومًا", ["15"]),
        ("خمسة وعشرون عاملا", ["25"]),
        ("أربع وأربعين ساعة", ["44"]),
        ("ثلاثون يوما", ["30"]),
        ("مائة عامل", ["100"]),
        ("مائة وخمسون عاملا", ["150"]),
        ("ثلاثمائة", ["300"]),
        ("ثلاث مئة وخمسة وعشرون", ["325"]),
        ("ألف", ["1000"]),
        ("ألفان", ["2000"]),
        ("ثلاثة آلاف", ["3000"]),
        ("شهرين", ["2"]),
        ("يومان ونصف", ["2.5"]),
        ("شهر واحد", ["1"]),
        ("ثلاثة أو أربعة", ["3", "4"]),
        ("لا يجوز لأي أحد", []),
        ("العامل والمستخدم", []),
    ],
)
def test_arabic_words(text: str, expected: list[str]) -> None:
    assert extract_numbers(text) == expected


def test_french_digits_and_arabic_wordings_agree() -> None:
    assert (
        extract_numbers("quinze jours") == extract_numbers("15") == extract_numbers("خمسة عشر يوما")
    )
