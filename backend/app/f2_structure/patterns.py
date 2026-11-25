"""Compiled regular expressions and matcher functions for legal text (Feature F2.1, F2.2)."""

import re
from dataclasses import dataclass

ARTICLE_HEADER_RE = re.compile(
    r"""^\s*
    (?P<label>Art(?:icle)?|ART(?:ICLE)?)\.?
    \s*
    (?:(?P<num>\d{1,3})(?:-(?P<sub>\d{1,2}))?(?!-\d)|(?P<premier>[Pp]remier)|(?P<ocr_one>[lI](?=er\b)))
    (?:\s*(?P<ord>er|ère))?
    (?:[\s.]*(?P<suffix>(?i:bis|ter|quater|quinquies|sexies|septies|octies|nonies|decies))\b)?
    \s*
    (?P<sep>[.\-–—:](?:\s*[\-–—:.])*)
    \s*
    (?P<rest>.*)$""",
    re.VERBOSE,
)

ARTICLE_BARE_RE = re.compile(
    r"""^\s*
    (?P<label>Art(?:icle)?|ART(?:ICLE)?)\.?
    \s*
    (?:(?P<num>\d{1,3})(?:-(?P<sub>\d{1,2}))?(?!-\d)|(?P<premier>[Pp]remier)|(?P<ocr_one>[lI](?=er\b)))
    (?:\s*(?P<ord>er|ère))?
    (?:[\s.]*(?P<suffix>(?i:bis|ter|quater|quinquies|sexies|septies|octies|nonies|decies))\b)?
    \s*
    [.\-–—:]?
    \s*$""",
    re.VERBOSE,
)

HEADING_RE = re.compile(
    r"""^\s*
    (?P<kw>TITRE|CHAPITRE|SECTION|SOUS[-\s]SECTION|Titre|Chapitre|Section|Sous[-\s]section)
    \s+
    (?P<num>[IVXLC]{1,6}|\d{1,2}|PREMIER|Premier|premier|Ier|1er)
    \b\.?
    \s*
    (?:[-–—:]\s*)?
    (?P<title>.*)$""",
    re.VERBOSE,
)

CLOSING_RE = re.compile(r"^\s*Fait\s+[àa]\s+Alger", re.IGNORECASE)

PAGE_NUMBER_RES = [
    re.compile(r"^\s*(?:-\s*)?\d{1,4}(?:\s*-)?\s*$"),
    re.compile(r"^\s*Page\s+\d+(\s*/\s*\d+)?\s*$"),
]

ENUM_MARKER_RE = re.compile(r"^(?:\d{1,2}\s*(?:°|\)|\.|-)|[a-z]\)|[-–•·])\s+\S")

ROMAN_RE = re.compile(r"^M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$")

WORD_RE = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ]+")

BARE_MARKER_RE = re.compile(
    r"^\s*(?:Art|ART)(?:icle|ICLE)?\.?\s*\d{1,3}"
    r"(?:\s*(?i:bis|ter|quater|quinquies|sexies|septies|octies|nonies|decies))?\s*$"
)

_LEVEL_MAP = {
    "TITRE": 1,
    "CHAPITRE": 2,
    "SECTION": 3,
    "SOUS-SECTION": 4,
}

_ALLOWED_TITLE_STARTS = ("(", "«", '"', "“", "”", "‘", "’")

_ARABIC_CHAR_RE = re.compile(r"[\u0600-\u06FF]")
_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_ARABIC_ORDINALS = {
    "الاول": 1,
    "الأول": 1,
    "الاولى": 1,
    "الأولى": 1,
    "الثاني": 2,
    "الثانية": 2,
    "الثالث": 3,
    "الثالثة": 3,
    "الرابع": 4,
    "الرابعة": 4,
    "الخامس": 5,
    "الخامسة": 5,
    "السادس": 6,
    "السادسة": 6,
    "السابع": 7,
    "السابعة": 7,
    "الثامن": 8,
    "الثامنة": 8,
    "التاسع": 9,
    "التاسعة": 9,
    "العاشر": 10,
    "العاشرة": 10,
}
_ARABIC_HEADING_LEVELS = {
    "باب": 1,
    "الباب": 1,
    "فصل": 2,
    "الفصل": 2,
    "قسم": 3,
    "القسم": 3,
    "فرع": 4,
    "الفرع": 4,
}
ARABIC_ARTICLE_HEADER_RE = re.compile(
    r"""^\s*
    (?P<label>المادة|مادة)
    \s*
    (?:
        (?P<num>\d{1,3})(?:-(?P<sub>\d{1,2}))?
        |
        (?P<ord>الأولى|الاولى|الأول|الاول)
    )
    (?:[\s.]*(?P<suffix>مكرر(?:\s*\d{1,2})?))?
    \s*
    (?P<sep>[.:\-–—](?:\s*[-–—:.])*)?
    \s*
    (?P<rest>.*)$""",
    re.VERBOSE,
)
ARABIC_HEADING_RE = re.compile(
    r"""^\s*
    (?P<kw>الباب|باب|الفصل|فصل|القسم|قسم|الفرع|فرع)
    \s+
    (?P<num>[^\s:.\-–—]+)
    (?:\s*[:.\-–—]\s*(?P<title>.*)|\s+(?P<title2>.*))?$""",
    re.VERBOSE,
)


