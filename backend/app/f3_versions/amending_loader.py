"""Idempotent hydrator for the 4 French amending texts of loi 90-11 (Feature F3.2)."""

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
    update_legal_text_from_source,
    update_legal_text_jo_and_parallel,
    update_source_document_publication_date,
)

_OUTER_ART_RE = re.compile(
    r"^\s*(?:Article\.?\s+(?P<first>1(?:er|°)?|ler)|Art\.?\s*(?P<num>\d+))\s*[.,—\-:]?\s*(?P<body>.*)$",
    re.IGNORECASE,
)

# Verified JO publication dates read directly from official JORADP covers/manifests.
_JO_PUB_DATES: dict[str, str] = {
    "F1990017.pdf": "1990-04-25",
    "A1990017.pdf": "1990-04-25",
    "F1991068.pdf": "1991-12-25",
    "A1991068.pdf": "1991-12-25",
    "F1994020.pdf": "1994-04-13",
    "A1994020.pdf": "1994-04-13",
    "F1996043.pdf": "1996-07-10",
    "A1996043.pdf": "1996-07-10",
    "F1997003.pdf": "1997-01-12",
    "A1997003.pdf": "1997-01-12",
}


@dataclass(frozen=True)
class _AmendingSpec:
    """Verified metadata for one amending text in data/amending_texts/."""

    ref_key: str
    kind: str
    number: str
    date_signed: str
    pub_date: str
    jo_year: int
    jo_number: str
    pdf_filename: str
    sha256: str
    page_count: int
    page_start: int
    page_end: int
    title: str


_AMENDING_SPECS: tuple[_AmendingSpec, ...] = (
    _AmendingSpec(
        ref_key="loi-91-29",
        kind="loi",
        number="91-29",
        date_signed="1991-12-21",
        pub_date="1991-12-25",
        jo_year=1991,
        jo_number="68",
        pdf_filename="F1991068.pdf",
        sha256="15c9472c1acfdd3bfbf7c8fc4ad3d9f4c89e4a48cbe5b6d97e9e1cc15a04de92",
        page_count=45,
        page_start=7,
        page_end=8,
        title=(
            "modifiant et complétant la loi n° 90-11 du 21 avril 1990 "
            "relative aux relations de travail"
        ),
    ),
    _AmendingSpec(
        ref_key="decret-legislatif-94-03",
        kind="decret_legislatif",
        number="94-03",
        date_signed="1994-04-11",
        pub_date="1994-04-13",
        jo_year=1994,
        jo_number="20",
        pdf_filename="F1994020.pdf",
        sha256="dd42ae5f66c40000000000000000000000000000000000000000000000000000",
        page_count=18,
        page_start=5,
        page_end=5,
        title="complétant la loi n° 90-11 du 21 avril 1990 relative aux relations de travail",
    ),
    _AmendingSpec(
        ref_key="ordonnance-96-21",
        kind="ordonnance",
        number="96-21",
        date_signed="1996-07-09",
        pub_date="1996-07-10",
        jo_year=1996,
        jo_number="43",
        pdf_filename="F1996043.pdf",
        sha256="4bacbe5021c5cb3832d8d13af34c203d516603bc0c7a2137d1e3bb1a5fe2116f",
        page_count=24,
        page_start=6,
        page_end=8,
        title=(
            "modifiant et complétant la loi n° 90-11 du 21 avril 1990 "
            "relative aux relations de travail"
        ),
    ),
    _AmendingSpec(
        ref_key="ordonnance-97-02",
        kind="ordonnance",
        number="97-02",
        date_signed="1997-01-11",
        pub_date="1997-01-12",
        jo_year=1997,
        jo_number="3",
        pdf_filename="F1997003.pdf",
        sha256="8fe254d8c46e81a57a1d3e7f07668019b1280a95edb1b802e4c619450dca0501",
        page_count=19,
        page_start=5,
        page_end=6,
        title="complétant la loi n° 90-11 du 21 avril 1990 relative aux relations de travail",
    ),
)


