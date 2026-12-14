"""Corpus loader populating database from segmentation and manifest (Feature F2.1)."""

import argparse
import hashlib
import re
import sqlite3
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.common.config import get_settings, resolve_db_path
from app.common.db import connect
from app.common.migrate import db_init
from app.common.repository import (
    ALLOWED_TABLES,
    count_rows,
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
from app.f2_structure.manifest import Manifest, TextMeta, load_manifest
from app.f2_structure.metadata import extract_document_metadata
from app.f2_structure.models import DocumentSegmentation, SegmentationResult
from app.f2_structure.validation import validate_articles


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


def _table_counts(conn: sqlite3.Connection) -> dict[str, int]:
    """Return the row count of every schema table (used to compute inserted rows)."""
    return {tbl: count_rows(conn, tbl) for tbl in sorted(ALLOWED_TABLES)}


def _validate_and_replace(
    conn: sqlite3.Connection,
    doc: DocumentSegmentation,
    manifest: Manifest,
    pdf_sha256: str,
    replace: bool,
) -> None:
    """Check manifest against document, then refuse or delete an already loaded copy."""
    problems = validate_manifest_against_document(manifest, doc)
    if problems:
        raise ManifestMismatch("; ".join(problems))

    existing_doc_id = find_source_document_by_sha(conn, pdf_sha256)
    if existing_doc_id is not None:
        if not replace:
            raise AlreadyLoaded(f"Document with SHA-256 {pdf_sha256} is already loaded")
        delete_source_document(conn, existing_doc_id)


def _insert_source_and_document(
    conn: sqlite3.Connection,
    doc: DocumentSegmentation,
    manifest: Manifest,
    pdf_sha256: str,
    pdf_path: str,
) -> int:
    """Insert (or reuse) the source row and insert the source_document row; return its id."""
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
    return insert_source_document(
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


def _insert_articles(
    conn: sqlite3.Connection,
    legal_text_id: int,
    unit_res: SegmentationResult,
    tree: dict[int | None, list[tuple[int, str]]],
) -> None:
    """Insert every article draft of one unit, each with its single snapshot version."""
    for order_idx, draft in enumerate(unit_res.articles, start=1):
        unit_id = _resolve_unit_id(draft.number, draft.heading_path, tree)
        aid = insert_article(
            conn,
            legal_text_id=legal_text_id,
            unit_id=unit_id,
            number=draft.number,
            base_number=draft.base_number,
            sub_number=draft.sub_number,
            suffix=draft.suffix,
            order_idx=order_idx,
        )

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


def _insert_unit(
    conn: sqlite3.Connection,
    meta: TextMeta,
    unit_res: SegmentationResult,
    source_doc_id: int,
) -> int:
    """Insert the legal text, structural units and articles of one unit; return text id."""
    articles = unit_res.articles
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
        page_start=min((a.page_start for a in articles), default=None),
        page_end=max((a.page_end for a in articles), default=None),
    )
    tree, _n_headings = _load_unit_headings(conn, lt_id, unit_res)
    _insert_articles(conn, lt_id, unit_res, tree)
    return lt_id


def _insert_units(
    conn: sqlite3.Connection,
    doc: DocumentSegmentation,
    manifest: Manifest,
    source_doc_id: int,
) -> dict[str, int]:
    """Insert the front unit (if both document and manifest have one) then main."""
    units_to_load = []
    if doc.front is not None and "front" in manifest.texts:
        units_to_load.append(("front", doc.front))
    units_to_load.append(("main", doc.main))

    legal_text_ids: dict[str, int] = {}
    for unit_key, unit_res in units_to_load:
        legal_text_ids[unit_key] = _insert_unit(
            conn, manifest.texts[unit_key], unit_res, source_doc_id
        )
    return legal_text_ids


def _insert_stubs_and_relations(
    conn: sqlite3.Connection,
    manifest: Manifest,
    main_id: int,
) -> list[str]:
    """Create missing stub texts for amending laws and link each to main; return new refs."""
    stubs_created: list[str] = []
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

        insert_text_relation(
            conn,
            from_text_id=stub_id,
            to_text_id=main_id,
            relation_type="modifies",
            effective_date=None,
            evidence_snippet=amd.evidence,
            status="proposed",
        )
    return stubs_created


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
    run_validation: bool = False,
    extract_metadata: bool = False,
) -> LoadReport:
    """Load a segmented document and its manifest into the database in one transaction.

    Inputs: open connection, segmentation, manifest, PDF sha256/path, optional replace,
        run_validation (F2.2/F2.6 checks), and extract_metadata (F2.3 header check) flags.
    Outputs: LoadReport with ids, inserted row counts per table, stubs and warnings.
    Example: report = load_document(conn, doc, manifest, pdf_sha256="...", pdf_path="...")
    """
    _validate_and_replace(conn, doc, manifest, pdf_sha256, replace)

    warnings: list[str] = []
    if "front" in manifest.texts and doc.front is None:
        warnings.append("Manifest contains 'front' text but document has no front unit")
    if run_validation:
        val_report = validate_articles(doc.main.articles)
        if not val_report.is_valid:
            warnings.extend(val_report.anomaly_flags or ["Article sequence validation warnings"])
    if extract_metadata and doc.main.preamble:
        lang = "ara" if manifest.document.language == "ar" else "fra"
        meta = extract_document_metadata(doc.main.preamble.splitlines(), lang=lang)
        main_num = manifest.texts["main"].number
        if main_num and meta.number and meta.number != main_num:
            warnings.append(
                f"Extracted metadata number {meta.number!r} differs from manifest {main_num!r}"
            )

    counts_before = _table_counts(conn)
    with conn:
        source_doc_id = _insert_source_and_document(conn, doc, manifest, pdf_sha256, pdf_path)
        legal_text_ids = _insert_units(conn, doc, manifest, source_doc_id)
        stubs_created = _insert_stubs_and_relations(conn, manifest, legal_text_ids["main"])
        rebuild_fts(conn)

    counts_after = _table_counts(conn)
    inserted_counts = {tbl: counts_after[tbl] - counts_before[tbl] for tbl in counts_after}
    return LoadReport(
        source_document_id=source_doc_id,
        legal_text_ids=legal_text_ids,
        inserted=inserted_counts,
        stubs_created=stubs_created,
        warnings=warnings,
    )


