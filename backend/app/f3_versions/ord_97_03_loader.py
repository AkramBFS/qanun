"""Idempotent loader for Ordonnance n° 97-03 and pre-1997 Loi 90-11 Arts. 22-26 (Feature F3.2)."""

import argparse
import json
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.common.db import begin_immediate, connect
from app.common.repository import (
    delete_article_embedding_for_version,
    fetch_article_versions,
    find_legal_text_id,
    find_source_document_by_sha,
    get_or_create_source,
    insert_article,
    insert_article_version,
    insert_legal_text,
    insert_source_document,
    rebuild_fts,
    reject_text_level_stub_relations,
    replace_article_version_source,
    resolve_article_ref,
    update_legal_text_from_source,
    update_legal_text_notes,
    upsert_validated_article_relation,
)
from app.f3_versions.version_manager import VersionManager


# @feature F3.2  LoadOrd9703Report - summary of loading ordonnance-97-03 and abrogations
# @tests   backend/tests/f3_versions/test_ord_97_03_loader.py
# @demo    make demo F=F3.2
@dataclass(frozen=True)
class LoadOrd9703Report:
    """Summary counts returned by load_ordonnance_97_03.

    Inputs: created/updated counts, relation ids, invalidated embeddings, FTS total.
    Outputs: immutable LoadOrd9703Report dataclass.
    Example: LoadOrd9703Report(10, 5, 5, 1, 5, 2, 188)
    """

    ord_articles_inserted: int
    loi_versions_dated: int
    relations_validated: int
    stub_relations_rejected: int
    applied_relations: int
    invalidated_embeddings: int
    fts_rows: int


def _ensure_source_document(conn: Any, doc: dict[str, Any]) -> int:
    """Return existing source_document id by sha256 or insert a new JORADP record."""
    existing = find_source_document_by_sha(conn, str(doc["sha256"]))
    if existing is not None:
        return existing
    source_id = get_or_create_source(conn, name="JORADP")
    return insert_source_document(
        conn,
        source_id=source_id,
        kind="jo_issue",
        title=f"JORADP French edition n°{doc['jo_number']}/{doc['jo_year']}",
        language=str(doc.get("language", "fr")),
        url=doc.get("url"),
        local_path=doc.get("local_path"),
        sha256=str(doc["sha256"]),
        extraction_method="ocr",
        page_count=doc.get("page_count"),
        jo_year=int(doc["jo_year"]),
        jo_number=str(doc["jo_number"]),
    )


def _hydrate_ord_text(conn: Any, manifest: dict[str, Any], source_doc_id: int) -> int:
    """Insert or hydrate the ordonnance-97-03 legal_text row and return its id."""
    lt = manifest["legal_text"]
    ref_key = str(lt["ref_key"])
    text_id = find_legal_text_id(conn, ref_key)
    if text_id is None:
        return insert_legal_text(
            conn,
            ref_key=ref_key,
            kind=str(lt["kind"]),
            number=str(lt["number"]),
            date_signed=str(lt["date_signed"]),
            title=str(lt["title"]),
            norm_rank=int(lt["norm_rank"]),
            source_document_id=source_doc_id,
            is_consolidated=False,
            is_stub=False,
            preamble=str(lt["preamble"]),
            closing=str(lt["closing"]),
            notes=str(lt["notes"]),
            page_start=int(lt["page_start"]),
            page_end=int(lt["page_end"]),
        )
    update_legal_text_from_source(
        conn,
        text_id=text_id,
        source_document_id=source_doc_id,
        date_signed=str(lt["date_signed"]),
        title=str(lt["title"]),
        preamble=str(lt["preamble"]),
        closing=str(lt["closing"]),
        notes=str(lt["notes"]),
        page_start=int(lt["page_start"]),
        page_end=int(lt["page_end"]),
    )
    return text_id


def _load_ord_articles(conn: Any, ord_text_id: int, manifest: dict[str, Any]) -> int:
    """Insert missing ordonnance-97-03 articles and original versions."""
    effective_date = str(manifest["legal_text"]["effective_date"])
    inserted = 0
    for art in manifest["articles"]:
        num = str(art["number"])
        ref = f"{manifest['legal_text']['ref_key']}#{num}"
        if resolve_article_ref(conn, ref) is not None:
            continue
        art_id = insert_article(
            conn,
            legal_text_id=ord_text_id,
            unit_id=None,
            number=num,
            base_number=int(art["base_number"]),
            sub_number=None,
            suffix=None,
            order_idx=int(art["order_idx"]),
        )
        paras = [str(p) for p in art["paragraphs"]]
        insert_article_version(
            conn,
            article_id=art_id,
            content="\n".join(paras),
            paragraphs=paras,
            valid_from=effective_date,
            valid_to=None,
            version_kind="original",
            introduced_by_text_id=ord_text_id,
            page_start=int(art["page_start"]),
            page_end=int(art["page_end"]),
        )
        inserted += 1
    return inserted


