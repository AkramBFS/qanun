"""Number and date extraction from French and Arabic prose, used by verifier check 4 (F5.3).

Two texts agree when they give the same tokens: "quinze jours", "15 jours" and the Arabic
wording all give "15". A date gives "date:YYYY-MM-DD", or "date:MM-DD" without a year.
"""

import re
import unicodedata
from decimal import Decimal

_FRENCH_VALUES = {
    "zéro": 0, "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6,
    "sept": 7, "huit": 8, "neuf": 9, "dix": 10, "onze": 11, "douze": 12, "treize": 13,
    "quatorze": 14, "quinze": 15, "seize": 16, "vingt": 20, "vingts": 20, "trente": 30,
    "quarante": 40, "cinquante": 50, "soixante": 60, "cent": 100, "cents": 100, "mille": 1000,
}  # fmt: skip
# Arabic keys are written after _fold_arabic (hamza carriers on alef become a bare alef).
_ARABIC_VALUES = {
    "واحد": 1, "واحدة": 1, "احدى": 1, "احد": 1,
    "اثنان": 2, "اثنين": 2, "اثنتان": 2, "اثنتين": 2, "اثنا": 2, "اثني": 2, "اثنتا": 2,
    "اثنتي": 2, "ثلاث": 3, "ثلاثة": 3, "اربع": 4, "اربعة": 4, "خمس": 5, "خمسة": 5,
    "ست": 6, "ستة": 6, "سبع": 7, "سبعة": 7, "ثمان": 8, "ثماني": 8, "ثمانية": 8,
    "تسع": 9, "تسعة": 9, "عشر": 10, "عشرة": 10,
    "عشرون": 20, "عشرين": 20, "ثلاثون": 30, "ثلاثين": 30, "اربعون": 40, "اربعين": 40,
    "خمسون": 50, "خمسين": 50, "ستون": 60, "ستين": 60, "سبعون": 70, "سبعين": 70,
    "ثمانون": 80, "ثمانين": 80, "تسعون": 90, "تسعين": 90,
    "مائة": 100, "مئة": 100, "مائتان": 200, "مائتين": 200, "مئتان": 200, "مئتين": 200,
    "الف": 1000, "الاف": 1000, "الفان": 2000, "الفين": 2000,
    "يومان": 2, "يومين": 2, "شهران": 2, "شهرين": 2, "سنتان": 2, "سنتين": 2, "عامان": 2,
    "عامين": 2, "اسبوعان": 2, "اسبوعين": 2, "ساعتان": 2, "ساعتين": 2,
}  # fmt: skip
_ARABIC_HUNDREDS = ("مائة", "مئة")
_MONTHS = {
    "janvier": 1, "février": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7,
    "août": 8, "septembre": 9, "octobre": 10, "novembre": 11, "décembre": 12,
    "جانفي": 1, "يناير": 1, "فيفري": 2, "فبراير": 2, "مارس": 3, "افريل": 4, "ابريل": 4,
    "ماي": 5, "مايو": 5, "جوان": 6, "يونيو": 6, "جويلية": 7, "يوليو": 7, "اوت": 8,
    "اغسطس": 8, "سبتمبر": 9, "اكتوبر": 10, "نوفمبر": 11, "ديسمبر": 12,
}  # fmt: skip

_MONTH_NAMES = "|".join(sorted(_MONTHS, key=len, reverse=True))
_FRENCH_WORDS = "|".join(sorted(_FRENCH_VALUES, key=len, reverse=True))

_ISO_DATE_RE = re.compile(r"(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)")
_SLASH_DATE_RE = re.compile(r"(?<!\d)(\d{1,2})[/.](\d{1,2})[/.](\d{4})(?!\d)")
_NAMED_DATE_RE = re.compile(rf"(?<!\d)(\d{{1,2}})(?:er)?\s+({_MONTH_NAMES})\b(?:\s+(\d{{4}})\b)?")
_MONTH_YEAR_RE = re.compile(rf"\b({_MONTH_NAMES})\s+(\d{{4}})\b")
_DIGITS_RE = re.compile(r"\d+(?:-\d+)+|\d{1,3}(?:[ .]\d{3})+(?!\d)(?:,\d+)?|\d+(?:[.,]\d+)?")
_FRENCH_RE = re.compile(
    rf"\b(?:{_FRENCH_WORDS})\b(?:(?:-|\s+)(?:et(?:-|\s+))?(?:{_FRENCH_WORDS})\b)*"
)
_ONE_UNIT_RE = re.compile(
    r"\s+(?:seule?\s+)?(?:jours?|journées?|mois|ans?|années?|semaines?|heures?|minutes?)\b"
)
_FRENCH_HALF_RE = re.compile(r"\s*\)?\s*(?:[^\W\d_]+\s+)?et\s+demie?\b")
_HALF_UNIT_RE = re.compile(r"\bdemi(?:e)?-[^\W\d_]+")
_ARABIC_WORD_RE = re.compile(r"[ء-ي]+")
_ARABIC_PREFIXES = ("", "ال", "ب", "ل", "ك", "ف", "بال", "لل", "كال", "فال")


