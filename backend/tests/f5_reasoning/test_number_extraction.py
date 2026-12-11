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
        ("centre, unique, sixte, milieu", []),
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


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("deux millions", ["2000000"]),
        ("un million", ["1000000"]),
        ("2 millions", ["2000000"]),
        ("2,5 millions", ["2500000"]),
        ("3 mille", ["3000"]),
        ("deux millions trois cent mille quatre", ["2300004"]),
        ("trois milliards", ["3000000000"]),
        ("un millier", ["1000"]),
        ("مليون", ["1000000"]),
        ("3 ملايين", ["3000000"]),
        ("مليونان", ["2000000"]),
        ("خمسة ملايين", ["5000000"]),
        ("مليون وخمسة آلاف", ["1005000"]),
        ("ألف وثلاث مئة", ["1300"]),
        ("مائة ألف", ["100000"]),
        ("خمسة و عشرون", ["25"]),
        ("ثلاثة و أربعة", ["3", "4"]),
        ("un à trois mois", ["1", "3"]),
        ("un à 3 mois", ["1", "3"]),
        ("un ou deux mois", ["1", "2"]),
        ("une ou plusieurs règles", []),
        ("le deuxième mois", ["2"]),
        ("une deuxième fois", ["2"]),
        ("la seconde fois", ["2"]),
        ("le vingt et unième jour", ["21"]),
        ("le vingt-cinquième jour", ["25"]),
        ("la neuvième année", ["9"]),
        ("le premier mois", ["1"]),
        ("en premier lieu", []),
        ("article premier", ["1"]),
        ("الشهر الثالث", ["3"]),
        ("السنة الثانية عشرة", ["12"]),
        ("الشهر الأول", ["1"]),
        ("السنة الأولى", ["1"]),
        ("في المقام الأول", []),
        ("une quinzaine de jours", ["15"]),
        ("deux dizaines", ["2", "10"]),
        ("un tiers", ["word:tiers"]),
        ("les trois quarts", ["3", "word:quart"]),
        ("la moitié", ["word:moitié"]),
        ("le double", ["word:double"]),
        ("ثلث الأجر", ["word:tiers"]),
        ("الربع", ["word:quart"]),
        ("نصف الأجر", ["word:moitié"]),
        ("ضعف الأجر", ["word:double"]),
        ("1/3 du salaire", ["1/3"]),
        ("½ mois", ["1/2"]),
        ("1½ mois", ["1", "1/2"]),
        ("XV jours", ["15"]),
        ("le titre II, chapitre V", ["2", "5"]),
        ("Titre V", ["5"]),
        ("au XIVe jour", ["14"]),
        ("Ⅳ et Ⅴ", ["4", "5"]),
        ("四", ["4"]),
        ("مائة وثلاثة عشر", ["113"]),
        ("ألف ومائة وأحد عشر", ["1111"]),
        ("CDI et CDD, MIXTE, IIII", []),
        ("01/02/90", ["01/02/90"]),
        ("①", ["1"]),
        ("15²", ["15", "2"]),
        ("qua\u200btre", ["4"]),
    ],
)
def test_forms_missed_by_the_first_version(text: str, expected: list[str]) -> None:
    assert sorted(extract_numbers(text)) == sorted(expected)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("fifteen days", ["15"]),
        ("thirty-two days", ["32"]),
        ("two hundred and fifty dinars", ["250"]),
        ("six hundred days", ["600"]),
        ("two million dinars", ["2000000"]),
        ("two days and a half", ["2.5"]),
        ("a half-day leave", ["0.5"]),
        ("half the salary", ["word:moitié"]),
        ("one third of wages", ["word:tiers"]),
        ("a quarter of the wage", ["word:quart"]),
        ("first month", ["1"]),
        ("fifth day", ["5"]),
        ("no one is exempt", []),
        ("once a year", []),
        ("June 15, 1995", ["date:1995-06-15"]),
        ("15th August 1995", ["date:1995-08-15"]),
        ("June 1995", ["date:1995-06"]),
        ("quince días", ["15"]),
        ("treinta días", ["30"]),
        ("treinta y un días", ["31"]),
        ("doscientos cincuenta dinares", ["250"]),
        ("un millón de dinares", ["1000000"]),
        ("dos días y medio", ["2.5"]),
        ("la mitad del salario", ["word:moitié"]),
        ("un tercio del salario", ["word:tiers"]),
        ("un cuarto del salario", ["word:quart"]),
        ("el doble", ["word:double"]),
        ("once días", ["11"]),
        ("un trabajador", []),
        ("15 de junio de 1995", ["date:1995-06-15"]),
        ("junio de 1995", ["date:1995-06"]),
    ],
)
def test_english_and_spanish_numbers_and_dates(text: str, expected: list[str]) -> None:
    assert sorted(extract_numbers(text)) == sorted(expected)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Workers aged 16 may work", ["16"]),
        ("Workers under 16 may not work", ["16"]),
        ("Article 15 may apply", ["15"]),
        ("15 May", ["date:05-15"]),
        ("15 may", ["date:05-15"]),
        ("15th may work", ["date:05-15"]),
        ("before 15 may workers rest", ["date:05-15"]),
        ("on the 15 may holiday", ["date:05-15"]),
        ("between 10 and 15 may", ["10", "date:05-15"]),
        ("15 May is a holiday", ["date:05-15"]),
        ("15 may, workers rest", ["date:05-15"]),
        ("15 may 1995 applies", ["date:1995-05-15"]),
        ("the rule starts 15 may every year", ["date:05-15"]),
        ("10/15 may work", ["10", "date:05-15"]),
        ("15 June applies", ["date:06-15"]),
        ("le 15 mai prochain", ["date:05-15"]),
        ("May 15 applies", ["date:05-15"]),
        ("at least one parent", ["1"]),
        ("at least one month", ["1"]),
        ("at least one calendar month", ["1"]),
        ("at least one third", ["word:tiers"]),
        ("at least one hundred days", ["100"]),
        ("one may resign", []),
        ("one token", ["1"]),
    ],
)
def test_english_may_and_one(text: str, expected: list[str]) -> None:
    assert sorted(extract_numbers(text)) == sorted(expected)


