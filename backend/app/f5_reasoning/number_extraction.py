"""Number and date extraction from multilingual prose, used by verifier check 4 (F5.3).

Two texts agree when they give the same tokens: "quinze jours", "15 jours", "fifteen days",
"quince días" and the Arabic wording all give "15". A date gives "date:YYYY-MM-DD", or
"date:MM-DD" without a year.
"""

import re
import unicodedata
from decimal import Decimal

_FRENCH_VALUES = {
    "zéro": 0, "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6,
    "sept": 7, "huit": 8, "neuf": 9, "dix": 10, "onze": 11, "douze": 12, "treize": 13,
    "quatorze": 14, "quinze": 15, "seize": 16, "vingt": 20, "vingts": 20, "trente": 30,
    "quarante": 40, "cinquante": 50, "soixante": 60, "cent": 100, "cents": 100, "mille": 1000,
    "million": 10**6, "millions": 10**6, "milliard": 10**9, "milliards": 10**9,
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
_ARABIC_VALUES |= {
    "مليون": 10**6, "ملايين": 10**6, "مليونان": 2 * 10**6, "مليونين": 2 * 10**6,
    "مليار": 10**9, "مليارات": 10**9,
    "حادي": 1, "حادية": 1, "ثاني": 2, "ثانية": 2, "ثالث": 3, "ثالثة": 3, "رابع": 4,
    "رابعة": 4, "خامس": 5, "خامسة": 5, "سادس": 6, "سادسة": 6, "سابع": 7, "سابعة": 7,
    "ثامن": 8, "ثامنة": 8, "تاسع": 9, "تاسعة": 9, "عاشر": 10, "عاشرة": 10,
}  # fmt: skip
_ARABIC_HUNDREDS = ("مائة", "مئة")
_SCALES = (100, 1000, 10**6, 10**9)
# Words rewritten as plain number words before reading: ordinals, and nouns such as "quinzaine".
_FRENCH_STEMS = {
    "un": "un", "deux": "deux", "trois": "trois", "quatr": "quatre", "cinqu": "cinq",
    "six": "six", "sept": "sept", "huit": "huit", "neuv": "neuf", "dix": "dix", "onz": "onze",
    "douz": "douze", "treiz": "treize", "quatorz": "quatorze", "quinz": "quinze",
    "seiz": "seize", "vingt": "vingt", "trent": "trente", "quarant": "quarante",
    "cinquant": "cinquante", "soixant": "soixante", "cent": "cent", "mill": "mille",
}  # fmt: skip
_FRENCH_REWRITES = {f"{stem}ième": word for stem, word in _FRENCH_STEMS.items()}
_FRENCH_REWRITES |= {f"{stem}aine": word for stem, word in _FRENCH_STEMS.items()}
_FRENCH_REWRITES |= {"dizaine": "dix", "millier": "mille", "second": "deux", "seconde": "deux"}
# Strict unit-fraction denominators (e.g. "au douzième de ..." <-> "one twelfth" <-> "1/12").
_FR_UNIT_FRAC_DENOMS = {
    "cinquième": 5, "sixième": 6, "septième": 7, "huitième": 8, "neuvième": 9,
    "dixième": 10, "onzième": 11, "douzième": 12, "treizième": 13, "quatorzième": 14,
    "quinzième": 15, "seizième": 16, "vingtième": 20, "trentième": 30,
}  # fmt: skip
_FR_UNIT_FRAC_RE = re.compile(
    rf"\b(?:au|du|le|un)\s+({'|'.join(sorted(_FR_UNIT_FRAC_DENOMS, key=len, reverse=True))})"
    r"(?=\s+(?:de|du|d'|des)\b)"
)
_EN_UNIT_FRAC_DENOMS = {
    "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9,
    "tenth": 10, "eleventh": 11, "twelfth": 12, "thirteenth": 13, "fourteenth": 14,
    "fifteenth": 15, "sixteenth": 16, "seventeenth": 17, "eighteenth": 18, "nineteenth": 19,
    "twentieth": 20, "thirtieth": 30,
}  # fmt: skip
_EN_UNIT_FRAC_RE = re.compile(
    rf"\bone[-\s]+({'|'.join(sorted(_EN_UNIT_FRAC_DENOMS, key=len, reverse=True))})s?\b"
)
# Quantities kept as words: the same word must be in the source. The Arabic keys are folded.
_QUANTITY_WORDS = {
    "tiers": "tiers", "quart": "quart", "quarts": "quart", "moitié": "moitié",
    "moitiés": "moitié", "double": "double", "doubles": "double", "triple": "triple",
    "triples": "triple", "quadruple": "quadruple", "ثلث": "tiers", "ثلثان": "tiers",
    "ثلثي": "tiers", "ثلثين": "tiers", "ربع": "quart", "نصف": "moitié", "ضعف": "double",
    "ضعفي": "double", "ضعفين": "double",
    "third": "tiers", "thirds": "tiers", "quarter": "quart", "quarters": "quart",
    "half": "moitié", "halves": "moitié", "quadruples": "quadruple",
    "tercio": "tiers", "tercios": "tiers", "cuarto": "quart", "cuartos": "quart",
    "mitad": "moitié", "mitades": "moitié", "doble": "double", "dobles": "double",
    "cuádruple": "quadruple", "cuadruple": "quadruple",
}  # fmt: skip
_MONTHS = {
    "janvier": 1, "février": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7,
    "août": 8, "septembre": 9, "octobre": 10, "novembre": 11, "décembre": 12,
    "جانفي": 1, "يناير": 1, "فيفري": 2, "فبراير": 2, "مارس": 3, "افريل": 4, "ابريل": 4,
    "ماي": 5, "مايو": 5, "جوان": 6, "يونيو": 6, "جويلية": 7, "يوليو": 7, "اوت": 8,
    "اغسطس": 8, "سبتمبر": 9, "اكتوبر": 10, "نوفمبر": 11, "ديسمبر": 12,
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6,
    "julio": 7, "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10,
    "noviembre": 11, "diciembre": 12,
}  # fmt: skip

_MONTH_NAMES = "|".join(sorted(_MONTHS, key=len, reverse=True))
_REWRITE_RE = re.compile(rf"\b({'|'.join(sorted(_FRENCH_REWRITES, key=len, reverse=True))})s?\b")
_TIME_UNITS = (
    r"(?:jours?|journées?|mois|ans?|années?|semaines?|heures?|minutes?"
    r"|days?|months?|years?|weeks?|hours?|días?|dias?|mes(?:es)?|años?|anos?|semanas?|horas?)\b"
)
_FIRST_RE = re.compile(
    rf"\b(?:premiers?|premières?|first|primer[oa]?)(?=\s+{_TIME_UNITS})"
    r"|(?<=\barticle )(?:premier|first)\b|(?<=\bart[ií]culo )primer[oa]?\b"
    r"|(?<=شهر )الاول\b|(?<=يوم )الاول\b|(?<=عام )الاول\b|(?<=اسبوع )الاول\b"
    r"|(?<=سنة )الاولي?ى?\b|(?<=مادة )الاولى\b"
)
_ROMAN = r"X{0,3}(?:IX|IV|V?I{0,3})"
_ROMAN_RE = re.compile(
    rf"(?<!\w)((?=[IVX]{{2}}){_ROMAN})(?:er|e|ème)?(?!\w)"
    rf"|\b(?i:titre|chapitre|section|livre|annexe) ((?=[IVX]){_ROMAN})(?:er|e)?(?!\w)"
)
_FRENCH_WORDS = "|".join(sorted(_FRENCH_VALUES, key=len, reverse=True))

_ISO_DATE_RE = re.compile(r"(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)")
_SLASH_DATE_RE = re.compile(r"(?<!\d)(\d{1,2})[/.](\d{1,2})[/.](\d{4})(?!\d)")
_NAMED_DATE_RE = re.compile(
    rf"(?<!\d)(\d{{1,2}})(?:er|st|nd|rd|th)?\s+(?:de\s+)?({_MONTH_NAMES})\b"
    r"(?:\s+(?:de\s+)?(\d{4})\b)?"
)
# English "may" is a verb in "aged 16 may work". In doubt it stays a month, so that an invented
# date is never reduced to its day number.
_MODAL_MAY_RE = re.compile(
    r"(?<!\bon )(?<!\bby )(?<!\bthe )(?<!\bfrom )(?<!\bsince )(?<!\buntil )(?<!\bbefore )"
    r"(?<!\bafter )(?<![\d/.-])(\d{1,2}) may(?= (?:not|never|also|be|have|work|resign|apply"
    r"|request|receive|take|refuse|terminate|join|perform|benefit|ask|claim)\b)"
)
_US_NAMED_DATE_RE = re.compile(
    rf"\b({_MONTH_NAMES})\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:,?\s+(\d{{4}}))?(?!\d)"
)
_MONTH_YEAR_RE = re.compile(rf"\b({_MONTH_NAMES})\s+(?:de\s+)?(\d{{4}})\b")
_SHORT_DATE_RE = re.compile(r"(?<!\d)\d{1,2}/\d{1,2}/\d{2}(?!\d)")
_FRACTION_RE = re.compile(r"(?<![\d/])(\d+)/(\d+)(?![\d/])")
_DIGITS_RE = re.compile(r"\d+(?:-\d+)+|\d{1,3}(?:[ .]\d{3})+(?!\d)(?:,\d+)?|\d+(?:[.,]\d+)?")
_FRENCH_RE = re.compile(
    rf"\b(?:{_FRENCH_WORDS})\b(?:(?:-|\s+)(?:et(?:-|\s+))?(?:{_FRENCH_WORDS})\b)*"
)
# What makes a lone "un" a number: a unit of time, or a range such as "un à trois".
_ONE_UNIT_RE = re.compile(
    rf"\s+(?:seule?\s+)?{_TIME_UNITS}|\s+(?:à|ou|et|a|o|y)\s+(?:\||(?:{_FRENCH_WORDS})\b)"
)
_SCALE_WORDS = {word: value for word, value in _FRENCH_VALUES.items() if value >= 1000}
_SCALE_WORDS |= {
    "الف": 1000, "الاف": 1000, "مليون": 10**6, "ملايين": 10**6, "مليار": 10**9,
    "thousand": 1000, "thousands": 1000, "billion": 10**9, "billions": 10**9,
    "mil": 1000, "millón": 10**6, "millon": 10**6, "millones": 10**6,
    "billón": 10**9, "billon": 10**9, "billones": 10**9,
}  # fmt: skip
_SCALE_AFTER_RE = re.compile(rf"\s+({'|'.join(sorted(_SCALE_WORDS, key=len, reverse=True))})\b")
_FRENCH_HALF_RE = re.compile(
    r"\s*\)?\s*(?:[^\W\d_]+\s+)?(?:et\s+demie?|and\s+a\s+half|y\s+medi[oa])\b"
)
_HALF_UNIT_RE = re.compile(r"\b(?:demi(?:e)?|half|medi[oa])-[^\W\d_]+")
_ENGLISH_VALUES = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
    "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40,
    "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
    "hundred": 100, "thousand": 1000, "million": 10**6, "millions": 10**6,
    "billion": 10**9, "billions": 10**9,
    "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9,
    "tenth": 10, "eleventh": 11, "twelfth": 12, "thirteenth": 13, "fourteenth": 14,
    "fifteenth": 15, "sixteenth": 16, "seventeenth": 17, "eighteenth": 18,
    "nineteenth": 19, "twentieth": 20, "thirtieth": 30,
}  # fmt: skip
_ENGLISH_EXCLUSIVE = frozenset(_ENGLISH_VALUES) - {"six", "million", "millions"}
_ENGLISH_WORDS = "|".join(sorted(_ENGLISH_VALUES, key=len, reverse=True))
_ENGLISH_RE = re.compile(
    rf"\b(?:{_ENGLISH_WORDS})\b(?:(?:-|\s+)(?:and(?:-|\s+))?(?:{_ENGLISH_WORDS})\b)*"
)
_EN_PRONOUN_ONE_RE = re.compile(r"\b(?:no|any|every|some|this|that|which)\s+$")
_EN_PRONOUN_ONE_AFTER_RE = re.compile(r"\s+(?:may|must|can|cannot|could|should|shall|might)\b")
# "one" as the numerator of a fraction: French "un tiers" and "au douzième" give no "1" either.
_EN_ORDINALS = frozenset(word for word in _ENGLISH_VALUES if word.endswith("th"))
_EN_FRACTION_AFTER_RE = re.compile(r"(?:-|\s+)(?:thirds?|quarters?|half)\b")
_SPANISH_VALUES = {
    "cero": 0, "uno": 1, "un": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5,
    "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12,
    "trece": 13, "catorce": 14, "quince": 15, "dieciséis": 16, "dieciseis": 16,
    "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20, "veintiuno": 21,
    "veintiún": 21, "veintiun": 21, "veintidós": 22, "veintidos": 22, "veintitrés": 23,
    "veintitres": 23, "veinticuatro": 24, "veinticinco": 25, "veintiséis": 26,
    "veintiseis": 26, "veintisiete": 27, "veintiocho": 28, "veintinueve": 29,
    "treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70,
    "ochenta": 80, "noventa": 90, "cien": 100, "ciento": 100, "doscientos": 200,
    "doscientas": 200, "trescientos": 300, "trescientas": 300, "cuatrocientos": 400,
    "cuatrocientas": 400, "quinientos": 500, "quinientas": 500, "seiscientos": 600,
    "seiscientas": 600, "setecientos": 700, "setecientas": 700, "ochocientos": 800,
    "ochocientas": 800, "novecientos": 900, "novecientas": 900, "mil": 1000,
    "millón": 10**6, "millon": 10**6, "millones": 10**6, "billón": 10**9,
    "billon": 10**9, "billones": 10**9,
    "segundo": 2, "segunda": 2, "tercero": 3, "tercera": 3, "quinto": 5, "quinta": 5,
    "sexto": 6, "sexta": 6, "séptimo": 7, "septimo": 7, "séptima": 7, "septima": 7,
    "octavo": 8, "octava": 8, "noveno": 9, "novena": 9, "décimo": 10, "decimo": 10,
    "décima": 10, "decima": 10,
}  # fmt: skip
_SPANISH_EXCLUSIVE = frozenset(_SPANISH_VALUES) - {"un", "una"}
_SPANISH_WORDS = "|".join(sorted(_SPANISH_VALUES, key=len, reverse=True))
_SPANISH_RE = re.compile(
    rf"\b(?:{_SPANISH_WORDS})\b(?:(?:-|\s+)(?:y(?:-|\s+))?(?:{_SPANISH_WORDS})\b)*"
)
_EN_ONCE_BEFORE_RE = re.compile(r"\bat\s+$")
_EN_ONCE_AFTER_RE = re.compile(r"\s+(?:a|an|the|per|more|again|upon|in)\b")
_ARABIC_WORD_RE = re.compile(r"[ء-ي]+")
_ARABIC_PREFIXES = ("", "ال", "ب", "ل", "ك", "ف", "بال", "لل", "كال", "فال")


