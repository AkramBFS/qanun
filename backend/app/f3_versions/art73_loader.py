"""Load the dated versions of loi 90-11 Arts. 73, 73-1 and 73-4 (Feature F3.2).

The corpus stores one undated consolidated snapshot for each of these articles. This loader
replaces it with the wordings printed in the Journal officiel, each with its start and end date:
the 1990 original, loi 91-29 and ordonnance 96-21. The wordings come from a manifest that a
human checked against the PDF pages; the loader refuses an unconfirmed manifest.
"""

import argparse
import datetime
import json
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.common.db import begin_immediate, connect
from app.common.repository import (
    content_hash,
    delete_article_embedding_for_version,
    fetch_article_versions,
    find_legal_text_id,
    find_source_document_by_sha,
    get_or_create_source,
    insert_article_version,
    insert_source_document,
    link_text_to_source,
    rebuild_fts,
    replace_article_version_source,
    resolve_article_ref,
    upsert_validated_article_relation,
)


# @feature F3.2  Art73LoadReport - summary of loading the dated versions of Arts. 73, 73-1, 73-4
# @tests   backend/tests/f3_versions/test_art73_loader.py
# @demo    make demo F=F3.2
@dataclass(frozen=True)
class Art73LoadReport:
    """Counts returned by load_article_73_versions.

    Owner: Anas. Feature F3.2.

    Inputs: versions written, relations recorded, embeddings invalidated.
    Outputs: immutable report. Example: Art73LoadReport(5, 4, 3)
    """

    versions_written: int
    relations_recorded: int
    invalidated_embeddings: int


def _day_before(date: str) -> str:
    """Return the previous day. Example: _day_before("1991-12-25") -> "1991-12-24"."""
    return (datetime.date.fromisoformat(date) - datetime.timedelta(days=1)).isoformat()


def _planned_versions(article: dict[str, Any]) -> list[dict[str, Any]]:
    """Add content and valid_to to the manifest versions of one article.

    A version ends the day before the next one starts; the last one is still in force.
    Inputs: manifest article entry. Outputs: list of version dicts, oldest first.
    Example: two versions from 1990 and 1991 -> the first ends on 1991-12-24
    """
    versions = sorted(article["versions"], key=lambda version: version["valid_from"])
    planned = []
    for index, version in enumerate(versions):
        is_last = index == len(versions) - 1
        end = None if is_last else _day_before(versions[index + 1]["valid_from"])
        content = "\n".join(version["paragraphs"])
        planned.append({**version, "content": content, "valid_to": end})
    return planned


def _already_loaded(rows: list[dict[str, Any]], planned: list[dict[str, Any]]) -> bool:
    """Tell whether the stored versions are exactly the planned ones.

    Inputs: stored version rows, planned versions. Outputs: bool.
    Example: second run of the loader -> True
    """
    if len(rows) != len(planned):
        return False
    stored = sorted((row["valid_from"] or "", row["valid_to"], row["content_hash"]) for row in rows)
    wanted = sorted((v["valid_from"], v["valid_to"], content_hash(v["content"])) for v in planned)
    return stored == wanted


def _ensure_source_document(conn: Any, doc: dict[str, Any]) -> int:
    """Return the source_document id of a JO issue, inserting it when missing.

    Inputs: connection, manifest source entry. Outputs: source_document id.
    Example: _ensure_source_document(conn, manifest["sources"]["F1991068"]) -> 4
    """
    existing = find_source_document_by_sha(conn, str(doc["sha256"]))
    if existing is not None:
        return existing
    return insert_source_document(
        conn,
        source_id=get_or_create_source(conn, name="JORADP"),
        kind="jo_issue",
        title=f"JORADP French edition n°{doc['jo_number']}/{doc['jo_year']}",
        language="fr",
        url=doc["url"],
        local_path=doc["local_path"],
        sha256=str(doc["sha256"]),
        extraction_method="ocr",
        page_count=int(doc["page_count"]),
        jo_year=int(doc["jo_year"]),
        jo_number=str(doc["jo_number"]),
    )


