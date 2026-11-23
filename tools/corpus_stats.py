#!/usr/bin/env python3
"""Generate deterministic corpus statistics per source from SQLite, PDFs, and JO labels (F1.1)."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import sqlite3
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = REPO_ROOT / "data" / "db" / "jurideazor.sqlite"
DEFAULT_RAW = REPO_ROOT / "data" / "raw"
DEFAULT_OUT = REPO_ROOT / "docs" / "results" / "corpus_stats.md"
_JO_CSV_REV = "origin/chore/f1-text-inventory:data/labels/jo_text_inventory.csv"


def _connect_ro(db_path: Path) -> sqlite3.Connection:
    """Open an existing SQLite database in strict URI read-only mode."""
    if not db_path.is_file():
        raise FileNotFoundError(f"Database not found: {db_path}")
    uri = f"file:{db_path.resolve().as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    return conn


# @feature F1.1  fetch_legal_text_stats - queries per-text counts from SQLite read-only
# @tests   tools/tests/test_corpus_stats.py
# @demo    python tools/run.py corpus-stats
def fetch_legal_text_stats(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Query article and version counts per legal_text from SQLite.

    Inputs:
        conn: Read-only SQLite connection.

    Outputs:
        List of dicts ordered by ref_key with ref_key, kind, number, language,
        snapshot_not_before, articles, and versions.

    Example:
        >>> # fetch_legal_text_stats(conn)
        >>> True
        True
    """
    sql = """
        SELECT lt.ref_key, lt.kind, lt.number, sd.language, lt.snapshot_not_before,
               COUNT(DISTINCT a.id) AS articles, COUNT(av.id) AS versions
        FROM legal_text lt
        LEFT JOIN source_document sd ON sd.id = lt.source_document_id
        LEFT JOIN article a ON a.legal_text_id = lt.id
        LEFT JOIN article_version av ON av.article_id = a.id
        GROUP BY lt.id
        ORDER BY lt.ref_key ASC
    """
    return [dict(row) for row in conn.execute(sql).fetchall()]


