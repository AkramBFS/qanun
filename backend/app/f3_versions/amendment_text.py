"""Low-level reading of French amending prose: quotes, numbers, laws and dates (Feature F3.1)."""

import re
import unicodedata
from dataclasses import dataclass

from app.common.temporal import parse_iso_date

# Quoted text is replaced by this character, so offsets stay valid and quoted words are ignored.
MASK = "\x00"

SUFFIXES = "bis|ter|quater|quinquies|sexies|septies|octies|nonies|decies"
# "5", "73-1", "87 bis", "1er", "premier". A trailing "87 bis 1" is kept whole, never cut.
NUMBER = rf"(?:premier|\d+(?:-\d+)?(?:\s*er\b)?)(?:\s*-?\s*(?:{SUFFIXES})\b(?:\s+\d{{1,2}}\b)?)?"

_QUOTE_PAIRS = {"«": "»", "“": "”"}
_MONTHS = {
    "janvier": 1, "février": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7,
    "août": 8, "septembre": 9, "octobre": 10, "novembre": 11, "décembre": 12,
}  # fmt: skip
_DATE_RE = re.compile(rf"(\d{{1,2}})\s*(?:er)?\s+({'|'.join(_MONTHS)})\s+(\d{{4}})", re.I)
_EFFECT_RE = re.compile(
    r"(?:[àa]\s+(?:compter|partir|dater)\s+du"
    r"|(?:prend|prennent|prendra|prendront)\s+effet\s+le"
    r"|(?:entre|entrent|entrera|entreront)\s+en\s+vigueur\s+le)\s+"
    r"(?:[^.;\x00]{0,60}?correspondant\s+au\s+)?",
    re.I,
)
_CODE_NAMES = (
    r"pénal|civil|de\s+commerce|de\s+procédure\s+(?:civile|pénale)|des\s+douanes"
    r"|du\s+travail|de\s+la\s+famille|des\s+impôts|communal|de\s+wilaya|maritime"
    r"|forestier|minier|électoral"
)
_LAW_RE = re.compile(
    r"(?P<kind>loi(?:\s+organique)?|ordonnance|décret(?:[\s-]+(?:législatif|présidentiel|exécutif))?"
    r"|arrêté(?:\s+interministériel)?)(?:\s*n\s*[°ºo]?\s*|\s+)(?P<number>\d{2,4}\s*-\s*\d{1,4})"
    r"|(?<!portant\s)\b(?P<code>code\s+(?:" + _CODE_NAMES + r"))\b"
    r"|(?P<own>(?:la\s+présente|de\s+la\s+présente)\s+(?:loi|ordonnance)|présent\s+(?:décret|arrêté))",
    re.I,
)
_ITEM_HEADER_RE = re.compile(
    rf"(?:^|\n)\s*Art(?:icle)?\s*\.?\s*(?P<number>{NUMBER})\s*\.?\s*"
    r"(?:\((?:nouveau|modifié)\)\s*)?[‐-―:-]+\s*",
    re.I,
)
# Dotted lines and "(sans changement)" stand for text that is not printed.
_INCOMPLETE_RE = re.compile(r"\.{3,}|…|(?:\.\s){3,}|sans\s+(?:aucun\s+)?changement", re.I)
_ENUM_START_RE = re.compile(r"^(?:[-–—•*]\s|\d{1,2}\s*[°).]\s|[a-z]\)\s)")


# @feature F3.1  LawMention - one law named in a sentence
# @tests   backend/tests/f3_versions/test_amendment_parser.py
# @demo    make demo F=F3.1
@dataclass(frozen=True)
class LawMention:
    """One law named in a sentence.

    Inputs: start offset, ref_key such as "loi-90-11", or "" for "la présente loi".
    Outputs: LawMention instance. Example: LawMention(start=10, ref_key="loi-00-99")
    """

    start: int
    ref_key: str


