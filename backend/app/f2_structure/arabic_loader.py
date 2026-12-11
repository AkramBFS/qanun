"""Idempotent loader for verified Arabic Loi 90-11 Arts. 20-33 (Feature F2.1)."""

import argparse
import re
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.common.db import begin_immediate, connect
from app.common.repository import (
    count_articles_for_text,
    find_legal_text_id,
    find_source_document_by_filename,
    get_or_create_source,
    insert_article,
    insert_article_version,
    insert_legal_text,
    insert_source_document,
    rebuild_fts,
    set_article_abrogation,
    update_legal_text_jo_and_parallel,
    update_source_document_publication_date,
)

_AR_ARTICLE_RE = re.compile(r"^\s*المادة\s+(\d+)\s*:\s*(.*)$")
_AR_HEADER_RE = re.compile(r"^\s*(?:الفصل|الفرع|الباب|القسم|اول\s+شوال|الجريدة\s+الرسمية)\b")
_ABROGATED_BY_ORD_97_03 = frozenset({"22", "23", "24", "25", "26"})
_JO_17_1990_PUB_DATE = "1990-04-25"
_ORD_97_03_EFFECTIVE = "1997-03-12"
_ORD_97_03_PREV_DAY = "1997-03-11"
_A1990017_SHA256 = "9999c31323eb83e5445f34f796c6b17f6e78db27c44db9e7a2b5db0a681f2a10"


# @feature F2.1  ArabicLoadReport - summary of loading verified Arabic loi-90-11 articles
# @tests   backend/tests/f2_structure/test_arabic_loader.py
# @demo    make demo F=F2.1
@dataclass(frozen=True)
class ArabicLoadReport:
    """Summary counts returned by load_arabic_loi_90_11.

    Inputs: text id, articles inserted, abrogated articles marked, skipped flag.
    Outputs: immutable ArabicLoadReport dataclass.
    Example: ArabicLoadReport(text_id=8, articles_inserted=14, abrogated_marked=5, skipped=False)
    """

    text_id: int
    articles_inserted: int
    abrogated_marked: int
    skipped: bool


# @feature F2.1  parse_arabic_articles - parses verified Arabic JO page text into numbered articles
# @tests   backend/tests/f2_structure/test_arabic_loader.py
# @demo    make demo F=F2.1
def parse_arabic_articles(raw_text: str) -> list[tuple[str, str]]:
    """Split a verified Arabic JORADP text file into (article_number, body) tuples.

    Inputs: UTF-8 string containing lines headed by 'المادة <N> : ...'.
    Outputs: ordered list of (number, cleaned_content) pairs.
    Example: parse_arabic_articles("المادة 20 : نص.") -> [("20", "نص.")]
    """
    articles: list[tuple[str, list[str]]] = []
    for raw_line in raw_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        match = _AR_ARTICLE_RE.match(line)
        if match:
            articles.append((match.group(1), [match.group(2).strip()]))
            continue
        if _AR_HEADER_RE.match(line):
            continue
        if articles:
            articles[-1][1].append(line)
    return [(num, "\n".join(p for p in parts if p)) for num, parts in articles]


def _ensure_arabic_source_doc(conn: Any) -> int:
    """Return existing A1990017.pdf source_document id or insert one."""
    doc_id = find_source_document_by_filename(conn, "A1990017.pdf")
    if doc_id is not None:
        update_source_document_publication_date(conn, doc_id, _JO_17_1990_PUB_DATE)
        return doc_id
    return insert_source_document(
        conn,
        source_id=get_or_create_source(conn, name="JORADP"),
        kind="jo_issue",
        title="JORADP Arabic edition n°17/1990",
        language="ar",
        url="https://www.joradp.dz/FTP/jo-arabe/1990/A1990017.pdf",
        local_path="data/raw/A1990017.pdf",
        sha256=_A1990017_SHA256,
        extraction_method="manual",
        page_count=16,
        jo_year=1990,
        jo_number="17",
        publication_date=_JO_17_1990_PUB_DATE,
    )


