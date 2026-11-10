"""Compiled regular expressions for legal text segmentation (Feature F2.1)."""

import re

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