def _text_ids(conn: Any, manifest: dict[str, Any]) -> dict[str, int]:
    """Return the ids of loi 90-11 and the amending texts, linking these to their JO issue.

    Inputs: connection, manifest. Outputs: {ref_key: legal_text id}.
    Example: _text_ids(conn, manifest)["loi-91-29"] -> 3
    """
    ids: dict[str, int] = {}
    for ref_key in [manifest["target_ref_key"], *manifest["amending_texts"]]:
        text_id = find_legal_text_id(conn, ref_key)
        if text_id is None:
            raise ValueError(f"{ref_key} not found in database")
        ids[ref_key] = text_id
    for ref_key, text in manifest["amending_texts"].items():
        source_id = _ensure_source_document(conn, manifest["sources"][text["source"]])
        link_text_to_source(
            conn,
            text_id=ids[ref_key],
            source_document_id=source_id,
            page_start=int(text["pdf_page_start"]),
            page_end=int(text["pdf_page_end"]),
        )
    return ids


def _write_versions(
    conn: Any, article_id: int, planned: list[dict[str, Any]], text_ids: dict[str, int]
) -> tuple[int, int]:
    """Replace the undated snapshot with the newest wording and insert the older ones.

    Inputs: connection, article id, planned versions, text ids.
    Outputs: (versions written, embeddings invalidated).
    Example: Art. 73 -> (2, 1): snapshot replaced by the 1991 wording, 1990 wording inserted
    """
    rows = fetch_article_versions(conn, article_id)
    if _already_loaded(rows, planned):
        return 0, 0
    if len(rows) != 1 or rows[0]["version_kind"] != "consolidated_snapshot":
        raise ValueError(f"article id {article_id}: expected one consolidated snapshot")
    if rows[0]["valid_from"] is not None:
        raise ValueError(f"article id {article_id}: the snapshot is already dated")
    *older, newest = planned
    changed = replace_article_version_source(
        conn,
        version_id=int(rows[0]["id"]),
        introduced_by_text_id=text_ids[newest["introduced_by"]],
        version_kind=newest["version_kind"],
        valid_from=newest["valid_from"],
        content=newest["content"],
        paragraphs=newest["paragraphs"],
        page_start=int(newest["pdf_page"]),
        page_end=int(newest["pdf_page"]),
    )
    invalidated = delete_article_embedding_for_version(conn, int(rows[0]["id"])) if changed else 0
    for version in older:
        insert_article_version(
            conn,
            article_id=article_id,
            content=version["content"],
            paragraphs=version["paragraphs"],
            valid_from=version["valid_from"],
            valid_to=version["valid_to"],
            version_kind=version["version_kind"],
            introduced_by_text_id=text_ids[version["introduced_by"]],
            page_start=int(version["pdf_page"]),
            page_end=int(version["pdf_page"]),
        )
    return len(planned), invalidated


def _evidence(manifest: dict[str, Any], relation: dict[str, Any]) -> str:
    """Return the amending provision: its opening sentence, then the quoted new wording.

    With the full provision, VersionManager.apply_relation can re-read the relation and
    see that it is already applied.
    Inputs: manifest, relation entry. Outputs: evidence text.
    Example: "Art. 2. — L'article 73 ... modifié comme suit :\\n« Art. 73. — Le licenciement ... »"
    """
    article = next(a for a in manifest["articles"] if a["number"] == relation["article"])
    version = next(v for v in article["versions"] if v["introduced_by"] == relation["from"])
    wording = "\n".join(version["paragraphs"])
    return f"{relation['evidence_snippet']}\n« Art. {relation['article']}. — {wording} »"


def _record_relations(conn: Any, manifest: dict[str, Any], text_ids: dict[str, int]) -> int:
    """Store one validated article-level relation per amending provision.

    Inputs: connection, manifest, text ids. Outputs: number of relations recorded.
    Example: _record_relations(conn, manifest, ids) -> 4
    """
    target = manifest["target_ref_key"]
    validated_at = f"{manifest['confirmed_on']}T00:00:00Z"
    for relation in manifest["relations"]:
        article_id = resolve_article_ref(conn, f"{target}#{relation['article']}")
        if article_id is None:
            raise ValueError(f"missing article {target}#{relation['article']}")
        upsert_validated_article_relation(
            conn,
            from_text_id=text_ids[relation["from"]],
            to_text_id=text_ids[target],
            to_article_id=article_id,
            relation_type=relation["relation_type"],
            effective_date=manifest["amending_texts"][relation["from"]]["effective_date"],
            evidence_snippet=_evidence(manifest, relation),
            validated_by=str(manifest["confirmed_by"]),
            validated_at=validated_at,
        )
    return len(manifest["relations"])


