"""Dates written in a user question, computed by code and never by the model (Feature F5.1)."""

import calendar
import datetime
import re
import unicodedata
from dataclasses import dataclass

from app.common.temporal import parse_iso_date

_MONTHS = {
    "janvier": 1, "février": 2, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6,
    "juillet": 7, "août": 8, "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11,
    "décembre": 12, "decembre": 12,
    "جانفي": 1, "يناير": 1, "فيفري": 2, "فبراير": 2, "مارس": 3, "افريل": 4, "ابريل": 4,
    "ماي": 5, "مايو": 5, "جوان": 6, "يونيو": 6, "جويلية": 7, "يوليو": 7, "اوت": 8,
    "اغسطس": 8, "سبتمبر": 9, "اكتوبر": 10, "نوفمبر": 11, "ديسمبر": 12,
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6,
    "julio": 7, "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10,
    "noviembre": 11, "diciembre": 12,
}  # fmt: skip
_NAMES = "|".join(sorted(_MONTHS, key=len, reverse=True))
_YEAR = r"(1[89]\d\d|20\d\d)"
_ISO_RE = re.compile(rf"(?<!\d){_YEAR}-(\d{{1,2}})-(\d{{1,2}})(?!\d)")
_NUMERIC_RE = re.compile(rf"(?<!\d)(\d{{1,2}})[/.-](\d{{1,2}})[/.-]{_YEAR}(?!\d)")
_NAMED_RE = re.compile(
    rf"(?<!\d)(\d{{1,2}})\s*(?:er|st|nd|rd|th)?\s+(?:de\s+)?({_NAMES})\s+(?:de\s+)?{_YEAR}(?!\d)"
)
_US_NAMED_RE = re.compile(rf"(?<!\w)({_NAMES})\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+{_YEAR}(?!\d)")
_MONTH_RE = re.compile(rf"(?<!\w)({_NAMES})\s+(?:de\s+)?{_YEAR}(?!\d)")
_YEAR_RE = re.compile(rf"(?<![\d\-/n°.]){_YEAR}(?![\d\-/])")
_AGO_RE = re.compile(
    r"il y a (\d{1,2}|un|une|deux|trois|quatre|cinq|six|dix) (an|mois|semaine|jour)"
)
_EN_AGO_RE = re.compile(
    r"\b(\d{1,2}|one|two|three|four|five|six|ten)\s+(year|month|week|day)s?\s+ago\b"
)
_ES_AGO_RE = re.compile(
    r"\bhace\s+(\d{1,2}|un|una|dos|tres|cuatro|cinco|seis|diez)\s+"
    r"(año|ano|mes|semana|día|dia)(?:e?s)?\b"
)
_WORDS = {
    "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "dix": 10,
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "ten": 10,
    "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "diez": 10,
}  # fmt: skip
_UNIT_MAP = {
    "an": "an", "mois": "mois", "semaine": "semaine", "jour": "jour",
    "year": "an", "month": "mois", "week": "semaine", "day": "jour",
    "año": "an", "ano": "an", "mes": "mois", "semana": "semaine", "día": "jour", "dia": "jour",
}  # fmt: skip
# Expression -> (unit, quantity) before today (longer phrases first).
_RELATIVE = {
    "aujourd'hui": ("jour", 0), "avant-hier": ("jour", 2), "hier": ("jour", 1),
    "la semaine dernière": ("semaine", 1), "la semaine passée": ("semaine", 1),
    "le mois dernier": ("mois", 1), "le mois passé": ("mois", 1),
    "l'année dernière": ("an", 1), "l'an dernier": ("an", 1), "l'année passée": ("an", 1),
    "اليوم": ("jour", 0), "امس": ("jour", 1), "الاسبوع الماضي": ("semaine", 1),
    "الشهر الماضي": ("mois", 1), "العام الماضي": ("an", 1), "السنة الماضية": ("an", 1),
    "the day before yesterday": ("jour", 2), "yesterday": ("jour", 1), "today": ("jour", 0),
    "last week": ("semaine", 1), "last month": ("mois", 1), "last year": ("an", 1),
    "anteayer": ("jour", 2), "ayer": ("jour", 1), "hoy": ("jour", 0),
    "la semana pasada": ("semaine", 1), "el mes pasado": ("mois", 1),
    "el año pasado": ("an", 1), "el ano pasado": ("an", 1),
}  # fmt: skip


# @feature F5.1  DateMention - a period named in a question
# @tests   backend/tests/f5_reasoning/test_date_mentions.py
# @demo    make demo F=F5.1
@dataclass(frozen=True)
class DateMention:
    """A day, month or year named in a question, as an inclusive period.

    Inputs: first and last ISO dates. Outputs: DateMention instance.
    Example: "en 1995" -> DateMention("1995-01-01", "1995-12-31")
    """

    first: str
    last: str