def _roman_value(roman: str) -> int:
    """Convert a Roman numeral made of I, V and X. Example: _roman_value("XIV") -> 14."""
    values = [{"i": 1, "v": 5, "x": 10}[letter] for letter in roman.lower()]
    following = [*values[1:], 0]
    return sum(v if v >= after else -v for v, after in zip(values, following, strict=True))


def _spell_symbol(char: str) -> str:
    """Rewrite one character so that only Western digits remain, and drop invisible ones.

    Inputs: one character. Outputs: text. Example: _spell_symbol("½") -> " 1/2 "
    """
    if char.isdecimal():
        return str(unicodedata.decimal(char))
    category = unicodedata.category(char)
    if category in ("Nl", "Lo") and unicodedata.numeric(char, None) is not None:
        return f" {int(unicodedata.numeric(char))} "
    if category == "No":
        return f" {unicodedata.normalize('NFKC', char)} ".replace("\u2044", "/")
    return "" if category == "Cf" else char


def _fold(text: str) -> str:
    """Lowercase, use Western digits and bare Arabic alefs, and simplify separators.

    Inputs: any text. Outputs: folded text. Example: _fold("٣ Mois") -> "3 mois"
    """
    text = "".join(_spell_symbol(char) for char in unicodedata.normalize("NFC", text))
    text = re.sub(r"\s+", " ", text)
    text = _ROMAN_RE.sub(lambda m: f" {_roman_value(m[1] or m[2])} ", text)
    text = re.sub("[\u064b-\u0652\u0640\u066c]", "", text.lower())
    text = re.sub("[أإآ]", "ا", text).replace("\u066b", ",")
    text = re.sub("[\u2010-\u2015\u2212]", "-", text)
    text = re.sub(r"\bو (?=[\u0621-\u064a])", "و", text)
    text = _FR_UNIT_FRAC_RE.sub(lambda m: f" 1/{_FR_UNIT_FRAC_DENOMS[m[1]]} ", text)
    return _FIRST_RE.sub("1", _REWRITE_RE.sub(lambda m: _FRENCH_REWRITES[m[1]], text))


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
    tokens.extend(_SHORT_DATE_RE.findall(text))
    text = _SHORT_DATE_RE.sub(" | ", text)
    text = _MODAL_MAY_RE.sub(r"\1 |", text)
    text = _NAMED_DATE_RE.sub(lambda m: add(m[3], _MONTHS[m[2]], m[1]), text)
    text = _US_NAMED_DATE_RE.sub(lambda m: add(m[3], _MONTHS[m[1]], m[2]), text)
    return _MONTH_YEAR_RE.sub(lambda m: add(m[2], _MONTHS[m[1]], None), text)