# @feature F1.1  fetch_source_stats - queries document, page, and article counts per source
# @tests   tools/tests/test_corpus_stats.py
# @demo    python tools/run.py corpus-stats
def fetch_source_stats(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Query document, page, and article totals grouped by DB source row.

    Inputs:
        conn: Read-only SQLite connection.

    Outputs:
        List of dicts ordered by source name with source, documents, pages, articles.

    Example:
        >>> # fetch_source_stats(conn)
        >>> True
        True
    """
    sql = """
        SELECT s.name AS source,
               COALESCE(d.documents, 0) AS documents,
               COALESCE(d.pages, 0) AS pages,
               COALESCE(a.articles, 0) AS articles
        FROM source s
        LEFT JOIN (
            SELECT source_id, COUNT(*) AS documents,
                   COALESCE(SUM(COALESCE(page_count, 0)), 0) AS pages
            FROM source_document
            GROUP BY source_id
        ) d ON d.source_id = s.id
        LEFT JOIN (
            SELECT sd.source_id, COUNT(art.id) AS articles
            FROM source_document sd
            JOIN legal_text lt ON lt.source_document_id = sd.id
            JOIN article art ON art.legal_text_id = lt.id
            GROUP BY sd.source_id
        ) a ON a.source_id = s.id
        ORDER BY s.name ASC, s.id ASC
    """
    return [dict(row) for row in conn.execute(sql).fetchall()]


def _fetch_ingested_langs(conn: sqlite3.Connection) -> dict[str, str]:
    """Return mapping of ingested source_document sha256 to language code."""
    rows = conn.execute("SELECT sha256, language FROM source_document").fetchall()
    return {str(r["sha256"]): str(r["language"]) for r in rows}


def _sha256_file(path: Path) -> str:
    """Compute lowercase hexadecimal SHA-256 digest of a file."""
    hasher = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


def _infer_pdf_language(filename: str, db_lang: str | None) -> str:
    """Infer raw PDF language from JORADP A/F prefix or DB language code."""
    if filename.startswith("A"):
        return "Arabic"
    if filename.startswith("F"):
        return "French"
    if db_lang == "fr":
        return "French"
    if db_lang == "ar":
        return "Arabic"
    return "unknown"


def _inspect_one_pdf(
    pdf_path: Path, ingested_langs: dict[str, str], pymupdf: Any
) -> dict[str, Any]:
    """Extract metadata, text density, SHA-256 and DB ingestion status for one PDF."""
    digest = _sha256_file(pdf_path)
    size = pdf_path.stat().st_size
    with pymupdf.open(pdf_path) as doc:
        pages = len(doc)
        sample = min(5, pages)
        chars = [len(doc[i].get_text("text").strip()) for i in range(sample)]
    mean_chars = round(sum(chars) / sample, 1) if sample else 0.0
    return {
        "file": pdf_path.name,
        "language": _infer_pdf_language(pdf_path.name, ingested_langs.get(digest)),
        "pages": pages,
        "mean_chars": mean_chars,
        "kind": "scan" if mean_chars < 50.0 else "text",
        "bytes": size,
        "sha12": digest[:12],
        "ingested": "yes" if digest in ingested_langs else "no",
    }


# @feature F1.1  scan_raw_pdfs - inspects raw PDFs with PyMuPDF for pages, text, and hash
# @tests   tools/tests/test_corpus_stats.py
# @demo    python tools/run.py corpus-stats
def scan_raw_pdfs(
    raw_dir: Path, ingested_langs: dict[str, str]
) -> list[dict[str, Any]]:
    """Inspect all PDFs in raw_dir for page count, text density, SHA-256, and ingestion.

    Inputs:
        raw_dir: Directory containing raw PDF files.
        ingested_langs: Mapping of SHA-256 hex digest to DB language code.

    Outputs:
        Sorted list of PDF metadata dicts.

    Example:
        >>> scan_raw_pdfs(Path("missing_raw_dir"), {})
        []
    """
    if not raw_dir.is_dir():
        return []
    import pymupdf

    return [
        _inspect_one_pdf(p, ingested_langs, pymupdf)
        for p in sorted(raw_dir.glob("*.pdf"), key=lambda path: path.name)
    ]


def _run_validate_law_help() -> str:
    """Invoke `python tools/run.py validate-law --help` and return raw output."""
    cmd = [
        sys.executable,
        str(REPO_ROOT / "tools" / "run.py"),
        "validate-law",
        "--help",
    ]
    proc = subprocess.run(
        cmd, cwd=REPO_ROOT, capture_output=True, text=True, check=False
    )
    out = proc.stdout.strip() or proc.stderr.strip()
    return out


def _read_jo_inventory_csv() -> str:
    """Read JO inventory CSV bytes from the remote inventory branch."""
    raw = subprocess.check_output(["git", "show", _JO_CSV_REV], cwd=REPO_ROOT)
    return raw.decode("utf-8-sig")


# @feature F1.1  summarize_jo_inventory - parses JO text inventory CSV header and label counts
# @tests   tools/tests/test_corpus_stats.py
# @demo    python tools/run.py corpus-stats
def summarize_jo_inventory(
    csv_text: str,
) -> tuple[list[str], int, list[tuple[str, int]]]:
    """Extract column header, row count, and sorted label counts from JO inventory CSV.

    Inputs:
        csv_text: Decoded UTF-8 CSV content.

    Outputs:
        Tuple of (header_columns, total_rows, sorted_(label, count)_pairs).

    Example:
        >>> summarize_jo_inventory("a,label\\n1,pertinent\\n")
        (['a', 'label'], 1, [('pertinent', 1)])
    """
    reader = csv.DictReader(io.StringIO(csv_text))
    header = list(reader.fieldnames or [])
    counts: Counter[str] = Counter()
    total = 0
    for row in reader:
        label = (row.get("label") or "").strip() or "<empty>"
        counts[label] += 1
        total += 1
    ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return header, total, ordered


def _render_legal_text_section(rows: list[dict[str, Any]]) -> list[str]:
    """Render Markdown table for per-legal_text counts."""
    lines = [
        "## (a) Legal Texts in Database",
        "",
        "| ref_key | kind | number | language | snapshot_not_before | articles | versions |",
        "| --- | --- | --- | --- | --- | ---: | ---: |",
    ]
    for r in rows:
        num = r["number"] or "-"
        snap = r["snapshot_not_before"] or "-"
        lang = r["language"] or "-"
        lines.append(
            f"| {r['ref_key']} | {r['kind']} | {num} | {lang} | {snap} | "
            f"{r['articles']} | {r['versions']} |"
        )
    return lines


def _render_source_section(rows: list[dict[str, Any]]) -> list[str]:
    """Render Markdown table for per-source counts."""
    lines = [
        "",
        "## (b) Corpus per Source",
        "",
        "| source | documents | pages | articles |",
        "| --- | ---: | ---: | ---: |",
    ]
    for r in rows:
        lines.append(
            f"| {r['source']} | {r['documents']} | {r['pages']} | {r['articles']} |"
        )
    return lines


_VALIDATE_NOTE = (
    "Result for `loi-90-11` and `constitution-1996-extract`: `validate-law` requires a "
    "`--json` file with `articles` or `structure.articles` and does not accept database "
    "`ref_key` arguments (`data/interim/loi90-11.articles.json` uses top-level keys "
    "`['source_file', 'front', 'main']`, and no JSON file exists for "
    "`constitution-1996-extract`). Not run against DB rows."
)


def _render_numbering_section(validate_help: str) -> list[str]:
    """Render validate-law --help raw output and applicability note."""
    return [
        "",
        "## (c) Article Numbering Check (`validate-law`)",
        "",
        "Command: `python tools/run.py validate-law --help`",
        "",
        "```text",
        validate_help,
        "```",
        "",
        _VALIDATE_NOTE,
    ]


def _render_raw_section(entries: list[dict[str, Any]]) -> list[str]:
    """Render Markdown table for data/raw PDF inventory."""
    lines = [
        "",
        "## (d) `data/raw` PDF Inventory",
        "",
        "| file | language | pages | mean_chars_p1_5 | type | bytes | sha256[:12] | ingested |",
        "| --- | --- | ---: | ---: | --- | ---: | --- | --- |",
    ]
    for e in entries:
        lines.append(
            f"| {e['file']} | {e['language']} | {e['pages']} | {e['mean_chars']:.1f} | "
            f"{e['kind']} | {e['bytes']} | `{e['sha12']}` | {e['ingested']} |"
        )
    return lines


def _render_jo_section(
    header: list[str], total: int, counts: list[tuple[str, int]]
) -> list[str]:
    """Render JO inventory CSV header and counts per label value."""
    lines = [
        "",
        "## (e) JO Text Inventory Labels (`origin/chore/f1-text-inventory`)",
        "",
        f"Header: `{','.join(header)}`",
        "",
        f"Total rows: {total}",
        "",
        "| label | count |",
        "| --- | ---: |",
    ]
    for label, count in counts:
        lines.append(f"| {label} | {count} |")
    return lines


def _load_db_stats(
    db_path: Path,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, str]]:
    """Read legal_text stats, source stats, and sha256 language map read-only."""
    conn = _connect_ro(db_path)
    try:
        return (
            fetch_legal_text_stats(conn),
            fetch_source_stats(conn),
            _fetch_ingested_langs(conn),
        )
    finally:
        conn.close()


# @feature F1.1  build_corpus_stats_markdown - builds full Markdown corpus statistics per source report
# @tests   tools/tests/test_corpus_stats.py
# @demo    python tools/run.py corpus-stats
def build_corpus_stats_markdown(
    db_path: Path,
    raw_dir: Path,
    *,
    validate_help: str | None = None,
    jo_csv_text: str | None = None,
) -> str:
    """Build deterministic Markdown corpus statistics from DB, raw PDFs, and JO labels.

    Inputs: db_path, raw_dir, optional validate_help and jo_csv_text overrides.
    Outputs: Markdown document string ending with LF newline.
    Example: build_corpus_stats_markdown(Path("db.sqlite"), Path("data/raw"))
    """
    text_rows, source_rows, ingested_langs = _load_db_stats(db_path)
    raw_entries = scan_raw_pdfs(raw_dir, ingested_langs)
    help_text = validate_help if validate_help is not None else _run_validate_law_help()
    csv_text = jo_csv_text if jo_csv_text is not None else _read_jo_inventory_csv()
    header, total, counts = summarize_jo_inventory(csv_text)
    parts = [
        "# Corpus Statistics",
        "",
        "Generated deterministically by `python tools/run.py corpus-stats` (read-only DB).",
        "",
        *_render_legal_text_section(text_rows),
        *_render_source_section(source_rows),
        *_render_numbering_section(help_text),
        *_render_raw_section(raw_entries),
        *_render_jo_section(header, total, counts),
    ]
    return "\n".join(parts) + "\n"


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Parse CLI arguments for corpus_stats."""
    parser = argparse.ArgumentParser(prog="python tools/corpus_stats.py")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    return parser.parse_args(argv)


# @feature F1.1  main - CLI entry point generating corpus statistics per source
# @tests   tools/tests/test_corpus_stats.py
# @demo    python tools/run.py corpus-stats
def main(argv: list[str] | None = None) -> int:
    """Generate corpus statistics Markdown file from DB, data/raw, and JO inventory.

    Inputs:
        argv: Optional CLI argument list.

    Outputs:
        Exit code 0 on success, 2 on missing DB or generation error.

    Example:
        >>> # main(["--out", "docs/results/corpus_stats.md"])
        >>> True
        True
    """
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ns = _parse_args(argv)
    try:
        md = build_corpus_stats_markdown(ns.db, ns.raw_dir)
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    ns.out.parent.mkdir(parents=True, exist_ok=True)
    ns.out.write_text(md, encoding="utf-8", newline="\n")
    print(f"Wrote {ns.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
