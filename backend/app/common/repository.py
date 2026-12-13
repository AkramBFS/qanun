"""Data-access layer and query repository for SQLite."""

import datetime
import hashlib
import json
import re
import sqlite3
from collections.abc import Mapping, Sequence
from contextlib import closing
from pathlib import Path
from typing import Any

from app.common.models import ArticleVersionView, EvalQuestion, TextRelationView
from app.common.refs import article_sort_key, format_article_ref
from app.common.textutil import detect_language_offline

REF_KEY_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]*$")

ALLOWED_TABLES = frozenset(
    {
        "source",
        "source_document",
        "legal_text",
        "structural_unit",
        "article",
        "article_version",
        "text_relation",
        "concept",
        "concept_synonym",
        "article_concept",
        "rule_card",
        "article_embedding",
        "qa_test",
        "qa_run",
        "qa_result",
        "llm_cache",
        "llm_call_log",
        "review_decision",
        "boundary_review",
        "fts_article",
        "schema_migrations",
    }
)


def _validate_date(date_str: str | None, field_name: str) -> None:
    """Validate ISO-8601 YYYY-MM-DD date format."""
    if date_str is not None:
        try:
            datetime.date.fromisoformat(date_str)
        except ValueError as e:
            raise ValueError(f"Invalid date format for '{field_name}': {date_str!r}") from e


def _validate_ref_key(ref_key: str) -> None:
    """Validate legal text ref_key pattern ^[a-z0-9][a-z0-9-]*$."""
    if not REF_KEY_PATTERN.match(ref_key):
        raise ValueError(f"Invalid ref_key '{ref_key}', must match ^[a-z0-9][a-z0-9-]*$")


