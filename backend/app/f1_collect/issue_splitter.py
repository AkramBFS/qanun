"""Issue splitting: segment a Journal officiel issue into legal enactments (Feature F1.4)."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

from app.f1_collect.pdf_text import PageText

# French legal types
FRENCH_TYPES: list[tuple[str, str, str]] = [
    ("joint_ministerial_order", "Arrêté interministériel", r"arr[eê]t[eé]\s+interminist[eé]riel"),
    ("ministerial_order", "Arrêté ministériel", r"arr[eê]t[eé]\s+minist[eé]riel|arr[eê]t[eé]"),
    ("organic_law", "Loi organique", r"loi\s+organique"),
    ("legislative_decree", "Décret législatif", r"d[eé]cret\s+l[eé]gislatif"),
    ("presidential_decree", "Décret présidentiel", r"d[eé]cret\s+pr[eé]sidentiel"),
    ("executive_decree", "Décret exécutif", r"d[eé]cret\s+ex[eé]cutif"),
    ("ordinance", "Ordonnance", r"ordonnance"),
    ("decision", "Décision", r"d[eé]cision"),
    ("proclamation", "Proclamation", r"proclamation"),
    ("law", "Loi", r"loi"),
]

# Arabic legal types
ARABIC_TYPES: list[tuple[str, str, str]] = [
    ("joint_ministerial_order", "قرار وزاري مشترك", r"قرار\s+وزاري\s+مشترك"),
    ("ministerial_order", "قرار وزاري", r"قرار\s+وزاري|قرار"),
    ("organic_law", "قانون عضوي", r"قانون\s+عضوي"),
    ("presidential_decree", "مرسوم رئاسي", r"مرسوم\s+رئاسي"),
    ("executive_decree", "مرسوم تنفيذي", r"مرسوم\s+تنفيذي"),
    ("ordinance", "أمر", r"أمر|امر"),
    ("decision", "قرار", r"قرار"),
    ("law", "قانون", r"قانون"),
]

_FR_SIGN_RE = re.compile(r"(?i)^\s*Fait\s+[àa]\s+Alger\b")
_AR_SIGN_RE = re.compile(r"^\s*حرر\s+بالجزائر\b")

_FR_GREG_MONTHS = {
    "janvier": 1,
    "fevrier": 2,
    "février": 2,
    "mars": 3,
    "avril": 4,
    "mai": 5,
    "juin": 6,
    "juillet": 7,
    "aout": 8,
    "août": 8,
    "septembre": 9,
    "octobre": 10,
    "novembre": 11,
    "decembre": 12,
    "décembre": 12,
}
_AR_GREG_MONTHS = {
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
_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_AR_DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670\u0640]")


# @feature F1.4  LegalEnactment - discrete legal text identified within a gazette issue
# @tests   backend/tests/f1_collect/test_issue_splitter.py
# @demo    make demo F=F1.4
@dataclass(frozen=True)
class LegalEnactment:
    """Individual legal text (loi, décret, arrêté) extracted from a gazette issue.

    Inputs:
        doc_id: Canonical identifier like '01_law_90_11'.
        type_code: Category code (e.g. 'law', 'executive_decree').
        type_label: Localized category title.
        number: Official text number (e.g. '90-11') or None.
        title: Short title or subject summary.
        date_signed: ISO date string of promulgation or signature.
        start_page: 1-based page index where the enactment starts.
        end_page: 1-based page index where the enactment ends.
        raw_text: Full textual body of the enactment.

    Outputs:
        Immutable LegalEnactment instance.

    Example:
        >>> le = LegalEnactment(
        ...     "01_loi_90_11", "law", "Loi", "90-11", "relations", "1990-04-21", 2, 8, "..."
        ... )
        >>> le.number
        '90-11'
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


# @feature F1.4  parse_enactment_dates - extracts Hijri and Gregorian dates from enactment title
# @tests   backend/tests/f1_collect/test_issue_splitter.py
# @demo    make demo F=F1.4
def parse_enactment_dates(text: str, *, lang: str = "fra") -> dict[str, str | None]:
    """Parse signature or promulgation dates from enactment title text.

    Inputs:
        text: Heading or title text.
        lang: Language ('ara' or 'fra').

    Outputs:
        Dictionary with 'gregorian' (ISO format YYYY-MM-DD or None) and 'hijri'.

    Example:
        >>> d = parse_enactment_dates("du 21 avril 1990", lang="fra")
        >>> d["gregorian"]
        '1990-04-21'
    """
    if lang.startswith("ar"):
        norm_text = _AR_DIACRITICS_RE.sub("", text).translate(_AR_DIGITS)
        m_greg = re.search(
            r"(\d{1,2}|اول|أول)\s+([^\s،,;]+)\s+(?:سنة\s*)?(\d{4})",
            norm_text,
        )
        if m_greg:
            day_str, month_name, year_str = m_greg.group(1), m_greg.group(2), m_greg.group(3)
            day = 1 if day_str in ("اول", "أول") else int(day_str)
            month = _AR_GREG_MONTHS.get(month_name)
            if month and 1 <= day <= 31:
                return {"gregorian": f"{int(year_str):04d}-{month:02d}-{day:02d}", "hijri": None}
        return {"gregorian": None, "hijri": None}

    for m_fr in re.finditer(
        r"(?i)\b(?:du|au)\s+(\d{1,2}|1er)\s+([a-zéèêûô]+)\s+(\d{4})\b",
        text,
    ):
        day_raw, month_name, year_str = m_fr.group(1), m_fr.group(2).lower(), m_fr.group(3)
        day = 1 if day_raw.lower() == "1er" else int(day_raw)
        month = _FR_GREG_MONTHS.get(month_name)
        if month and 1 <= day <= 31:
            return {"gregorian": f"{int(year_str):04d}-{month:02d}-{day:02d}", "hijri": None}
    return {"gregorian": None, "hijri": None}