def _half_after(text: str, end: int) -> Decimal:
    """Return 0.5 when "et demi" follows position end, else 0.

    Inputs: folded text and index. Outputs: Decimal. Example: "2 jours et demi", 1 -> 0.5
    """
    return Decimal("0.5") if _FRENCH_HALF_RE.match(text, end) else Decimal(0)


def _take_fractions(text: str, tokens: list[str]) -> str:
    """Append tokens for fractions and quantity words; return the text without fractions.

    Inputs: folded text, list to extend. Outputs: remaining text.
    Example: "1/3 ou le double" adds "1/3" and "word:double"
    """
    tokens.extend("0.5" for _ in _HALF_UNIT_RE.finditer(text))
    text = _HALF_UNIT_RE.sub(" | ", text)
    tokens.extend(f"1/{_EN_UNIT_FRAC_DENOMS[m[1]]}" for m in _EN_UNIT_FRAC_RE.finditer(text))
    text = _EN_UNIT_FRAC_RE.sub(" | ", text)
    for match in re.finditer(r"[^\W\d_]+", text):
        word = match.group()
        if word == "half" and re.search(r"\band\s+a\s+$", text[: match.start()]):
            continue
        stems = [
            word.removeprefix(prefix) for prefix in _ARABIC_PREFIXES if word.startswith(prefix)
        ]
        found = next((stem for stem in stems if stem in _QUANTITY_WORDS), None)
        if found is not None:
            tokens.append(f"word:{_QUANTITY_WORDS[found]}")
    tokens.extend(f"{int(m[1])}/{int(m[2])}" for m in _FRACTION_RE.finditer(text))
    return _FRACTION_RE.sub(" | ", text)