# @feature F5.1  InvalidDateMention - the question contains an impossible date
# @tests   backend/tests/f5_reasoning/test_date_mentions.py
# @demo    make demo F=F5.1
class InvalidDateMention(ValueError):
    """Raised when a question contains a date that does not exist, such as 31/02/1995.

    Inputs: message. Outputs: exception. Example: raise InvalidDateMention("31/02/1995")
    """

    def __init__(self, message: str) -> None:
        """Store the message."""
        super().__init__(message)


def _fold(text: str) -> str:
    """Lowercase, use Western digits, straight apostrophes and bare Arabic alefs.

    Inputs: text. Outputs: folded text. Example: _fold("L’An ١٩٩٥") -> "l'an 1995"
    """
    text = unicodedata.normalize("NFC", text).lower()
    text = re.sub("[’‘ʼ]", "'", text)
    text = re.sub("[ً-ْـ]", "", re.sub("[أإآ]", "ا", text))
    text = "".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in text)
    return re.sub(r"\s+", " ", text)


def _day(year: int, month: int, day: int) -> DateMention:
    """Build a one-day period. Example: _day(1995, 3, 2).first -> "1995-03-02"."""
    try:
        date = datetime.date(year, month, day).isoformat()
    except ValueError as exc:
        raise InvalidDateMention(f"{day}/{month}/{year}") from exc
    return DateMention(date, date)


def _month(year: int, month: int) -> DateMention:
    """Build a one-month period. Example: _month(1995, 2).last -> "1995-02-28"."""
    last = calendar.monthrange(year, month)[1]
    return DateMention(f"{year}-{month:02d}-01", f"{year}-{month:02d}-{last:02d}")


def _before(today: datetime.date, unit: str, quantity: int) -> DateMention:
    """Go back from today, staying inside the month when the day does not exist.

    Inputs: today, unit, quantity. Outputs: one-day period.
    Example: one month before 31 March 2023 -> 28 February 2023
    """
    if unit in ("jour", "semaine"):
        days = quantity * (7 if unit == "semaine" else 1)
        date = today - datetime.timedelta(days=days)
        return _day(date.year, date.month, date.day)
    months = today.year * 12 + today.month - 1 - quantity * (12 if unit == "an" else 1)
    year, month = divmod(months, 12)
    last = calendar.monthrange(year, month + 1)[1]
    return _day(year, month + 1, min(today.day, last))


# @feature F5.1  find_date_mentions - lists the periods named in a question
# @tests   backend/tests/f5_reasoning/test_date_mentions.py
# @demo    make demo F=F5.1
def find_date_mentions(question: str, *, today: str) -> list[DateMention]:
    """List every day, month or year named in a user question (FR, AR, EN, ES).

    Raises InvalidDateMention for an impossible date, ValueError for a malformed today.
    Inputs: question, ISO date of today. Outputs: periods, most precise forms first.
    Example: find_date_mentions("En juin 1991 ?", today="2026-01-01")[0].first -> "1991-06-01"
    """
    now = parse_iso_date(today)
    text = _fold(question)
    found: list[DateMention] = []
    for pattern, order in ((_ISO_RE, (1, 2, 3)), (_NUMERIC_RE, (3, 2, 1))):
        for match in pattern.finditer(text):
            year, month, day = (int(match[index]) for index in order)
            found.append(_day(year, month, day))
        text = pattern.sub(" ; ", text)
    for match in _NAMED_RE.finditer(text):
        found.append(_day(int(match[3]), _MONTHS[match[2]], int(match[1])))
    text = _NAMED_RE.sub(" ; ", text)
    for match in _US_NAMED_RE.finditer(text):
        found.append(_day(int(match[3]), _MONTHS[match[1]], int(match[2])))
    text = _US_NAMED_RE.sub(" ; ", text)
    found += [_month(int(m[2]), _MONTHS[m[1]]) for m in _MONTH_RE.finditer(text)]
    text = _MONTH_RE.sub(" ; ", text)
    found += [DateMention(f"{m[1]}-01-01", f"{m[1]}-12-31") for m in _YEAR_RE.finditer(text)]
    for ago_re in (_AGO_RE, _EN_AGO_RE, _ES_AGO_RE):
        for match in ago_re.finditer(text):
            quantity = _WORDS.get(match[1]) or int(match[1])
            found.append(_before(now, _UNIT_MAP[match[2]], quantity))
    for expression, (unit, quantity) in _RELATIVE.items():
        if re.search(rf"(?<![\w-]){re.escape(expression)}(?!\w)", text):
            found.append(_before(now, unit, quantity))
            text = text.replace(expression, " ")
    return list(dict.fromkeys(found))
