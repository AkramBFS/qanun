"""Corpus loader populating database from segmentation and manifest (Feature F2.1)."""

import argparse
import hashlib
import sqlite3
import sys
from dataclasses import dataclass, field
from pathlib import Path

from app.common.config import get_settings, resolve_db_path
from app.common.db import connect
from app.common.migrate import db_init
from app.common.repository import (
    delete_source_document,
    find_legal_text_id,
    find_source_document_by_sha,
    get_or_create_source,
    insert_article,
    insert_article_version,
    insert_legal_text,
    insert_source_document,
    insert_structural_unit,
    insert_text_relation,
    rebuild_fts,
)
from app.f2_structure.manifest import Manifest, load_manifest
from app.f2_structure.models import DocumentSegmentation, SegmentationResult


# @feature F2.1  LoadError - base exception for document ingestion failures
# @tests   backend/tests/f2_structure/test_loader.py
# @demo    make demo F=X2
class LoadError(Exception):
    """Base exception for document loading and ingestion failures.

    Inputs:
        message: Descriptive error text.

    Outputs:
        LoadError instance.

    Example:
        >>> raise LoadError("Ingestion failed")
    """


# @feature F2.1  AlreadyLoaded - raised when document sha256 already exists in DB
# @tests   backend/tests/f2_structure/test_loader.py
# @demo    make demo F=X2
class AlreadyLoaded(LoadError):
    """Raised when an identical document SHA-256 is already stored in the database.

    Inputs:
        message: Descriptive error text.

    Outputs:
        AlreadyLoaded instance.

    Example:
        >>> raise AlreadyLoaded("Document already loaded")
    """


# @feature F2.1  ManifestMismatch - raised when manifest contradicts document text
# @tests   backend/tests/f2_structure/test_loader.py
# @demo    make demo F=X2
class ManifestMismatch(LoadError):
    """Raised when manifest metadata fails verification against document contents.

    Inputs:
        message: Descriptive error text.

    Outputs:
        ManifestMismatch instance.

    Example:
        >>> raise ManifestMismatch("Preamble missing amending text")
    """


# @feature F2.1  LoadReport - summary report of document ingestion operations
# @tests   backend/tests/f2_structure/test_loader.py
# @demo    make demo F=X2
@dataclass
class LoadReport:
    """Summary report detailing loaded records and table insert counts.

    Inputs:
        source_document_id: Database primary key of the ingested document.
        legal_text_ids: Mapping of unit keys ('front', 'main') to legal_text IDs.
        inserted: Dictionary counting inserted rows per schema table.
        stubs_created: List of ref_keys for amending text stubs created.
        warnings: List of non-fatal warnings encountered during ingestion.

    Outputs:
        LoadReport instance.

    Example:
        >>> r = LoadReport(1, {"main": 1}, {"article": 10}, [], [])
        >>> r.source_document_id
        1
    """

    source_document_id: int
    legal_text_ids: dict[str, int] = field(default_factory=dict)
    inserted: dict[str, int] = field(default_factory=dict)
    stubs_created: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