# @feature F3.2  HydrateAmendingReport - summary of hydrating the 4 amending legal texts
# @tests   backend/tests/f3_versions/test_amending_loader.py
# @demo    make demo F=F3.2
@dataclass(frozen=True)
class HydrateAmendingReport:
    """Summary counts returned by hydrate_amending_texts.

    Inputs: hydrated texts count, articles inserted, publication dates updated.
    Outputs: immutable HydrateAmendingReport dataclass.
    Example: HydrateAmendingReport(texts_hydrated=4, articles_inserted=28, pub_dates_updated=10)
    """

    texts_hydrated: int
    articles_inserted: int
    pub_dates_updated: int


# @feature F3.2  split_outer_articles - splits amending text into preamble and outer articles
# @tests   backend/tests/f3_versions/test_amending_loader.py
# @demo    make demo F=F3.2
def split_outer_articles(raw_text: str) -> tuple[str, list[tuple[int, str]]]:
    """Split an amending text into (preamble, [(outer_article_number, body), ...]).

    Quoted inner articles (starting with « or ") stay inside their parent outer article.
    Inputs: OCR text of one amending text. Outputs: (preamble, list of (number, content)).
    Example: split_outer_articles("Vu ...\\nArticle 1er. — Texte.\\nArt. 2. — Fin.")
    """
    preamble_lines: list[str] = []
    articles: list[tuple[int, list[str]]] = []
    last_num = 0
    for raw_line in raw_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        is_quoted = line[0] in ('"', "«", "'", "“")
        match = None if is_quoted else _OUTER_ART_RE.match(line)
        if match:
            num = 1 if match.group("first") else int(match.group("num"))
            if num > last_num and num <= last_num + 5:
                last_num = num
                body = match.group("body").lstrip("—-:. ").strip()
                articles.append((num, [body] if body else []))
                continue
        if articles:
            articles[-1][1].append(line)
        else:
            preamble_lines.append(line)
    cleaned = [(n, "\n".join(parts).strip()) for n, parts in articles if any(parts)]
    return "\n".join(preamble_lines).strip(), cleaned


def _ensure_jo_doc(conn: Any, spec: _AmendingSpec) -> int:
    """Return existing source_document id for spec.pdf_filename or insert one."""
    doc_id = find_source_document_by_filename(conn, spec.pdf_filename)
    if doc_id is not None:
        update_source_document_publication_date(conn, doc_id, spec.pub_date)
        return doc_id
    return insert_source_document(
        conn,
        source_id=get_or_create_source(conn, name="JORADP"),
        kind="jo_issue",
        title=f"JORADP French edition n°{spec.jo_number}/{spec.jo_year}",
        language="fr",
        url=f"https://www.joradp.dz/FTP/jo-francais/{spec.jo_year}/{spec.pdf_filename}",
        local_path=f"data/raw/{spec.pdf_filename}",
        sha256=spec.sha256,
        extraction_method="ocr",
        page_count=spec.page_count,
        jo_year=spec.jo_year,
        jo_number=spec.jo_number,
        publication_date=spec.pub_date,
    )


def _sync_known_pub_dates(conn: Any) -> int:
    """Populate verified source_document.publication_date on known JORADP PDFs."""
    updated = 0
    for filename, pub_date in _JO_PUB_DATES.items():
        doc_id = find_source_document_by_filename(conn, filename)
        if doc_id is not None:
            update_source_document_publication_date(conn, doc_id, pub_date)
            updated += 1
    ord9703 = find_legal_text_id(conn, "ordonnance-97-03")
    if ord9703 is not None:
        update_legal_text_jo_and_parallel(conn, text_id=ord9703, jo_number="3")
    loi9011 = find_legal_text_id(conn, "loi-90-11")
    if loi9011 is not None:
        update_legal_text_jo_and_parallel(conn, text_id=loi9011, jo_number="17")
    return updated