# @feature F2.2 HeadingMatch - parsed structural heading match
# @tests   backend/tests/f2_structure/test_headings.py
# @demo    make demo F=F2.1
@dataclass(frozen=True)
class HeadingMatch:
    """Parsed metadata for a legal heading line.

    Inputs:
        level: Integer hierarchy depth (1 to 4).
        label_head: Normalized keyword and number string.
        title: Trailing heading title text if present.

    Outputs:
        HeadingMatch instance.

    Example:
        >>> hm = HeadingMatch(level=1, label_head="TITRE I", title="Objet")
        >>> hm.level
        1
    """

    level: int
    label_head: str
    title: str


# @feature F2.2 match_heading - parse and validate structural heading lines
# @tests   backend/tests/f2_structure/test_headings.py
# @demo    make demo F=F2.1
def match_heading(text: str) -> HeadingMatch | None:
    """Parse a heading line, applying length, Roman numeral, and title casing rules.

    Inputs:
        text: Raw line text to evaluate.

    Outputs:
        HeadingMatch instance if valid heading, else None.

    Example:
        >>> hm = match_heading("TITRE I - Dispositions")
        >>> hm.level if hm else None
        1
    """
    if len(text) > 140:
        return None

    if _ARABIC_CHAR_RE.search(text):
        m_ar = ARABIC_HEADING_RE.match(text)
        if not m_ar:
            return None
        kw = m_ar.group("kw")
        num_str = m_ar.group("num").translate(_ARABIC_DIGITS)
        title = (m_ar.group("title") or m_ar.group("title2") or "").strip()
        level = _ARABIC_HEADING_LEVELS.get(kw, 1)
        label_head = f"{kw} {num_str}"
        return HeadingMatch(level=level, label_head=label_head, title=title)

    match = HEADING_RE.match(text)
    if not match:
        return None

    num = match.group("num")
    # If num consists only of IVXLC letters, must match strict Roman syntax
    if set(num.upper()).issubset(set("IVXLC")) and not ROMAN_RE.match(num.upper()):
        return None

    title = match.group("title").strip()
    if title:
        first = title[0]
        if first.islower():
            return None
        if not (first.isupper() or first.isdigit() or first in _ALLOWED_TITLE_STARTS):
            return None

    kw_norm = match.group("kw").upper().replace(" ", "-")
    level = _LEVEL_MAP.get(kw_norm)
    if level is None:
        return None

    label_head = f"{kw_norm} {num}"
    return HeadingMatch(level=level, label_head=label_head, title=title)


# @feature F2.1 HeaderMatch - parsed article header line match
# @tests   backend/tests/f2_structure/test_article_header.py
# @demo    make demo F=F2.1
@dataclass(frozen=True)
class HeaderMatch:
    """Parsed metadata for an article header line.

    Inputs:
        base: Integer base number of the article (1 for premier/1er).
        suffix: Lowercase suffix string like 'bis', 'ter', or None.
        rest: Trailing line text following the separator.
        weak: True if line is bare or rest starts with lowercase character.
        bare: True if matched by bare header pattern without rest.
        sub: Integer sub-article number (e.g. 1 in 73-1), or None.

    Outputs:
        HeaderMatch instance.

    Example:
        >>> hm = HeaderMatch(base=1, suffix=None, rest="Contenu", weak=False, bare=False)
        >>> hm.base
        1
    """

    base: int
    suffix: str | None
    rest: str
    weak: bool
    bare: bool
    sub: int | None = None


# @feature F2.1 match_article_header - parse and validate article header syntax
# @tests   backend/tests/f2_structure/test_article_header.py
# @demo    make demo F=F2.1
def match_article_header(text: str) -> HeaderMatch | None:
    """Parse an article header line trying strict pattern first, then bare pattern.

    Inputs:
        text: Raw line text to evaluate.

    Outputs:
        HeaderMatch instance if valid article header, else None.

    Example:
        >>> hm = match_article_header("Art. 1er. — Contenu")
        >>> hm.base if hm else None
        1
    """
    if _ARABIC_CHAR_RE.search(text):
        m_ar = ARABIC_ARTICLE_HEADER_RE.match(text)
        if not m_ar:
            return None
        if m_ar.group("ord"):
            base = _ARABIC_ORDINALS.get(m_ar.group("ord"), 1)
        else:
            base = int(m_ar.group("num").translate(_ARABIC_DIGITS))
        raw_sub = m_ar.group("sub")
        sub = int(raw_sub.translate(_ARABIC_DIGITS)) if raw_sub else None
        suffix = m_ar.group("suffix")
        rest = (m_ar.group("rest") or "").strip()
        return HeaderMatch(
            base=base,
            suffix=suffix,
            rest=rest,
            weak=False,
            bare=not rest,
            sub=sub,
        )

    m = ARTICLE_HEADER_RE.match(text)
    if m:
        if m.group("premier") or m.group("ocr_one"):
            base = 1
        else:
            base = int(m.group("num"))
        raw_sub = m.group("sub")
        sub = int(raw_sub) if raw_sub else None
        raw_sfx = m.group("suffix")
        suffix = raw_sfx.lower() if raw_sfx else None
        if sub is not None and suffix is not None:
            return None
        rest = m.group("rest").strip()
        weak = bool(rest and rest[0].islower())
        return HeaderMatch(
            base=base,
            suffix=suffix,
            rest=rest,
            weak=weak,
            bare=False,
            sub=sub,
        )

    mb = ARTICLE_BARE_RE.match(text)
    if mb:
        if mb.group("sub") is not None:
            return None
        if mb.group("premier") or mb.group("ocr_one"):
            base = 1
        else:
            base = int(mb.group("num"))
        raw_sfx = mb.group("suffix")
        suffix = raw_sfx.lower() if raw_sfx else None
        return HeaderMatch(
            base=base,
            suffix=suffix,
            rest="",
            weak=True,
            bare=True,
            sub=None,
        )

    return None