def _clean_number(raw_num: str | None) -> str | None:
    """Normalize OCR-confused digits and separators in enactment numbers."""
    if not raw_num:
        return None
    cleaned = raw_num.translate(_AR_DIGITS)
    cleaned = cleaned.replace("O", "0").replace("o", "0").replace("l", "1").replace("I", "1")
    parts = re.split(r"\s*[-–—/]\s*", cleaned.strip())
    if len(parts) == 2 and parts[0] and parts[1]:
        return f"{parts[0]}-{parts[1]}"
    return cleaned.strip()


_SIGNER_RE = re.compile(r"\b[A-ZÀ-Ý]{3,}\b")


def _signature_end(line_stream: list[tuple[int, str]], sign_idx: int, end_idx: int) -> int:
    """Return the index just after the signature block that starts at sign_idx.

    The block keeps at most two lines after "Fait à Alger" (date, signer) and stops after
    the first line holding a surname in capitals, such as "Chadli BENDJEDID.".
    Example: ["Fait à Alger, le 21 avril 1990.", "Chadli BENDJEDID.", "Texte"] -> 2
    """
    limit = min(sign_idx + 3, end_idx)
    for idx in range(sign_idx + 1, limit):
        if _SIGNER_RE.search(line_stream[idx][1]):
            return idx + 1
    return limit


def _match_enactment_type(line: str, lang: str) -> tuple[str, str, str | None] | None:
    """Identify if line starts a new legal enactment and extract its type and number."""
    if lang.startswith("ar"):
        norm_line = _AR_DIACRITICS_RE.sub("", line).translate(_AR_DIGITS)
        for code, label, pattern in ARABIC_TYPES:
            m = re.search(
                rf"^\s*(?:{pattern})(?=\s|$|[،,:;.-])"
                r"(?:\s+(?:رقم\s*)?([0-9]{1,4}\s*[-–—/]\s*[0-9]{1,4}))?",
                norm_line,
            )
            if m:
                return code, label, _clean_number(m.group(1))
        return None

    # Require uppercase start and reject preamble visa wraps ending with ';'.
    stripped = line.lstrip()
    if not stripped or not stripped[0].isupper() or stripped.rstrip().endswith(";"):
        return None
    for code, label, pattern in FRENCH_TYPES:
        m = re.search(
            rf"(?i)^\s*({pattern})\b"
            r"(?:\s+n[°ºo.]?\s*([0-9OlI]{1,4}\s*[-–—/]\s*[0-9OlI]{1,4}))?",
            stripped,
        )
        if m:
            num = _clean_number(m.group(2))
            has_date_or_title = bool(re.search(r"(?i)\bdu\s+(\d{1,2}|1er)\b", stripped))
            if num is not None or has_date_or_title or len(stripped) <= 120:
                return code, label, num
    return None