def _fold(text: str) -> str:
    """Lowercase, use Western digits and bare Arabic alefs, and simplify separators.

    Inputs: any text. Outputs: folded text. Example: _fold("٣ Mois") -> "3 mois"
    """
    text = unicodedata.normalize("NFC", text).lower()
    text = re.sub("[ً-ْـ٬]", "", text)
    text = re.sub("[أإآ]", "ا", text).replace("٫", ",")
    text = re.sub("[‐-―−]", "-", text)
    text = "".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in text)
    return re.sub(r"\s+", " ", text)


def _canonical(value: Decimal) -> str:
    """Write a number without useless zeros. Example: _canonical(Decimal("2.50")) -> "2.5"."""
    return f"{value.normalize():f}"


def _take_dates(text: str, tokens: list[str]) -> str:
    """Append date tokens and return the text without those dates.

    Inputs: folded text, list to extend. Outputs: remaining text.
    Example: _take_dates("le 30 juin", tokens) adds "date:06-30"
    """

    def add(year: str | None, month: int, day: str | None) -> str:
        parts = [year or "", f"{month:02d}", f"{int(day):02d}" if day else ""]
        tokens.append("date:" + "-".join(part for part in parts if part))
        return " | "

    text = _ISO_DATE_RE.sub(lambda m: add(m[1], int(m[2]), m[3]), text)
    text = _SLASH_DATE_RE.sub(lambda m: add(m[3], int(m[2]), m[1]), text)
    text = _NAMED_DATE_RE.sub(lambda m: add(m[3], _MONTHS[m[2]], m[1]), text)
    return _MONTH_YEAR_RE.sub(lambda m: add(m[2], _MONTHS[m[1]], None), text)


def _half_after(text: str, end: int) -> Decimal:
    """Return 0.5 when "et demi" follows position end, else 0.

    Inputs: folded text and index. Outputs: Decimal. Example: "2 jours et demi", 1 -> 0.5
    """
    return Decimal("0.5") if _FRENCH_HALF_RE.match(text, end) else Decimal(0)


def _take_digits(text: str, tokens: list[str]) -> str:
    """Append tokens for numbers written with digits and return the text without them.

    A hyphenated number such as "73-1" is one identifier, so it never proves 73 or 1.
    Inputs: folded text, list to extend. Outputs: remaining text.
    Example: _take_digits("2,5 jours", tokens) adds "2.5"
    """
    for match in _DIGITS_RE.finditer(text):
        raw = match.group()
        if "-" in raw:
            tokens.append(raw)
            continue
        if re.fullmatch(r"\d{1,3}(?:[ .]\d{3})+(?:,\d+)?", raw):
            raw = raw.replace(" ", "").replace(".", "")
        value = Decimal(raw.replace(",", "."))
        tokens.append(_canonical(value + _half_after(text, match.end())))
    return _DIGITS_RE.sub(" | ", text)


def _french_extends(current: int, value: int) -> bool:
    """Tell whether a French number word continues the current number.

    Inputs: current value and next word value. Outputs: True when both form one number.
    Example: _french_extends(20, 4) -> True; _french_extends(3, 4) -> False
    """
    rest = current % 100
    if value == 100:
        return 0 < current < 10
    if rest == 0:
        return current > 0 and 0 < value < 100
    if rest == 10:
        return 7 <= value <= 9
    if rest in (70, 90):
        return 7 <= value <= 9
    if rest == 4 and value == 20:
        return True
    if rest in (60, 80):
        return 0 < value < 20
    return rest in (20, 30, 40, 50) and 0 < value < 10


def _french_numbers(words: list[str]) -> list[int]:
    """Convert a run of French number words to one or several integers.

    Inputs: words of one run, without "et". Outputs: list of values.
    Example: _french_numbers(["cent", "cinquante"]) -> [150]
    """
    found: list[int] = []
    thousands, current, started = 0, 0, False
    for word in words:
        value = _FRENCH_VALUES[word]
        if value == 1000 and thousands == 0:
            thousands, current, started = max(current, 1) * 1000, 0, True
        elif not started:
            current, started = value, True
        elif current == 0 and thousands and value < 1000:
            current = value
        elif _french_extends(current, value):
            if value == 100:
                current *= 100
            elif current % 100 == 4 and value == 20:
                current += 76
            else:
                current += value
        else:
            found.append(thousands + current)
            thousands, current = 0, value
    found.append(thousands + current)
    return found


