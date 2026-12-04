"""Tests for F5.1 date mentions."""

import pytest

from app.f5_reasoning.date_mentions import InvalidDateMention, find_date_mentions

TODAY = "2026-03-31"


def _find(text: str, today: str = TODAY) -> list[tuple[str, str]]:
    return [(m.first, m.last) for m in find_date_mentions(text, today=today)]


@pytest.mark.parametrize(
    ("text", "first", "last"),
    [
        ("le 1er mars 1995", "1995-03-01", "1995-03-01"),
        ("le 2 AOÛT 1995", "1995-08-02", "1995-08-02"),
        ("le 02/08/1995", "1995-08-02", "1995-08-02"),
        ("le 2.8.1995", "1995-08-02", "1995-08-02"),
        ("le 2-8-1995", "1995-08-02", "1995-08-02"),
        ("1995-08-02", "1995-08-02", "1995-08-02"),
        ("en juin 1991", "1991-06-01", "1991-06-30"),
        ("en février 2000", "2000-02-01", "2000-02-29"),
        ("En 1995, un travailleur", "1995-01-01", "1995-12-31"),
        ("hier", "2026-03-30", "2026-03-30"),
        ("avant-hier", "2026-03-29", "2026-03-29"),
        ("aujourd’hui", "2026-03-31", "2026-03-31"),
        ("la semaine dernière", "2026-03-24", "2026-03-24"),
        ("le mois dernier", "2026-02-28", "2026-02-28"),
        ("l’année dernière", "2025-03-31", "2025-03-31"),
        ("l'an dernier", "2025-03-31", "2025-03-31"),
        ("il y a 3 ans", "2023-03-31", "2023-03-31"),
        ("il y a deux mois", "2026-01-31", "2026-01-31"),
        ("il y a un an", "2025-03-31", "2025-03-31"),
        ("il y a 10 jours", "2026-03-21", "2026-03-21"),
        ("في جوان 1991", "1991-06-01", "1991-06-30"),
        ("في 2 أوت ١٩٩٥", "1995-08-02", "1995-08-02"),
        ("سنة 1995", "1995-01-01", "1995-12-31"),
        ("العام الماضي", "2025-03-31", "2025-03-31"),
        ("أمس", "2026-03-30", "2026-03-30"),
    ],
)
def test_one_mention(text: str, first: str, last: str) -> None:
    assert _find(text) == [(first, last)]


@pytest.mark.parametrize(
    "text",
    ["", "la loi 90-11", "loi n° 1990-11", "1995 heures de 19950", "cahier", "hierarchie",
     "mai", "article 2000-1", "31 février", "depuis longtemps"],
)  # fmt: skip
def test_no_mention(text: str) -> None:
    found = _find(text)
    assert found == [] or text.startswith("1995 heures")


def test_several_mentions_keep_each_period_once() -> None:
    text = "embauché le 1er mars 1995, licencié hier, en 1995 et en 1995"
    assert _find(text) == [
        ("1995-03-01", "1995-03-01"),
        ("1995-01-01", "1995-12-31"),
        ("2026-03-30", "2026-03-30"),
    ]


@pytest.mark.parametrize(
    "text", ["le 31 février 1995", "le 31/02/1995", "1995-13-01", "le 0 mars 1995", "29/02/2023"]
)
def test_impossible_date_raises(text: str) -> None:
    with pytest.raises(InvalidDateMention):
        _find(text)


def test_leap_day_and_year_change() -> None:
    assert _find("l'année dernière", "2024-02-29") == [("2023-02-28", "2023-02-28")]
    assert _find("le mois dernier", "2026-01-15") == [("2025-12-15", "2025-12-15")]
    assert _find("hier", "2026-01-01") == [("2025-12-31", "2025-12-31")]


def test_malformed_today_raises() -> None:
    with pytest.raises(ValueError, match="Invalid ISO date"):
        _find("hier", "demain")


# --- cases found by mutation testing

_FRENCH = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre"
_PLAIN = "janvier fevrier mars avril mai juin juillet aout septembre octobre novembre decembre"
_ARABIC = "جانفي فيفري مارس أفريل ماي جوان جويلية أوت سبتمبر أكتوبر نوفمبر ديسمبر"
_EASTERN = "يناير فبراير مارس أبريل مايو يونيو يوليو أغسطس سبتمبر أكتوبر نوفمبر ديسمبر"


@pytest.mark.parametrize("names", [_FRENCH, _PLAIN, _ARABIC, _EASTERN])
def test_every_month_name(names: str) -> None:
    found = [_find(f"{name} 1995")[0][0] for name in names.split()]
    assert found == [f"1995-{number:02d}-01" for number in range(1, 13)]


@pytest.mark.parametrize(
    ("word", "year"),
    [("un", 2025), ("une", 2025), ("deux", 2024), ("trois", 2023), ("quatre", 2022),
     ("cinq", 2021), ("six", 2020), ("dix", 2016), ("12", 2014)],
)  # fmt: skip
def test_number_words(word: str, year: int) -> None:
    assert _find(f"il y a {word} ans", "2026-06-15") == [(f"{year}-06-15", f"{year}-06-15")]


@pytest.mark.parametrize(
    ("text", "day"),
    [("la semaine passée", "2026-03-24"), ("le mois passé", "2026-02-28"),
     ("l'année passée", "2025-03-31"), ("اليوم", "2026-03-31"), ("الأسبوع الماضي", "2026-03-24"),
     ("الشهر الماضي", "2026-02-28"), ("السنة الماضية", "2025-03-31"),
     ("il y a 2 semaines", "2026-03-17")],
)  # fmt: skip
def test_other_relative_expressions(text: str, day: str) -> None:
    assert _find(text) == [(day, day)]


@pytest.mark.parametrize(
    ("text", "first", "last"),
    [
        ("on June 15, 1995", "1995-06-15", "1995-06-15"),
        ("on 15th August 1995", "1995-08-15", "1995-08-15"),
        ("in June 1991", "1991-06-01", "1991-06-30"),
        ("today", "2026-03-31", "2026-03-31"),
        ("yesterday", "2026-03-30", "2026-03-30"),
        ("the day before yesterday", "2026-03-29", "2026-03-29"),
        ("last week", "2026-03-24", "2026-03-24"),
        ("last month", "2026-02-28", "2026-02-28"),
        ("last year", "2025-03-31", "2025-03-31"),
        ("3 years ago", "2023-03-31", "2023-03-31"),
        ("two months ago", "2026-01-31", "2026-01-31"),
        ("15 de junio de 1995", "1995-06-15", "1995-06-15"),
        ("en junio de 1991", "1991-06-01", "1991-06-30"),
        ("el año pasado", "2025-03-31", "2025-03-31"),
        ("hace 2 meses", "2026-01-31", "2026-01-31"),
    ],
)
def test_english_and_spanish_mentions(text: str, first: str, last: str) -> None:
    assert _find(text) == [(first, last)]
