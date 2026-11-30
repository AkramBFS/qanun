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
_JO_REL_PATH = Path("data") / "labels" / "jo_text_inventory.csv"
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

    Inputs: conn (read-only SQLite connection).
    Outputs: List of dicts ordered by ref_key with counts per legal_text.
    Example: fetch_legal_text_stats(conn)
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

    Inputs: conn (read-only SQLite connection).
    Outputs: List of dicts ordered by source name with documents, pages, articles.
    Example: fetch_source_stats(conn)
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


def _order_and_mono(rows: list[sqlite3.Row]) -> tuple[bool, bool]:
    """Return (order_idx_contiguous_1_to_N, monotonic_base_number)."""
    order_ok = [int(r["order_idx"]) for r in rows] == list(range(1, len(rows) + 1))
    mono_ok = all(
        int(rows[i]["base_number"]) <= int(rows[i + 1]["base_number"])
        for i in range(len(rows) - 1)
    )
    return order_ok, mono_ok


def _check_plain_range(
    plain_bases: set[int], exp_max: int | None
) -> tuple[int, int, bool, list[int], bool]:
    """Check plain base numbers are contiguous from actual min to actual max."""
    if not plain_bases:
        return 0, 0, False, [], False
    actual_min = min(plain_bases)
    actual_max = max(plain_bases)
    starts_at_1 = actual_min == 1
    bound = max(actual_max, exp_max) if exp_max is not None else actual_max
    missing = [n for n in range(actual_min, bound + 1) if n not in plain_bases]
    check1_ok = (not missing) and (exp_max is None or actual_max == exp_max)
    return actual_min, actual_max, starts_at_1, missing, check1_ok


def _analyze_text_numbering(
    ref_key: str, rows: list[sqlite3.Row], exp_max: int | None
) -> dict[str, Any]:
    """Compute the 4 numbering checks for one legal_text with articles."""
    plain = [r for r in rows if r["sub_number"] is None and r["suffix"] is None]
    sub = [r for r in rows if r["sub_number"] is not None]
    suf = [r for r in rows if r["suffix"] is not None]
    plain_bases = {int(r["base_number"]) for r in plain}
    actual_min, actual_max, starts_at_1, missing, c1_ok = _check_plain_range(
        plain_bases, exp_max
    )
    orphans = [
        str(r["number"])
        for r in [*sub, *suf]
        if int(r["base_number"]) not in plain_bases
    ]
    order_ok, mono_ok = _order_and_mono(rows)
    return {
        "ref_key": ref_key,
        "total": len(rows),
        "plain": len(plain),
        "sub": len(sub),
        "suffix": len(suf),
        "actual_min": actual_min,
        "actual_max": actual_max,
        "starts_at_1": starts_at_1,
        "expected_max": exp_max,
        "missing": missing,
        "check1_ok": c1_ok,
        "orphans": orphans,
        "check2_ok": not orphans,
        "order_ok": order_ok,
        "mono_ok": mono_ok,
        "check3_ok": order_ok and mono_ok,
        "check4_ok": len(plain) + len(sub) + len(suf) == len(rows),
        "numbers": [str(r["number"]) for r in rows],
    }