# @feature F3.1  clean_text - normalizes characters of amending prose
# @tests   backend/tests/f3_versions/test_amendment_parser.py
# @demo    make demo F=F3.1
def clean_text(text: str) -> str:
    """Normalize characters without merging lines.

    Inputs: raw text. Outputs: NFC text with plain spaces and straight apostrophes.
    Example: clean_text("l’article 5") -> "l'article 5"
    """
    text = unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub("[   \t]", " ", text)
    text = re.sub("[­​]", "", text)
    return re.sub("[’‘ʼ]", "'", text)


# @feature F3.1  mask_quotes - hides quoted passages, keeping offsets
# @tests   backend/tests/f3_versions/test_amendment_parser.py
# @demo    make demo F=F3.1
def mask_quotes(text: str) -> tuple[str, list[tuple[int, int, str]]]:
    """Replace quoted passages by MASK characters, keeping every offset.

    Raises ValueError when a quote is not closed: the limits of the new wording would be a guess.
    Inputs: clean text. Outputs: (masked text, list of (start, end, quoted text)).
    Example: mask_quotes("dit « a »")[1] -> [(4, 9, "a")]
    """
    quotes: list[tuple[int, int, str]] = []
    masked = list(text)
    position = 0
    while position < len(text):
        char = text[position]
        if char in _QUOTE_PAIRS.values():
            raise ValueError("unbalanced quotation marks: closing mark without opening mark")
        if char != '"' and char not in _QUOTE_PAIRS:
            position += 1
            continue
        end = _quote_end(text, position)
        quotes.append((position, end, text[position + 1 : end - 1].strip()))
        masked[position:end] = MASK * (end - position)
        position = end
    return "".join(masked), quotes


def _quote_end(text: str, start: int) -> int:
    """Return the offset just after the mark closing the quote opened at start.

    Inputs: text and offset of an opening mark. Outputs: end offset, or ValueError.
    Example: _quote_end("« a »", 0) -> 5
    """
    opening = text[start]
    closing = _QUOTE_PAIRS.get(opening, opening)
    depth = 0
    for position in range(start, len(text)):
        char = text[position]
        if char == opening and (opening != closing or position == start):
            depth += 1
        elif char == closing:
            depth -= 1
        if depth == 0:
            return position + 1
    raise ValueError("unbalanced quotation marks: quote is never closed")


# @feature F3.1  normalize_number - writes an article number as stored
# @tests   backend/tests/f3_versions/test_amendment_parser.py
# @demo    make demo F=F3.1
def normalize_number(raw: str) -> str:
    """Write an article number as it is stored in the database.

    Inputs: raw number. Outputs: canonical number.
    Example: normalize_number("12  BIS") -> "12 bis"; normalize_number("1er") -> "1"
    """
    text = re.sub(r"\s+", " ", raw.strip().lower())
    text = re.sub(r"^premier", "1", text)
    text = re.sub(r"^(\d+)\s*er\b", r"\1", text)
    return re.sub(rf"^(\d+(?:-\d+)?)\s*-?\s*({SUFFIXES})\b", r"\1 \2", text)


def _slug(raw: str) -> str:
    """Turn a French legal text kind or code name into an ASCII hyphenated slug.

    Inputs: raw kind or code phrase. Outputs: lowercase ASCII slug.
    Example: _slug("code pénal") -> "code-penal"
    """
    normalized = unicodedata.normalize("NFD", raw.lower())
    ascii_only = "".join(char for char in normalized if not unicodedata.combining(char))
    return re.sub(r"[\s-]+", "-", ascii_only.strip())