def _take_digits(text: str, tokens: list[str]) -> str:
    """Append tokens for numbers written with digits and return the text without them.

    A hyphenated number such as "73-1" is one identifier, so it never proves 73 or 1.
    Inputs: folded text, list to extend. Outputs: remaining text.
    Example: _take_digits("2,5 millions", tokens) adds "2500000"
    """
    rest: list[str] = []
    end = 0
    for match in _DIGITS_RE.finditer(text):
        rest += [text[end : match.start()], " | "]
        end = match.end()
        raw = match.group()
        if "-" in raw:
            tokens.append(raw)
            continue
        if re.fullmatch(r"\d{1,3}(?:[ .]\d{3})+(?:,\d+)?", raw):
            raw = raw.replace(" ", "").replace(".", "")
        value = Decimal(raw.replace(",", ".")) + _half_after(text, end)
        scale = _SCALE_AFTER_RE.match(text, end)
        if scale:
            value *= _SCALE_WORDS[scale[1]]
            end = scale.end()
        tokens.append(_canonical(value))
    return "".join([*rest, text[end:]])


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
    total, current, last_scale, started = 0, 0, 10**12, False
    for word in words:
        value = _FRENCH_VALUES[word]
        if value >= 1000 and value < last_scale:
            total, current, last_scale = total + max(current, 1) * value, 0, value
        elif not started or (current == 0 and total and value < 1000):
            current = value
        elif _french_extends(current, value):
            multiplies = value == 100
            four_twenty = current % 100 == 4 and value == 20
            current = current * 100 if multiplies else current + (76 if four_twenty else value)
        else:
            found.append(total + current)
            total, current, last_scale = (value, 0, value) if value >= 1000 else (0, value, 10**12)
        started = True
    return [*found, total + current]


