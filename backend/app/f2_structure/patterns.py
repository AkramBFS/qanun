"""Compiled regular expressions and matcher functions for legal text (Feature F2.1, F2.2)."""

import re
from dataclasses import dataclass

ARTICLE_HEADER_RE = re.compile(
    r"""^\s*
    (?P<label>Art(?:icle)?|ART(?:ICLE)?)\.?
    \s*
    (?:(?P<num>\d{1,3})|(?P<premier>[Pp]remier))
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
    (?:(?P<num>\d{1,3})|(?P<premier>[Pp]remier))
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

_LEVEL_MAP = {
    "TITRE": 1,
    "CHAPITRE": 2,
    "SECTION": 3,
    "SOUS-SECTION": 4,
}

_ALLOWED_TITLE_STARTS = ("(", "«", '"', "“", "”", "‘", "’")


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