# @feature F2.1  validate_manifest_against_document - verifies manifest against text
# @tests   backend/tests/f2_structure/test_loader.py
# @demo    make demo F=X2
def validate_manifest_against_document(manifest: Manifest, doc: DocumentSegmentation) -> list[str]:
    """Verify that manifest metadata conforms strictly to extracted document content.

    Inputs:
        manifest: Validated Manifest model instance.
        doc: DocumentSegmentation containing parsed units and preambles.

    Outputs:
        List of problem strings; empty list indicates validation success.

    Example:
        >>> problems = validate_manifest_against_document(manifest, doc)
        >>> len(problems)
        0
    """
    problems: list[str] = []
    preamble = doc.main.preamble

    # (a) doc.main.preamble contains main text number and 4-digit date_signed year
    main_meta = manifest.texts["main"]
    if main_meta.number and main_meta.number not in preamble:
        problems.append(f"Main text number '{main_meta.number}' not found in main preamble")
    if main_meta.date_signed:
        year = main_meta.date_signed[:4]
        if year not in preamble:
            problems.append(f"Main text year '{year}' not found in main preamble")

    # (b) Amending texts must appear in preamble and preamble line must have the year
    preamble_lines = preamble.splitlines()
    for amd in manifest.amended_by:
        if amd.number not in preamble:
            problems.append(f"Amending text number '{amd.number}' not found in main preamble")
        amd_year = amd.date_signed[:4]
        matching_lines = [line for line in preamble_lines if amd.number in line]
        if not any(amd_year in line for line in matching_lines):
            problems.append(
                f"Preamble line for amending text '{amd.number}' does not contain year '{amd_year}'"
            )

    # (c) Front text manifest existence check
    if doc.front is not None and "front" not in manifest.texts:
        problems.append("Document has front unit, but manifest has no 'front' text")

    return problems


def _resolve_unit_id(
    art_number: str,
    heading_path: list[str],
    tree: dict[int | None, list[tuple[int, str]]],
) -> int | None:
    """Walk the structural unit tree matching heading path labels."""
    if not heading_path:
        return None

    curr_parent: int | None = None
    for label in heading_path:
        children = tree.get(curr_parent, [])
        matches = [su_id for su_id, hdr_label in children if hdr_label == label]
        if not matches:
            msg = (
                f"Article {art_number}: heading label '{label}' "
                f"missing from tree under parent {curr_parent}"
            )
            raise LoadError(msg)
        if len(matches) > 1:
            msg = (
                f"Article {art_number}: multiple structural units with "
                f"label '{label}' under parent {curr_parent}"
            )
            raise LoadError(msg)
        curr_parent = matches[0]

    return curr_parent


def _load_unit_headings(
    conn: sqlite3.Connection,
    legal_text_id: int,
    unit_res: SegmentationResult,
) -> tuple[dict[int | None, list[tuple[int, str]]], int]:
    """Insert headings with stack logic and return parent-child tree mapping."""
    tree: dict[int | None, list[tuple[int, str]]] = {}
    stack: list[tuple[int, int]] = []
    count = 0

    for order_idx, h in enumerate(unit_res.headings, start=1):
        while stack and stack[-1][0] >= h.level:
            stack.pop()
        parent_id = stack[-1][1] if stack else None
        su_id = insert_structural_unit(
            conn,
            legal_text_id=legal_text_id,
            parent_id=parent_id,
            level=h.level,
            label=h.label,
            order_idx=order_idx,
        )
        stack.append((h.level, su_id))
        tree.setdefault(parent_id, []).append((su_id, h.label))
        count += 1

    return tree, count