def _date_original_loi_articles(
    conn: Any, loi_id: int, manifest: dict[str, Any]
) -> tuple[int, int]:
    """Hydrate original 1990-04-25 wording on loi-90-11 Arts. 22-26 and clear stale embeddings."""
    orig = manifest["original_loi_90_11_versions"]
    valid_from = str(orig["valid_from"])
    dated, invalidated = 0, 0
    for art in orig["articles"]:
        art_id = resolve_article_ref(conn, f"loi-90-11#{art['number']}")
        if art_id is None:
            continue
        versions = fetch_article_versions(conn, art_id)
        if not versions:
            continue
        v_first = versions[0]
        if v_first["valid_from"] == valid_from and v_first["version_kind"] == "original":
            continue
        paras = [str(p) for p in art["paragraphs"]]
        changed = replace_article_version_source(
            conn,
            version_id=int(v_first["id"]),
            introduced_by_text_id=loi_id,
            version_kind="original",
            valid_from=valid_from,
            content="\n".join(paras),
            paragraphs=paras,
            page_start=int(art["page_start"]),
            page_end=int(art["page_end"]),
        )
        dated += 1
        if changed:
            invalidated += delete_article_embedding_for_version(conn, int(v_first["id"]))
    return dated, invalidated


def _record_relations(
    conn: Any, ord_id: int, loi_id: int, manifest: dict[str, Any]
) -> tuple[int, list[int]]:
    """Reject stub text-level relation and upsert the 5 validated article abrogations."""
    abr = manifest["abrogates"]
    rejected = reject_text_level_stub_relations(
        conn,
        from_text_id=ord_id,
        to_text_id=loi_id,
        validated_by=str(abr["validated_by"]),
        validated_at=str(abr["validated_at"]),
    )
    rel_ids: list[int] = []
    for num in abr["target_article_numbers"]:
        art_id = resolve_article_ref(conn, f"{abr['target_ref_key']}#{num}")
        if art_id is None:
            raise ValueError(f"missing target article {abr['target_ref_key']}#{num}")
        rel_ids.append(
            upsert_validated_article_relation(
                conn,
                from_text_id=ord_id,
                to_text_id=loi_id,
                to_article_id=art_id,
                relation_type="abrogates",
                effective_date=str(abr["effective_date"]),
                evidence_snippet=str(abr["evidence_snippet"]),
                validated_by=str(abr["validated_by"]),
                validated_at=str(abr["validated_at"]),
            )
        )
    return rejected, rel_ids


# @feature F3.2  load_ordonnance_97_03 - loads ordonnance-97-03 and applies Art. 8 abrogations
# @tests   backend/tests/f3_versions/test_ord_97_03_loader.py
# @demo    make demo F=F3.2
def load_ordonnance_97_03(db_path: Path, manifest_path: Path) -> LoadOrd9703Report:
    """Load verified Ordonnance n° 97-03, date Loi 90-11 Arts. 22-26 (1990), and abrogate them.

    Inputs: SQLite database path and verified JSON manifest path.
    Outputs: LoadOrd9703Report summary; idempotent across repeated runs.
    Example:
        load_ordonnance_97_03(Path('db.sqlite'), Path('ordonnance-97-03.verified.json'))
    """
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    with closing(connect(db_path)) as conn:
        begin_immediate(conn)
        try:
            src_doc_id = _ensure_source_document(conn, manifest["source_document"])
            ord_id = _hydrate_ord_text(conn, manifest, src_doc_id)
            loi_id = find_legal_text_id(conn, "loi-90-11")
            if loi_id is None:
                raise ValueError("loi-90-11 not found in database")
            ord_inserted = _load_ord_articles(conn, ord_id, manifest)
            loi_dated, invalidated = _date_original_loi_articles(conn, loi_id, manifest)
            rejected, rel_ids = _record_relations(conn, ord_id, loi_id, manifest)
            update_legal_text_notes(
                conn,
                "loi-90-11",
                "Consolidated WIPO Lex snapshot (through 1997-01-11), except Arts. 22-26 "
                "which kept 1990 wording and were NOT updated for Ordonnance n° 97-03. "
                "Arts. 22-26 original wording loaded from F1990017.pdf p. 4 (JO 1990-04-25) "
                "and abrogated on 1997-03-12 by ordonnance-97-03 Art. 8.",
            )
            fts_rows = rebuild_fts(conn)
            conn.commit()
        except Exception:
            conn.rollback()
            raise

    vm = VersionManager(db_path)
    applied = sum(1 for rid in rel_ids if vm.apply_relation(rid))
    with closing(connect(db_path)) as conn:
        fts_rows = rebuild_fts(conn)
        conn.commit()

    return LoadOrd9703Report(
        ord_articles_inserted=ord_inserted,
        loi_versions_dated=loi_dated,
        relations_validated=len(rel_ids),
        stub_relations_rejected=rejected,
        applied_relations=applied,
        invalidated_embeddings=invalidated,
        fts_rows=fts_rows,
    )


# @feature F3.2  main - CLI entry point for loading verified Ordonnance 97-03
# @tests   backend/tests/f3_versions/test_ord_97_03_loader.py
# @demo    make demo F=F3.2
def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint to load verified Ordonnance n° 97-03 into SQLite.

    Inputs: optional CLI argument list (--db, --manifest). Outputs: exit code 0.
    Example: main(["--db", "data/db/jurideazor.sqlite"])
    """
    parser = argparse.ArgumentParser(description="Load verified Ordonnance n° 97-03")
    parser.add_argument("--db", type=Path, default=Path("data/db/jurideazor.sqlite"))
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("data/manifests/ordonnance-97-03.verified.json"),
    )
    args = parser.parse_args(argv)
    rep = load_ordonnance_97_03(args.db, args.manifest)
    print(rep)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