# @feature F3.2  read_confirmed_manifest - reads a manifest only if a human confirmed it
# @tests   backend/tests/f3_versions/test_art73_loader.py
# @demo    make demo F=F3.2
def read_confirmed_manifest(manifest_path: Path) -> dict[str, Any]:
    """Read a JSON manifest and refuse it until a human has checked it against the PDF.

    Owner: Anas. Feature F3.2.

    Inputs: manifest path. Outputs: manifest dict, or ValueError when confirmed_by is empty.
    Example: read_confirmed_manifest(Path("data/manifests/loi-90-11-art73.verified.json"))
    """
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not manifest.get("confirmed_by") or not manifest.get("confirmed_on"):
        raise ValueError(f"{manifest_path.name}: not confirmed by a human against the PDF")
    return manifest


# @feature F3.2  load_article_73_versions - loads the dated JO versions of Arts. 73, 73-1, 73-4
# @tests   backend/tests/f3_versions/test_art73_loader.py
# @demo    make demo F=F3.2
def load_article_73_versions(db_path: Path, manifest_path: Path) -> Art73LoadReport:
    """Write the dated versions of loi 90-11 Arts. 73, 73-1 and 73-4 in one transaction.

    Owner: Anas. Feature F3.2.

    Running it twice changes nothing. Embeddings of changed versions are deleted; run
    `make embed` afterwards to rebuild the missing ones.
    Inputs: SQLite path, confirmed manifest path. Outputs: Art73LoadReport.
    Example: load_article_73_versions(Path("data/db/jurideazor.sqlite"), manifest_path)
    """
    manifest = read_confirmed_manifest(manifest_path)
    written = invalidated = 0
    with closing(connect(db_path)) as conn:
        begin_immediate(conn)
        try:
            text_ids = _text_ids(conn, manifest)
            for article in manifest["articles"]:
                ref = f"{manifest['target_ref_key']}#{article['number']}"
                article_id = resolve_article_ref(conn, ref)
                if article_id is None:
                    raise ValueError(f"missing article {ref}")
                count, dropped = _write_versions(
                    conn, article_id, _planned_versions(article), text_ids
                )
                written, invalidated = written + count, invalidated + dropped
            relations = _record_relations(conn, manifest, text_ids)
            rebuild_fts(conn)
            conn.commit()
        except Exception:
            conn.rollback()
            raise
    return Art73LoadReport(written, relations, invalidated)


# @feature F3.2  versions_table - Markdown table of the dated versions listed in the manifest
# @tests   backend/tests/f3_versions/test_art73_loader.py
# @demo    make demo F=F3.2
def versions_table(manifest: dict[str, Any]) -> str:
    """Build the evidence table: article, version, start, end, JO issue and page.

    Owner: Anas. Feature F3.2.

    Inputs: manifest dict. Outputs: Markdown table text.
    Example: versions_table(manifest).splitlines()[2] -> "| 73 | v1 | 1990-04-25 | ..."
    """
    lines = [
        "| Article | Version | Introduced by | From | To | JO | JO page (PDF page) |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for article in manifest["articles"]:
        for number, version in enumerate(_planned_versions(article), start=1):
            source = manifest["sources"][version["source"]]
            issue = (
                f"n° {source['jo_number']}/{source['jo_year']} ({source['jo_publication_date']})"
            )
            lines.append(
                f"| {article['number']} | v{number} | {version['introduced_by']} "
                f"| {version['valid_from']} | {version['valid_to'] or 'in force'} | {issue} "
                f"| {version['jo_page']} ({version['pdf_page']}) |"
            )
    return "\n".join(lines)


# @feature F3.2  main - CLI entry point for loading the Art. 73 versions
# @tests   backend/tests/f3_versions/test_art73_loader.py
# @demo    make demo F=F3.2
def main(argv: list[str] | None = None) -> int:
    """Load the versions, then print the report and the evidence table.

    Owner: Anas. Feature F3.2.

    Inputs: optional CLI arguments (--db, --manifest). Outputs: exit code 0.
    Example: main(["--db", "data/db/jurideazor.sqlite"])
    """
    parser = argparse.ArgumentParser(description="Load dated versions of Arts. 73, 73-1, 73-4")
    parser.add_argument("--db", type=Path, default=Path("data/db/jurideazor.sqlite"))
    parser.add_argument(
        "--manifest", type=Path, default=Path("data/manifests/loi-90-11-art73.verified.json")
    )
    args = parser.parse_args(argv)
    print(load_article_73_versions(args.db, args.manifest))
    print(versions_table(read_confirmed_manifest(args.manifest)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