# @feature F2.1  load_document - loads parsed segmentation and manifest into database
# @tests   backend/tests/f2_structure/test_loader.py
# @demo    make demo F=X2
def load_document(
    conn: sqlite3.Connection,
    doc: DocumentSegmentation,
    manifest: Manifest,
    *,
    pdf_sha256: str,
    pdf_path: str,
    replace: bool = False,
) -> LoadReport:
    """Load structured legal document and manifest into database within a transaction.

    Inputs:
        conn: Open SQLite connection.
        doc: DocumentSegmentation containing parsed statutory units.
        manifest: Validated corpus Manifest model.
        pdf_sha256: SHA-256 hash string of original PDF file.
        pdf_path: Local path string to the PDF file.
        replace: If True, replaces previously loaded document with same SHA-256.

    Outputs:
        LoadReport detailing created records and row counts.

    Example:
        >>> report = load_document(conn, doc, manifest, pdf_sha256="...", pdf_path="...")
        >>> isinstance(report, LoadReport)
        True
    """
    problems = validate_manifest_against_document(manifest, doc)
    if problems:
        raise ManifestMismatch("; ".join(problems))

    existing_doc_id = find_source_document_by_sha(conn, pdf_sha256)
    if existing_doc_id is not None:
        if not replace:
            raise AlreadyLoaded(f"Document with SHA-256 {pdf_sha256} is already loaded")
        delete_source_document(conn, existing_doc_id)

    warnings: list[str] = []
    if "front" in manifest.texts and doc.front is None:
        warnings.append("Manifest contains 'front' text but document has no front unit")

    legal_text_ids: dict[str, int] = {}
    stubs_created: list[str] = []
    inserted_counts: dict[str, int] = {
        "source": 0,
        "source_document": 0,
        "legal_text": 0,
        "structural_unit": 0,
        "article": 0,
        "article_version": 0,
        "text_relation": 0,
        "fts_article": 0,
    }

    with conn:
        # Source and document
        robots = None
        if manifest.source.robots_allowed is not None:
            robots = 1 if manifest.source.robots_allowed else 0
        src_id = get_or_create_source(
            conn,
            name=manifest.source.name,
            base_url=manifest.source.base_url,
            licence=manifest.source.licence,
            robots_allowed=robots,
            notes=manifest.source.notes,
        )

        n_pages = (doc.front.n_pages if doc.front else 0) + doc.main.n_pages
        source_doc_id = insert_source_document(
            conn,
            source_id=src_id,
            kind=manifest.document.kind,
            title=manifest.document.title,
            language=manifest.document.language,
            url=manifest.document.url,
            local_path=pdf_path,
            sha256=pdf_sha256,
            extraction_method=manifest.document.extraction_method,
            page_count=n_pages,
        )
        inserted_counts["source_document"] += 1

        # Units: front then main
        units_to_load = []
        if doc.front is not None and "front" in manifest.texts:
            units_to_load.append(("front", doc.front))
        units_to_load.append(("main", doc.main))

        for unit_key, unit_res in units_to_load:
            meta = manifest.texts[unit_key]
            articles = unit_res.articles
            p_start = min((a.page_start for a in articles), default=None)
            p_end = max((a.page_end for a in articles), default=None)

            lt_id = insert_legal_text(
                conn,
                ref_key=meta.ref_key,
                kind=meta.kind,
                norm_rank=meta.norm_rank,
                number=meta.number,
                date_signed=meta.date_signed,
                title=meta.title,
                source_document_id=source_doc_id,
                is_consolidated=meta.is_consolidated,
                snapshot_not_before=meta.snapshot_not_before,
                is_stub=False,
                preamble=unit_res.preamble,
                closing=unit_res.closing,
                notes=meta.notes,
                page_start=p_start,
                page_end=p_end,
            )
            legal_text_ids[unit_key] = lt_id
            inserted_counts["legal_text"] += 1

            # Headings
            tree, n_headings = _load_unit_headings(conn, lt_id, unit_res)
            inserted_counts["structural_unit"] += n_headings

            # Articles
            for order_idx, draft in enumerate(articles, start=1):
                unit_id = _resolve_unit_id(draft.number, draft.heading_path, tree)
                aid = insert_article(
                    conn,
                    legal_text_id=lt_id,
                    unit_id=unit_id,
                    number=draft.number,
                    base_number=draft.base_number,
                    sub_number=draft.sub_number,
                    suffix=draft.suffix,
                    order_idx=order_idx,
                )
                inserted_counts["article"] += 1

                insert_article_version(
                    conn,
                    article_id=aid,
                    content=draft.content,
                    paragraphs=draft.paragraphs,
                    valid_from=None,
                    valid_to=None,
                    version_kind="consolidated_snapshot",
                    introduced_by_text_id=None,
                    page_start=draft.page_start,
                    page_end=draft.page_end,
                    is_abrogated_marker=draft.is_abrogated_marker,
                    flags=draft.flags,
                )
                inserted_counts["article_version"] += 1

        # Amending texts stubs and relations
        main_id = legal_text_ids["main"]
        for amd in manifest.amended_by:
            stub_id = find_legal_text_id(conn, amd.ref_key)
            if stub_id is None:
                stub_id = insert_legal_text(
                    conn,
                    ref_key=amd.ref_key,
                    kind=amd.kind,
                    norm_rank=amd.norm_rank,
                    number=amd.number,
                    date_signed=amd.date_signed,
                    title=None,
                    source_document_id=None,
                    is_stub=True,
                )
                stubs_created.append(amd.ref_key)
                inserted_counts["legal_text"] += 1

            insert_text_relation(
                conn,
                from_text_id=stub_id,
                to_text_id=main_id,
                relation_type="modifies",
                effective_date=None,
                evidence_snippet=amd.evidence,
                status="proposed",
            )
            inserted_counts["text_relation"] += 1

        n_fts = rebuild_fts(conn)
        inserted_counts["fts_article"] = n_fts

    return LoadReport(
        source_document_id=source_doc_id,
        legal_text_ids=legal_text_ids,
        inserted=inserted_counts,
        stubs_created=stubs_created,
        warnings=warnings,
    )