# @feature X2  content_hash - deterministic hash of normalized text
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def content_hash(text: str) -> str:
    """Compute normalized SHA-256 hash over whitespace-normalized text.

    Inputs:
        text: Arbitrary text string.

    Outputs:
        Hexadecimal SHA-256 digest string.

    Example:
        >>> content_hash("a  b\\n c") == content_hash("a b c")
        True
    """
    normalized = " ".join(text.split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


# @feature X2  get_or_create_source - retrieves or inserts official document source
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def get_or_create_source(
    conn: sqlite3.Connection,
    *,
    name: str,
    base_url: str | None = None,
    licence: str | None = None,
    robots_allowed: int | None = None,
    notes: str | None = None,
) -> int:
    """Fetch existing source by name or insert a new record.

    Inputs:
        conn: Open SQLite connection.
        name: Unique source name string.
        base_url: Optional root URL.
        licence: Optional licence description.
        robots_allowed: 1 if allowed, 0 if forbidden, or None.
        notes: Optional descriptive notes.

    Outputs:
        Integer primary key id of the source.

    Example:
        >>> src_id = get_or_create_source(conn, name="JORADP")
        >>> isinstance(src_id, int)
        True
    """
    row = conn.execute("SELECT id FROM source WHERE name = ?;", (name,)).fetchone()
    if row is not None:
        return int(row["id"])

    cur = conn.execute(
        "INSERT INTO source (name, base_url, licence, robots_allowed, notes) "
        "VALUES (?, ?, ?, ?, ?);",
        (name, base_url, licence, robots_allowed, notes),
    )
    return int(cur.lastrowid)


# @feature X2  insert_source_document - inserts an ingested document file record
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def insert_source_document(
    conn: sqlite3.Connection,
    *,
    source_id: int | None,
    kind: str,
    title: str | None,
    language: str,
    url: str | None,
    local_path: str | Path | None,
    sha256: str,
    extraction_method: str,
    page_count: int | None,
    jo_year: int | None = None,
    jo_number: str | None = None,
    publication_date: str | None = None,
) -> int:
    """Insert a source document file record into source_document.

    Inputs:
        conn: Open SQLite connection.
        source_id: Optional source foreign key.
        kind: Document classification ('jo_issue', 'consolidated_text', 'other').
        title: Document title or header.
        language: Language code ('fr' or 'ar').
        url: Source download URL.
        local_path: Path on local disk.
        sha256: Unique SHA-256 digest of original PDF file.
        extraction_method: 'text_layer', 'ocr', or 'manual'.
        page_count: Number of pages in source document.
        jo_year: Optional gazette year.
        jo_number: Optional gazette issue number.
        publication_date: Optional ISO publication date (YYYY-MM-DD).

    Outputs:
        Integer primary key id of the created document row.

    Example:
        >>> doc_id = insert_source_document(conn, source_id=1, kind="other", ...)
    """
    _validate_date(publication_date, "publication_date")
    cur = conn.execute(
        "INSERT INTO source_document (source_id, kind, title, jo_year, jo_number, "
        "language, url, local_path, sha256, extraction_method, page_count, publication_date) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
        (
            source_id,
            kind,
            title,
            jo_year,
            jo_number,
            language,
            url,
            str(local_path) if local_path is not None else None,
            sha256,
            extraction_method,
            page_count,
            publication_date,
        ),
    )
    return int(cur.lastrowid)


# @feature X2  find_source_document_by_sha - finds document id by SHA-256 digest
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def find_source_document_by_sha(conn: sqlite3.Connection, sha256: str) -> int | None:
    """Look up a source_document primary key by its SHA-256 hash.

    Inputs:
        conn: Open SQLite connection.
        sha256: SHA-256 hexadecimal string.

    Outputs:
        Integer document id if found, else None.

    Example:
        >>> doc_id = find_source_document_by_sha(conn, "abc...")
    """
    row = conn.execute("SELECT id FROM source_document WHERE sha256 = ?;", (sha256,)).fetchone()
    return int(row["id"]) if row is not None else None


# @feature X2  delete_source_document - deletes document and cascades related rows
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def delete_source_document(conn: sqlite3.Connection, source_document_id: int) -> None:
    """Delete a source document and cascade-delete all child legal texts.

    Inputs:
        conn: Open SQLite connection.
        source_document_id: Primary key id of document to remove.

    Outputs:
        None.

    Example:
        >>> delete_source_document(conn, 1)
    """
    # The FTS table is standalone (no triggers): remove its rows first, while the
    # joins from the document down to the article versions still exist.
    conn.execute(
        "DELETE FROM fts_article WHERE rowid IN ("
        "  SELECT av.id FROM article_version av "
        "  JOIN article a ON a.id = av.article_id "
        "  JOIN legal_text lt ON lt.id = a.legal_text_id "
        "  WHERE lt.source_document_id = ?"
        ");",
        (source_document_id,),
    )
    conn.execute("DELETE FROM source_document WHERE id = ?;", (source_document_id,))
    # Only unreferenced stubs may go: is_stub = 1, no source document, and no
    # relation, abrogation or version introduction points at them.
    conn.execute(
        "DELETE FROM legal_text WHERE is_stub = 1 AND source_document_id IS NULL "
        "AND id NOT IN (SELECT from_text_id FROM text_relation) "
        "AND id NOT IN (SELECT to_text_id FROM text_relation WHERE to_text_id IS NOT NULL) "
        "AND id NOT IN (SELECT abrogated_by_text_id FROM article "
        "               WHERE abrogated_by_text_id IS NOT NULL) "
        "AND id NOT IN (SELECT introduced_by_text_id FROM article_version "
        "               WHERE introduced_by_text_id IS NOT NULL);"
    )


# @feature X2  insert_legal_text - inserts legal text entity with metadata
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def insert_legal_text(
    conn: sqlite3.Connection,
    *,
    ref_key: str,
    kind: str,
    norm_rank: int,
    number: str | None = None,
    date_signed: str | None = None,
    title: str | None = None,
    source_document_id: int | None = None,
    is_consolidated: bool = False,
    snapshot_not_before: str | None = None,
    is_stub: bool = False,
    preamble: str | None = None,
    closing: str | None = None,
    notes: str | None = None,
    page_start: int | None = None,
    page_end: int | None = None,
    language: str = "fr",
    parallel_of_id: int | None = None,
    jo_number: str | None = None,
) -> int:
    """Insert a legal text record into legal_text.

    Inputs:
        conn: Open SQLite connection.
        ref_key: Stable unique slug identifier matching ^[a-z0-9][a-z0-9-]*$.
        kind: Classification ('loi', 'decret_executif', etc.).
        norm_rank: Integer rank between 1 and 5.
        number: Optional statutory identifier number.
        date_signed: Optional enactment date in YYYY-MM-DD.
        title: Descriptive title.
        source_document_id: Foreign key to source_document.
        is_consolidated: True if text incorporates subsequent amendments.
        snapshot_not_before: Optional lower bound date of consolidation.
        is_stub: True if text is a placeholder known only by reference.
        preamble: Preceding introductory text.
        closing: Enactment formula and signatures.
        notes: Editorial notes.
        page_start: First page number in source document.
        page_end: Last page number in source document.
        language: Text language ('fr' or 'ar').
        parallel_of_id: Optional foreign key to parallel-language legal_text.
        jo_number: Optional JORADP issue number string for same-day tie-breaking.

    Outputs:
        Integer primary key id of created legal_text.

    Example:
        >>> tid = insert_legal_text(conn, ref_key="loi-90-11", kind="loi", norm_rank=2)
    """
    _validate_ref_key(ref_key)
    _validate_date(date_signed, "date_signed")
    _validate_date(snapshot_not_before, "snapshot_not_before")

    cur = conn.execute(
        "INSERT INTO legal_text (ref_key, source_document_id, kind, number, "
        "date_signed, title, norm_rank, is_consolidated, snapshot_not_before, "
        "is_stub, preamble, closing, notes, page_start, page_end, "
        "language, parallel_of_id, jo_number) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
        (
            ref_key,
            source_document_id,
            kind,
            number,
            date_signed,
            title,
            norm_rank,
            1 if is_consolidated else 0,
            snapshot_not_before,
            1 if is_stub else 0,
            preamble,
            closing,
            notes,
            page_start,
            page_end,
            language,
            parallel_of_id,
            jo_number,
        ),
    )
    return int(cur.lastrowid)


# @feature X2  find_legal_text_id - looks up legal text id by ref_key
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def find_legal_text_id(conn: sqlite3.Connection, ref_key: str) -> int | None:
    """Find legal_text primary key id by its human-readable ref_key slug.

    Inputs:
        conn: Open SQLite connection.
        ref_key: Slug identifier, e.g. 'loi-90-11'.

    Outputs:
        Integer id if found, else None.

    Example:
        >>> tid = find_legal_text_id(conn, "loi-90-11")
    """
    row = conn.execute("SELECT id FROM legal_text WHERE ref_key = ?;", (ref_key,)).fetchone()
    return int(row["id"]) if row is not None else None


# @feature X2  insert_structural_unit - inserts hierarchy unit like Titre or Chapitre
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def insert_structural_unit(
    conn: sqlite3.Connection,
    *,
    legal_text_id: int,
    parent_id: int | None,
    level: int,
    label: str,
    order_idx: int,
) -> int:
    """Insert a structural heading node into structural_unit.

    Inputs:
        conn: Open SQLite connection.
        legal_text_id: Parent legal text id.
        parent_id: Optional parent structural unit id in tree.
        level: Integer level (1 to 4).
        label: Full heading title string.
        order_idx: Document-order sequence index.

    Outputs:
        Integer primary key id of created structural unit.

    Example:
        >>> uid = insert_structural_unit(
        ...     conn, legal_text_id=1, parent_id=None, level=1, label="TITRE I", order_idx=1
        ... )
    """
    cur = conn.execute(
        "INSERT INTO structural_unit (legal_text_id, parent_id, level, label, order_idx) "
        "VALUES (?, ?, ?, ?, ?);",
        (legal_text_id, parent_id, level, label, order_idx),
    )
    return int(cur.lastrowid)


# @feature X2  insert_article - inserts article statutory identity
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def insert_article(
    conn: sqlite3.Connection,
    *,
    legal_text_id: int,
    unit_id: int | None,
    number: str,
    base_number: int,
    sub_number: int | None,
    suffix: str | None,
    order_idx: int,
) -> int:
    """Insert an article statutory identity row into article.

    Inputs:
        conn: Open SQLite connection.
        legal_text_id: Foreign key to legal_text.
        unit_id: Optional foreign key to structural_unit.
        number: Full article number string, e.g. '73-1' or '33 bis'.
        base_number: Integer base number, e.g. 73.
        sub_number: Optional integer sub-article number, e.g. 1.
        suffix: Optional Latin suffix, e.g. 'bis'.
        order_idx: Document-order sequence index.

    Outputs:
        Integer primary key id of created article.

    Example:
        >>> aid = insert_article(
        ...     conn, legal_text_id=1, unit_id=None, number="1",
        ...     base_number=1, sub_number=None, suffix=None, order_idx=1
        ... )
    """
    cur = conn.execute(
        "INSERT INTO article (legal_text_id, unit_id, number, base_number, "
        "sub_number, suffix, order_idx) "
        "VALUES (?, ?, ?, ?, ?, ?, ?);",
        (
            legal_text_id,
            unit_id,
            number,
            base_number,
            sub_number,
            suffix,
            order_idx,
        ),
    )
    return int(cur.lastrowid)


# @feature X2  insert_article_version - inserts content snapshot of an article
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def insert_article_version(
    conn: sqlite3.Connection,
    *,
    article_id: int,
    content: str,
    paragraphs: Sequence[str],
    valid_from: str | None = None,
    valid_to: str | None = None,
    version_kind: str = "consolidated_snapshot",
    introduced_by_text_id: int | None = None,
    page_start: int | None = None,
    page_end: int | None = None,
    is_abrogated_marker: bool = False,
    flags: Sequence[str] = (),
) -> int:
    """Insert an article text version into article_version.

    Inputs:
        conn: Open SQLite connection.
        article_id: Foreign key to article identity.
        content: Verbatim text of the article.
        paragraphs: Sequence of alineas strings.
        valid_from: Optional starting date in YYYY-MM-DD.
        valid_to: Optional abrogation/superseded date in YYYY-MM-DD.
        version_kind: 'original', 'amendment', or 'consolidated_snapshot'.
        introduced_by_text_id: Optional amending text foreign key.
        page_start: Starting page in source PDF.
        page_end: Ending page in source PDF.
        is_abrogated_marker: True if text marks article as abrogated.
        flags: Sequence of warning or anomaly flags.

    Outputs:
        Integer primary key id of created article version.

    Example:
        >>> vid = insert_article_version(conn, article_id=1, content="...", paragraphs=["..."])
    """
    _validate_date(valid_from, "valid_from")
    _validate_date(valid_to, "valid_to")

    c_hash = content_hash(content)
    p_json = json.dumps(list(paragraphs), ensure_ascii=False)
    f_json = json.dumps(list(flags), ensure_ascii=False)

    cur = conn.execute(
        "INSERT INTO article_version (article_id, introduced_by_text_id, version_kind, "
        "content, paragraphs_json, valid_from, valid_to, content_hash, "
        "page_start, page_end, is_abrogated_marker, flags_json) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
        (
            article_id,
            introduced_by_text_id,
            version_kind,
            content,
            p_json,
            valid_from,
            valid_to,
            c_hash,
            page_start,
            page_end,
            1 if is_abrogated_marker else 0,
            f_json,
        ),
    )
    return int(cur.lastrowid)


# @feature X2  insert_text_relation - inserts cross-text modification or citation link
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def insert_text_relation(
    conn: sqlite3.Connection,
    *,
    from_text_id: int,
    relation_type: str,
    to_text_id: int | None = None,
    to_article_id: int | None = None,
    effective_date: str | None = None,
    evidence_snippet: str | None = None,
    status: str = "proposed",
) -> int:
    """Insert a legal relationship edge into text_relation.

    Inputs:
        conn: Open SQLite connection.
        from_text_id: Modifying or citing source legal_text id.
        relation_type: 'modifies', 'abrogates', 'completes', 'applies', 'cites'.
        to_text_id: Optional target legal_text id.
        to_article_id: Optional target article id.
        effective_date: Optional effective date in YYYY-MM-DD.
        evidence_snippet: Excerpt from modifying text establishing relation.
        status: Validation status ('proposed', 'validated', 'rejected', 'unresolved').

    Outputs:
        Integer primary key id of created relation edge.

    Example:
        >>> rid = insert_text_relation(conn, from_text_id=2, relation_type="modifies", to_text_id=1)
    """
    _validate_date(effective_date, "effective_date")

    cur = conn.execute(
        "INSERT INTO text_relation (from_text_id, to_text_id, to_article_id, "
        "relation_type, effective_date, evidence_snippet, status) "
        "VALUES (?, ?, ?, ?, ?, ?, ?);",
        (
            from_text_id,
            to_text_id,
            to_article_id,
            relation_type,
            effective_date,
            evidence_snippet,
            status,
        ),
    )
    return int(cur.lastrowid)


# @feature X2  article_ref - formats canonical article reference string
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def article_ref(conn: sqlite3.Connection, article_id: int) -> str | None:
    """Format canonical human-readable reference '<ref_key>#<number>'.

    Inputs:
        conn: Open SQLite connection.
        article_id: Primary key id of article.

    Outputs:
        String reference like 'loi-90-11#73-1', or None if not found.

    Example:
        >>> ref = article_ref(conn, 1)
        >>> ref
        'loi-90-11#1'
    """
    row = conn.execute(
        "SELECT lt.ref_key, a.number "
        "FROM article a JOIN legal_text lt ON a.legal_text_id = lt.id "
        "WHERE a.id = ?;",
        (article_id,),
    ).fetchone()
    if row is None:
        return None
    return f"{row['ref_key']}#{row['number']}"


# @feature X2  resolve_article_ref - resolves reference string to article id
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def resolve_article_ref(conn: sqlite3.Connection, ref: str) -> int | None:
    """Resolve reference string '<ref_key>#<number>' to article primary key id.

    Inputs:
        conn: Open SQLite connection.
        ref: Reference string with '#' separating ref_key and article number.

    Outputs:
        Integer article id if found, else None.

    Example:
        >>> aid = resolve_article_ref(conn, "loi-90-11#73-1")
    """
    ref_key, sep, number = ref.rpartition("#")
    if not sep or not ref_key or not number:
        return None

    row = conn.execute(
        "SELECT a.id "
        "FROM article a JOIN legal_text lt ON a.legal_text_id = lt.id "
        "WHERE lt.ref_key = ? AND a.number = ?;",
        (ref_key, number),
    ).fetchone()
    return int(row["id"]) if row is not None else None


# @feature X2  fetch_article_versions - fetches versions ordered by valid_from then id
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def fetch_article_versions(conn: sqlite3.Connection, article_id: int) -> list[dict[str, Any]]:
    """Fetch all versions of an article ordered with NULL valid_from first.

    Inputs:
        conn: Open SQLite connection.
        article_id: Target article primary key.

    Outputs:
        List of dictionaries representing version records.

    Example:
        >>> vers = fetch_article_versions(conn, 1)
    """
    rows = conn.execute(
        "SELECT * FROM article_version "
        "WHERE article_id = ? "
        "ORDER BY (valid_from IS NOT NULL), valid_from ASC, id ASC;",
        (article_id,),
    ).fetchall()
    return [dict(row) for row in rows]


# @feature F3.3  fetch_abrogating_ref_key - returns the text that abrogated an article
# @tests   backend/tests/f3_versions/test_version_manager.py
# @demo    make demo F=F3.3
def fetch_abrogating_ref_key(conn: sqlite3.Connection, article_id: int) -> str | None:
    """Return the ref_key of the legal text that abrogated an article.

    Inputs: open SQLite connection and article primary key.
    Outputs: ref_key string, or None when unknown or not abrogated.
    Example: fetch_abrogating_ref_key(conn, 5) -> 'fake-law-2'
    """
    row = conn.execute(
        "SELECT lt.ref_key FROM article a "
        "JOIN legal_text lt ON lt.id = a.abrogated_by_text_id WHERE a.id = ?;",
        (article_id,),
    ).fetchone()
    return str(row["ref_key"]) if row is not None else None


# @feature F3.2  fetch_text_relation - reads one text_relation row
# @tests   backend/tests/f3_versions/test_apply_relation.py
# @demo    make demo F=F3.2
def fetch_text_relation(conn: sqlite3.Connection, relation_id: int) -> dict[str, Any] | None:
    """Read one text_relation row.

    Inputs: open SQLite connection, relation id. Outputs: row as a dict, or None.
    Example: fetch_text_relation(conn, 7)
    """
    row = conn.execute("SELECT * FROM text_relation WHERE id = ?;", (relation_id,)).fetchone()
    return dict(row) if row is not None else None


# @feature F3.2  fetch_article - reads one article row
# @tests   backend/tests/f3_versions/test_apply_relation.py
# @demo    make demo F=F3.2
def fetch_article(conn: sqlite3.Connection, article_id: int) -> dict[str, Any] | None:
    """Read one article row.

    Inputs: open SQLite connection, article id. Outputs: row as a dict, or None.
    Example: fetch_article(conn, 5)
    """
    row = conn.execute("SELECT * FROM article WHERE id = ?;", (article_id,)).fetchone()
    return dict(row) if row is not None else None


# @feature F3.2  fetch_legal_text - reads the identity and dates of one legal text
# @tests   backend/tests/f3_versions/test_apply_relation.py
# @demo    make demo F=F3.2
def fetch_legal_text(conn: sqlite3.Connection, text_id: int) -> dict[str, Any] | None:
    """Read the identity and dates of one legal text.

    Inputs: open SQLite connection, legal text id. Outputs: row as a dict, or None.
    Example: fetch_legal_text(conn, 2)
    """
    row = conn.execute(
        "SELECT id, ref_key, date_signed, snapshot_not_before FROM legal_text WHERE id = ?;",
        (text_id,),
    ).fetchone()
    return dict(row) if row is not None else None


# @feature F3.2  set_version_end - sets the last day of a version
# @tests   backend/tests/f3_versions/test_apply_relation.py
# @demo    make demo F=F3.2
def set_version_end(conn: sqlite3.Connection, version_id: int, valid_to: str) -> None:
    """Set the last day of a version.

    Inputs: open SQLite connection, version id, ISO date. Outputs: None.
    Example: set_version_end(conn, 1, "2000-12-31")
    """
    _validate_date(valid_to, "valid_to")
    conn.execute("UPDATE article_version SET valid_to = ? WHERE id = ?;", (valid_to, version_id))


# @feature F3.2  date_article_version - records when a known wording started
# @tests   backend/tests/f3_versions/test_apply_relation.py
# @demo    make demo F=F3.2
def date_article_version(
    conn: sqlite3.Connection, version_id: int, valid_from: str, introduced_by_text_id: int
) -> None:
    """Record when a known wording started and which text introduced it.

    Inputs: open SQLite connection, version id, ISO date, amending text id. Outputs: None.
    Example: date_article_version(conn, 3, "1996-07-10", 5)
    """
    _validate_date(valid_from, "valid_from")
    conn.execute(
        "UPDATE article_version SET valid_from = ?, introduced_by_text_id = ? WHERE id = ?;",
        (valid_from, introduced_by_text_id, version_id),
    )


# @feature F3.2  set_article_abrogation - marks an article as abrogated
# @tests   backend/tests/f3_versions/test_apply_relation.py
# @demo    make demo F=F3.2
def set_article_abrogation(
    conn: sqlite3.Connection, article_id: int, abrogated_on: str, by_text_id: int
) -> None:
    """Mark an article as abrogated from a date.

    Inputs: open SQLite connection, article id, ISO date, abrogating text id. Outputs: None.
    Example: set_article_abrogation(conn, 5, "2001-05-01", 9)
    """
    _validate_date(abrogated_on, "abrogated_on")
    conn.execute(
        "UPDATE article SET abrogated_on = ?, abrogated_by_text_id = ? WHERE id = ?;",
        (abrogated_on, by_text_id, article_id),
    )


# @feature F3.2  insert_article_in_order - inserts an article at its place in a law
# @tests   backend/tests/f3_versions/test_apply_relation.py
# @demo    make demo F=F3.2
def insert_article_in_order(conn: sqlite3.Connection, legal_text_id: int, number: str) -> int:
    """Insert an article identity after the last smaller number, shifting the next ones.

    The article joins a chapter only when both its neighbours are in that chapter.
    Inputs: open SQLite connection, legal text id, article number. Outputs: new article id.
    Example: insert_article_in_order(conn, 2, "5 bis")
    """
    base, sub, _ = article_sort_key(number)
    rows = conn.execute(
        "SELECT id, number, unit_id, order_idx FROM article WHERE legal_text_id = ? "
        "ORDER BY order_idx;",
        (legal_text_id,),
    ).fetchall()
    smaller = [row for row in rows if article_sort_key(row["number"]) < article_sort_key(number)]
    previous = smaller[-1] if smaller else None
    position = int(previous["order_idx"]) + 1 if previous is not None else 1
    following = [row for row in rows if row["order_idx"] >= position]
    for row in reversed(following):
        conn.execute("UPDATE article SET order_idx = order_idx + 1 WHERE id = ?;", (row["id"],))
    same_unit = (
        previous is not None and following and previous["unit_id"] == following[0]["unit_id"]
    )
    suffix = number.partition(" ")[2] or None
    return insert_article(
        conn,
        legal_text_id=legal_text_id,
        unit_id=previous["unit_id"] if same_unit else None,
        number=number,
        base_number=base,
        sub_number=None if suffix else (sub or None),
        suffix=suffix,
        order_idx=position,
    )


# @feature F3.2  update_legal_text_from_source - hydrates stub legal_text metadata
# @tests   backend/tests/f3_versions/test_ord_97_03_loader.py
# @demo    make demo F=F3.2
def update_legal_text_from_source(
    conn: sqlite3.Connection,
    *,
    text_id: int,
    source_document_id: int,
    date_signed: str,
    title: str,
    preamble: str,
    closing: str,
    notes: str,
    page_start: int,
    page_end: int,
) -> None:
    """Update a legal_text row with verified source_document provenance and metadata.

    Inputs: open SQLite connection, legal_text id, source_document_id, dates, texts, pages.
    Outputs: None. Caller commits transaction.
    Example: update_legal_text_from_source(conn, text_id=7, source_document_id=18, ...)
    """
    _validate_date(date_signed, "date_signed")
    conn.execute(
        "UPDATE legal_text SET source_document_id = ?, date_signed = ?, title = ?, "
        "is_stub = 0, preamble = ?, closing = ?, notes = ?, page_start = ?, page_end = ? "
        "WHERE id = ?;",
        (
            source_document_id,
            date_signed,
            title,
            preamble,
            closing,
            notes,
            page_start,
            page_end,
            text_id,
        ),
    )


# @feature F3.2  update_legal_text_notes - updates editorial notes on a legal_text row
# @tests   backend/tests/f3_versions/test_ord_97_03_loader.py
# @demo    make demo F=F3.2
def update_legal_text_notes(conn: sqlite3.Connection, ref_key: str, notes: str) -> None:
    """Update legal_text.notes for an existing ref_key. Caller commits transaction.

    Inputs: open SQLite connection, ref_key slug, notes string. Outputs: None.
    Example: update_legal_text_notes(conn, 'loi-90-11', 'Corrected snapshot notes.')
    """
    conn.execute("UPDATE legal_text SET notes = ? WHERE ref_key = ?;", (notes, ref_key))


# @feature F3.2  link_text_to_source - records the JO issue and pages of a partly loaded text
# @tests   backend/tests/f3_versions/test_art73_loader.py
# @demo    make demo F=F3.2
def link_text_to_source(
    conn: sqlite3.Connection,
    *,
    text_id: int,
    source_document_id: int,
    page_start: int,
    page_end: int,
) -> None:
    """Record where a legal text is printed, without changing its stub status.

    Owner: Anas. Feature F3.2.

    A stub text keeps is_stub = 1 because its own articles are still not loaded.
    Inputs: open SQLite connection, legal_text id, source_document id, PDF pages.
    Outputs: None. Caller commits the transaction.
    Example: link_text_to_source(conn, text_id=3, source_document_id=4, page_start=7, page_end=8)
    """
    conn.execute(
        "UPDATE legal_text SET source_document_id = ?, page_start = ?, page_end = ? WHERE id = ?;",
        (source_document_id, page_start, page_end, text_id),
    )


# @feature X2  update_legal_text_snapshot_not_before - sets snapshot_not_before on a legal_text row
# @tests   backend/tests/f3_versions/test_ord_97_03_loader.py
# @demo    make demo F=X2
def update_legal_text_snapshot_not_before(
    conn: sqlite3.Connection, ref_key: str, snapshot_not_before: str | None
) -> int:
    """Update legal_text.snapshot_not_before for an existing ref_key and return rowcount.

    Inputs: open SQLite connection, ref_key slug, ISO date YYYY-MM-DD or None.
    Outputs: integer number of rows updated. Caller commits transaction.
    Example: update_legal_text_snapshot_not_before(conn, 'constitution-1996-extract', '1996-12-07')
    """
    if snapshot_not_before is not None:
        _validate_date(snapshot_not_before, "snapshot_not_before")
    cur = conn.execute(
        "UPDATE legal_text SET snapshot_not_before = ? WHERE ref_key = ?;",
        (snapshot_not_before, ref_key),
    )
    return int(cur.rowcount)


# @feature X2  update_source_document_publication_date - sets publication_date on a source_document
# @tests   backend/tests/f3_versions/test_amending_loader.py
# @demo    make demo F=X2
def update_source_document_publication_date(
    conn: sqlite3.Connection, doc_id: int, publication_date: str
) -> None:
    """Set source_document.publication_date (YYYY-MM-DD) for a given source_document id.

    Inputs: open SQLite connection, source_document id, ISO date YYYY-MM-DD.
    Outputs: None. Caller commits transaction.
    Example: update_source_document_publication_date(conn, 2, '1991-12-25')
    """
    _validate_date(publication_date, "publication_date")
    conn.execute(
        "UPDATE source_document SET publication_date = ? WHERE id = ?;",
        (publication_date, doc_id),
    )


# @feature X2  find_source_document_by_filename - finds a source_document by local_path filename
# @tests   backend/tests/f2_structure/test_arabic_loader.py
# @demo    make demo F=X2
def find_source_document_by_filename(conn: sqlite3.Connection, filename: str) -> int | None:
    """Find source_document id whose local_path ends with filename (case-insensitive).

    Inputs: open SQLite connection, PDF basename like 'A1990017.pdf'.
    Outputs: source_document id or None.
    Example: find_source_document_by_filename(conn, 'A1990017.pdf')
    """
    rows = conn.execute("SELECT id, local_path FROM source_document WHERE local_path IS NOT NULL;")
    target = filename.lower()
    for row in rows:
        path = str(row["local_path"]).replace("\\", "/").lower()
        if path == target or path.endswith(f"/{target}"):
            return int(row["id"])
    return None


# @feature X2  update_legal_text_jo_and_parallel - updates jo_number and parallel_of_id
# @tests   backend/tests/f2_structure/test_arabic_loader.py
# @demo    make demo F=X2
def update_legal_text_jo_and_parallel(
    conn: sqlite3.Connection,
    *,
    text_id: int,
    jo_number: str | None = None,
    parallel_of_id: int | None = None,
) -> None:
    """Update jo_number and/or parallel_of_id on an existing legal_text row.

    Inputs: open SQLite connection, legal_text id, optional jo_number, optional parallel_of_id.
    Outputs: None. Caller commits transaction.
    Example: update_legal_text_jo_and_parallel(conn, text_id=8, jo_number='17', parallel_of_id=2)
    """
    if jo_number is not None:
        conn.execute("UPDATE legal_text SET jo_number = ? WHERE id = ?;", (jo_number, text_id))
    if parallel_of_id is not None:
        conn.execute(
            "UPDATE legal_text SET parallel_of_id = ? WHERE id = ?;", (parallel_of_id, text_id)
        )


# @feature X2  count_articles_for_text - counts article rows belonging to a legal_text
# @tests   backend/tests/f3_versions/test_amending_loader.py
# @demo    make demo F=X2
def count_articles_for_text(conn: sqlite3.Connection, legal_text_id: int) -> int:
    """Return number of articles currently stored for legal_text_id.

    Inputs: open SQLite connection, legal_text id.
    Outputs: integer count of articles.
    Example: count_articles_for_text(conn, 3) -> 4
    """
    row = conn.execute(
        "SELECT COUNT(*) AS n FROM article WHERE legal_text_id = ?;", (legal_text_id,)
    ).fetchone()
    return int(row["n"]) if row is not None else 0


# @feature F3.2  replace_article_version_source - updates a version with verified source text
# @tests   backend/tests/f3_versions/test_ord_97_03_loader.py
# @demo    make demo F=F3.2
def replace_article_version_source(
    conn: sqlite3.Connection,
    *,
    version_id: int,
    introduced_by_text_id: int,
    version_kind: str,
    valid_from: str,
    content: str,
    paragraphs: Sequence[str],
    page_start: int,
    page_end: int,
) -> bool:
    """Update an article_version with verified original source wording and return hash_changed.

    Inputs: open SQLite connection, version_id, provenance fields, content, paragraphs, pages.
    Outputs: True when content_hash changed compared to the previously stored version.
    Example: changed = replace_article_version_source(conn, version_id=29, ...)
    """
    _validate_date(valid_from, "valid_from")
    row = conn.execute(
        "SELECT content_hash FROM article_version WHERE id = ?;", (version_id,)
    ).fetchone()
    if row is None:
        raise ValueError(f"unknown article_version id: {version_id}")
    new_hash = content_hash(content)
    changed = str(row["content_hash"]) != new_hash
    conn.execute(
        "UPDATE article_version SET introduced_by_text_id = ?, version_kind = ?, "
        "valid_from = ?, content = ?, paragraphs_json = ?, content_hash = ?, "
        "page_start = ?, page_end = ? WHERE id = ?;",
        (
            introduced_by_text_id,
            version_kind,
            valid_from,
            content,
            json.dumps(list(paragraphs), ensure_ascii=False),
            new_hash,
            page_start,
            page_end,
            version_id,
        ),
    )
    return changed


# @feature F3.2  reject_text_level_stub_relations - marks text-level stub relations superseded
# @tests   backend/tests/f3_versions/test_ord_97_03_loader.py
# @demo    make demo F=F3.2
def reject_text_level_stub_relations(
    conn: sqlite3.Connection,
    *,
    from_text_id: int,
    to_text_id: int,
    validated_by: str,
    validated_at: str,
) -> int:
    """Mark text-level stub relations (to_article_id IS NULL) as rejected/superseded.

    Inputs: connection, from_text_id, to_text_id, reviewer name, UTC ISO timestamp.
    Outputs: count of updated rows.
    Example: reject_text_level_stub_relations(conn, from_text_id=7, to_text_id=2, ...)
    """
    cur = conn.execute(
        "UPDATE text_relation SET status = 'rejected', validated_by = ?, validated_at = ? "
        "WHERE from_text_id = ? AND to_text_id = ? AND to_article_id IS NULL "
        "AND relation_type = 'modifies' AND status != 'rejected';",
        (validated_by, validated_at, from_text_id, to_text_id),
    )
    return int(cur.rowcount)


# @feature F3.2  upsert_validated_article_relation - ensures one validated article relation
# @tests   backend/tests/f3_versions/test_ord_97_03_loader.py
# @demo    make demo F=F3.2
def upsert_validated_article_relation(
    conn: sqlite3.Connection,
    *,
    from_text_id: int,
    to_text_id: int,
    to_article_id: int,
    relation_type: str,
    effective_date: str,
    evidence_snippet: str,
    validated_by: str,
    validated_at: str,
) -> int:
    """Return existing or newly inserted validated article-level text_relation id.

    Inputs: connection, from/to text ids, target article id, type, date, evidence, reviewer.
    Outputs: integer text_relation primary key id.
    Example: rid = upsert_validated_article_relation(conn, from_text_id=7, ...)
    """
    _validate_date(effective_date, "effective_date")
    row = conn.execute(
        "SELECT id FROM text_relation "
        "WHERE from_text_id = ? AND to_article_id = ? AND relation_type = ?;",
        (from_text_id, to_article_id, relation_type),
    ).fetchone()
    if row is not None:
        rid = int(row["id"])
        conn.execute(
            "UPDATE text_relation SET to_text_id = ?, effective_date = ?, "
            "evidence_snippet = ?, status = 'validated', validated_by = ?, validated_at = ? "
            "WHERE id = ?;",
            (to_text_id, effective_date, evidence_snippet, validated_by, validated_at, rid),
        )
        return rid
    cur = conn.execute(
        "INSERT INTO text_relation (from_text_id, to_text_id, to_article_id, "
        "relation_type, effective_date, evidence_snippet, status, validated_by, validated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, 'validated', ?, ?);",
        (
            from_text_id,
            to_text_id,
            to_article_id,
            relation_type,
            effective_date,
            evidence_snippet,
            validated_by,
            validated_at,
        ),
    )
    return int(cur.lastrowid)


# @feature X2  count_rows - returns total row count for an allowlisted table
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def count_rows(conn: sqlite3.Connection, table: str) -> int:
    """Count rows in a database table verified against allowlist.

    Inputs:
        conn: Open SQLite connection.
        table: Table name to count.

    Outputs:
        Total integer row count.

    Example:
        >>> count = count_rows(conn, "article")
    """
    if table not in ALLOWED_TABLES:
        raise ValueError(f"Table '{table}' is not in allowlist of schema tables")

    cur = conn.execute(f"SELECT COUNT(*) FROM {table};")
    return int(cur.fetchone()[0])


def _build_heading_path(
    unit_id: int | None,
    unit_map: dict[int, tuple[int | None, str]],
) -> str:
    """Construct '/' separated path of structural unit labels from root to node."""
    if unit_id is None or unit_id not in unit_map:
        return ""
    path: list[str] = []
    curr: int | None = unit_id
    seen: set[int] = set()
    while curr is not None and curr in unit_map and curr not in seen:
        seen.add(curr)
        parent_id, label = unit_map[curr]
        path.append(label)
        curr = parent_id
    path.reverse()
    return " / ".join(path)


# @feature X2  rebuild_fts - rebuilds FTS5 full-text search index from versions
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def rebuild_fts(conn: sqlite3.Connection) -> int:
    """Rebuild fts_article index from article_version and structural_unit records.

    Inputs:
        conn: Open SQLite connection.

    Outputs:
        Total number of index entries inserted into fts_article.

    Example:
        >>> total = rebuild_fts(conn)
    """
    units = conn.execute("SELECT id, parent_id, label FROM structural_unit;").fetchall()
    unit_map = {
        int(u["id"]): (
            int(u["parent_id"]) if u["parent_id"] is not None else None,
            str(u["label"]),
        )
        for u in units
    }

    versions = conn.execute(
        "SELECT av.id AS version_id, av.content, a.unit_id "
        "FROM article_version av JOIN article a ON av.article_id = a.id "
        "ORDER BY av.id;"
    ).fetchall()

    conn.execute("DELETE FROM fts_article;")
    for row in versions:
        headings = _build_heading_path(row["unit_id"], unit_map)
        conn.execute(
            "INSERT INTO fts_article (rowid, body, headings) VALUES (?, ?, ?);",
            (row["version_id"], row["content"], headings),
        )
    return len(versions)


# @feature X1  llm_cache_get - reads a cached raw model response by cache key
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X1
def llm_cache_get(conn: sqlite3.Connection, cache_key: str) -> dict[str, Any] | None:
    """Return the cached response row for a cache key, or None when absent.

    Inputs:
        conn: Open SQLite connection.
        cache_key: sha256 hex cache key.

    Outputs:
        Dict with keys response, model, tokens_in, tokens_out; or None.

    Example:
        >>> llm_cache_get(conn, "unknown-key") is None
        True
    """
    row = conn.execute(
        "SELECT response, model, tokens_in, tokens_out FROM llm_cache WHERE cache_key = ?;",
        (cache_key,),
    ).fetchone()
    return dict(row) if row is not None else None


# @feature X1  llm_cache_put - stores or overwrites a cached raw model response
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X1
def llm_cache_put(
    conn: sqlite3.Connection,
    *,
    cache_key: str,
    model: str,
    prompt_hash: str,
    response: str,
    tokens_in: int | None,
    tokens_out: int | None,
) -> None:
    """Insert a cache entry, replacing the existing entry with the same key.

    Inputs:
        conn: Open SQLite connection.
        cache_key: sha256 hex cache key.
        model: Model identifier that produced the response.
        prompt_hash: sha256 of the prompt text alone.
        response: Raw response text.
        tokens_in: Prompt token count or None.
        tokens_out: Response token count or None.

    Outputs:
        None.

    Example:
        >>> llm_cache_put(conn, cache_key="k", model="m", prompt_hash="h",
        ...               response="r", tokens_in=1, tokens_out=1)
    """
    conn.execute(
        "INSERT INTO llm_cache (cache_key, model, prompt_hash, response, tokens_in, tokens_out) "
        "VALUES (?, ?, ?, ?, ?, ?) "
        "ON CONFLICT(cache_key) DO UPDATE SET model = excluded.model, "
        "prompt_hash = excluded.prompt_hash, response = excluded.response, "
        "tokens_in = excluded.tokens_in, tokens_out = excluded.tokens_out, "
        "created_at = datetime('now');",
        (cache_key, model, prompt_hash, response, tokens_in, tokens_out),
    )
    conn.commit()


_CALL_LOG_SQL = (
    "INSERT INTO llm_call_log (task, model, mode, cache_hit, backend_calls, tokens_in, "
    "tokens_out, latency_ms, status, error) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);"
)


# @feature X1  llm_call_log_insert - appends one gateway request to the call log
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X1
def llm_call_log_insert(
    conn: sqlite3.Connection,
    *,
    task: str,
    model: str,
    mode: str,
    cache_hit: bool,
    backend_calls: int,
    tokens_in: int | None,
    tokens_out: int | None,
    latency_ms: int | None,
    status: str,
    error: str | None,
) -> int:
    """Insert one llm_call_log row and return its integer id.

    Inputs: connection and request/token/status metadata (error must already be redacted).
    Outputs: integer row id of the inserted call-log record.
    Example: llm_call_log_insert(conn, task='t', model='m', mode='fake', cache_hit=False,
        backend_calls=1, tokens_in=None, tokens_out=None, latency_ms=0, status='ok', error=None)
    """
    params = (
        task,
        model,
        mode,
        int(cache_hit),
        backend_calls,
        tokens_in,
        tokens_out,
        latency_ms,
        status,
        error,
    )
    cur = conn.execute(_CALL_LOG_SQL, params)
    conn.commit()
    return int(cur.lastrowid)


# @feature X1  llm_call_stats - aggregates the call log per mode and task
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X1
def llm_call_stats(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Aggregate llm_call_log into one dict per (mode, task).

    Inputs:
        conn: Open SQLite connection.

    Outputs:
        List of dicts ordered by mode then task with keys mode, task, requests,
        cache_hits, backend_calls, failures, tokens_in, tokens_out (NULL tokens count 0).

    Example:
        >>> llm_call_stats(conn)
        []
    """
    rows = conn.execute(
        "SELECT mode, task, COUNT(*) AS requests, SUM(cache_hit) AS cache_hits, "
        "SUM(backend_calls) AS backend_calls, "
        "SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) AS failures, "
        "SUM(COALESCE(tokens_in, 0)) AS tokens_in, SUM(COALESCE(tokens_out, 0)) AS tokens_out "
        "FROM llm_call_log GROUP BY mode, task ORDER BY mode, task;"
    ).fetchall()
    return [dict(row) for row in rows]


# @feature X1  llm_real_call_total - total real backend calls (quota consumed)
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X1
def llm_real_call_total(conn: sqlite3.Connection) -> int:
    """Return the sum of backend_calls over rows logged in real mode.

    Inputs:
        conn: Open SQLite connection.

    Outputs:
        Integer total, 0 when there are no real rows.

    Example:
        >>> llm_real_call_total(conn)
        0
    """
    row = conn.execute(
        "SELECT COALESCE(SUM(backend_calls), 0) FROM llm_call_log WHERE mode = 'real';"
    ).fetchone()
    return int(row[0])


# @feature X1  llm_usage_since - requests and tokens used in the last hours (daily guard)
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X1
def llm_usage_since(conn: sqlite3.Connection, *, hours: int, mode: str) -> dict[str, int]:
    """Sum backend calls and tokens of llm_call_log rows of one mode in a time window.

    Inputs: connection, window length in hours, mode ('fake' or 'real').
    Outputs: dict with requests (sum of backend_calls) and tokens (tokens_in plus
        tokens_out, NULL counted as 0); both 0 when there are no rows.
    Example: llm_usage_since(conn, hours=24, mode='real') -> {'requests': 0, 'tokens': 0}
    """
    row = conn.execute(
        "SELECT COALESCE(SUM(backend_calls), 0), "
        "COALESCE(SUM(COALESCE(tokens_in, 0) + COALESCE(tokens_out, 0)), 0) "
        "FROM llm_call_log WHERE mode = ? AND created_at >= datetime('now', ?);",
        (mode, f"-{int(hours)} hours"),
    ).fetchone()
    return {"requests": int(row[0]), "tokens": int(row[1])}


# @feature X1  llm_cache_all - every cache row, ordered by key (for export)
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X1
def llm_cache_all(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Return every llm_cache row ordered by cache_key.

    Inputs: connection. Outputs: list of dicts with cache_key, model, prompt_hash,
        response, tokens_in, tokens_out.
    Example: llm_cache_all(conn) -> []
    """
    rows = conn.execute(
        "SELECT cache_key, model, prompt_hash, response, tokens_in, tokens_out "
        "FROM llm_cache ORDER BY cache_key;"
    ).fetchall()
    return [dict(row) for row in rows]


# @feature X1  llm_cache_insert_if_absent - add a cache row without overwriting
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X1
def llm_cache_insert_if_absent(
    conn: sqlite3.Connection,
    *,
    cache_key: str,
    model: str,
    prompt_hash: str,
    response: str,
    tokens_in: int | None,
    tokens_out: int | None,
) -> bool:
    """Insert a cache row unless the key exists; never overwrite. The caller commits.

    Inputs: connection and the six cache columns.
    Outputs: True when a row was inserted, False when the key already existed.
    Example: llm_cache_insert_if_absent(conn, cache_key='k', model='m', prompt_hash='h',
        response='r', tokens_in=None, tokens_out=None) -> True
    """
    cur = conn.execute(
        "INSERT OR IGNORE INTO llm_cache "
        "(cache_key, model, prompt_hash, response, tokens_in, tokens_out) "
        "VALUES (?, ?, ?, ?, ?, ?);",
        (cache_key, model, prompt_hash, response, tokens_in, tokens_out),
    )
    return cur.rowcount == 1


_VIEW_BATCH_SIZE = 500
_VIEW_SELECT_SQL = (
    "SELECT av.id AS version_id, av.article_id, av.content, av.paragraphs_json, "
    "av.valid_from, av.valid_to, av.version_kind, av.page_start, av.page_end, "
    "av.is_abrogated_marker, a.unit_id, a.number, a.abrogated_on, lt.ref_key, lt.norm_rank, "
    "lt.is_interpretation, lt.kind AS text_kind, lt.is_consolidated, "
    "lt.snapshot_not_before, lt.source_document_id, "
    "COALESCE(sd.language, lt.language, 'fr') AS language, "
    "COALESCE(lt_par.ref_key, "
    "(SELECT rev.ref_key FROM legal_text rev WHERE rev.parallel_of_id = lt.id LIMIT 1)"
    ") AS parallel_ref_key "
    "FROM article_version av "
    "JOIN article a ON av.article_id = a.id "
    "JOIN legal_text lt ON a.legal_text_id = lt.id "
    "LEFT JOIN source_document sd ON lt.source_document_id = sd.id "
    "LEFT JOIN legal_text lt_par ON lt_par.id = lt.parallel_of_id "
)


def _fetch_heading_path(conn: sqlite3.Connection, unit_id: int | None) -> list[str]:
    """Return structural unit labels from root down to unit_id."""
    path: list[str] = []
    seen: set[int] = set()
    curr = unit_id
    while curr is not None and curr not in seen:
        seen.add(curr)
        row = conn.execute(
            "SELECT parent_id, label FROM structural_unit WHERE id = ?;", (curr,)
        ).fetchone()
        if row is None:
            break
        path.append(str(row["label"]))
        curr = int(row["parent_id"]) if row["parent_id"] is not None else None
    path.reverse()
    return path


def _row_to_version_view(row: sqlite3.Row, heading_path: list[str]) -> ArticleVersionView:
    """Convert a joined version SQL row and heading path into ArticleVersionView."""
    ref_key = str(row["ref_key"])
    number = str(row["number"])
    par_key = row["parallel_ref_key"] if "parallel_ref_key" in row.keys() else None
    par_ref = format_article_ref(str(par_key), number) if par_key is not None else None
    return ArticleVersionView(
        version_id=int(row["version_id"]),
        article_id=int(row["article_id"]),
        ref=format_article_ref(ref_key, number),
        ref_key=ref_key,
        number=number,
        language=row["language"],
        content=str(row["content"]),
        paragraphs=list(json.loads(str(row["paragraphs_json"]))),
        heading_path=list(heading_path),
        valid_from=row["valid_from"],
        valid_to=row["valid_to"],
        version_kind=str(row["version_kind"]),
        page_start=row["page_start"],
        page_end=row["page_end"],
        is_abrogated_marker=bool(row["is_abrogated_marker"]),
        norm_rank=int(row["norm_rank"]),
        is_interpretation=bool(row["is_interpretation"]),
        text_kind=str(row["text_kind"]),
        is_consolidated=bool(row["is_consolidated"]),
        snapshot_not_before=row["snapshot_not_before"],
        abrogated_on=row["abrogated_on"],
        source_document_id=row["source_document_id"],
        parallel_ref=par_ref,
    )


# @feature X2  fetch_version_views - fetches ArticleVersionView records in input ID order
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def fetch_version_views(
    conn: sqlite3.Connection, version_ids: Sequence[int]
) -> list[ArticleVersionView]:
    """Fetch ArticleVersionView records in the order of version_ids.

    Unknown ids are silently omitted; duplicates are preserved; queries run in batches of 500.
    Inputs: open SQLite connection and sequence of version primary keys.
    Outputs: list of ArticleVersionView matching input order and multiplicities.
    Example: fetch_version_views(conn, [3, 1, 3])
    """
    if not version_ids:
        return []
    unique_ids = list(dict.fromkeys(int(vid) for vid in version_ids))
    headings: dict[int | None, list[str]] = {None: []}
    by_id: dict[int, ArticleVersionView] = {}
    for start in range(0, len(unique_ids), _VIEW_BATCH_SIZE):
        batch = unique_ids[start : start + _VIEW_BATCH_SIZE]
        ph = ",".join("?" for _ in batch)
        rows = conn.execute(f"{_VIEW_SELECT_SQL} WHERE av.id IN ({ph});", batch).fetchall()
        for row in rows:
            uid = int(row["unit_id"]) if row["unit_id"] is not None else None
            if uid not in headings:
                headings[uid] = _fetch_heading_path(conn, uid)
            view = _row_to_version_view(row, headings[uid])
            by_id[view.version_id] = view
    return [by_id[int(vid)].model_copy(deep=True) for vid in version_ids if int(vid) in by_id]


# @feature X2  list_version_ids - lists article version ids with optional filters
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def list_version_ids(
    conn: sqlite3.Connection,
    *,
    languages: Sequence[str] | None = None,
    ref_keys: Sequence[str] | None = None,
) -> list[int]:
    """List article_version ids ordered by legal_text.id, article.order_idx, version.id.

    Inputs: open SQLite connection and optional non-empty language / ref_key filter sequences.
    Outputs: sorted list of article_version ids. ValueError on empty filter sequence.
    Example: list_version_ids(conn, languages=['fr'])
    """
    clauses: list[str] = []
    params: list[Any] = []
    for col, values, name in (
        ("COALESCE(sd.language, lt.language, 'fr')", languages, "languages"),
        ("lt.ref_key", ref_keys, "ref_keys"),
    ):
        if values is not None:
            seq = list(values)
            if not seq:
                raise ValueError(f"{name} filter must not be empty; use None for no filter")
            ph = ",".join("?" for _ in seq)
            clauses.append(f"{col} IN ({ph})")
            params.extend(seq)
    where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
    sql = (
        "SELECT av.id FROM article_version av "
        "JOIN article a ON av.article_id = a.id "
        "JOIN legal_text lt ON a.legal_text_id = lt.id "
        "LEFT JOIN source_document sd ON lt.source_document_id = sd.id"
        f"{where} ORDER BY lt.id ASC, a.order_idx ASC, av.id ASC;"
    )
    return [int(r["id"]) for r in conn.execute(sql, params).fetchall()]


_RELATION_FOR_ARTICLE_SQL = (
    "SELECT tr.id, lt_from.ref_key AS from_ref_key, "
    "COALESCE(lt_to.ref_key, lt_art.ref_key) AS to_ref_key, "
    "lt_art.ref_key AS to_art_ref_key, a_to.number AS to_art_number, "
    "tr.relation_type, tr.effective_date, tr.status, tr.evidence_snippet "
    "FROM text_relation tr "
    "JOIN legal_text lt_from ON lt_from.id = tr.from_text_id "
    "LEFT JOIN legal_text lt_to ON lt_to.id = tr.to_text_id "
    "LEFT JOIN article a_to ON a_to.id = tr.to_article_id "
    "LEFT JOIN legal_text lt_art ON lt_art.id = a_to.legal_text_id "
    "WHERE tr.to_article_id = ? "
    "OR (tr.to_article_id IS NULL "
    "AND tr.to_text_id = (SELECT legal_text_id FROM article WHERE id = ?)) "
    "ORDER BY tr.id ASC;"
)


def _relation_rows_to_views(rows: Sequence[sqlite3.Row]) -> list[TextRelationView]:
    """Convert joined text_relation rows into TextRelationView models."""
    views: list[TextRelationView] = []
    for row in rows:
        art_ref = (
            format_article_ref(str(row["to_art_ref_key"]), str(row["to_art_number"]))
            if row["to_art_ref_key"] is not None
            else None
        )
        views.append(
            TextRelationView(
                id=int(row["id"]),
                from_ref_key=str(row["from_ref_key"]),
                to_ref_key=row["to_ref_key"],
                to_article_ref=art_ref,
                relation_type=str(row["relation_type"]),
                effective_date=row["effective_date"],
                status=str(row["status"]),
                evidence_snippet=row["evidence_snippet"],
            )
        )
    return views


# @feature X2  fetch_text_relations_for_article - fetches incoming relations for an article
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def fetch_text_relations_for_article(
    conn: sqlite3.Connection, article_id: int
) -> list[TextRelationView]:
    """Fetch text_relation rows targeting article_id or its legal text, ordered by id.

    Inputs: open SQLite connection and target article primary key id.
    Outputs: list of TextRelationView with resolved ref keys and to_article_ref.
    Example: fetch_text_relations_for_article(conn, 1)
    """
    rows = conn.execute(_RELATION_FOR_ARTICLE_SQL, (article_id, article_id)).fetchall()
    return _relation_rows_to_views(rows)


# @feature X2  list_version_keys - lists article version ids with ref, language and hash
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def list_version_keys(
    conn: sqlite3.Connection,
    *,
    languages: Sequence[str] | None = None,
) -> list[tuple[int, str, str, str]]:
    """List (version_id, ref, language, content_hash) ordered like list_version_ids.

    Inputs: open SQLite connection and optional non-empty language sequence.
    Outputs: list of (version_id, ref, language, content_hash). ValueError on empty languages.
    Example: list_version_keys(conn, languages=['fr'])
    """
    where, params = "", []
    if languages is not None:
        seq = list(languages)
        if not seq:
            raise ValueError("languages filter must not be empty; use None for no filter")
        ph = ",".join("?" for _ in seq)
        where, params = f" WHERE COALESCE(sd.language, lt.language, 'fr') IN ({ph})", seq
    sql = (
        "SELECT av.id AS version_id, lt.ref_key, a.number, "
        "COALESCE(sd.language, lt.language, 'fr') AS language, av.content_hash "
        "FROM article_version av JOIN article a ON av.article_id = a.id "
        "JOIN legal_text lt ON a.legal_text_id = lt.id "
        "LEFT JOIN source_document sd ON lt.source_document_id = sd.id"
        f"{where} ORDER BY lt.id ASC, a.order_idx ASC, av.id ASC;"
    )
    rows = conn.execute(sql, params).fetchall()
    return [
        (
            int(r["version_id"]),
            format_article_ref(str(r["ref_key"]), str(r["number"])),
            str(r["language"]),
            str(r["content_hash"]),
        )
        for r in rows
    ]


# @feature X2  upsert_article_embedding - inserts or updates one float32 vector blob
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def upsert_article_embedding(
    conn: sqlite3.Connection,
    *,
    version_id: int,
    model: str,
    dim: int,
    vector: bytes,
) -> None:
    """Insert or update an article_embedding row. The caller commits.

    Inputs: connection, version_id, model name, vector dim, float32 bytes of length dim * 4.
    Outputs: None. Raises ValueError if dim <= 0 or len(vector) != dim * 4.
    Example: upsert_article_embedding(conn, version_id=1, model='m', dim=2, vector=b'\\x00'*8)
    """
    if isinstance(dim, bool) or dim <= 0:
        raise ValueError(f"dim must be a positive integer, got {dim!r}")
    if len(vector) != dim * 4:
        raise ValueError(f"vector byte length {len(vector)} does not match dim * 4 ({dim * 4})")
    conn.execute(
        "INSERT INTO article_embedding (article_version_id, model, dim, vector) "
        "VALUES (?, ?, ?, ?) "
        "ON CONFLICT(article_version_id, model) "
        "DO UPDATE SET dim = excluded.dim, vector = excluded.vector;",
        (version_id, model, dim, bytes(vector)),
    )


# @feature X2  load_article_embeddings - loads stored vector blobs for one model
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def load_article_embeddings(conn: sqlite3.Connection, model: str) -> list[tuple[int, bytes]]:
    """Return (version_id, vector) pairs for model ordered by version_id ascending.

    Inputs: open SQLite connection and model identifier string.
    Outputs: list of (version_id, vector bytes) tuples ordered by article_version_id.
    Example: load_article_embeddings(conn, 'BAAI/bge-m3')
    """
    rows = conn.execute(
        "SELECT article_version_id, vector FROM article_embedding "
        "WHERE model = ? ORDER BY article_version_id ASC;",
        (model,),
    ).fetchall()
    return [(int(row["article_version_id"]), bytes(row["vector"])) for row in rows]


# @feature X2  count_article_embeddings - counts stored embedding rows for one model
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def count_article_embeddings(conn: sqlite3.Connection, model: str) -> int:
    """Count rows in article_embedding matching model.

    Inputs: open SQLite connection and model identifier string.
    Outputs: integer row count.
    Example: count_article_embeddings(conn, 'BAAI/bge-m3')
    """
    row = conn.execute(
        "SELECT COUNT(*) FROM article_embedding WHERE model = ?;",
        (model,),
    ).fetchone()
    return int(row[0])


# @feature X2  delete_article_embeddings - deletes stored embedding rows for one model
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def delete_article_embeddings(conn: sqlite3.Connection, model: str) -> int:
    """Delete article_embedding rows for model and return count deleted. The caller commits.

    Inputs: open SQLite connection and model identifier string.
    Outputs: integer count of deleted rows.
    Example: delete_article_embeddings(conn, 'BAAI/bge-m3')
    """
    cur = conn.execute("DELETE FROM article_embedding WHERE model = ?;", (model,))
    return int(cur.rowcount)


# @feature X2  count_embeddings_by_model - aggregates stored embedding counts per model
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def count_embeddings_by_model(conn: sqlite3.Connection) -> list[tuple[str, int, int]]:
    """Return (model, dim, count) tuples from article_embedding ordered by model and dim.

    Inputs: open SQLite connection.
    Outputs: sorted list of (model, dim, row_count) tuples.
    Example: count_embeddings_by_model(conn)
    """
    rows = conn.execute(
        "SELECT model, dim, COUNT(*) AS cnt "
        "FROM article_embedding GROUP BY model, dim ORDER BY model ASC, dim ASC;"
    ).fetchall()
    return [(str(row["model"]), int(row["dim"]), int(row["cnt"])) for row in rows]


# @feature F4.2  list_missing_embedding_version_ids - finds version ids missing embeddings
# @tests   backend/tests/f4_retrieval/test_dense.py
# @demo    make demo F=F4.2
def list_missing_embedding_version_ids(
    conn: sqlite3.Connection,
    model: str,
    *,
    languages: Sequence[str] | None = None,
) -> list[int]:
    """Return article_version ids with no stored embedding row for model.

    Inputs: open SQLite connection, embedding model name, optional languages filter.
    Outputs: sorted list of article_version primary keys missing from article_embedding.
    Example: list_missing_embedding_version_ids(conn, 'BAAI/bge-m3')
    """
    sql = (
        "SELECT av.id FROM article_version av "
        "JOIN article a ON a.id = av.article_id "
        "JOIN legal_text lt ON lt.id = a.legal_text_id "
        "LEFT JOIN source_document sd ON sd.id = lt.source_document_id "
        "LEFT JOIN article_embedding ae "
        "  ON ae.article_version_id = av.id AND ae.model = ? "
        "WHERE ae.article_version_id IS NULL "
    )
    params: list[Any] = [model]
    if languages:
        placeholders = ",".join("?" for _ in languages)
        sql += f"AND COALESCE(sd.language, 'fr') IN ({placeholders}) "
        params.extend(languages)
    sql += "ORDER BY av.id ASC;"
    rows = conn.execute(sql, params).fetchall()
    return [int(row["id"]) for row in rows]


# @feature F4.2  delete_article_embedding_for_version - deletes embedding for one version
# @tests   backend/tests/f3_versions/test_ord_97_03_loader.py
# @demo    make demo F=F4.2
def delete_article_embedding_for_version(
    conn: sqlite3.Connection, version_id: int, model: str | None = None
) -> int:
    """Delete article_embedding row(s) for one article_version id. The caller commits.

    Inputs: open SQLite connection, article_version id, optional model name filter.
    Outputs: count of deleted rows.
    Example: delete_article_embedding_for_version(conn, 29)
    """
    if model is not None:
        cur = conn.execute(
            "DELETE FROM article_embedding WHERE article_version_id = ? AND model = ?;",
            (version_id, model),
        )
    else:
        cur = conn.execute(
            "DELETE FROM article_embedding WHERE article_version_id = ?;",
            (version_id,),
        )
    return int(cur.rowcount)


# @feature X2  save_qa_tests - writes benchmark questions into qa_test
# @tests   backend/tests/f7_eval/test_questions.py
# @demo    make demo F=X2
def save_qa_tests(
    conn: sqlite3.Connection,
    items: Sequence[tuple[EvalQuestion, Sequence[str]]],
    *,
    replace: bool = False,
) -> int:
    """Upsert EvalQuestion rows into qa_test (optionally clearing first). Caller commits.

    Inputs: connection, (EvalQuestion, resolved_refs) pairs, replace flag.
    Outputs: number of rows written. Example: save_qa_tests(conn, [(q, ["law#1"])])
    """
    if replace:
        conn.execute("DELETE FROM qa_test;")
    sql = (
        "INSERT INTO qa_test (external_id, question, language, level, split, expected_answer, "
        "expected_article_refs_json, as_of_date, should_refuse, annotated_by, notes) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(external_id) DO UPDATE SET "
        "question=excluded.question, language=excluded.language, level=excluded.level, "
        "split=excluded.split, expected_answer=excluded.expected_answer, "
        "expected_article_refs_json=excluded.expected_article_refs_json, "
        "as_of_date=excluded.as_of_date, should_refuse=excluded.should_refuse, "
        "annotated_by=excluded.annotated_by, notes=excluded.notes;"
    )
    rows = [
        (
            q.external_id,
            q.question,
            q.language if q.language in ("fr", "ar") else "fr",
            q.level,
            q.split,
            q.expected_answer,
            json.dumps(list(refs), ensure_ascii=False),
            q.as_of_date,
            int(q.should_refuse),
            q.annotated_by,
            q.notes,
        )
        for q, refs in items
    ]
    conn.executemany(sql, rows)
    return len(rows)


def _validate_eval_split(split: str | None) -> None:
    """Ensure split filter/column value is None, 'dev', or 'heldout'."""
    if split is not None and split not in ("dev", "heldout"):
        raise ValueError(f"Invalid split {split!r}; expected None, 'dev', or 'heldout'")


def _resolved_qa_language(stored: str | None, question: str) -> str:
    """Resolve question language using stored 'ar' or offline multilingual detection."""
    if stored == "ar":
        return "ar"
    inferred = detect_language_offline(question)
    return inferred if inferred != "fr" else (stored or "fr")


# @feature X2  list_qa_tests - lists benchmark questions from qa_test by split
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def list_qa_tests(conn: sqlite3.Connection, *, split: str | None = None) -> list[EvalQuestion]:
    """Return EvalQuestion rows from qa_test ordered by external_id.

    Inputs: open SQLite connection and optional split filter ('dev' or 'heldout').
    Outputs: list of EvalQuestion models with language from qa_test or offline detection.
    Example: list_qa_tests(conn, split='dev')
    """
    _validate_eval_split(split)
    where = " WHERE split = ?" if split is not None else ""
    params: tuple[Any, ...] = (split,) if split is not None else ()
    sql = (
        "SELECT external_id, question, language, level, split, expected_answer, "
        "expected_article_refs_json, as_of_date, should_refuse, annotated_by, notes "
        f"FROM qa_test{where} ORDER BY external_id ASC;"
    )
    rows = conn.execute(sql, params).fetchall()
    return [
        EvalQuestion(
            external_id=str(row["external_id"]),
            question=str(row["question"]),
            language=_resolved_qa_language(row["language"], str(row["question"])),
            level=row["level"],
            split=row["split"],
            expected_answer=row["expected_answer"],
            expected_article_refs=list(json.loads(str(row["expected_article_refs_json"]))),
            as_of_date=row["as_of_date"],
            should_refuse=bool(row["should_refuse"]),
            annotated_by=row["annotated_by"],
            notes=row["notes"],
        )
        for row in rows
    ]


# @feature X2  resolve_qa_test_ids - maps qa_test external_id values to primary key ids
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def resolve_qa_test_ids(conn: sqlite3.Connection, external_ids: Sequence[str]) -> dict[str, int]:
    """Resolve qa_test external_id strings to their integer primary keys.

    Inputs: open SQLite connection and sequence of external_id strings.
    Outputs: dict mapping found external_id -> qa_test.id.
    Example: resolve_qa_test_ids(conn, ['Q001', 'Q002'])
    """
    unique_ids = list(dict.fromkeys(str(eid) for eid in external_ids))
    if not unique_ids:
        return {}
    mapping: dict[str, int] = {}
    for start in range(0, len(unique_ids), _VIEW_BATCH_SIZE):
        batch = unique_ids[start : start + _VIEW_BATCH_SIZE]
        ph = ",".join("?" for _ in batch)
        rows = conn.execute(
            f"SELECT id, external_id FROM qa_test WHERE external_id IN ({ph});",
            batch,
        ).fetchall()
        for row in rows:
            mapping[str(row["external_id"])] = int(row["id"])
    return mapping


# @feature X2  insert_qa_run - inserts one evaluation run record into qa_run
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def insert_qa_run(
    conn: sqlite3.Connection,
    *,
    config_json: str,
    split: str | None,
    llm_calls: int,
    notes: str | None = None,
) -> int:
    """Insert a qa_run row and return its generated primary key. Caller commits.

    Inputs: connection, serialized config_json, split ('dev'/'heldout'/None), llm_calls, notes.
    Outputs: inserted integer qa_run.id.
    Example: insert_qa_run(conn, config_json='{}', split='dev', llm_calls=0)
    """
    _validate_eval_split(split)
    if isinstance(llm_calls, bool) or llm_calls < 0:
        raise ValueError(f"llm_calls must be a non-negative integer, got {llm_calls!r}")
    cur = conn.execute(
        "INSERT INTO qa_run (config_json, split, llm_calls, notes) VALUES (?, ?, ?, ?);",
        (config_json, split, llm_calls, notes),
    )
    return int(cur.lastrowid)


# @feature X2  insert_qa_results - batch-inserts per-question evaluation outcomes into qa_result
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def insert_qa_results(
    conn: sqlite3.Connection,
    run_id: int,
    rows: Sequence[Mapping[str, Any]],
) -> int:
    """Insert per-question qa_result rows for run_id. Caller commits.

    Inputs: connection, run_id, sequence of result dicts (test_id, retrieved_refs,
        rank_of_expected, answer_json, citation_valid, refused, status, score).
    Outputs: number of rows inserted. Example: insert_qa_results(conn, 1, rows)
    """
    if not rows:
        return 0
    sql = (
        "INSERT INTO qa_result (run_id, test_id, retrieved_refs_json, rank_of_expected, "
        "answer_json, citation_valid, refused, status, score) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);"
    )
    params = [
        (
            run_id,
            int(row["test_id"]),
            json.dumps(list(row.get("retrieved_refs", [])), ensure_ascii=False),
            row.get("rank_of_expected"),
            row.get("answer_json"),
            None if row.get("citation_valid") is None else int(bool(row["citation_valid"])),
            None if row.get("refused") is None else int(bool(row["refused"])),
            str(row.get("status", "ok")),
            row.get("score"),
        )
        for row in rows
    ]
    conn.executemany(sql, params)
    return len(params)


# @feature X2  list_qa_runs - lists stored evaluation runs with per-status counts
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def list_qa_runs(
    conn: sqlite3.Connection,
    *,
    split: str | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """List saved qa_run records newest-first with aggregated outcome counts.

    Inputs: connection, optional split filter ('dev' or 'heldout'), positive integer limit.
    Outputs: list of dicts with id, started_at, config, split, llm_calls, notes, counts.
    Example: list_qa_runs(conn, split='dev', limit=20)
    """
    _validate_eval_split(split)
    if isinstance(limit, bool) or limit < 1:
        raise ValueError(f"limit must be a positive integer, got {limit!r}")
    where = " WHERE r.split = ?" if split is not None else ""
    params: list[Any] = [split, limit] if split is not None else [limit]
    sql = (
        "SELECT r.id, r.started_at, r.config_json, r.split, r.llm_calls, r.notes, "
        "COUNT(res.id) AS total_questions, "
        "COALESCE(SUM(CASE WHEN res.status = 'ok' THEN 1 ELSE 0 END), 0) AS ok_count, "
        "COALESCE(SUM(CASE WHEN res.status = 'skipped' THEN 1 ELSE 0 END), 0) AS skipped_count, "
        "COALESCE(SUM(CASE WHEN res.status = 'failed' THEN 1 ELSE 0 END), 0) AS failed_count "
        "FROM qa_run r LEFT JOIN qa_result res ON res.run_id = r.id"
        f"{where} GROUP BY r.id ORDER BY r.id DESC LIMIT ?;"
    )
    return [
        {
            "id": int(row["id"]),
            "started_at": str(row["started_at"]),
            "config": json.loads(str(row["config_json"])),
            "split": row["split"],
            "llm_calls": int(row["llm_calls"]),
            "notes": row["notes"],
            "total_questions": int(row["total_questions"]),
            "ok_count": int(row["ok_count"]),
            "skipped_count": int(row["skipped_count"]),
            "failed_count": int(row["failed_count"]),
        }
        for row in conn.execute(sql, params).fetchall()
    ]


# @feature X2  fetch_qa_run - fetches a single evaluation run header by id
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def fetch_qa_run(conn: sqlite3.Connection, run_id: int) -> dict[str, Any] | None:
    """Fetch one qa_run header dictionary by primary key id, or None if missing.

    Inputs: open SQLite connection and integer run_id.
    Outputs: run metadata dictionary or None.
    Example: fetch_qa_run(conn, 1)
    """
    row = conn.execute(
        "SELECT id, started_at, config_json, split, llm_calls, notes FROM qa_run WHERE id = ?;",
        (run_id,),
    ).fetchone()
    if row is None:
        return None
    return {
        "id": int(row["id"]),
        "started_at": str(row["started_at"]),
        "config": json.loads(str(row["config_json"])),
        "split": row["split"],
        "llm_calls": int(row["llm_calls"]),
        "notes": row["notes"],
    }


# @feature X2  fetch_qa_results - fetches joined per-question outcomes for one run
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def fetch_qa_results(conn: sqlite3.Connection, run_id: int) -> list[dict[str, Any]]:
    """Fetch qa_result rows joined with qa_test metadata for run_id ordered by external_id.

    Inputs: open SQLite connection and integer run_id.
    Outputs: list of combined question + outcome dictionaries.
    Example: fetch_qa_results(conn, 1)
    """
    sql = (
        "SELECT qr.id, qr.run_id, qr.test_id, qr.retrieved_refs_json, qr.rank_of_expected, "
        "qr.answer_json, qr.citation_valid, qr.refused, qr.status, qr.score, "
        "qt.external_id, qt.question, qt.level, qt.split, qt.expected_answer, "
        "qt.expected_article_refs_json, qt.as_of_date, qt.should_refuse, "
        "qt.annotated_by, qt.notes "
        "FROM qa_result qr JOIN qa_test qt ON qt.id = qr.test_id "
        "WHERE qr.run_id = ? ORDER BY qt.external_id ASC;"
    )
    rows = conn.execute(sql, (run_id,)).fetchall()
    return [_qa_result_row_to_dict(row) for row in rows]


def _qa_result_row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    """Convert one joined qa_result + qa_test row to a plain dictionary."""
    raw_answer = row["answer_json"]
    return {
        "id": int(row["id"]),
        "run_id": int(row["run_id"]),
        "test_id": int(row["test_id"]),
        "external_id": str(row["external_id"]),
        "question": str(row["question"]),
        "language": detect_language_offline(str(row["question"])),
        "level": str(row["level"]),
        "split": str(row["split"]),
        "expected_answer": row["expected_answer"],
        "expected_article_refs": list(json.loads(str(row["expected_article_refs_json"]))),
        "as_of_date": row["as_of_date"],
        "should_refuse": bool(row["should_refuse"]),
        "annotated_by": row["annotated_by"],
        "notes": row["notes"],
        "retrieved_refs": list(json.loads(str(row["retrieved_refs_json"]))),
        "rank_of_expected": row["rank_of_expected"],
        "answer_payload": json.loads(str(raw_answer)) if raw_answer is not None else None,
        "citation_valid": None if row["citation_valid"] is None else bool(row["citation_valid"]),
        "refused": None if row["refused"] is None else bool(row["refused"]),
        "status": str(row["status"]),
        "score": row["score"],
    }


def _empty_db_health(
    *, db_exists: bool, db_locked: bool = False, db_error: str | None = None
) -> dict[str, Any]:
    """Return a default database health snapshot for missing, locked, or errored DBs."""
    return {
        "db_exists": db_exists,
        "db_locked": db_locked,
        "db_error": db_error,
        "legal_texts": 0,
        "article_versions": 0,
        "llm_real_calls": 0,
        "embedding_models": {},
        "fts_rows": 0,
        "keyword_index_ok": False,
        "meaning_index_ok": False,
    }


def _probe_open_db(conn: sqlite3.Connection) -> dict[str, Any]:
    """Read row counts and index readiness from an unlocked SQLite connection."""
    tables = {
        str(r[0])
        for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type IN ('table', 'view');"
        ).fetchall()
    }
    legal_texts = count_rows(conn, "legal_text") if "legal_text" in tables else 0
    article_versions = count_rows(conn, "article_version") if "article_version" in tables else 0
    llm_calls = llm_real_call_total(conn) if "llm_call_log" in tables else 0
    fts_rows = (
        int(conn.execute("SELECT COUNT(*) FROM fts_article;").fetchone()[0])
        if "fts_article" in tables
        else 0
    )
    emb_counts = count_embeddings_by_model(conn) if "article_embedding" in tables else []
    emb_models = {model: total for model, total, _ in emb_counts}
    return {
        "db_exists": True,
        "db_locked": False,
        "db_error": None,
        "legal_texts": legal_texts,
        "article_versions": article_versions,
        "llm_real_calls": llm_calls,
        "embedding_models": emb_models,
        "fts_rows": fts_rows,
        "keyword_index_ok": ("fts_article" in tables) and (fts_rows > 0 or article_versions == 0),
        "meaning_index_ok": ("article_embedding" in tables) and (sum(emb_models.values()) > 0),
    }


# @feature X2  inspect_db_health - probes DB availability, lock state and index readiness (E24)
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def inspect_db_health(db_path: Path) -> dict[str, Any]:
    """Inspect SQLite health, write-lock state, FTS5 keyword index and embedding index.

    Inputs: pathlib.Path pointing to the SQLite database file.
    Outputs: dict with db_exists, db_locked, db_error, counts and index readiness booleans.
    Example: inspect_db_health(Path("data/db/jurideazor.sqlite"))
    """
    if not db_path.exists():
        return _empty_db_health(db_exists=False)
    try:
        with closing(sqlite3.connect(str(db_path), timeout=0.05)) as conn:
            conn.row_factory = sqlite3.Row
            try:
                conn.execute("BEGIN IMMEDIATE;")
                conn.rollback()
            except sqlite3.OperationalError as exc:
                if "readonly" not in str(exc).lower():
                    raise
            return _probe_open_db(conn)
    except sqlite3.DatabaseError as exc:
        msg = str(exc).lower()
        locked = "locked" in msg or "busy" in msg
        return _empty_db_health(
            db_exists=True,
            db_locked=locked,
            db_error=None if locked else type(exc).__name__,
        )


def _group_counts(conn: sqlite3.Connection, sql: str) -> dict[str, int]:
    """Run a two-column GROUP BY query into a str-to-int mapping."""
    return {str(r[0]): int(r[1]) for r in conn.execute(sql).fetchall()}


# @feature X2  fetch_corpus_stats - computes corpus counts and distributions for the dashboard
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def fetch_corpus_stats(conn: sqlite3.Connection) -> dict[str, Any]:
    """Compute corpus-wide counts, index sizes and kind/language breakdowns.

    Inputs: open SQLite connection.
    Outputs: dict with table totals, versions_in_force, abrogated_articles, kinds, languages.
    Example: fetch_corpus_stats(conn)["legal_texts"]
    """
    in_force = int(
        conn.execute("SELECT COUNT(*) FROM article_version WHERE valid_to IS NULL;").fetchone()[0]
    )
    abrogated = int(
        conn.execute(
            "SELECT COUNT(*) FROM article "
            "WHERE abrogated_on IS NOT NULL OR abrogated_by_text_id IS NOT NULL;"
        ).fetchone()[0]
    )
    try:
        fts_rows = int(conn.execute("SELECT COUNT(*) FROM fts_article;").fetchone()[0])
    except sqlite3.OperationalError:
        fts_rows = 0
    emb_models = {m: t for m, t, _ in count_embeddings_by_model(conn)}
    lang_sql = (
        "SELECT COALESCE(sd.language, lt.language, 'fr'), COUNT(*) FROM article_version av "
        "JOIN article a ON a.id = av.article_id "
        "JOIN legal_text lt ON lt.id = a.legal_text_id "
        "LEFT JOIN source_document sd ON sd.id = lt.source_document_id "
        "GROUP BY COALESCE(sd.language, lt.language, 'fr');"
    )
    return {
        "sources": count_rows(conn, "source"),
        "source_documents": count_rows(conn, "source_document"),
        "legal_texts": count_rows(conn, "legal_text"),
        "structural_units": count_rows(conn, "structural_unit"),
        "articles": count_rows(conn, "article"),
        "article_versions": count_rows(conn, "article_version"),
        "versions_in_force": in_force,
        "abrogated_articles": abrogated,
        "text_relations": count_rows(conn, "text_relation"),
        "fts_rows": fts_rows,
        "embedding_models": emb_models,
        "kinds": _group_counts(conn, "SELECT kind, COUNT(*) FROM legal_text GROUP BY kind;"),
        "languages": _group_counts(conn, lang_sql),
    }


# @feature X2  list_corpus_languages - returns distinct languages present in article_version
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def list_corpus_languages(conn: sqlite3.Connection) -> set[str]:
    """Return the set of language codes currently indexed in article_version.

    Inputs: open SQLite connection.
    Outputs: set of corpus language strings (e.g. {'fr'} or {'fr', 'ar'}).
    Example: list_corpus_languages(conn) -> {'fr'}
    """
    rows = conn.execute(
        "SELECT DISTINCT COALESCE(sd.language, lt.language, 'fr') FROM article_version av "
        "JOIN article a ON a.id = av.article_id "
        "JOIN legal_text lt ON lt.id = a.legal_text_id "
        "LEFT JOIN source_document sd ON sd.id = lt.source_document_id;"
    ).fetchall()
    return {str(row[0]) for row in rows}


# @feature X2  list_sources - lists configured collection sources with document counts
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def list_sources(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """List registered sources ordered by name with source_document counts.

    Inputs: open SQLite connection.
    Outputs: list of source dicts (id, name, base_url, licence, robots_allowed, document_count).
    Example: list_sources(conn)
    """
    rows = conn.execute(
        "SELECT s.id, s.name, s.base_url, s.licence, s.robots_allowed, s.notes, "
        "COUNT(sd.id) AS document_count "
        "FROM source s LEFT JOIN source_document sd ON sd.source_id = s.id "
        "GROUP BY s.id ORDER BY s.name ASC, s.id ASC;"
    ).fetchall()
    return [
        {
            "id": int(r["id"]),
            "name": str(r["name"]),
            "base_url": r["base_url"],
            "licence": r["licence"],
            "robots_allowed": r["robots_allowed"],
            "notes": r["notes"],
            "document_count": int(r["document_count"]),
        }
        for r in rows
    ]


# @feature X2  fetch_source_document - fetches metadata for one source document by id
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def fetch_source_document(
    conn: sqlite3.Connection, source_document_id: int
) -> dict[str, Any] | None:
    """Fetch a single source_document joined with its source metadata.

    Inputs: open SQLite connection and source_document primary key id.
    Outputs: source_document dict or None when not found.
    Example: fetch_source_document(conn, 1)
    """
    row = conn.execute(
        "SELECT sd.*, s.name AS source_name "
        "FROM source_document sd LEFT JOIN source s ON s.id = sd.source_id "
        "WHERE sd.id = ?;",
        (source_document_id,),
    ).fetchone()
    return dict(row) if row is not None else None


# @feature X2  list_legal_texts - lists legal texts with kind/language filter and pagination
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def list_legal_texts(
    conn: sqlite3.Connection,
    *,
    kind: str | None = None,
    language: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    """List legal_text summaries with optional kind/language filters and pagination.

    Inputs: connection, optional kind and language ('fr'/'ar'), positive limit, non-negative offset.
    Outputs: tuple (items, total_matching_rows) ordered by norm_rank ASC, date_signed DESC.
    Example: list_legal_texts(conn, kind="loi", limit=20)
    """
    if limit < 1 or offset < 0:
        raise ValueError("limit must be positive and offset non-negative")
    if language is not None and language not in ("fr", "ar"):
        raise ValueError(f"Unsupported language filter: {language}")
    clauses, params = _legal_text_filters(kind=kind, language=language)
    where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
    total = int(
        conn.execute(
            "SELECT COUNT(*) FROM legal_text lt "
            f"LEFT JOIN source_document sd ON sd.id = lt.source_document_id{where};",
            params,
        ).fetchone()[0]
    )
    sql = (
        "SELECT lt.id, lt.ref_key, lt.kind, lt.number, lt.date_signed, lt.title, "
        "lt.norm_rank, lt.is_interpretation, lt.is_consolidated, lt.is_stub, "
        "lt.source_document_id, COALESCE(sd.language, lt.language, 'fr') AS language, "
        "sd.jo_year, COALESCE(lt.jo_number, sd.jo_number) AS jo_number, "
        "(SELECT COUNT(*) FROM article a WHERE a.legal_text_id = lt.id) AS article_count "
        "FROM legal_text lt LEFT JOIN source_document sd ON sd.id = lt.source_document_id"
        f"{where} ORDER BY lt.norm_rank ASC, lt.date_signed DESC, lt.id ASC LIMIT ? OFFSET ?;"
    )
    rows = conn.execute(sql, [*params, limit, offset]).fetchall()
    return ([_legal_text_summary_row(r) for r in rows], total)


def _legal_text_filters(*, kind: str | None, language: str | None) -> tuple[list[str], list[Any]]:
    """Build SQL WHERE clauses and bind parameters for list_legal_texts."""
    clauses: list[str] = []
    params: list[Any] = []
    if kind is not None:
        clauses.append("lt.kind = ?")
        params.append(kind)
    if language is not None:
        clauses.append("COALESCE(sd.language, lt.language, 'fr') = ?")
        params.append(language)
    return clauses, params


def _legal_text_summary_row(row: sqlite3.Row) -> dict[str, Any]:
    """Convert one joined legal_text row to a typed summary dict."""
    return {
        "id": int(row["id"]),
        "ref_key": str(row["ref_key"]),
        "kind": str(row["kind"]),
        "number": row["number"],
        "date_signed": row["date_signed"],
        "title": str(row["title"] or ""),
        "norm_rank": int(row["norm_rank"]),
        "is_interpretation": bool(row["is_interpretation"]),
        "is_consolidated": bool(row["is_consolidated"]),
        "is_stub": bool(row["is_stub"]),
        "source_document_id": int(row["source_document_id"])
        if row["source_document_id"] is not None
        else None,
        "language": str(row["language"]),
        "jo_year": row["jo_year"],
        "jo_number": row["jo_number"],
        "article_count": int(row["article_count"]),
    }


# @feature X2  fetch_legal_text_by_ref - fetches one legal text and source details by ref_key
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def fetch_legal_text_by_ref(conn: sqlite3.Connection, ref_key: str) -> dict[str, Any] | None:
    """Fetch a legal_text record by ref_key along with source_document metadata.

    Inputs: open SQLite connection and valid legal text ref_key.
    Outputs: legal text dict or None if no row matches ref_key.
    Example: fetch_legal_text_by_ref(conn, "loi-90-11")
    """
    _validate_ref_key(ref_key)
    row = conn.execute(
        "SELECT lt.*, COALESCE(sd.language, lt.language, 'fr') AS language, "
        "sd.jo_year, COALESCE(lt.jo_number, sd.jo_number) AS jo_number, "
        "sd.url AS source_url, sd.sha256, sd.extraction_method, sd.page_count, "
        "sd.title AS source_document_title "
        "FROM legal_text lt LEFT JOIN source_document sd ON sd.id = lt.source_document_id "
        "WHERE lt.ref_key = ?;",
        (ref_key,),
    ).fetchone()
    if row is None:
        return None
    data = dict(row)
    for flag in ("is_interpretation", "is_consolidated", "is_stub"):
        data[flag] = bool(data[flag])
    return data


# @feature X2  list_structural_units - lists ordered structural headings for a legal text
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def list_structural_units(conn: sqlite3.Connection, legal_text_id: int) -> list[dict[str, Any]]:
    """List structural_unit rows for a legal text ordered by order_idx and id.

    Inputs: open SQLite connection and legal_text primary key id.
    Outputs: list of dicts with id, parent_id, level, label, order_idx.
    Example: list_structural_units(conn, 1)
    """
    rows = conn.execute(
        "SELECT id, parent_id, level, label, order_idx "
        "FROM structural_unit WHERE legal_text_id = ? ORDER BY order_idx ASC, id ASC;",
        (legal_text_id,),
    ).fetchall()
    return [
        {
            "id": int(r["id"]),
            "parent_id": int(r["parent_id"]) if r["parent_id"] is not None else None,
            "level": int(r["level"]),
            "label": str(r["label"]),
            "order_idx": int(r["order_idx"]),
        }
        for r in rows
    ]


# @feature X2  list_articles_for_text - lists articles in legal order with version summary
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def list_articles_for_text(conn: sqlite3.Connection, legal_text_id: int) -> list[dict[str, Any]]:
    """List articles of a legal text ordered legally, with latest version summary and headings.

    Inputs: open SQLite connection and legal_text primary key id.
    Outputs: list of dicts with id, ref, number, is_abrogated, version_count, latest fields.
    Example: list_articles_for_text(conn, 1)
    """
    rows = conn.execute(
        "SELECT a.id, lt.ref_key, a.number, a.unit_id, a.abrogated_on, a.abrogated_by_text_id, "
        "COALESCE(sd.language, lt.language, 'fr') AS language, "
        "(SELECT COUNT(*) FROM article_version avc WHERE avc.article_id = a.id) AS version_count "
        "FROM article a JOIN legal_text lt ON lt.id = a.legal_text_id "
        "LEFT JOIN source_document sd ON sd.id = lt.source_document_id "
        "WHERE a.legal_text_id = ?;",
        (legal_text_id,),
    ).fetchall()
    items = [_build_article_list_item(conn, r) for r in rows]
    items.sort(key=lambda item: article_sort_key(item["number"]))
    return items


def _build_article_list_item(conn: sqlite3.Connection, row: sqlite3.Row) -> dict[str, Any]:
    """Assemble one article summary item with its latest version metadata and heading path."""
    art_id = int(row["id"])
    latest = conn.execute(
        "SELECT id, valid_from, valid_to "
        "FROM article_version WHERE article_id = ? "
        "ORDER BY valid_from DESC, id DESC LIMIT 1;",
        (art_id,),
    ).fetchone()
    return {
        "id": art_id,
        "ref": format_article_ref(str(row["ref_key"]), str(row["number"])),
        "number": str(row["number"]),
        "is_abrogated": bool(
            row["abrogated_on"] is not None or row["abrogated_by_text_id"] is not None
        ),
        "abrogated_on": row["abrogated_on"],
        "version_count": int(row["version_count"]),
        "latest_version_id": int(latest["id"]) if latest is not None else None,
        "latest_language": str(row["language"]),
        "latest_valid_from": latest["valid_from"] if latest is not None else None,
        "latest_valid_to": latest["valid_to"] if latest is not None else None,
        "heading_path": _fetch_heading_path(conn, row["unit_id"]),
    }


_RELATION_FOR_TEXT_SQL = (
    "SELECT tr.id, lt_from.ref_key AS from_ref_key, "
    "COALESCE(lt_to.ref_key, lt_art.ref_key) AS to_ref_key, "
    "lt_art.ref_key AS to_art_ref_key, a_to.number AS to_art_number, "
    "tr.relation_type, tr.effective_date, tr.status, tr.evidence_snippet "
    "FROM text_relation tr "
    "JOIN legal_text lt_from ON lt_from.id = tr.from_text_id "
    "LEFT JOIN legal_text lt_to ON lt_to.id = tr.to_text_id "
    "LEFT JOIN article a_to ON a_to.id = tr.to_article_id "
    "LEFT JOIN legal_text lt_art ON lt_art.id = a_to.legal_text_id "
    "WHERE tr.from_text_id = ? OR tr.to_text_id = ? OR a_to.legal_text_id = ? "
    "ORDER BY tr.id ASC;"
)


# @feature X2  fetch_text_relations_for_text - fetches incoming and outgoing relations for a text
# @tests   backend/tests/common/test_repository.py
# @demo    make demo F=X2
def fetch_text_relations_for_text(
    conn: sqlite3.Connection, legal_text_id: int
) -> list[TextRelationView]:
    """Fetch all text_relation rows originating from or targeting legal_text_id.

    Inputs: open SQLite connection and legal_text primary key id.
    Outputs: list of TextRelationView ordered by relation id.
    Example: fetch_text_relations_for_text(conn, 1)
    """
    rows = conn.execute(
        _RELATION_FOR_TEXT_SQL, (legal_text_id, legal_text_id, legal_text_id)
    ).fetchall()
    return _relation_rows_to_views(rows)


# @feature X2  upsert_concept - inserts or updates an ontology concept row by label_fr
# @tests   backend/tests/f2_structure/test_ontology_tagger.py
# @demo    make demo F=F2.5
def upsert_concept(
    conn: sqlite3.Connection,
    *,
    label_fr: str,
    parent_id: int | None = None,
    label_ar: str | None = None,
    concept_id: int | None = None,
) -> int:
    """Insert or update a concept row keyed by label_fr and return its id.

    Inputs: open connection, label_fr, optional parent_id, label_ar, preferred concept_id.
    Outputs: integer concept primary key.
    Example: cid = upsert_concept(conn, label_fr="conge annuel", parent_id=1)
    """
    existing = conn.execute(
        "SELECT id FROM concept WHERE label_fr = ?;",
        (label_fr,),
    ).fetchone()
    if existing is not None:
        cid = int(existing["id"])
        conn.execute(
            "UPDATE concept SET parent_id = ?, label_ar = COALESCE(?, label_ar) WHERE id = ?;",
            (parent_id, label_ar, cid),
        )
        return cid
    if concept_id is not None:
        id_taken = conn.execute("SELECT 1 FROM concept WHERE id = ?;", (concept_id,)).fetchone()
        if id_taken is None:
            conn.execute(
                "INSERT INTO concept (id, parent_id, label_fr, label_ar) VALUES (?, ?, ?, ?);",
                (concept_id, parent_id, label_fr, label_ar),
            )
            return concept_id
    cur = conn.execute(
        "INSERT INTO concept (parent_id, label_fr, label_ar) VALUES (?, ?, ?);",
        (parent_id, label_fr, label_ar),
    )
    if cur.lastrowid is None:
        raise RuntimeError(f"failed to insert concept {label_fr!r}")
    return int(cur.lastrowid)


# @feature X2  insert_concept_synonym - idempotently inserts a concept synonym term
# @tests   backend/tests/f2_structure/test_ontology_tagger.py
# @demo    make demo F=F2.5
def insert_concept_synonym(conn: sqlite3.Connection, *, concept_id: int, term: str) -> None:
    """Insert a synonym term for concept_id if not already present.

    Inputs: open connection, concept_id primary key, synonym term string.
    Outputs: None.
    Example: insert_concept_synonym(conn, concept_id=20, term="conge paye")
    """
    conn.execute(
        "INSERT OR IGNORE INTO concept_synonym (concept_id, term) VALUES (?, ?);",
        (concept_id, term),
    )


# @feature X2  list_concepts_with_synonyms - fetches all concepts and their synonyms
# @tests   backend/tests/f2_structure/test_ontology_tagger.py
# @demo    make demo F=F2.5
def list_concepts_with_synonyms(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Return every concept row with its ordered list of synonym terms.

    Inputs: open SQLite connection.
    Outputs: list of dicts with id, parent_id, label_fr, label_ar, and synonyms.
    Example: concepts = list_concepts_with_synonyms(conn)
    """
    rows = conn.execute(
        "SELECT id, parent_id, label_fr, label_ar FROM concept ORDER BY id ASC;"
    ).fetchall()
    syn_rows = conn.execute(
        "SELECT concept_id, term FROM concept_synonym ORDER BY id ASC;"
    ).fetchall()
    syns_by_id: dict[int, list[str]] = {}
    for srow in syn_rows:
        syns_by_id.setdefault(int(srow["concept_id"]), []).append(str(srow["term"]))
    return [
        {
            "id": int(r["id"]),
            "parent_id": int(r["parent_id"]) if r["parent_id"] is not None else None,
            "label_fr": str(r["label_fr"]),
            "label_ar": str(r["label_ar"]) if r["label_ar"] is not None else None,
            "synonyms": syns_by_id.get(int(r["id"]), []),
        }
        for r in rows
    ]


# @feature X2  list_articles_for_tagging - lists article ids eligible for ontology tagging
# @tests   backend/tests/f2_structure/test_ontology_tagger.py
# @demo    make demo F=F2.5
def list_articles_for_tagging(conn: sqlite3.Connection, *, only_untagged: bool = True) -> list[int]:
    """List article primary keys ordered deterministically for concept tagging.

    Inputs: open connection and only_untagged flag.
    Outputs: sorted list of article ids.
    Example: ids = list_articles_for_tagging(conn, only_untagged=True)
    """
    if only_untagged:
        rows = conn.execute(
            "SELECT a.id FROM article a "
            "WHERE NOT EXISTS ("
            "  SELECT 1 FROM article_concept ac WHERE ac.article_id = a.id"
            ") "
            "ORDER BY a.id ASC;"
        ).fetchall()
    else:
        rows = conn.execute("SELECT id FROM article ORDER BY id ASC;").fetchall()
    return [int(r["id"]) for r in rows]


# @feature X2  fetch_article_tagging_text - fetches heading path and latest content for an article
# @tests   backend/tests/f2_structure/test_ontology_tagger.py
# @demo    make demo F=F2.5
def fetch_article_tagging_text(conn: sqlite3.Connection, article_id: int) -> str | None:
    """Fetch combined structural headings and latest version body for article tagging.

    Inputs: open connection and article_id primary key.
    Outputs: combined text string or None if article or versions do not exist.
    Example: text = fetch_article_tagging_text(conn, 42)
    """
    row = conn.execute(
        "SELECT a.unit_id, av.content "
        "FROM article a "
        "JOIN article_version av ON av.article_id = a.id "
        "WHERE a.id = ? "
        "ORDER BY (av.valid_to IS NULL) DESC, COALESCE(av.valid_from, '') DESC, av.id DESC "
        "LIMIT 1;",
        (article_id,),
    ).fetchone()
    if row is None:
        return None
    headings = _fetch_heading_path(
        conn, int(row["unit_id"]) if row["unit_id"] is not None else None
    )
    parts = [*headings, str(row["content"])]
    return " ".join(p for p in parts if p)


# @feature X2  replace_article_concepts - stores unvalidated concept tags for an article
# @tests   backend/tests/f2_structure/test_ontology_tagger.py
# @demo    make demo F=F2.5
def replace_article_concepts(
    conn: sqlite3.Connection,
    *,
    article_id: int,
    concept_ids: Sequence[int],
    source: str = "manual",
) -> None:
    """Replace unvalidated concept tags on article_id while preserving validated rows.

    Inputs: open connection, article_id, sequence of concept_ids, and source ('manual'|'llm').
    Outputs: None. Always inserts with validated=0.
    Example: replace_article_concepts(conn, article_id=42, concept_ids=[1, 20], source="manual")
    """
    if source not in ("llm", "manual"):
        raise ValueError(f"invalid article_concept source: {source!r}")
    conn.execute(
        "DELETE FROM article_concept WHERE article_id = ? AND validated = 0;",
        (article_id,),
    )
    for cid in concept_ids:
        conn.execute(
            "INSERT OR IGNORE INTO article_concept (article_id, concept_id, source, validated) "
            "VALUES (?, ?, ?, 0);",
            (article_id, cid, source),
        )


# @feature X2  query_fts_candidates - runs FTS5 BM25 search returning (version_id, score) pairs
# @tests   backend/tests/f4_retrieval/test_bm25.py
# @demo    make demo F=F4.1
def query_fts_candidates(
    conn: sqlite3.Connection,
    match_expr: str,
    *,
    body_weight: float = 1.0,
    headings_weight: float = 0.5,
    limit: int = 1000,
) -> list[tuple[int, float]]:
    """Run SQLite FTS5 BM25 search and return (version_id, positive_score) pairs.

    Inputs: connection, safe FTS5 MATCH expression, column weights, max row limit.
    Outputs: list of (version_id, score) sorted highest-score-first with id tie-break.
    Example: query_fts_candidates(conn, '"conge" OR "annuel"', limit=50)
    """
    rows = conn.execute(
        "SELECT rowid, bm25(fts_article, ?, ?) AS score "
        "FROM fts_article WHERE fts_article MATCH ? "
        "ORDER BY score ASC, rowid ASC LIMIT ?;",
        (body_weight, headings_weight, match_expr, limit),
    ).fetchall()
    return [
        (int(row["rowid"]), 0.0 if row["score"] == 0.0 else -float(row["score"])) for row in rows
    ]


# @feature X2  fetch_article_ids_by_ref - returns (article_id, legal_text_id) for ref_key+number
# @tests   backend/tests/f4_retrieval/test_graph.py
# @demo    make demo F=F4.5
def fetch_article_ids_by_ref(
    conn: sqlite3.Connection, ref_key: str, number: str
) -> tuple[int, int] | None:
    """Resolve (ref_key, article number) to (article_id, legal_text_id) or None.

    Inputs: open connection, legal_text ref_key, article number string.
    Outputs: (article_id, legal_text_id) tuple or None if not found.
    Example: fetch_article_ids_by_ref(conn, "loi-90-11", "41")
    """
    row = conn.execute(
        "SELECT a.id, a.legal_text_id FROM article a "
        "JOIN legal_text lt ON lt.id = a.legal_text_id "
        "WHERE lt.ref_key = ? AND a.number = ?;",
        (ref_key, number),
    ).fetchone()
    if row is None:
        return None
    return int(row["id"]), int(row["legal_text_id"])


# @feature X2  fetch_relations_touching_article - fetches incoming/outgoing relations for article
# @tests   backend/tests/f4_retrieval/test_graph.py
# @demo    make demo F=F4.5
def fetch_relations_touching_article(
    conn: sqlite3.Connection, article_id: int, legal_text_id: int
) -> list[TextRelationView]:
    """Fetch all text_relation rows touching article_id or its parent legal_text_id.

    Inputs: open connection, article_id, legal_text_id.
    Outputs: list of TextRelationView ordered by relation id.
    Example: fetch_relations_touching_article(conn, 1, 2)
    """
    sql = (
        "SELECT tr.id, lt_from.ref_key AS from_ref_key, "
        "COALESCE(lt_to.ref_key, lt_art.ref_key) AS to_ref_key, "
        "lt_art.ref_key AS to_art_ref_key, a_to.number AS to_art_number, "
        "tr.relation_type, tr.effective_date, tr.status, tr.evidence_snippet "
        "FROM text_relation tr "
        "JOIN legal_text lt_from ON lt_from.id = tr.from_text_id "
        "LEFT JOIN legal_text lt_to ON lt_to.id = tr.to_text_id "
        "LEFT JOIN article a_to ON a_to.id = tr.to_article_id "
        "LEFT JOIN legal_text lt_art ON lt_art.id = a_to.legal_text_id "
        "WHERE tr.to_article_id = ? "
        "OR (tr.to_article_id IS NULL AND tr.to_text_id = ?) "
        "OR tr.from_text_id = ? "
        "ORDER BY tr.id ASC;"
    )
    rows = conn.execute(sql, (article_id, legal_text_id, legal_text_id)).fetchall()
    return _relation_rows_to_views(rows)


# @feature X2  fetch_graph_expansion_candidates - fetches active article versions for a text
# @tests   backend/tests/f4_retrieval/test_graph.py
# @demo    make demo F=F4.5
def fetch_graph_expansion_candidates(
    conn: sqlite3.Connection,
    ref_key: str,
    *,
    as_of: str | None = None,
    limit: int = 2,
) -> list[dict[str, Any]]:
    """Fetch top candidate article versions belonging to ref_key for graph expansion.

    Inputs: connection, candidate legal_text ref_key, optional ISO as_of date, limit.
    Outputs: list of dicts with version_id, ref_key, number, language, content.
    Example: fetch_graph_expansion_candidates(conn, "ordonnance-97-03", as_of="2025-01-01")
    """
    text_id = find_legal_text_id(conn, ref_key)
    if text_id is None:
        return []
    sql = (
        "SELECT av.id AS version_id, lt.ref_key, a.number, "
        "COALESCE(sd.language, lt.language, 'fr') AS language, "
        "av.content, av.valid_from, av.valid_to "
        "FROM article_version av "
        "JOIN article a ON a.id = av.article_id "
        "JOIN legal_text lt ON lt.id = a.legal_text_id "
        "LEFT JOIN source_document sd ON sd.id = lt.source_document_id "
        "WHERE a.legal_text_id = ? "
    )
    params: list[Any] = [text_id]
    if as_of:
        sql += "AND (av.valid_from IS NULL OR av.valid_from <= ?) "
        sql += "AND (av.valid_to IS NULL OR av.valid_to >= ?) "
        params.extend([as_of, as_of])
    sql += "ORDER BY a.order_idx ASC, av.id ASC LIMIT ?;"
    params.append(limit)
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


# @feature X2  fetch_norm_rank_by_ref_key - returns (norm_rank, kind) for a legal text
# @tests   backend/tests/f4_retrieval/test_graph.py
# @demo    make demo F=F4.5
def fetch_norm_rank_by_ref_key(conn: sqlite3.Connection, ref_key: str) -> tuple[int, str] | None:
    """Look up (norm_rank, kind) for ref_key from legal_text, or None if absent.

    Inputs: open connection and legal_text ref_key string.
    Outputs: (norm_rank, kind) tuple or None.
    Example: fetch_norm_rank_by_ref_key(conn, "loi-90-11") -> (2, "loi")
    """
    row = conn.execute(
        "SELECT norm_rank, kind FROM legal_text WHERE ref_key = ?;",
        (ref_key,),
    ).fetchone()
    if row is None:
        return None
    return int(row["norm_rank"]), str(row["kind"])


# @feature X2  fetch_graph_export_edges - fetches non-rejected text_relation edges for graph
# @tests   backend/tests/f4_retrieval/test_graph.py
# @demo    make demo F=F4.5
def fetch_graph_export_edges(
    conn: sqlite3.Connection, *, as_of: str | None = None
) -> list[dict[str, Any]]:
    """Fetch non-rejected legal relations for graph and triple export.

    Inputs: open connection and optional ISO date as_of upper bound.
    Outputs: list of edge dicts with from_ref_key, to_ref_key, relation_type, etc.
    Example: fetch_graph_export_edges(conn, as_of="2025-01-01")
    """
    sql = (
        "SELECT tr.id, lt_from.ref_key AS from_ref_key, "
        "COALESCE(lt_to.ref_key, lt_art.ref_key) AS to_ref_key, "
        "a_to.number AS to_article_number, "
        "tr.relation_type, tr.effective_date, tr.status, tr.evidence_snippet "
        "FROM text_relation tr "
        "JOIN legal_text lt_from ON lt_from.id = tr.from_text_id "
        "LEFT JOIN legal_text lt_to ON lt_to.id = tr.to_text_id "
        "LEFT JOIN article a_to ON a_to.id = tr.to_article_id "
        "LEFT JOIN legal_text lt_art ON lt_art.id = a_to.legal_text_id "
        "WHERE tr.status != 'rejected' "
    )
    params: list[Any] = []
    if as_of:
        sql += "AND (tr.effective_date IS NULL OR tr.effective_date <= ?) "
        params.append(as_of)
    sql += "ORDER BY tr.id ASC;"
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


# @feature X2  fetch_graph_export_nodes - fetches legal_text node metadata for graph export
# @tests   backend/tests/f4_retrieval/test_graph.py
# @demo    make demo F=F4.5
def fetch_graph_export_nodes(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Fetch legal_text node attributes ordered by ref_key for GraphService.export.

    Inputs: open SQLite connection.
    Outputs: list of dicts with ref_key, title, kind, norm_rank, is_stub.
    Example: fetch_graph_export_nodes(conn)
    """
    rows = conn.execute(
        "SELECT ref_key, title, kind, norm_rank, is_stub FROM legal_text ORDER BY ref_key ASC;"
    ).fetchall()
    return [dict(r) for r in rows]


# @feature X2  fetch_rule_cards_for_versions - loads rule_card rows linked to version ids
# @tests   backend/tests/f5_reasoning/test_rule_engine.py
# @demo    make demo F=F5.4
def fetch_rule_cards_for_versions(
    conn: sqlite3.Connection,
    article_version_ids: Sequence[int],
    *,
    validated_only: bool = True,
) -> list[dict[str, Any]]:
    """Fetch rule_card rows linked to article_version_ids ordered by rule_card.id.

    Inputs: connection, version id sequence, validated_only boolean filter.
    Outputs: list of rule_card row dicts (empty if rule_card table is absent).
    Example: fetch_rule_cards_for_versions(conn, [1, 2], validated_only=True)
    """
    if not article_version_ids:
        return []
    exists = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='rule_card';"
    ).fetchone()
    if exists is None:
        return []
    placeholders = ",".join("?" for _ in article_version_ids)
    sql = (
        "SELECT id, article_version_id, name, conditions_json, conclusion_json, "
        f"validated, notes FROM rule_card WHERE article_version_id IN ({placeholders})"
    )
    if validated_only:
        sql += " AND validated = 1"
    sql += " ORDER BY id ASC;"
    rows = conn.execute(sql, list(article_version_ids)).fetchall()
    return [dict(r) for r in rows]


# @feature X2  fetch_latest_version_id_for_article - returns current version id for an article
# @tests   backend/tests/f5_reasoning/test_rule_loader.py
# @demo    make demo F=F5.4
def fetch_latest_version_id_for_article(conn: sqlite3.Connection, article_id: int) -> int | None:
    """Return the latest (preferring in-force) article_version.id for article_id.

    Inputs: open connection and article primary key id.
    Outputs: integer version id or None if no versions exist.
    Example: fetch_latest_version_id_for_article(conn, 42)
    """
    row = conn.execute(
        "SELECT id FROM article_version WHERE article_id = ? "
        "ORDER BY (valid_to IS NULL) DESC, COALESCE(valid_from, '') DESC, id DESC LIMIT 1;",
        (article_id,),
    ).fetchone()
    return int(row["id"]) if row is not None else None


# @feature X2  upsert_rule_card - inserts or updates a rule_card row by (version_id, name)
# @tests   backend/tests/f5_reasoning/test_rule_loader.py
# @demo    make demo F=F5.4
def upsert_rule_card(
    conn: sqlite3.Connection,
    *,
    article_version_id: int,
    name: str,
    conditions_json: str,
    conclusion_json: str,
    validated: bool,
    validated_by: str | None,
    notes: str,
    preserve_existing_validation: bool = False,
) -> int:
    """Upsert a rule_card keyed by (article_version_id, name) and return its primary key.

    Inputs: connection, version id, rule name, JSON payloads, validation metadata, notes.
    Outputs: integer rule_card.id. Caller commits.
    Example: upsert_rule_card(conn, article_version_id=1, name="r", ...)
    """
    existing = conn.execute(
        "SELECT id, validated, validated_by FROM rule_card "
        "WHERE article_version_id = ? AND name = ?;",
        (article_version_id, name),
    ).fetchone()
    is_val = 1 if validated else 0
    if existing is not None:
        rid = int(existing["id"])
        if preserve_existing_validation and int(existing["validated"]) == 1 and not validated:
            is_val = 1
            validated_by = existing["validated_by"]
        conn.execute(
            "UPDATE rule_card SET conditions_json = ?, conclusion_json = ?, "
            "validated = ?, validated_by = ?, "
            "validated_at = CASE WHEN ? = 1 THEN COALESCE(validated_at, datetime('now')) "
            "ELSE NULL END, notes = ? WHERE id = ?;",
            (conditions_json, conclusion_json, is_val, validated_by, is_val, notes, rid),
        )
        return rid
    cur = conn.execute(
        "INSERT INTO rule_card "
        "(article_version_id, name, conditions_json, conclusion_json, "
        "validated, validated_by, validated_at, notes) "
        "VALUES (?, ?, ?, ?, ?, ?, CASE WHEN ? = 1 THEN datetime('now') ELSE NULL END, ?);",
        (
            article_version_id,
            name,
            conditions_json,
            conclusion_json,
            is_val,
            validated_by,
            is_val,
            notes,
        ),
    )
    return int(cur.lastrowid or 0)


# @feature X2  fetch_text_publication_date - returns source publication date for a legal text
# @tests   backend/tests/f3_versions/test_apply_relation.py
# @demo    make demo F=F3.2
def fetch_text_publication_date(conn: sqlite3.Connection, legal_text_id: int) -> str | None:
    """Return source_document.publication_date linked to legal_text_id, or None.

    Inputs: open SQLite connection and legal_text primary key id.
    Outputs: ISO YYYY-MM-DD publication date string or None.
    Example: fetch_text_publication_date(conn, 2)
    """
    row = conn.execute(
        "SELECT sd.publication_date FROM legal_text lt "
        "LEFT JOIN source_document sd ON sd.id = lt.source_document_id "
        "WHERE lt.id = ?;",
        (legal_text_id,),
    ).fetchone()
    if row is None or row["publication_date"] is None:
        return None
    return str(row["publication_date"])


# @feature X2  fetch_text_jo_number - returns JO issue number for deterministic same-day order
# @tests   backend/tests/f3_versions/test_apply_relation.py
# @demo    make demo F=F3.2
def fetch_text_jo_number(conn: sqlite3.Connection, legal_text_id: int) -> str | None:
    """Return legal_text.jo_number (falling back to source_document.jo_number) or None.

    Inputs: open SQLite connection and legal_text primary key id.
    Outputs: JO issue number string or None.
    Example: fetch_text_jo_number(conn, 3)
    """
    row = conn.execute(
        "SELECT COALESCE(lt.jo_number, sd.jo_number) AS jo_number FROM legal_text lt "
        "LEFT JOIN source_document sd ON sd.id = lt.source_document_id "
        "WHERE lt.id = ?;",
        (legal_text_id,),
    ).fetchone()
    if row is None or row["jo_number"] is None:
        return None
    return str(row["jo_number"])


# @feature X2  insert_boundary_review - inserts a boundary review queue record (E05, E06, F2.6)
# @tests   backend/tests/f2_structure/test_review_queue.py
# @demo    make demo F=F2.6
def insert_boundary_review(
    conn: sqlite3.Connection,
    *,
    summary: str,
    evidence_snippet: str = "",
    source_document_id: int | None = None,
    legal_text_id: int | None = None,
    page_start: int | None = None,
    page_end: int | None = None,
) -> int:
    """Insert an open boundary_review item for human triage and return its primary key.

    Inputs: connection, summary, optional evidence, source_document_id, legal_text_id, pages.
    Outputs: inserted integer boundary_review.id. Caller commits.
    Example: insert_boundary_review(conn, summary="Ambiguous enactment boundary pp. 3-4")
    """
    cur = conn.execute(
        "INSERT INTO boundary_review "
        "(source_document_id, legal_text_id, page_start, page_end, summary, evidence_snippet) "
        "VALUES (?, ?, ?, ?, ?, ?);",
        (source_document_id, legal_text_id, page_start, page_end, summary, evidence_snippet),
    )
    return int(cur.lastrowid or 0)


def _review_status_sql(base: str) -> str:
    """Build SQL status expression prioritizing logged review_decision over source status."""
    return (
        "CASE d.decision WHEN 'edit' THEN 'edited' "
        "WHEN 'reject' THEN 'rejected' WHEN 'accept' THEN 'accepted' "
        f"ELSE {base} END"
    )


_REVIEW_QUEUE_CTE = f"""
WITH queue AS (
    SELECT 'relation' AS kind, r.id AS item_id,
           {
    _review_status_sql(
        "CASE r.status WHEN 'validated' THEN 'accepted' "
        "WHEN 'rejected' THEN 'rejected' ELSE 'open' END"
    )
} AS status,
           ft.ref_key || ' ' || r.relation_type || ' ' ||
               COALESCE(tt.ref_key, tat.ref_key || '#' || ta.number, '?') AS summary,
           COALESCE(r.evidence_snippet, '') AS evidence,
           ft.page_start AS source_page,
           ft.source_document_id AS source_document_id
    FROM text_relation r
    JOIN legal_text ft ON ft.id = r.from_text_id
    LEFT JOIN legal_text tt ON tt.id = r.to_text_id
    LEFT JOIN article ta ON ta.id = r.to_article_id
    LEFT JOIN legal_text tat ON tat.id = ta.legal_text_id
    LEFT JOIN review_decision d ON d.kind = 'relation' AND d.item_id = r.id

    UNION ALL

    SELECT 'rule_card', c.id,
           {_review_status_sql("CASE c.validated WHEN 1 THEN 'accepted' ELSE 'open' END")},
           COALESCE(c.name, '') || ' (article_version ' || c.article_version_id || ')',
           COALESCE(c.conditions_json, '') || ' => ' || COALESCE(c.conclusion_json, ''),
           v.page_start, lt.source_document_id
    FROM rule_card c
    JOIN article_version v ON v.id = c.article_version_id
    JOIN article a ON a.id = v.article_id
    JOIN legal_text lt ON lt.id = a.legal_text_id
    LEFT JOIN review_decision d ON d.kind = 'rule_card' AND d.item_id = c.id

    UNION ALL

    SELECT 'concept_tag', ac.rowid,
           {_review_status_sql("CASE ac.validated WHEN 1 THEN 'accepted' ELSE 'open' END")},
           COALESCE(cn.label_fr, cn.label_ar, '') || ' <- art. ' ||
               a.number || ' (' || lt.ref_key || ')',
           'source: ' || COALESCE(ac.source, ''),
           (SELECT MIN(v.page_start) FROM article_version v WHERE v.article_id = a.id),
           lt.source_document_id
    FROM article_concept ac
    JOIN concept cn ON cn.id = ac.concept_id
    JOIN article a ON a.id = ac.article_id
    JOIN legal_text lt ON lt.id = a.legal_text_id
    LEFT JOIN review_decision d ON d.kind = 'concept_tag' AND d.item_id = ac.rowid

    UNION ALL

    SELECT 'boundary', br.id,
           {_review_status_sql("br.status")},
           br.summary,
           COALESCE(br.evidence_snippet, ''),
           br.page_start,
           br.source_document_id
    FROM boundary_review br
    LEFT JOIN review_decision d ON d.kind = 'boundary' AND d.item_id = br.id
)
"""

_REVIEW_COLUMNS = "kind, item_id, status, summary, evidence, source_page, source_document_id"
_REVIEW_KIND_ORDER = (
    "CASE kind WHEN 'relation' THEN 1 WHEN 'rule_card' THEN 2 WHEN 'concept_tag' THEN 3 ELSE 4 END"
)


# @feature X2  list_review_rows - queries unified review queue across all 4 ReviewKinds
# @tests   backend/tests/f2_structure/test_review_queue.py
# @demo    make demo F=F2.6
def list_review_rows(
    conn: sqlite3.Connection,
    *,
    kind: str | None = None,
    status: str | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """Query unified human review queue rows ordered deterministically (open first).

    Inputs: open connection, optional kind and status filters, positive limit.
    Outputs: list of row dicts with ReviewItem fields.
    Example: list_review_rows(conn, kind="relation", status="open", limit=20)
    """
    rows = conn.execute(
        f"{_REVIEW_QUEUE_CTE} SELECT {_REVIEW_COLUMNS} FROM queue "
        "WHERE (:kind IS NULL OR kind = :kind) "
        "AND (:status IS NULL OR status = :status) "
        f"ORDER BY CASE status WHEN 'open' THEN 0 ELSE 1 END, "
        f"{_REVIEW_KIND_ORDER}, item_id LIMIT :limit;",
        {"kind": kind, "status": status, "limit": limit},
    ).fetchall()
    return [dict(r) for r in rows]


# @feature X2  fetch_review_row - fetches a single review queue item by (kind, item_id)
# @tests   backend/tests/f2_structure/test_review_queue.py
# @demo    make demo F=F2.6
def fetch_review_row(conn: sqlite3.Connection, *, kind: str, item_id: int) -> dict[str, Any] | None:
    """Fetch one review queue row by (kind, item_id), or None if absent.

    Inputs: open connection, review kind string, positive item_id.
    Outputs: row dict or None.
    Example: fetch_review_row(conn, kind="relation", item_id=1)
    """
    row = conn.execute(
        f"{_REVIEW_QUEUE_CTE} SELECT {_REVIEW_COLUMNS} FROM queue WHERE kind = ? AND item_id = ?;",
        (kind, item_id),
    ).fetchone()
    return dict(row) if row is not None else None


# @feature X2  apply_review_decision - persists a review decision to source table and audit log
# @tests   backend/tests/f2_structure/test_review_queue.py
# @demo    make demo F=F2.6
def apply_review_decision(
    conn: sqlite3.Connection,
    *,
    kind: str,
    item_id: int,
    decision: str,
    reviewer: str,
    edited_text: str | None = None,
) -> None:
    """Persist accept/reject/edit decision across source table and review_decision audit log.

    Inputs: connection (caller manages transaction), kind, item_id, decision, reviewer, edited_text.
    Outputs: None.
    Example: apply_review_decision(conn, kind="relation", item_id=1, decision="accept", ...)
    """
    accepted = 0 if decision == "reject" else 1
    note = f"edit by {reviewer}: {edited_text}" if decision == "edit" else None
    if kind == "relation":
        conn.execute(
            "UPDATE text_relation SET status = ?, validated_by = ?, "
            "validated_at = datetime('now') WHERE id = ?;",
            ("validated" if accepted else "rejected", reviewer, item_id),
        )
    elif kind == "rule_card":
        conn.execute(
            "UPDATE rule_card SET validated = ?, validated_by = ?, "
            "validated_at = datetime('now') WHERE id = ?;",
            (accepted, reviewer, item_id),
        )
        if note:
            conn.execute(
                "UPDATE rule_card SET notes = CASE WHEN notes IS NULL OR notes = '' "
                "THEN ? ELSE notes || char(10) || ? END WHERE id = ?;",
                (note, note, item_id),
            )
    elif kind == "concept_tag":
        conn.execute(
            "UPDATE article_concept SET validated = ?, validated_by = ?, "
            "validated_at = datetime('now') WHERE rowid = ?;",
            (accepted, reviewer, item_id),
        )
    elif kind == "boundary":
        status_val = {"accept": "accepted", "reject": "rejected", "edit": "edited"}[decision]
        conn.execute(
            "UPDATE boundary_review SET status = ?, edited_text = COALESCE(?, edited_text), "
            "reviewed_by = ?, reviewed_at = datetime('now') WHERE id = ?;",
            (status_val, edited_text, reviewer, item_id),
        )
    conn.execute(
        "INSERT INTO review_decision (kind, item_id, decision, reviewer, edited_text) "
        "VALUES (?, ?, ?, ?, ?) "
        "ON CONFLICT(kind, item_id) DO UPDATE SET "
        "decision = excluded.decision, reviewer = excluded.reviewer, "
        "edited_text = excluded.edited_text, decided_at = datetime('now');",
        (kind, item_id, decision, reviewer, edited_text),
    )


# @feature X2  count_review_progress - counts review queue items grouped by (kind, status)
# @tests   backend/tests/f2_structure/test_review_queue.py
# @demo    make demo F=F2.6
def count_review_progress(conn: sqlite3.Connection) -> list[tuple[str, str, int]]:
    """Count review queue rows grouped by (kind, status).

    Inputs: open SQLite connection.
    Outputs: list of (kind, status, count) tuples.
    Example: count_review_progress(conn)
    """
    rows = conn.execute(
        f"{_REVIEW_QUEUE_CTE} SELECT kind, status, COUNT(*) AS n FROM queue GROUP BY kind, status;"
    ).fetchall()
    return [(str(r["kind"]), str(r["status"]), int(r["n"])) for r in rows]


# @feature F6.1  search_articles_autocomplete - searches articles by ref, number, title, or text
# @tests   backend/tests/api/test_endpoints.py
# @demo    make demo F=F6.1
def search_articles_autocomplete(
    conn: sqlite3.Connection, q: str, *, limit: int = 20
) -> list[dict[str, Any]]:
    """Search corpus articles for command palette autocomplete by number, ref, or text.

    Inputs: open SQLite connection, search string q, maximum item limit (1..50).
    Outputs: ordered list of article summary dicts with ref, title, snippet, version_count.
    Example: search_articles_autocomplete(conn, "73-4", limit=10)
    """
    cleaned = q.strip()
    base_select = (
        "SELECT lt.ref_key, COALESCE(lt.title, lt.ref_key) AS text_title, "
        "lt.norm_rank, COALESCE(sd.language, lt.language, 'fr') AS language, "
        "a.number, a.id AS article_id, "
        "(SELECT COUNT(*) FROM article_version avc WHERE avc.article_id = a.id) AS version_count, "
        "(SELECT av2.content FROM article_version av2 WHERE av2.article_id = a.id "
        " ORDER BY (av2.valid_to IS NULL) DESC, COALESCE(av2.valid_from, '') DESC, av2.id DESC "
        " LIMIT 1) AS content "
        "FROM article a "
        "JOIN legal_text lt ON lt.id = a.legal_text_id "
        "LEFT JOIN source_document sd ON sd.id = lt.source_document_id "
    )
    if not cleaned:
        rows = conn.execute(
            f"{base_select} ORDER BY lt.norm_rank ASC, lt.id ASC, a.order_idx ASC LIMIT ?;",
            (limit,),
        ).fetchall()
    else:
        num_probe = re.sub(r"^(?:art(?:icle)?\.?\s*)", "", cleaned, flags=re.IGNORECASE).strip()
        like_pat = f"%{cleaned.lower()}%"
        num_like = f"{num_probe.lower()}%" if num_probe else like_pat
        rows = conn.execute(
            f"{base_select} "
            "WHERE LOWER(lt.ref_key || '#' || a.number) LIKE ? "
            "   OR LOWER(a.number) LIKE ? "
            "   OR LOWER(COALESCE(lt.title, '')) LIKE ? "
            "   OR EXISTS ("
            "       SELECT 1 FROM article_version avm WHERE avm.article_id = a.id "
            "       AND LOWER(avm.content) LIKE ?"
            "   ) "
            "ORDER BY (LOWER(a.number) = ?) DESC, (LOWER(a.number) LIKE ?) DESC, "
            "         lt.norm_rank ASC, a.order_idx ASC LIMIT ?;",
            (like_pat, num_like, like_pat, like_pat, num_probe.lower(), num_like, limit),
        ).fetchall()
    out: list[dict[str, Any]] = []
    for r in rows:
        content = str(r["content"] or "").replace("\n", " ").strip()
        out.append(
            {
                "ref": format_article_ref(str(r["ref_key"]), str(r["number"])),
                "ref_key": str(r["ref_key"]),
                "number": str(r["number"]),
                "text_title": str(r["text_title"]),
                "norm_rank": int(r["norm_rank"]),
                "language": str(r["language"]),
                "snippet": content[:180],
                "version_count": int(r["version_count"]),
            }
        )
    return out


# @feature F4.5  fetch_rdf_articles - fetches articles and parent ref_keys for RDF graph export
# @tests   backend/tests/f4_retrieval/test_rdf_export.py
# @demo    make demo F=F4.5
def fetch_rdf_articles(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Fetch article identities with parent legal_text ref_key and abrogation metadata for RDF.

    Inputs: open SQLite connection.
    Outputs: list of dicts with article_id, ref_key, number, abrogated_on.
    Example: fetch_rdf_articles(conn)
    """
    rows = conn.execute(
        "SELECT a.id AS article_id, lt.ref_key, a.number, a.abrogated_on "
        "FROM article a JOIN legal_text lt ON lt.id = a.legal_text_id "
        "ORDER BY lt.ref_key ASC, a.order_idx ASC;"
    ).fetchall()
    return [dict(r) for r in rows]


# @feature F4.5  fetch_rdf_article_concepts - fetches article-to-concept links for RDF export
# @tests   backend/tests/f4_retrieval/test_rdf_export.py
# @demo    make demo F=F4.5
def fetch_rdf_article_concepts(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Fetch article_concept rows joined with ref_key and article number for RDF export.

    Inputs: open SQLite connection.
    Outputs: list of dicts with ref_key, number, concept_id, validated.
    Example: fetch_rdf_article_concepts(conn)
    """
    rows = conn.execute(
        "SELECT lt.ref_key, a.number, ac.concept_id, ac.validated "
        "FROM article_concept ac "
        "JOIN article a ON a.id = ac.article_id "
        "JOIN legal_text lt ON lt.id = a.legal_text_id "
        "ORDER BY lt.ref_key ASC, a.order_idx ASC, ac.concept_id ASC;"
    ).fetchall()
    return [dict(r) for r in rows]


# @feature F3.2  fetch_unapplied_amendments_for_texts - lists loaded amending texts not yet applied
# @tests   backend/tests/f5_reasoning/test_pipeline.py
# @demo    make demo F=F3.2
def fetch_unapplied_amendments_for_texts(
    conn: sqlite3.Connection, ref_keys: Sequence[str]
) -> list[dict[str, str]]:
    """Return loaded amending texts linked via unapplied ('proposed') relations to ref_keys.

    Inputs: open SQLite connection and sequence of target legal_text ref_keys.
    Outputs: deduplicated list of dicts with from_ref_key, to_ref_key, relation_type, date_signed.
    Example: fetch_unapplied_amendments_for_texts(conn, ["loi-90-11"])
    """
    clean = sorted({rk.strip() for rk in ref_keys if rk and rk.strip()})
    if not clean:
        return []
    placeholders = ", ".join("?" for _ in clean)
    rows = conn.execute(
        "SELECT DISTINCT src.ref_key AS from_ref_key, tgt.ref_key AS to_ref_key, "
        "tr.relation_type, COALESCE(src.date_signed, '') AS date_signed "
        "FROM text_relation tr "
        "JOIN legal_text src ON src.id = tr.from_text_id "
        "JOIN legal_text tgt ON tgt.id = tr.to_text_id "
        f"WHERE tgt.ref_key IN ({placeholders}) "
        "AND src.is_stub = 0 "
        "AND tr.status = 'proposed' "
        "AND tr.relation_type IN ('modifies', 'completes', 'abrogates') "
        "ORDER BY src.date_signed DESC, src.ref_key ASC;",
        tuple(clean),
    ).fetchall()
    return [dict(r) for r in rows]