def _take_french_words(text: str, tokens: list[str]) -> None:
    """Append tokens for numbers written in French words.

    A lone "un" or "une" is an indefinite article, unless a unit of time follows it.
    Inputs: folded text, list to extend. Example: "vingt et un jours" adds "21"
    """
    for match in _FRENCH_RE.finditer(text):
        words = [word for word in re.split(r"[-\s]+", match.group()) if word != "et"]
        if words in (["un"], ["une"]) and not _ONE_UNIT_RE.match(text, match.end()):
            continue
        if words[0] in ("un", "une") and len(words) > 1 and _FRENCH_VALUES[words[1]] < 1000:
            words = words[1:]  # "une deuxième fois": "une" is an article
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
        if value == 10 and 1 <= current % 100 <= 9:
            return current + 10
        rest = current % value
        if value not in _SCALES or rest == 0 or (value == 100 and rest >= 10):
            return None
        return current - rest + rest * value
    if 0 < current % 100 < 10 and 20 <= value < 100:
        return current + value
    if current >= 100 and current % 100 == 0 and value < 100:
        return current + value
    for scale in (1000, 10**6, 10**9):
        if current >= scale and current % scale == 0 and value < scale:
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
        # After folding, "وأحد" (and one) is spelled like "واحد" (one).
        joined = joined or (word == "واحد" and current is not None and current % 100 == 0)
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
    if current is not None and wording not in ("احد", "احدى", "باحدى", "لاحد", "حادي"):
        tokens.append(_canonical(Decimal(current)))