# @feature F2.1  main - CLI entrypoint for corpus document loader
# @tests   backend/tests/f2_structure/test_loader.py
# @demo    make demo F=X2
def main(argv: list[str] | None = None) -> int:
    """CLI runner executing document ingestion and database population.

    Inputs:
        argv: Optional command line argument list, defaults to sys.argv[1:].

    Outputs:
        Exit code: 0 on success, 1 on AlreadyLoaded, 2 on mismatch/missing.

    Example:
        >>> main(["--pdf", "data/raw/loi90-11_1990.pdf"])
        0
    """
    parser = argparse.ArgumentParser(description="Load structured legal document into database.")
    parser.add_argument("--pdf", type=Path, default=None, help="Path to PDF")
    parser.add_argument("--manifest", type=Path, default=None, help="Path to manifest JSON")
    parser.add_argument("--db", type=Path, default=None, help="Path to SQLite DB")
    parser.add_argument("--replace", action="store_true", help="Replace existing document")
    args = parser.parse_args(argv if argv is not None else sys.argv[1:])

    repo_root = Path(__file__).resolve().parents[3]
    pdf_p = args.pdf if args.pdf is not None else Path("data/raw/loi90-11_1990.pdf")
    if not pdf_p.is_absolute():
        pdf_p = repo_root / pdf_p

    man_p = (
        args.manifest
        if args.manifest is not None
        else Path("data/manifests/loi90-11.manifest.json")
    )
    if not man_p.is_absolute():
        man_p = repo_root / man_p

    db_p = args.db if args.db is not None else resolve_db_path(get_settings())
    if not db_p.is_absolute():
        db_p = repo_root / db_p

    if not pdf_p.is_file():
        print(f"Error: PDF file not found at {pdf_p}", file=sys.stderr)
        return 2

    if not man_p.is_file():
        print(f"Error: Manifest file not found at {man_p}", file=sys.stderr)
        return 2

    try:
        manifest = load_manifest(man_p)
    except Exception as e:
        print(f"Error loading manifest: {e}", file=sys.stderr)
        return 2

    db_init(db_p)

    pdf_sha256 = hashlib.sha256(pdf_p.read_bytes()).hexdigest()
    from app.f2_structure.article_segmenter import segment_pdf

    doc = segment_pdf(pdf_p)

    conn = connect(db_p)
    try:
        report = load_document(
            conn,
            doc,
            manifest,
            pdf_sha256=pdf_sha256,
            pdf_path=str(pdf_p),
            replace=args.replace,
        )
    except AlreadyLoaded:
        print("already loaded; use --replace to reload")
        return 1
    except ManifestMismatch as e:
        print(f"Manifest mismatch: {e}", file=sys.stderr)
        return 2
    finally:
        conn.close()

    print(f"Document loaded successfully (source_document_id: {report.source_document_id})")
    for tbl, count in sorted(report.inserted.items()):
        print(f"  {tbl:<20} : {count}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
