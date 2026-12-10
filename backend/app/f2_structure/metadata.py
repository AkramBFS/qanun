"""Legal document metadata extraction: types, dates, authorities, and visas (Feature F2.3)."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from app.f1_collect.issue_splitter import parse_enactment_dates

_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_ARABIC_CHAR_RE = re.compile(r"[\u0600-\u06FF]")
_AR_VISA_RE = re.compile(r"^(?:بمقتضى|وبمقتضى|بناء\s+على|وبناء\s+على)\s+(.+)")
_FR_VISA_RE = re.compile(r"(?i)^(?:vu|consid[eé]rant)\s+(.+)")


# @feature F2.3  DocumentMetadata - metadata attributes for a segmented legal document
# @tests   backend/tests/f2_structure/test_metadata.py
# @demo    make demo F=F2.3
@dataclass(frozen=True)
class DocumentMetadata:
    """Standardized metadata headers and identifiers for a legal enactment.

    Inputs:
        doc_type: Normalized type code (e.g. 'loi', 'decret_executif').
        number: Canonical text number (e.g. '90-11').
        date_signed: ISO date string of promulgation.
        title: Official title or subject description.
        authority: Promulgating institution or signatory title.
        visas: List of cited legal precedents and constitutional grounds.

    Outputs:
        Immutable DocumentMetadata instance.

    Example:
        >>> meta = DocumentMetadata(
        ...     "loi", "90-11", "1990-04-21", "Relations de travail", "Président", []
        ... )
        >>> meta.number
        '90-11'
    """

    doc_type: str
    number: str | None
    date_signed: str | None
    title: str
    authority: str | None
    visas: list[str]


# @feature F2.3  parse_visas - extracts structured legal basis and visas from preamble
# @tests   backend/tests/f2_structure/test_metadata.py
# @demo    make demo F=F2.3
def parse_visas(lines: Sequence[str], *, lang: str = "fra") -> list[str]:
    """Extract individual legal visa statements from preamble lines.

    Inputs:
        lines: Sequence of preamble text lines.
        lang: Language ('ara' or 'fra').

    Outputs:
        List of cleaned visa text strings.

    Example:
        >>> visas = parse_visas(["Vu la Constitution ;", "Vu la loi n° 90-11 ;"])
        >>> len(visas)
        2
    """
    visa_re = _AR_VISA_RE if lang.startswith("ar") else _FR_VISA_RE
    visas: list[str] = []
    for line in lines:
        cleaned = line.strip()
        m = visa_re.match(cleaned)
        if m:
            visas.append(cleaned.rstrip(";,.").strip())
    return visas


def _detect_doc_type(first_block: str, lang: str) -> str:
    """Map enactment header keywords to schema-valid legal_text.kind values."""
    if lang.startswith("ar"):
        if "دستور" in first_block:
            return "constitution"
        if "أمر" in first_block or "امر" in first_block:
            return "ordonnance"
        if "مرسوم تشريعي" in first_block:
            return "decret_legislatif"
        if "مرسوم رئاسي" in first_block:
            return "decret_presidentiel"
        if "مرسوم تنفيذي" in first_block or "مرسوم" in first_block:
            return "decret_executif"
        if "قانون" in first_block:
            return "loi"
        if "قرار" in first_block:
            return "arrete"
        if "منشور" in first_block or "تعليمة" in first_block:
            return "circulaire"
        return "other"

    fb = first_block.lower()
    if "constitution" in fb:
        return "constitution"
    if "ordonnance" in fb:
        return "ordonnance"
    if "décret législatif" in fb or "decret legislatif" in fb:
        return "decret_legislatif"
    if "décret présidentiel" in fb or "decret presidentiel" in fb:
        return "decret_presidentiel"
    if "décret exécutif" in fb or "decret executif" in fb or "décret" in fb or "decret" in fb:
        return "decret_executif"
    if "loi" in fb:
        return "loi"
    if "arrêté" in fb or "arrete" in fb:
        return "arrete"
    if "circulaire" in fb:
        return "circulaire"
    return "other"


def _detect_authority(lines: Sequence[str], lang: str) -> str | None:
    """Detect promulgating authority line in French or Arabic header/preamble."""
    head = " ".join(lines[:15])
    if lang.startswith("ar"):
        for marker in ("رئيس الجمهورية", "رئيس الدولة", "رئيس الحكومة", "الوزير الأول"):
            if marker in head:
                return marker
        return None
    for marker in (
        "Le Président de la République",
        "Le Président de l'Etat",
        "Le Chef du Gouvernement",
        "Le Premier ministre",
    ):
        if marker.lower() in head.lower():
            return marker
    return None


def _extract_number(first_block: str) -> str | None:
    """Extract normalized enactment number (e.g. '90-11') from FR/AR header block."""
    normalized = first_block.translate(_AR_DIGITS)
    m_num = re.search(
        r"(?:n[°ºo.]?|رقم)\s*[:：]?\s*([0-9OlI]{1,3})\s*[-–—/]\s*([0-9OlI]{1,3})",
        normalized,
        re.IGNORECASE,
    )
    if not m_num:
        return None
    n1 = m_num.group(1).replace("O", "0").replace("o", "0").replace("l", "1").replace("I", "1")
    n2 = m_num.group(2).replace("O", "0").replace("o", "0").replace("l", "1").replace("I", "1")
    return f"{n1}-{n2}"


def _header_lines(lines: Sequence[str]) -> str:
    """Join initial title/header lines before preamble visas begin."""
    collected: list[str] = []
    for line in lines[:5]:
        stripped = line.strip()
        if not stripped:
            continue
        if _FR_VISA_RE.match(stripped) or _AR_VISA_RE.match(stripped):
            break
        collected.append(stripped)
    return " ".join(collected) if collected else " ".join(lines[:5])


# @feature F2.3  extract_document_metadata - extracts legal metadata, authority, dates and visas
# @tests   backend/tests/f2_structure/test_metadata.py
# @demo    make demo F=F2.3
def extract_document_metadata(
    lines: Sequence[str],
    *,
    lang: str = "fra",
) -> DocumentMetadata:
    """Analyze initial lines of an enactment to extract type, number, dates, and visas.

    Inputs:
        lines: Initial text lines of the document.
        lang: Language identifier ('fra' or 'ara').

    Outputs:
        DocumentMetadata containing parsed statutory headers.

    Example:
        >>> line = "Loi n° 90-11 du 21 avril 1990 relative aux relations de travail"
        >>> meta = extract_document_metadata([line])
        >>> meta.number
        '90-11'
    """
    header_block = _header_lines(lines)
    first_block = " ".join(lines[:5])
    dates = parse_enactment_dates(header_block, lang=lang)
    if dates.get("gregorian") is None:
        dates = parse_enactment_dates(first_block, lang=lang)
    num = _extract_number(header_block) or _extract_number(first_block)
    doc_type = _detect_doc_type(header_block, lang)
    authority = _detect_authority(lines, lang)

    title_match = re.search(
        r"(?:relative?\s+aux?|portant|fixant|modifiant|compl[eé]tant)\s+([^\n;]+)",
        header_block,
        re.IGNORECASE,
    )
    title = title_match.group(0).strip() if title_match else (lines[0].strip() if lines else "")
    visas = parse_visas(lines[:50], lang=lang)

    return DocumentMetadata(
        doc_type=doc_type,
        number=num,
        date_signed=dates.get("gregorian"),
        title=title[:200],
        authority=authority,
        visas=visas,
    )


def _build_parser() -> argparse.ArgumentParser:
    """Create CLI parser for document metadata extraction."""
    parser = argparse.ArgumentParser(description="Extract metadata from legal text.")
    parser.add_argument("--file", type=Path, required=True, help="Input text or json file")
    parser.add_argument("--lang", default="fra", choices=["fra", "ara"], help="Language")
    return parser


# @feature F2.3  main - CLI entrypoint for legal text metadata extraction
# @tests   backend/tests/f2_structure/test_metadata.py
# @demo    make demo F=F2.3
def main(argv: list[str] | None = None) -> int:
    """Extract and print metadata from target legal file.

    Inputs:
        argv: Optional arguments list.

    Outputs:
        0 on success, non-zero on error.

    Example:
        >>> main(["--file", "data/interim/ocr/final_fr/final_page_001.txt"])
        0
    """
    args = _build_parser().parse_args(argv if argv is not None else sys.argv[1:])
    target_file = args.file
    if not target_file.is_file():
        print(f"Error: file not found: {target_file}")
        return 1

    content = target_file.read_text(encoding="utf-8")
    lines = content.splitlines()
    meta = extract_document_metadata(lines, lang=args.lang)

    print(
        json.dumps(
            {
                "doc_type": meta.doc_type,
                "number": meta.number,
                "date_signed": meta.date_signed,
                "title": meta.title,
                "visas_count": len(meta.visas),
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