@pytest.mark.parametrize(
    ("claim", "source"),
    [
        # leave_refusal_diagnosis.md: loi 90-11 Art. 52 says "au douzième".
        (
            "equals one twelfth of the total remuneration",
            "est égale au douzième de la rémunération",
        ),
        ("one-twelfth of the wage", "le douzième du salaire"),
        ("one third of wages", "un tiers des salaires"),
        ("one quarter of the wage", "le quart du salaire"),
        ("one half of the salary", "la moitié du salaire"),
    ],
)
def test_english_fraction_numerator_one_is_not_a_number(claim: str, source: str) -> None:
    assert sorted(extract_numbers(claim)) == sorted(extract_numbers(source))


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("one month and one third", ["1", "word:tiers"]),
        ("one, twelfth", ["1", "12"]),
        ("two thirds of wages", ["2", "word:tiers"]),
    ],
)
def test_only_the_numerator_one_is_dropped(text: str, expected: list[str]) -> None:
    assert sorted(extract_numbers(text)) == sorted(expected)


@pytest.mark.parametrize("word", ["on", "by", "the", "from", "since", "until", "before", "after"])
def test_may_after_a_date_word_stays_a_month(word: str) -> None:
    assert extract_numbers(f"{word} 15 may work") == ["date:05-15"]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("est égale au douzième de la rémunération", ["1/12"]),
        ("un douzième du salaire", ["1/12"]),
        ("equals one twelfth of total remuneration", ["1/12"]),
        ("one-twelfth of total pay", ["1/12"]),
        ("one half of the break", ["word:moitié"]),
        ("1/2 of the break", ["1/2"]),
    ],
)
def test_cross_lingual_unit_fractions(text: str, expected: list[str]) -> None:
    assert extract_numbers(text) == expected