# @feature F3.1  find_laws - lists the numbered laws and named codes of a sentence
# @tests   backend/tests/f3_versions/test_amendment_parser.py
# @demo    make demo F=F3.1
def find_laws(sentence: str) -> list[LawMention]:
    """List the numbered laws and named codes in a sentence, in order.

    Inputs: masked sentence. Outputs: LawMention list.
    Example: find_laws("la loi n° 00-99")[0].ref_key -> "loi-00-99"
    """
    mentions = []
    for match in _LAW_RE.finditer(sentence):
        ref_key = ""
        if match["number"]:
            number = re.sub(r"\s", "", match["number"])
            ref_key = f"{_slug(match['kind'])}-{number}"
        elif match["code"]:
            ref_key = _slug(match["code"])
        mentions.append(LawMention(match.start(), ref_key))
    return mentions


# @feature F3.1  find_effective_dates - lists stated dates of entry into force
# @tests   backend/tests/f3_versions/test_amendment_parser.py
# @demo    make demo F=F3.1
def find_effective_dates(sentence: str) -> list[str]:
    """List the dates of entry into force stated in a sentence.

    Inputs: masked sentence. Outputs: ISO dates. Raises ValueError on an impossible date.
    Example: find_effective_dates("à compter du 1er mai 2001") -> ["2001-05-01"]
    """
    dates = []
    for effect in _EFFECT_RE.finditer(sentence):
        match = _DATE_RE.match(sentence, effect.end())
        if match:
            month = _MONTHS[match[2].lower()]
            date = f"{match[3]}-{month:02d}-{int(match[1]):02d}"
            parse_iso_date(date)
            dates.append(date)
    return dates


# @feature F3.1  split_new_articles - splits a quote at its article headers
# @tests   backend/tests/f3_versions/test_amendment_parser.py
# @demo    make demo F=F3.1
def split_new_articles(quoted: str) -> list[tuple[str | None, str]]:
    """Split a quoted passage at its own "Art. N. —" headers.

    Inputs: quoted text. Outputs: (number or None, body) pairs.
    Example: split_new_articles("Art. 5. — Texte.") -> [("5", "Texte.")]
    """
    headers = list(_ITEM_HEADER_RE.finditer(quoted))
    if not headers:
        return [(None, join_wrapped_lines(quoted))]
    parts: list[tuple[str | None, str]] = []
    before = quoted[: headers[0].start()].strip()
    if before:
        parts.append((None, join_wrapped_lines(before)))
    ends = [header.start() for header in headers[1:]] + [len(quoted)]
    for header, end in zip(headers, ends, strict=True):
        body = join_wrapped_lines(quoted[header.end() : end])
        parts.append((normalize_number(header["number"]), body))
    return parts


# @feature F3.1  join_wrapped_lines - joins lines cut by the page layout
# @tests   backend/tests/f3_versions/test_amendment_parser.py
# @demo    make demo F=F3.1
def join_wrapped_lines(text: str) -> str:
    """Join lines cut by the page layout, keeping one line per paragraph.

    Inputs: text. Outputs: text where a line break means a new paragraph.
    Example: join_wrapped_lines("Le texte\\ncontinue.") -> "Le texte continue."
    """
    paragraphs: list[str] = []
    for line in (re.sub(r" +", " ", raw).strip() for raw in text.split("\n")):
        if not line:
            continue
        starts_new = bool(_ENUM_START_RE.match(line))
        if not paragraphs or starts_new or re.search(r"[.;:!?]$", paragraphs[-1]):
            paragraphs.append(line)
        else:
            paragraphs[-1] = f"{paragraphs[-1]} {line}"
    return "\n".join(paragraphs)


# @feature F3.1  is_complete_wording - tells whether a wording is printed in full
# @tests   backend/tests/f3_versions/test_amendment_parser.py
# @demo    make demo F=F3.1
def is_complete_wording(text: str) -> bool:
    """Tell whether a wording is printed in full, without dotted parts or an unread header.

    Inputs: body text. Outputs: bool. Example: is_complete_wording("a ..... b") -> False
    """
    starts_with_header = re.match(rf"\s*Art(?:icle)?\s*\.?\s*{NUMBER}", text, re.I) is not None
    return text.strip() != "" and not starts_with_header and not _INCOMPLETE_RE.search(text)