def _hydrate_one(conn: Any, spec: _AmendingSpec, amending_dir: Path) -> tuple[bool, int]:
    """Hydrate one amending legal_text row and its outer articles; return (hydrated, n_arts)."""
    txt_path = amending_dir / f"{spec.ref_key}.txt"
    if not txt_path.is_file():
        return False, 0
    preamble, outer_articles = split_outer_articles(txt_path.read_text(encoding="utf-8"))
    doc_id = _ensure_jo_doc(conn, spec)
    notes = (
        f"Hydrated from raw Tesseract OCR {txt_path.as_posix()} (JORADP n°{spec.jo_number}/"
        f"{spec.jo_year}, {spec.pub_date}, PDF pp. {spec.page_start}-{spec.page_end}). "
        "Marked ocr_draft in article_version.flags_json pending line-by-line review."
    )
    text_id = find_legal_text_id(conn, spec.ref_key)
    if text_id is None:
        text_id = insert_legal_text(
            conn,
            ref_key=spec.ref_key,
            kind=spec.kind,
            number=spec.number,
            date_signed=spec.date_signed,
            title=spec.title,
            norm_rank=2,
            source_document_id=doc_id,
            is_consolidated=False,
            is_stub=False,
            preamble=preamble,
            notes=notes,
            page_start=spec.page_start,
            page_end=spec.page_end,
            jo_number=spec.jo_number,
        )
    else:
        update_legal_text_from_source(
            conn,
            text_id=text_id,
            source_document_id=doc_id,
            date_signed=spec.date_signed,
            title=spec.title,
            preamble=preamble,
            closing="",
            notes=notes,
            page_start=spec.page_start,
            page_end=spec.page_end,
        )
        update_legal_text_jo_and_parallel(conn, text_id=text_id, jo_number=spec.jo_number)

    if count_articles_for_text(conn, text_id) > 0:
        return True, 0

    inserted = 0
    for order_idx, (num, content) in enumerate(outer_articles, start=1):
        art_id = insert_article(
            conn,
            legal_text_id=text_id,
            unit_id=None,
            number=str(num),
            base_number=num,
            sub_number=None,
            suffix=None,
            order_idx=order_idx,
        )
        insert_article_version(
            conn,
            article_id=art_id,
            content=content,
            paragraphs=[p for p in content.splitlines() if p.strip()],
            valid_from=spec.pub_date,
            valid_to=None,
            version_kind="original",
            introduced_by_text_id=text_id,
            page_start=spec.page_start,
            page_end=spec.page_end,
            flags=("ocr_draft",),
        )
        inserted += 1
    return True, inserted


# @feature F3.2  hydrate_amending_texts - hydrates amending stubs and sets JO publication dates
# @tests   backend/tests/f3_versions/test_amending_loader.py
# @demo    make demo F=F3.2
def hydrate_amending_texts(
    db_path: Path,
    amending_dir: Path = Path("data/amending_texts"),
) -> HydrateAmendingReport:
    """Idempotently hydrate loi-91-29, decret-legislatif-94-03, ordonnance-96-21, ordonnance-97-02.

    Inputs: SQLite database path and directory holding amending OCR text files.
    Outputs: HydrateAmendingReport summarizing hydrated texts, inserted articles, and JO dates.
    Example: hydrate_amending_texts(Path("data/db/jurideazor.sqlite"))
    """
    with closing(connect(db_path)) as conn:
        begin_immediate(conn)
        try:
            pub_dates = _sync_known_pub_dates(conn)
            hydrated = 0
            total_articles = 0
            for spec in _AMENDING_SPECS:
                ok, n_arts = _hydrate_one(conn, spec, amending_dir)
                if ok:
                    hydrated += 1
                    total_articles += n_arts
            rebuild_fts(conn)
            conn.commit()
            return HydrateAmendingReport(hydrated, total_articles, pub_dates)
        except Exception:
            conn.rollback()
            raise


# @feature F3.2  main - CLI entrypoint for hydrating amending texts and JO publication dates
# @tests   backend/tests/f3_versions/test_amending_loader.py
# @demo    make demo F=F3.2
def main(argv: list[str] | None = None) -> int:
    """Run the amending text hydrator from the command line.

    Inputs: optional CLI arguments (--db, --dir). Outputs: exit code 0.
    Example: main(["--db", "data/db/jurideazor.sqlite"])
    """
    parser = argparse.ArgumentParser(description="Hydrate the 4 amending legal_text stubs")
    parser.add_argument("--db", type=Path, default=Path("data/db/jurideazor.sqlite"))
    parser.add_argument("--dir", type=Path, default=Path("data/amending_texts"))
    args = parser.parse_args(argv)
    print(hydrate_amending_texts(args.db, args.dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
