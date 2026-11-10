"""Text normalization and header/footer removal for legal documents (Feature F2.1)."""

import difflib
import re
import unicodedata
from dataclasses import dataclass

from app.f1_collect.pdf_text import PageText
from app.f2_structure.models import RemovedLine
from app.f2_structure.patterns import (
    ARTICLE_BARE_RE,
    ARTICLE_HEADER_RE,
    BARE_MARKER_RE,
    HEADING_RE,
    PAGE_NUMBER_RES,
)

_LIGATURE_MAP = {
    "\ufb00": "ff",
    "\ufb01": "fi",
    "\ufb02": "fl",
    "\ufb03": "ffi",
    "\ufb04": "ffl",
}


# @feature F2.1 Line - normalized text line with associated page number
# @tests   backend/tests/f2_structure/test_normalize.py
# @demo    make demo F=F2.1
@dataclass(frozen=True)
class Line:
    """Immutable representation of a normalized text line.

    Inputs:
        text: Normalized line string content.
        page: 1-based source PDF page number.

    Outputs:
        Line instance.

    Example:
        >>> line = Line(text="Article 1", page=2)
        >>> line.page
        2
    """

    text: str
    page: int


def _clean_line_characters(raw_text: str) -> str:
    """Apply NFC, whitespace replacements, soft hyphen deletion, and ligature expansions."""
    text = unicodedata.normalize("NFC", raw_text)
    text = text.replace("\u00a0", " ").replace("\u202f", " ").replace("\u2009", " ")
    text = text.replace("\u00ad", "").replace("\u200b", "")
    for lig, rep in _LIGATURE_MAP.items():
        text = text.replace(lig, rep)
    return text


def _rejoin_split_headers(lines: list[str]) -> list[str]:
    """Rejoin an article header whose separator wrapped to the beginning of the next line."""
    rejoined: list[str] = []
    skip_next = False
    for i, line in enumerate(lines):
        if skip_next:
            skip_next = False
            continue
        if i + 1 < len(lines) and ARTICLE_BARE_RE.match(line):
            nxt = lines[i + 1]
            if re.match(r"^[-–—:.]\s*[A-Za-zÀ-ÖØ-öø-ÿ]", nxt):
                merged = f"{line} {nxt}"
                if ARTICLE_HEADER_RE.match(merged):
                    rejoined.append(merged)
                    skip_next = True
                    continue
        rejoined.append(line)
    return rejoined


def _clean_page_lines(page_text: str) -> list[str]:
    """Split page into lines, clean characters, strip, and collapse blank lines."""
    raw_lines = page_text.splitlines()
    cleaned_lines: list[str] = []
    for raw in raw_lines:
        cleaned = _clean_line_characters(raw)
        stripped = re.sub(r"[ \t]+", " ", cleaned).strip()
        cleaned_lines.append(stripped)

    # Collapse consecutive blank lines
    collapsed: list[str] = []
    prev_blank = False
    for line in cleaned_lines:
        if line == "":
            if not prev_blank:
                collapsed.append("")
                prev_blank = True
        else:
            collapsed.append(line)
            prev_blank = False
    return _rejoin_split_headers(collapsed)


def _zone_key(text: str) -> str:
    """Generate normalized key replacing digits with # for zone comparison."""
    s = text.lower()
    s = re.sub(r"\d", "#", s)
    return re.sub(r"\s+", " ", s).strip()


def _is_strict_header(text: str) -> bool:
    """Check whether a line matches article header pattern with non-empty rest."""
    m = ARTICLE_HEADER_RE.match(text)
    return bool(m and m.group("rest").strip())


def _is_protected(text: str) -> bool:
    """Check whether a line is a strict article header or heading that must never be removed."""
    return bool(_is_strict_header(text) or HEADING_RE.match(text))


def _count_strict_headers(cleaned_per_page: list[list[str]]) -> int:
    """Count lines across all pages matching ARTICLE_HEADER_RE with non-empty rest."""
    return sum(1 for lines in cleaned_per_page for line in lines if _is_strict_header(line))


def _filter_line(
    text: str,
    idx: int,
    zone: set[int],
    page: int,
    repeated_keys: set[str],
    remove_bare: bool,
) -> tuple[Line | None, RemovedLine | None]:
    """Determine whether to retain a line or record it as a removed line."""
    if not text:
        return Line(text=text, page=page), None

    if BARE_MARKER_RE.match(text):
        if remove_bare:
            return None, RemovedLine(page=page, text=text, reason="running_article_marker")
        return Line(text=text, page=page), None

    if _is_protected(text):
        return Line(text=text, page=page), None

    if idx in zone:
        k = _zone_key(text)
        if k in repeated_keys:
            return None, RemovedLine(page=page, text=text, reason="repeated_header_footer")
        if any(difflib.SequenceMatcher(None, k, fk).ratio() >= 0.9 for fk in repeated_keys):
            return None, RemovedLine(page=page, text=text, reason="repeated_header_footer_fuzzy")
        if any(pat.match(text) for pat in PAGE_NUMBER_RES):
            return None, RemovedLine(page=page, text=text, reason="page_number")

    return Line(text=text, page=page), None


# @feature F2.1 normalize_pages - clean text and filter headers/footers
# @tests   backend/tests/f2_structure/test_normalize.py
# @demo    make demo F=F2.1
def normalize_pages(pages: list[PageText]) -> tuple[list[Line], list[RemovedLine]]:
    """Clean pages, collapse whitespace, and strip repeated headers and page numbers in zone lines.

    Inputs:
        pages: List of extracted PageText objects.

    Outputs:
        Tuple of (retained Line objects, list of RemovedLine objects).

    Example:
        >>> p = [PageText(number=1, text="Art. 1 - Texte")]
        >>> lines, removed = normalize_pages(p)
        >>> len(lines)
        1
    """
    cleaned_per_page: list[list[str]] = [_clean_page_lines(p.text) for p in pages]
    zone_indices_per_page: list[set[int]] = []
    key_page_occurrences: dict[str, set[int]] = {}

    for page_idx, lines in enumerate(cleaned_per_page):
        non_empty = [i for i, line in enumerate(lines) if line != ""]
        zone = set(non_empty if len(non_empty) <= 6 else non_empty[:3] + non_empty[-3:])
        zone_indices_per_page.append(zone)

        for i in zone:
            k = _zone_key(lines[i])
            if k:
                key_page_occurrences.setdefault(k, set()).add(page_idx)

    # Threshold: at least max(3, 30% of pages)
    min_pages = max(3.0, 0.30 * len(pages))
    repeated_keys = {k for k, p_set in key_page_occurrences.items() if len(p_set) >= min_pages}
    remove_bare = _count_strict_headers(cleaned_per_page) >= 20

    result_lines: list[Line] = []
    removed_lines: list[RemovedLine] = []

    for page_obj, lines, zone in zip(pages, cleaned_per_page, zone_indices_per_page, strict=True):
        pno = page_obj.number
        for idx, line_text in enumerate(lines):
            line_out, removed = _filter_line(line_text, idx, zone, pno, repeated_keys, remove_bare)
            if removed:
                removed_lines.append(removed)
            if line_out is not None:
                result_lines.append(line_out)

    return result_lines, removed_lines