# @feature F1.1  check_article_numbering - runs native read-only numbering checks per text
# @tests   tools/tests/test_corpus_stats.py
# @demo    python tools/run.py corpus-stats
def check_article_numbering(
    conn: sqlite3.Connection,
    expected_max: dict[str, int] | None = None,
) -> list[dict[str, Any]]:
    """Run four native article numbering checks for each legal_text with articles.

    Inputs: conn (read-only SQLite connection), optional expected_max per ref_key.
    Outputs: List of check result dictionaries ordered by ref_key.
    Example: check_article_numbering(conn, {"loi-90-11": 158})
    """
    targets = expected_max or {}
    texts = conn.execute(
        "SELECT DISTINCT lt.id, lt.ref_key FROM legal_text lt "
        "JOIN article a ON a.legal_text_id = lt.id ORDER BY lt.ref_key ASC"
    ).fetchall()
    results: list[dict[str, Any]] = []
    for lt in texts:
        rows = conn.execute(
            "SELECT number, base_number, sub_number, suffix, order_idx "
            "FROM article WHERE legal_text_id = ? ORDER BY order_idx ASC",
            (int(lt["id"]),),
        ).fetchall()
        rk = str(lt["ref_key"])
        results.append(_analyze_text_numbering(rk, rows, targets.get(rk)))
    return results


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

    Inputs: raw_dir, ingested_langs SHA-256 map. Outputs: sorted list of PDF metadata dicts.
    Example: scan_raw_pdfs(Path("missing_raw_dir"), {})
    """
    if not raw_dir.is_dir():
        return []
    import pymupdf

    return [
        _inspect_one_pdf(p, ingested_langs, pymupdf)
        for p in sorted(raw_dir.glob("*.pdf"), key=lambda path: path.name)
    ]


def _read_jo_inventory_csv(repo_root: Path | None = None) -> tuple[str, str]:
    """Read JO inventory CSV from disk if present, else via git show on inventory branch."""
    root = repo_root or REPO_ROOT
    disk_path = root / _JO_REL_PATH
    if disk_path.is_file():
        return disk_path.read_text(
            encoding="utf-8-sig"
        ), f"disk: {_JO_REL_PATH.as_posix()}"
    raw = subprocess.check_output(["git", "show", _JO_CSV_REV], cwd=root)
    return raw.decode("utf-8-sig"), f"git: {_JO_CSV_REV}"


# @feature F1.1  summarize_jo_inventory - parses JO CSV header, label, mention, and page counts
# @tests   tools/tests/test_corpus_stats.py
# @demo    python tools/run.py corpus-stats
def summarize_jo_inventory(csv_text: str) -> dict[str, Any]:
    """Extract header, total rows, label counts, mentionne_90_11 and page_90_11 stats.

    Inputs: csv_text (decoded UTF-8 CSV content).
    Outputs: dict with header, total, labels, mentions, non_empty_page_90_11.
    Example: summarize_jo_inventory("a,label,mentionne_90_11,page_90_11\\n1,np,non,\\n")
    """
    reader = csv.DictReader(io.StringIO(csv_text))
    labels: Counter[str] = Counter()
    mentions: Counter[str] = Counter()
    total, non_empty_pages = 0, 0
    for row in reader:
        labels[(row.get("label") or "").strip() or "<empty>"] += 1
        mentions[(row.get("mentionne_90_11") or "").strip() or "<empty>"] += 1
        if (row.get("page_90_11") or "").strip():
            non_empty_pages += 1
        total += 1
    return {
        "header": list(reader.fieldnames or []),
        "total": total,
        "labels": sorted(labels.items(), key=lambda kv: (-kv[1], kv[0])),
        "mentions": sorted(mentions.items(), key=lambda kv: (-kv[1], kv[0])),
        "non_empty_page_90_11": non_empty_pages,
    }


def _render_legal_text_section(rows: list[dict[str, Any]]) -> list[str]:
    """Render Markdown table for per-legal_text counts."""
    lines = [
        "## (a) Legal Texts in Database",
        "",
        "| ref_key | kind | number | language | snapshot_not_before | articles | versions |",
        "| --- | --- | --- | --- | --- | ---: | ---: |",
    ]
    for r in rows:
        num, snap, lang = (
            r["number"] or "-",
            r["snapshot_not_before"] or "-",
            r["language"] or "-",
        )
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


def _render_text_numbering_block(item: dict[str, Any]) -> list[str]:
    """Render the four native numbering check lines for one legal_text."""
    exp = (
        f", expected={item['expected_max']}" if item["expected_max"] is not None else ""
    )
    starts = "yes" if item["starts_at_1"] else "no"
    note = ", extract" if not item["starts_at_1"] and item["actual_min"] > 0 else ""
    s1 = "PASS" if item["check1_ok"] else "FAIL"
    s2 = "PASS" if item["check2_ok"] else "FAIL"
    s3 = "PASS" if item["check3_ok"] else "FAIL"
    s4 = "PASS" if item["check4_ok"] else "FAIL"
    c1_range = f"range {item['actual_min']}..{item['actual_max']}"
    c1_meta = f"starts at 1: {starts}{note}{exp}; missing={item['missing']}"
    lines = [
        f"### `{item['ref_key']}`",
        "",
        f"- Check 1 (plain articles contiguous min..max): **{s1}** ({c1_range}, {c1_meta})",
        f"- Check 2 (sub/suffix bases exist as plain): **{s2}** (sub+suffix={item['sub'] + item['suffix']}; orphans={item['orphans']})",
        f"- Check 3 (order_idx 1..N & monotonic base): **{s3}** (order_1_to_N={item['order_ok']}; monotonic_base={item['mono_ok']})",
        f"- Check 4 (count identity): **{s4}** (plain={item['plain']} + sub={item['sub']} + suffix={item['suffix']} = {item['plain'] + item['sub'] + item['suffix']} vs total={item['total']})",
    ]
    if item["ref_key"] == "constitution-1996-extract":
        lines.append(f"- Article numbers: {', '.join(item['numbers'])}")
    lines.append("")
    return lines


def _render_numbering_section(checks: list[dict[str, Any]]) -> list[str]:
    """Render native numbering checks for all texts with articles."""
    lines = [
        "",
        "## (c) Article Numbering Check (Native Read-Only DB)",
        "",
        "Note: `python tools/run.py validate-law` requires a `--json` file (`articles` / `structure.articles`), not a SQLite DB; checks below query the DB read-only.",
        "",
    ]
    for item in checks:
        lines.extend(_render_text_numbering_block(item))
    return lines


def _render_raw_section(entries: list[dict[str, Any]]) -> list[str]:
    """Render Markdown table for data/raw PDF inventory."""
    lines = [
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


def _render_jo_section(summary: dict[str, Any], csv_source: str) -> list[str]:
    """Render JO inventory source, header, label counts, mentionne_90_11 and page_90_11."""
    lines = [
        "",
        "## (e) JO Text Inventory Labels",
        "",
        f"Source: `{csv_source}`",
        "",
        f"Header: `{','.join(summary['header'])}`",
        "",
        f"Total rows: {summary['total']} | Non-empty `page_90_11` rows: {summary['non_empty_page_90_11']}",
        "",
        "| label | count |",
        "| --- | ---: |",
    ]
    lines.extend(f"| {lbl} | {cnt} |" for lbl, cnt in summary["labels"])
    lines.extend(["", "| mentionne_90_11 | count |", "| --- | ---: |"])
    lines.extend(f"| {val} | {cnt} |" for val, cnt in summary["mentions"])
    return lines


def _load_db_stats(
    db_path: Path, expected_max: dict[str, int] | None
) -> tuple[
    list[dict[str, Any]], list[dict[str, Any]], dict[str, str], list[dict[str, Any]]
]:
    """Read legal_text stats, source stats, sha256 map, and numbering checks read-only."""
    conn = _connect_ro(db_path)
    try:
        return (
            fetch_legal_text_stats(conn),
            fetch_source_stats(conn),
            _fetch_ingested_langs(conn),
            check_article_numbering(conn, expected_max),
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
    expected_max: dict[str, int] | None = None,
    jo_csv_text: str | None = None,
    jo_csv_source: str | None = None,
) -> str:
    """Build deterministic Markdown corpus statistics from DB, raw PDFs, and JO labels.

    Inputs: db_path, raw_dir, optional expected_max map and jo_csv overrides.
    Outputs: Markdown document string ending with LF newline.
    Example: build_corpus_stats_markdown(Path("db.sqlite"), Path("data/raw"))
    """
    text_rows, source_rows, ingested_langs, num_checks = _load_db_stats(
        db_path, expected_max
    )
    raw_entries = scan_raw_pdfs(raw_dir, ingested_langs)
    if jo_csv_text is not None:
        csv_text, csv_source = jo_csv_text, jo_csv_source or "override"
    else:
        csv_text, csv_source = _read_jo_inventory_csv()
    summary = summarize_jo_inventory(csv_text)
    parts = [
        "# Corpus Statistics",
        "",
        "Generated deterministically by `python tools/run.py corpus-stats` (read-only DB).",
        "",
        *_render_legal_text_section(text_rows),
        *_render_source_section(source_rows),
        *_render_numbering_section(num_checks),
        *_render_raw_section(raw_entries),
        *_render_jo_section(summary, csv_source),
    ]
    return "\n".join(parts) + "\n"


def _parse_expected_max(items: list[str]) -> dict[str, int]:
    """Parse repeatable REF=N options into a ref_key -> int mapping."""
    parsed: dict[str, int] = {}
    for raw in items:
        if "=" not in raw:
            raise ValueError(f"Expected REF=N for --expected-max, got {raw!r}")
        ref_key, val_str = raw.split("=", 1)
        ref_key = ref_key.strip()
        val = int(val_str.strip())
        if not ref_key or val < 1:
            raise ValueError(f"Invalid --expected-max entry: {raw!r}")
        parsed[ref_key] = val
    return parsed


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Parse CLI arguments for corpus_stats."""
    parser = argparse.ArgumentParser(prog="python tools/corpus_stats.py")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--expected-max", action="append", default=[], metavar="REF=N")
    return parser.parse_args(argv)


# @feature F1.1  main - CLI entry point generating corpus statistics per source
# @tests   tools/tests/test_corpus_stats.py
# @demo    python tools/run.py corpus-stats
def main(argv: list[str] | None = None) -> int:
    """Generate corpus statistics Markdown file from DB, data/raw, and JO inventory.

    Inputs: optional argv list. Outputs: exit code 0 on success, 2 on error.
    Example: main(["--expected-max", "loi-90-11=158"])
    """
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ns = _parse_args(argv)
    try:
        exp_map = _parse_expected_max(ns.expected_max)
        md = build_corpus_stats_markdown(ns.db, ns.raw_dir, expected_max=exp_map)
    except (FileNotFoundError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    ns.out.parent.mkdir(parents=True, exist_ok=True)
    ns.out.write_text(md, encoding="utf-8", newline="\n")
    print(f"Wrote {ns.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