def _parse_scale_numbers(words: list[str], values: dict[str, int]) -> list[int]:
    """Convert a run of English or Spanish number words into one or more integers."""
    found: list[int] = []
    total, current, last_scale, started = 0, 0, 10**12, False
    for word in words:
        value = values[word]
        if value >= 1000 and value < last_scale:
            total, current, last_scale = total + max(current, 1) * value, 0, value
        elif value == 100 and 0 < current < 10:
            current *= 100
        elif not started or (current == 0 and total and value < 1000):
            current = value
        elif (current % 100 == 0 and 0 < value < 100) or (
            20 <= current % 100 <= 90 and current % 10 == 0 and 0 < value < 10
        ):
            current += value
        else:
            found.append(total + current)
            total, current, last_scale = (value, 0, value) if value >= 1000 else (0, value, 10**12)
        started = True
    return [*found, total + current]


def _take_english_words(text: str, tokens: list[str]) -> str:
    """Append tokens for English number words and mask matched spans from text."""
    rest: list[str] = []
    end = 0
    for match in _ENGLISH_RE.finditer(text):
        words = [w for w in re.split(r"[-\s]+", match.group()) if w != "and"]
        if not any(w in _ENGLISH_EXCLUSIVE for w in words):
            continue
        if words == ["one"] and (
            _EN_PRONOUN_ONE_RE.search(text[: match.start()])
            or _EN_PRONOUN_ONE_AFTER_RE.match(text, match.end())
            or _EN_FRACTION_AFTER_RE.match(text, match.end())
        ):
            continue
        if words[0] == "one" and len(words) > 1 and words[1] in _EN_ORDINALS:
            words = words[1:]
        values = [Decimal(v) for v in _parse_scale_numbers(words, _ENGLISH_VALUES)]
        values[-1] += _half_after(text, match.end())
        tokens.extend(_canonical(v) for v in values)
        rest += [text[end : match.start()], " | "]
        end = match.end()
    return "".join([*rest, text[end:]])