# @feature F1.4  split_gazette - segments a gazette issue into distinct legal enactments
# @tests   backend/tests/f1_collect/test_issue_splitter.py
# @demo    make demo F=F1.4
def split_gazette(
    pages: Sequence[PageText],
    *,
    lang: str = "fra",
) -> list[LegalEnactment]:
    """Segment extracted pages of an official gazette issue into discrete legal texts.

    Inputs:
        pages: Sequence of PageText objects in reading order.
        lang: Language identifier ('fra' or 'ara').

    Outputs:
        List of LegalEnactment objects representing distinct statutes/decrees.

    Example:
        >>> txt = "Loi n° 90-11 du 21 avril 1990\\nFait à Alger"
        >>> enactments = split_gazette([PageText(number=1, text=txt)])
        >>> len(enactments)
        1
    """
    if not pages:
        return []

    sign_re = _AR_SIGN_RE if lang.startswith("ar") else _FR_SIGN_RE
    enactments: list[LegalEnactment] = []

    # Flatten lines with page origin
    line_stream: list[tuple[int, str]] = []
    for p in pages:
        for ln in p.text.splitlines():
            stripped = ln.strip()
            if stripped:
                line_stream.append((p.number, stripped))

    boundaries: list[dict[str, Any]] = []
    for idx, (p_num, line) in enumerate(line_stream):
        match = _match_enactment_type(line, lang)
        if match is not None:
            code, label, num = match
            boundaries.append(
                {
                    "line_idx": idx,
                    "page": p_num,
                    "type_code": code,
                    "type_label": label,
                    "number": num,
                    "first_line": line,
                }
            )

    if not boundaries:
        # Fallback: treat entire stream as one single unnamed enactment
        full_text = "\n".join(ln for _, ln in line_stream)
        return [
            LegalEnactment(
                doc_id="01_document",
                type_code="unknown",
                type_label="Document",
                number=None,
                title="",
                date_signed=None,
                start_page=pages[0].number,
                end_page=pages[-1].number,
                raw_text=full_text,
            )
        ]

    for b_idx, b in enumerate(boundaries):
        start_idx = b["line_idx"]
        end_idx = (
            boundaries[b_idx + 1]["line_idx"] if b_idx + 1 < len(boundaries) else len(line_stream)
        )

        # Look for signing line before the next boundary
        for cand_idx in range(start_idx, end_idx):
            if sign_re.search(line_stream[cand_idx][1]):
                end_idx = _signature_end(line_stream, cand_idx, end_idx)
                break

        segment_lines = line_stream[start_idx:end_idx]
        text_block = "\n".join(ln for _, ln in segment_lines)
        header_lines: list[str] = []
        for _, ln in segment_lines[:6]:
            if re.match(r"^[—–-]{3,}$", ln) or re.match(
                r"(?i)^(Le Pr[eé]sident|Le Premier ministre|Le Chef du Gouvernement|"
                r"Vu |Art(?:icle)?\.?\s*1)",
                ln,
            ):
                break
            header_lines.append(ln)
        header_block = " ".join(header_lines) or b["first_line"]
        dates = parse_enactment_dates(header_block, lang=lang)
        doc_slug = b["number"].replace("/", "-") if b["number"] else f"{b['type_code']}_{b_idx + 1}"
        doc_id = f"{b_idx + 1:02d}_{doc_slug}"

        enactments.append(
            LegalEnactment(
                doc_id=doc_id,
                type_code=b["type_code"],
                type_label=b["type_label"],
                number=b["number"],
                title=re.sub(r"\s+", " ", header_block).strip()[:280],
                date_signed=dates["gregorian"],
                start_page=segment_lines[0][0],
                end_page=segment_lines[-1][0],
                raw_text=text_block,
            )
        )

    return enactments


def _build_parser() -> argparse.ArgumentParser:
    """Create CLI parser for gazette issue splitting."""
    parser = argparse.ArgumentParser(description="Split gazette OCR pages into legal enactments.")
    parser.add_argument(
        "--input-dir", type=Path, required=True, help="Directory containing page text files"
    )
    parser.add_argument(
        "--out-dir", type=Path, default=Path("data/interim/structured"), help="Output directory"
    )
    parser.add_argument("--lang", default="fra", choices=["fra", "ara"], help="Language edition")
    return parser


# @feature F1.4  main - CLI entrypoint for gazette issue splitting
# @tests   backend/tests/f1_collect/test_issue_splitter.py
# @demo    make demo F=F1.4
def main(argv: list[str] | None = None) -> int:
    """Run gazette issue splitter over a directory of page text files.

    Inputs:
        argv: Optional arguments list.

    Outputs:
        0 on success, non-zero on error.

    Example:
        >>> main(["--input-dir", "data/interim/ocr/final_fr", "--lang", "fra"])
        0
    """
    args = _build_parser().parse_args(argv if argv is not None else sys.argv[1:])
    in_dir = args.input_dir
    out_dir = args.out_dir
    if not in_dir.is_dir():
        print(f"Error: input directory does not exist: {in_dir}")
        return 1

    files = sorted(in_dir.glob("*.txt"))
    if not files:
        print(f"No text files found in {in_dir}")
        return 1

    pages: list[PageText] = []
    for idx, f in enumerate(files, 1):
        content = f.read_text(encoding="utf-8")
        pages.append(PageText(number=idx, text=content))

    enactments = split_gazette(pages, lang=args.lang)
    out_dir.mkdir(parents=True, exist_ok=True)
    for e in enactments:
        target = out_dir / f"{e.doc_id}.json"
        data = {
            "doc_id": e.doc_id,
            "type_code": e.type_code,
            "type_label": e.type_label,
            "number": e.number,
            "title": e.title,
            "date_signed": e.date_signed,
            "pages": [e.start_page, e.end_page],
            "raw_text": e.raw_text,
        }
        target.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        pages_span = f"{e.start_page}..{e.end_page}"
        print(f"Wrote {target.name} ({e.type_label} {e.number or ''}, pages {pages_span})")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