_ENACTMENT_KIND_MAP: dict[str, tuple[str, int]] = {
    "law": ("loi", 2),
    "organic_law": ("loi", 2),
    "ordinance": ("ordonnance", 2),
    "legislative_decree": ("decret_legislatif", 2),
    "presidential_decree": ("decret_presidentiel", 3),
    "executive_decree": ("decret_executif", 3),
    "ministerial_order": ("arrete", 4),
    "joint_ministerial_order": ("arrete", 4),
    "order": ("arrete", 4),
    "circular": ("circulaire", 5),
}

_JO_RUNNING_HEADER_RE = re.compile(
    r"^(?:\d+\s+)?JOURNAL OFFICIEL DE LA REPUBLIQUE ALGERIENNE\b", re.IGNORECASE
)
_HIJRI_LINE_RE = re.compile(r"^\d{1,2}\s+[A-Za-zÀ-ÿ'\s]+\s+14\d{2}$")
_GREG_DATE_LINE_RE = re.compile(
    r"^\d{1,2}(?:er)?\s+(?:janvier|f[eé]vrier|mars|avril|mai|juin|juillet|ao[uû]t|"
    r"septembre|octobre|novembre|d[eé]cembre)\s+\d{4}$",
    re.IGNORECASE,
)


def _slugify_ref_key(kind: str, number: str | None, fallback_id: str, language: str) -> str:
    """Build a schema-valid lowercase ref_key from enactment kind and number."""
    prefix = kind.replace("_", "-")
    raw_num = number or fallback_id
    slug_num = re.sub(r"[^a-z0-9]+", "-", raw_num.lower()).strip("-")
    base = f"{prefix}-{slug_num}" if slug_num else prefix
    return f"{base}-ar" if language == "ar" and not base.endswith("-ar") else base