def _take_spanish_words(text: str, tokens: list[str]) -> str:
    """Append tokens for Spanish number words and mask matched spans from text."""
    rest: list[str] = []
    end = 0
    for match in _SPANISH_RE.finditer(text):
        words = [w for w in re.split(r"[-\s]+", match.group()) if w != "y"]
        if not any(w in _SPANISH_EXCLUSIVE for w in words):
            continue
        if words == ["once"] and (
            _EN_ONCE_BEFORE_RE.search(text[: match.start()])
            or _EN_ONCE_AFTER_RE.match(text, match.end())
        ):
            continue
        if words in (["un"], ["una"]) and not _ONE_UNIT_RE.match(text, match.end()):
            continue
        if words[0] in ("un", "una") and len(words) > 1 and _SPANISH_VALUES[words[1]] < 1000:
            words = words[1:]
        values = [Decimal(v) for v in _parse_scale_numbers(words, _SPANISH_VALUES)]
        values[-1] += _half_after(text, match.end())
        tokens.extend(_canonical(v) for v in values)
        rest += [text[end : match.start()], " | "]
        end = match.end()
    return "".join([*rest, text[end:]])


# @feature F5.3  extract_numbers - lists numbers and dates of a text as comparable tokens
# @tests   backend/tests/f5_reasoning/test_number_extraction.py
# @demo    make demo F=F5.3
def extract_numbers(text: str) -> list[str]:
    """List every number and date of a multilingual text (FR, AR, EN, ES), in canonical form.

    Digits (all scripts), FR/AR/EN/ES words, ordinals and Roman numerals below 40 give plain
    values. Other quantities give a token of their own: "1/3", or "word:tiers" for "un tiers".
    Known limit: spelled-out number words in languages beyond FR/AR/EN/ES are not parsed.
    Inputs: any text. Outputs: list of tokens, with duplicates.
    Example: extract_numbers("quinze (15) jours") -> ["15", "15"]
    """
    tokens: list[str] = []
    rest = _take_dates(_fold(text), tokens)
    rest = _take_digits(_take_fractions(rest, tokens), tokens)
    rest = _take_english_words(rest, tokens)
    rest = _take_spanish_words(rest, tokens)
    _take_french_words(rest, tokens)
    _take_arabic_words(rest, tokens)
    return tokens