def _take_french_words(text: str, tokens: list[str]) -> None:
    """Append tokens for numbers written in French words.

    A lone "un" or "une" is an indefinite article, unless a unit of time follows it.
    Inputs: folded text, list to extend. Example: "vingt et un jours" adds "21"
    """
    tokens.extend("0.5" for _ in _HALF_UNIT_RE.finditer(text))
    for match in _FRENCH_RE.finditer(text):
        words = [word for word in re.split(r"[-\s]+", match.group()) if word != "et"]
        if words in (["un"], ["une"]) and not _ONE_UNIT_RE.match(text, match.end()):
            continue
        values = [Decimal(value) for value in _french_numbers(words)]
        values[-1] += _half_after(text, match.end())
        tokens.extend(_canonical(value) for value in values)


def _arabic_value(word: str) -> tuple[int, bool] | None:
    """Return (value, joined by waw) for an Arabic number word, else None.

    Inputs: folded Arabic word. Outputs: pair or None. Example: "وعشرون" -> (20, True)
    """
    for joined, rest in ((False, word), (True, word[1:] if word.startswith("و") else "")):
        for prefix in _ARABIC_PREFIXES:
            stem = rest.removeprefix(prefix)
            if not rest.startswith(prefix):
                continue
            if stem in _ARABIC_VALUES:
                return _ARABIC_VALUES[stem], joined
            for hundred in _ARABIC_HUNDREDS:
                unit = _ARABIC_VALUES.get(stem.removesuffix(hundred), 0)
                if stem.endswith(hundred) and 3 <= unit <= 9:
                    return unit * 100, joined
    return None


def _arabic_combine(current: int, value: int, joined: bool) -> int | None:
    """Combine an Arabic number with the next number word, or return None.

    Inputs: current value, next value, waw flag. Outputs: combined value or None.
    Example: _arabic_combine(5, 20, True) -> 25; _arabic_combine(5, 10, False) -> 15
    """
    if not joined:
        if value == 10 and 1 <= current <= 9:
            return current + 10
        if value in (100, 1000) and 0 < current < value:
            return current * value
        return None
    if 0 < current % 100 < 10 and 20 <= value < 100:
        return current + value
    if current >= 100 and current % 100 == 0 and value < 100:
        return current + value
    if current >= 1000 and current % 1000 == 0 and value < 1000:
        return current + value
    return None


def _take_arabic_words(text: str, tokens: list[str]) -> None:
    """Append tokens for numbers written in Arabic words.

    Inputs: folded text, list to extend. Example: "خمسة عشر يوما" adds "15"
    """
    current: int | None = None
    start = end = 0
    previous_word = ""
    for match in _ARABIC_WORD_RE.finditer(text):
        word = match.group()
        parsed = _arabic_value(word)
        adjacent = text[end : match.start()].strip() == ""
        if word in ("ونصف", "والنصف") and current is not None:
            tokens.append(_canonical(Decimal(current) + Decimal("0.5")))
            current = None
            continue
        if parsed is None:
            continue
        value, joined = parsed
        combined = _arabic_combine(current, value, joined) if current and adjacent else None
        if combined is None:
            _flush_arabic(current, previous_word, tokens)
            combined, start = value, match.start()
        current, end, previous_word = combined, match.end(), text[start : match.end()]
    _flush_arabic(current, previous_word, tokens)


def _flush_arabic(current: int | None, wording: str, tokens: list[str]) -> None:
    """Append a finished Arabic number, ignoring a lone "احد" which means "anyone".

    Inputs: value or None, its wording, list to extend. Example: 15, "خمسة عشر" adds "15"
    """
    if current is not None and wording not in ("احد", "احدى", "باحدى", "لاحد"):
        tokens.append(_canonical(Decimal(current)))


# @feature F5.3  extract_numbers - lists numbers and dates of a text as comparable tokens
# @tests   backend/tests/f5_reasoning/test_number_extraction.py
# @demo    make demo F=F5.3
def extract_numbers(text: str) -> list[str]:
    """List every number and date of a French or Arabic text, in canonical form.

    Digits, French words and Arabic words are supported, up to the thousands. Not read:
    Roman numerals, ordinals in words, and fractions other than halves.
    Inputs: any text. Outputs: list of tokens, with duplicates.
    Example: extract_numbers("quinze (15) jours") -> ["15", "15"]
    """
    tokens: list[str] = []
    rest = _take_dates(_fold(text), tokens)
    rest = _take_digits(rest, tokens)
    _take_french_words(rest, tokens)
    _take_arabic_words(rest, tokens)
    return tokens