def _ensure_arabic_legal_text(conn: Any, doc_id: int) -> int:
    """Insert or return legal_text id for loi-90-11-ar linked to loi-90-11."""
    fr_id = find_legal_text_id(conn, "loi-90-11")
    ar_id = find_legal_text_id(conn, "loi-90-11-ar")
    if ar_id is not None:
        update_legal_text_jo_and_parallel(conn, text_id=ar_id, jo_number="17", parallel_of_id=fr_id)
        return ar_id
    return insert_legal_text(
        conn,
        ref_key="loi-90-11-ar",
        kind="loi",
        number="90-11",
        date_signed="1990-04-21",
        title="قانون رقم 90-11 يتعلق بعلاقات العمل (المواد 20 إلى 33)",
        norm_rank=2,
        source_document_id=doc_id,
        is_consolidated=False,
        is_stub=False,
        notes=(
            "Verified Arabic official gazette extract (JORADP n°17/1990, printed p. 565 / "
            "PDF p. 5, data/ocr_reference/A1990017_p005.txt). Arts. 22-26 carry D-036 "
            "abrogation parity with ordonnance-97-03 (effective 1997-03-12)."
        ),
        page_start=5,
        page_end=5,
        language="ar",
        parallel_of_id=fr_id,
        jo_number="17",
    )


# @feature F2.1  load_arabic_loi_90_11 - loads verified Arabic loi 90-11 Arts. 20-33 into SQLite
# @tests   backend/tests/f2_structure/test_arabic_loader.py
# @demo    make demo F=F2.1
def load_arabic_loi_90_11(
    db_path: Path,
    reference_path: Path = Path("data/ocr_reference/A1990017_p005.txt"),
) -> ArabicLoadReport:
    """Idempotently load verified Arabic loi-90-11 Arts. 20-33 linked to French loi-90-11.

    Inputs: SQLite database path and path to verified A1990017_p005.txt transcription.
    Outputs: ArabicLoadReport with counts of inserted articles and abrogations.
    Example: load_arabic_loi_90_11(Path("data/db/jurideazor.sqlite"))
    """
    raw_text = reference_path.read_text(encoding="utf-8")
    parsed = parse_arabic_articles(raw_text)
    if not parsed:
        raise ValueError(f"No Arabic articles parsed from {reference_path}")

    with closing(connect(db_path)) as conn:
        begin_immediate(conn)
        try:
            doc_id = _ensure_arabic_source_doc(conn)
            ar_text_id = _ensure_arabic_legal_text(conn, doc_id)
            if count_articles_for_text(conn, ar_text_id) >= len(parsed):
                conn.commit()
                return ArabicLoadReport(ar_text_id, 0, 0, skipped=True)

            ord_97_03_id = find_legal_text_id(conn, "ordonnance-97-03")
            inserted = 0
            abrogated = 0
            for order_idx, (number, content) in enumerate(parsed, start=1):
                art_id = insert_article(
                    conn,
                    legal_text_id=ar_text_id,
                    unit_id=None,
                    number=number,
                    base_number=int(number),
                    sub_number=None,
                    suffix=None,
                    order_idx=order_idx,
                )
                is_abrogated = number in _ABROGATED_BY_ORD_97_03
                insert_article_version(
                    conn,
                    article_id=art_id,
                    content=content,
                    paragraphs=[p for p in content.splitlines() if p.strip()],
                    valid_from=_JO_17_1990_PUB_DATE,
                    valid_to=_ORD_97_03_PREV_DAY if is_abrogated else None,
                    version_kind="original",
                    introduced_by_text_id=ar_text_id,
                    page_start=5,
                    page_end=5,
                )
                if is_abrogated and ord_97_03_id is not None:
                    set_article_abrogation(
                        conn,
                        article_id=art_id,
                        abrogated_on=_ORD_97_03_EFFECTIVE,
                        by_text_id=ord_97_03_id,
                    )
                    abrogated += 1
                inserted += 1
            rebuild_fts(conn)
            conn.commit()
            return ArabicLoadReport(ar_text_id, inserted, abrogated, skipped=False)
        except Exception:
            conn.rollback()
            raise


# @feature F2.1  main - CLI entrypoint for loading verified Arabic loi-90-11 articles
# @tests   backend/tests/f2_structure/test_arabic_loader.py
# @demo    make demo F=F2.1
def main(argv: list[str] | None = None) -> int:
    """Run the Arabic loi-90-11 loader from the command line.

    Inputs: optional CLI arguments (--db, --ref). Outputs: exit code 0.
    Example: main(["--db", "data/db/jurideazor.sqlite"])
    """
    parser = argparse.ArgumentParser(description="Load verified Arabic loi-90-11 Arts. 20-33")
    parser.add_argument("--db", type=Path, default=Path("data/db/jurideazor.sqlite"))
    parser.add_argument("--ref", type=Path, default=Path("data/ocr_reference/A1990017_p005.txt"))
    args = parser.parse_args(argv)
    print(load_arabic_loi_90_11(args.db, args.ref))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