def _clean_enactment_lines(raw_text: str, start_page: int) -> list[Any]:
    """Normalize enactment text and strip mid-enactment JO running headers and page digits."""
    from app.f1_collect.pdf_text import PageText
    from app.f2_structure.normalize import normalize_pages

    norm_lines, _ = normalize_pages([PageText(number=start_page, text=raw_text)])
    return [
        ln
        for ln in norm_lines
        if not _JO_RUNNING_HEADER_RE.match(ln.text)
        and not _HIJRI_LINE_RE.match(ln.text)
        and not _GREG_DATE_LINE_RE.match(ln.text)
        and not re.match(r"^\d{1,3}$", ln.text)
    ]


# @feature F2.1  persist_enactment - segments and persists one collected enactment to SQLite
# @tests   backend/tests/f1_collect/test_collection_pipeline.py
# @demo    make demo F=F1.5
def persist_enactment(
    conn: sqlite3.Connection,
    enactment: Any,
    *,
    source_document_id: int,
    jo_number: str | None = None,
    language: str = "fr",
    valid_from: str | None = None,
    notes: str | None = None,
    require_clean_validation: bool = True,
) -> dict[str, Any]:
    """Segment one split gazette enactment and persist it into legal_text and article tables.

    Inputs: open SQLite connection, LegalEnactment-like object, source_document_id, optional
        jo_number, language ('fr'/'ar'), valid_from ISO date, notes, and validation gate flag.
    Outputs: dict with status ('inserted'/'skipped_existing'/'skipped_invalid'), ref_key,
        legal_text_id, article_count, missing_numbers, and duplicate_numbers.
    Example: persist_enactment(conn, enactment, source_document_id=5, jo_number="49")
    """
    from app.f2_structure.article_segmenter import segment_lines

    kind, norm_rank = _ENACTMENT_KIND_MAP.get(enactment.type_code, ("other", 4))
    ref_key = _slugify_ref_key(kind, enactment.number, enactment.doc_id, language)
    existing_id = find_legal_text_id(conn, ref_key)
    if existing_id is not None:
        return {"status": "skipped_existing", "ref_key": ref_key, "legal_text_id": existing_id}

    cleaned_lines = _clean_enactment_lines(enactment.raw_text, enactment.start_page)
    unit_res = segment_lines(cleaned_lines)
    val = validate_articles(unit_res.articles)
    if not unit_res.articles or (require_clean_validation and not val.is_valid):
        return {
            "status": "skipped_invalid",
            "ref_key": ref_key,
            "article_count": len(unit_res.articles),
            "missing_numbers": val.missing_numbers,
            "duplicate_numbers": val.duplicate_numbers,
        }

    eff_date = valid_from or enactment.date_signed
    with conn:
        lt_id = insert_legal_text(
            conn,
            ref_key=ref_key,
            kind=kind,
            norm_rank=norm_rank,
            number=enactment.number,
            date_signed=enactment.date_signed,
            title=enactment.title,
            source_document_id=source_document_id,
            is_consolidated=False,
            is_stub=False,
            preamble=unit_res.preamble,
            closing=unit_res.closing,
            notes=notes,
            page_start=enactment.start_page,
            page_end=enactment.end_page,
            language=language,
            jo_number=jo_number,
        )
        tree, _ = _load_unit_headings(conn, lt_id, unit_res)
        for order_idx, draft in enumerate(unit_res.articles, start=1):
            aid = insert_article(
                conn,
                legal_text_id=lt_id,
                unit_id=_resolve_unit_id(draft.number, draft.heading_path, tree),
                number=draft.number,
                base_number=draft.base_number,
                sub_number=draft.sub_number,
                suffix=draft.suffix,
                order_idx=order_idx,
            )
            insert_article_version(
                conn,
                article_id=aid,
                content=draft.content,
                paragraphs=draft.paragraphs,
                valid_from=eff_date,
                valid_to=None,
                version_kind="original",
                introduced_by_text_id=lt_id,
                page_start=enactment.start_page,
                page_end=enactment.end_page,
                is_abrogated_marker=draft.is_abrogated_marker,
                flags=draft.flags,
            )
        rebuild_fts(conn)
    return {
        "status": "inserted",
        "ref_key": ref_key,
        "legal_text_id": lt_id,
        "article_count": len(unit_res.articles),
        "missing_numbers": val.missing_numbers,
        "duplicate_numbers": val.duplicate_numbers,
    }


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
