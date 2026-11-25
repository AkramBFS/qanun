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
            visas.append(cleaned.rstrip(";,."))
    return visas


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
    first_block = " ".join(lines[:5])
    dates = parse_enactment_dates(first_block, lang=lang)

    num: str | None = None
    doc_type = "document"
    m_num = re.search(r"n[°o.]?\s*([0-9OlI٠-٩]{1,3}[-–—/][0-9OlI٠-٩]{1,3})", first_block)
    if m_num:
        num = m_num.group(1).replace("O", "0").replace("o", "0").replace("l", "1").replace("I", "1")

    if lang.startswith("ar"):
        if "قانون" in first_block:
            doc_type = "loi"
        elif "مرسوم" in first_block:
            doc_type = "decret"
        elif "قرار" in first_block:
            doc_type = "arrete"
    else:
        fb_lower = first_block.lower()
        if "loi" in fb_lower:
            doc_type = "loi"
        elif "decret" in fb_lower or "décret" in fb_lower:
            doc_type = "decret"
        elif "arrete" in fb_lower or "arrêté" in fb_lower:
            doc_type = "arrete"

    title_match = re.search(r"(?:relative?\s+aux?|portant)\s+([^\n;]+)", first_block, re.IGNORECASE)
    title = title_match.group(0).strip() if title_match else (lines[0] if lines else "")

    visas = parse_visas(lines[:50], lang=lang)

    return DocumentMetadata(
        doc_type=doc_type,
        number=num,
        date_signed=dates.get("gregorian"),
        title=title[:200],
        authority=None,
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
