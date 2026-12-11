"""F1.5 Gazette splitter.

Uses broad line-by-line heading detection while preserving the original
extracted text. Independent from the F1.4 issue_splitter implementation.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from app.f1_collect.pdf_text import PageText


# @feature F1.5  F1_5LegalEnactment - gazette enactment record produced by line-level splitter
# @tests   backend/tests/f1_collect/test_collection_pipeline.py
# @demo    make demo F=F1.5
@dataclass(frozen=True)
class F1_5LegalEnactment:
    """Frozen enactment record extracted by split_gazette_f1_5.

    Inputs: doc_id, type_code, type_label, number, title, date_signed, pages, raw_text.
    Outputs: F1_5LegalEnactment instance.
    Example: F1_5LegalEnactment("01_90-11", "law", "Loi", "90-11", "Loi", None, 1, 1, "...")
    """

    doc_id: str
    type_code: str
    type_label: str
    number: str | None
    title: str
    date_signed: str | None
    start_page: int
    end_page: int
    raw_text: str


# Specific types must come before their more general forms.
AR_TYPES = [
    (r"قرار\s+وزاري\s+مشترك", "joint_ministerial_order", "قرار وزاري مشترك"),
    (r"مرسوم\s+رئاسي", "presidential_decree", "مرسوم رئاسي"),
    (r"مرسوم\s+تنفيذي", "executive_decree", "مرسوم تنفيذي"),
    (r"مرسوم\s+تشريعي", "legislative_decree", "مرسوم تشريعي"),
    (r"قانون\s+عضوي", "organic_law", "قانون عضوي"),
    (r"قرار\s+وزاري", "ministerial_order", "قرار وزاري"),
    (r"قرار", "decision", "قرار"),
    (r"قانون", "law", "قانون"),
    (r"أمر|امر", "ordinance", "أمر"),
]

FR_TYPES = [
    (r"arrêté\s+interministériel", "joint_ministerial_order", "Arrêté interministériel"),
    (r"arrêté\s+ministériel", "ministerial_order", "Arrêté ministériel"),
    (r"décret\s+présidentiel", "presidential_decree", "Décret présidentiel"),
    (r"décret\s+exécutif", "executive_decree", "Décret exécutif"),
    (r"décret\s+législatif", "legislative_decree", "Décret législatif"),
    (r"loi\s+organique", "organic_law", "Loi organique"),
    (r"ordonnance", "ordinance", "Ordonnance"),
    (r"décision", "decision", "Décision"),
    (r"arrêté", "order", "Arrêté"),
    (r"loi", "law", "Loi"),
]

_ARABIC_DIGITS = str.maketrans(
    "٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹",
    "01234567890123456789",
)

_DIACRITICS = re.compile(r"[\u064B-\u065F\u0670\u0640]")
_SPACES = re.compile(r"\s+")

_AR_SIGN_RE = re.compile(r"^\s*حرر\s+بالجزائر\b")
_FR_SIGN_RE = re.compile(r"(?i)^\s*Fait\s+[àa]\s+Alger\b")

_FR_MONTHS = {
    "janvier": 1,
    "février": 2,
    "fevrier": 2,
    "mars": 3,
    "avril": 4,
    "mai": 5,
    "juin": 6,
    "juillet": 7,
    "août": 8,
    "aout": 8,
    "septembre": 9,
    "octobre": 10,
    "novembre": 11,
    "décembre": 12,
    "decembre": 12,
}

_AR_MONTHS = {
    "جانفي": 1,
    "يناير": 1,
    "فيفري": 2,
    "فبراير": 2,
    "مارس": 3,
    "افريل": 4,
    "أفريل": 4,
    "ابريل": 4,
    "أبريل": 4,
    "ماي": 5,
    "مايو": 5,
    "جوان": 6,
    "يونيو": 6,
    "جويلية": 7,
    "يوليو": 7,
    "اوت": 8,
    "أوت": 8,
    "غشت": 8,
    "اغسطس": 8,
    "أغسطس": 8,
    "سبتمبر": 9,
    "شتنبر": 9,
    "اكتوبر": 10,
    "أكتوبر": 10,
    "نوفمبر": 11,
    "ديسمبر": 12,
}


def _normalize(text: str) -> str:
    """Normalize text for matching without changing stored source text."""
    text = unicodedata.normalize("NFKC", text)
    text = text.translate(_ARABIC_DIGITS)
    text = _DIACRITICS.sub("", text)
    text = text.replace("ـ", "")
    text = _SPACES.sub(" ", text)
    return text.strip()


def _type_info(text: str, lang: str):
    """Identify a legal type only when it starts the candidate heading."""
    normalized = _normalize(text)
    patterns = AR_TYPES if lang.lower().startswith("ar") else FR_TYPES

    for pattern, code, label in patterns:
        match = re.match(
            rf"^\s*(?:{pattern})(?=\s|$|[،,:;.-])",
            normalized,
            re.IGNORECASE,
        )
        if match:
            return code, label

    return None


def _extract_number(text: str, lang: str) -> str | None:
    normalized = _normalize(text)

    if lang.lower().startswith("ar"):
        patterns = [
            r"(?:رقم)\s*[:：]?\s*(\d{1,4})\s*[-–—/]\s*(\d{1,4})",
            r"(?:رقم)\s*[:：]?\s*(\d{1,4})\s*[/]\s*(\d{1,4})",
        ]
    else:
        patterns = [
            r"n\s*[°ºo.]?\s*[:.]?\s*(\d{1,4})\s*[-–—/]\s*(\d{1,4})",
        ]

    for pattern in patterns:
        match = re.search(pattern, normalized, re.IGNORECASE)
        if match:
            return f"{match.group(1)}-{match.group(2)}"

    return None


def _extract_date(text: str, lang: str) -> str | None:
    """Extract a Gregorian date when it is explicitly present."""
    normalized = _normalize(text)

    # Numeric dates: 21/04/1990 or 21-04-1990.
    match = re.search(
        r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b",
        normalized,
    )
    if match:
        day, month, year = map(int, match.groups())
        if 1 <= day <= 31 and 1 <= month <= 12:
            return f"{year:04d}-{month:02d}-{day:02d}"

    if lang.lower().startswith("ar"):
        match = re.search(
            r"(\d{1,2}|اول)\s+([^\s]+)\s+(?:سنة\s*)?(\d{4})",
            normalized,
        )
        if match:
            day_raw, month_name, year = match.groups()
            day = 1 if day_raw == "اول" else int(day_raw)
            month = _AR_MONTHS.get(month_name)
            if month and 1 <= day <= 31:
                return f"{int(year):04d}-{month:02d}-{day:02d}"

    else:
        match = re.search(
            r"(?i)\b(?:du|en date du)\s+(\d{1,2}|1er)\s+([a-zéèêûôàùç]+)\s+(\d{4})\b",
            normalized,
        )
        if match:
            day_raw, month_name, year = match.groups()
            day = 1 if day_raw.lower() == "1er" else int(day_raw)
            month = _FR_MONTHS.get(month_name.lower())
            if month and 1 <= day <= 31:
                return f"{int(year):04d}-{month:02d}-{day:02d}"

    return None


def _build_line_stream(pages: list[PageText] | tuple[PageText, ...]):
    """Keep every non-empty line and its original page number."""
    lines = []

    for page in pages:
        for line in page.text.splitlines():
            original = line.strip()
            if original:
                lines.append((page.number, original))

    return lines


# @feature F1.5  split_gazette_f1_5 - splits gazette pages into enactments for F1.5 filtering
# @tests   backend/tests/f1_collect/test_collection_pipeline.py
# @demo    make demo F=F1.5
def split_gazette_f1_5(
    pages: list[PageText] | tuple[PageText, ...],
    *,
    lang: str = "ara",
) -> list[F1_5LegalEnactment]:
    """Split a Gazette into legal enactments using line-by-line detection.

    Inputs: ordered PageText sequence and language code ('ara' or 'fra').
    Outputs: list of F1_5LegalEnactment records.
    Example: split_gazette_f1_5([PageText(1, "Loi n° 90-11 du 21 avril 1990...")], lang="fra")
    """

    if not pages:
        return []

    lines = _build_line_stream(pages)

    if not lines:
        return []

    sign_re = _AR_SIGN_RE if lang.lower().startswith("ar") else _FR_SIGN_RE

    boundaries = []

    # Examine every line, not only the first lines of each page.
    # Joining up to four lines supports headings broken by PDF extraction/OCR.
    for position, (page_number, original_line) in enumerate(lines):
        joined_parts = [original_line]

        for next_position in range(position + 1, min(position + 4, len(lines))):
            # Do not join lines belonging to another page.
            if lines[next_position][0] != page_number:
                break
            joined_parts.append(lines[next_position][1])

        heading_text = " ".join(joined_parts)
        info = _type_info(heading_text, lang)

        if info is None:
            continue

        code, label = info
        number = _extract_number(heading_text, lang)
        date = _extract_date(heading_text, lang)

        boundaries.append(
            {
                "index": position,
                "page": page_number,
                "type_code": code,
                "type_label": label,
                "number": number,
                "title": heading_text[:200],
                "date": date,
            }
        )

    if not boundaries:
        return []

    enactments = []

    for boundary_index, boundary in enumerate(boundaries):
        start = boundary["index"]
        end = (
            boundaries[boundary_index + 1]["index"]
            if boundary_index + 1 < len(boundaries)
            else len(lines)
        )

        # Preserve the previous splitter's signing-line stopping behavior.
        for candidate_index in range(start, end):
            if sign_re.search(lines[candidate_index][1]):
                end = min(candidate_index + 3, end)
                break

        segment = lines[start:end]

        if not segment:
            continue

        number = boundary["number"]
        slug = (
            number.replace("/", "-") if number else f"{boundary['type_code']}_{boundary_index + 1}"
        )

        enactments.append(
            F1_5LegalEnactment(
                doc_id=f"{len(enactments) + 1:02d}_{slug}",
                type_code=boundary["type_code"],
                type_label=boundary["type_label"],
                number=number,
                title=boundary["title"],
                date_signed=boundary["date"],
                start_page=segment[0][0],
                end_page=segment[-1][0],
                raw_text="\n".join(line for _, line in segment),
            )
        )

    return enactments
