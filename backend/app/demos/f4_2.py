"""Interactive demo for F4.2 dense embeddings and retrieval using FAKE data."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path

from app.common.db import connect
from app.common.migrate import db_init
from app.common.repository import (
    fetch_version_views,
    get_or_create_source,
    insert_article,
    insert_article_version,
    insert_legal_text,
    insert_source_document,
    insert_structural_unit,
)
from app.f4_retrieval.common import format_result_line
from app.f4_retrieval.dense import (
    DenseRetriever,
    EmbeddingsMissing,
    HashingEmbedder,
    dump_embeddings_npz,
    embed_corpus,
    embedding_text,
    import_embeddings_report,
)


def _seed_articles(conn: sqlite3.Connection, law_fr: int, law_ar: int) -> list[int]:
    """Insert synthetic FAKE French, temporal, and Arabic articles."""
    u_fr = insert_structural_unit(
        conn, legal_text_id=law_fr, parent_id=None, level=1, label="Chapitre Demo", order_idx=1
    )
    u_ar = insert_structural_unit(
        conn, legal_text_id=law_ar, parent_id=None, level=1, label="باب تجريبي", order_idx=1
    )
    a1 = insert_article(
        conn,
        legal_text_id=law_fr,
        unit_id=u_fr,
        number="1",
        base_number=1,
        sub_number=None,
        suffix=None,
        order_idx=1,
    )
    v1 = insert_article_version(
        conn,
        article_id=a1,
        content="Le zorbax matinal observe le bassin calme.",
        paragraphs=["Le zorbax matinal observe le bassin calme."],
    )
    a2 = insert_article(
        conn,
        legal_text_id=law_fr,
        unit_id=u_fr,
        number="2",
        base_number=2,
        sub_number=None,
        suffix=None,
        order_idx=2,
    )
    v2_old = insert_article_version(
        conn,
        article_id=a2,
        content="Le beryl ancien repose sous les lanternes.",
        paragraphs=["Le beryl ancien repose sous les lanternes."],
        valid_from="1990-01-01",
        valid_to="1991-12-31",
        version_kind="original",
    )
    v2_new = insert_article_version(
        conn,
        article_id=a2,
        content="Le beryl nouveau brille sur la colline.",
        paragraphs=["Le beryl nouveau brille sur la colline."],
        valid_from="1992-01-01",
        version_kind="amendment",
    )
    a_ar = insert_article(
        conn,
        legal_text_id=law_ar,
        unit_id=u_ar,
        number="1",
        base_number=1,
        sub_number=None,
        suffix=None,
        order_idx=1,
    )
    v_ar = insert_article_version(
        conn,
        article_id=a_ar,
        content="تشرق شمس جميلة فوق قمر هادئ.",
        paragraphs=["تشرق شمس جميلة فوق قمر هادئ."],
    )
    return [v1, v2_old, v2_new, v_ar]


def _build_demo_db(db_path: Path) -> list[int]:
    """Create a temporary FAKE bilingual SQLite corpus for the F4.2 demo."""
    db_init(db_path)
    conn = connect(db_path)
    try:
        src = get_or_create_source(conn, name="fake-demo")
        doc_fr = insert_source_document(
            conn,
            source_id=src,
            kind="consolidated_text",
            title="Fake FR",
            language="fr",
            url="https://example.invalid/fr.pdf",
            local_path="data/fixtures/fr.pdf",
            sha256="a" * 64,
            extraction_method="text_layer",
            page_count=1,
        )
        doc_ar = insert_source_document(
            conn,
            source_id=src,
            kind="consolidated_text",
            title="Fake AR",
            language="ar",
            url="https://example.invalid/ar.pdf",
            local_path="data/fixtures/ar.pdf",
            sha256="b" * 64,
            extraction_method="text_layer",
            page_count=1,
        )
        law_fr = insert_legal_text(
            conn,
            ref_key="fake-demo",
            kind="loi",
            norm_rank=2,
            source_document_id=doc_fr,
            is_consolidated=True,
            snapshot_not_before="1997-01-11",
        )
        law_ar = insert_legal_text(
            conn,
            ref_key="fake-demo-ar",
            kind="loi",
            norm_rank=2,
            source_document_id=doc_ar,
            is_consolidated=True,
            snapshot_not_before="1997-01-11",
        )
        vids = _seed_articles(conn, law_fr, law_ar)
        conn.commit()
        return vids
    finally:
        conn.close()


def main(argv: list[str] | None = None) -> int:
    """Run offline F4.2 demo showing embedding, NPZ export/import, and dense search."""
    _ = argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    embedder = HashingEmbedder(64)
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp = Path(tmp_dir)
        src_db = tmp / "src_f4_2.sqlite"
        fresh_db = tmp / "fresh_f4_2.sqlite"
        npz_path = tmp / "fake_vecs.npz"
        vids = _build_demo_db(src_db)
        _build_demo_db(fresh_db)

        conn = connect(src_db)
        try:
            sample = fetch_version_views(conn, [vids[0]])[0]
        finally:
            conn.close()
        print("1. Embedding text recipe v1:")
        print(f"   {embedding_text(sample)!r}")

        missing_ret = DenseRetriever(fresh_db, embedder, tmp / "missing.npz")
        try:
            missing_ret.search("zorbax")
        except EmbeddingsMissing as exc:
            print(f"2. EmbeddingsMissing caught cleanly: {exc}")

        written = embed_corpus(src_db, embedder, batch_size=2)
        dumped = dump_embeddings_npz(src_db, npz_path, model_name=embedder.name, max_length=512)
        rep = import_embeddings_report(fresh_db, npz_path, model_name=embedder.name)
        print(
            f"3. Embedded={written}, dumped={dumped} to npz, "
            f"imported={rep.written}/{rep.total_rows} (unmatched={rep.unmatched_rows})"
        )

        retriever = DenseRetriever(fresh_db, embedder, npz_path)
        print("4. Dense search FR ('zorbax bassin', as_of=2025-01-01):")
        for hit in retriever.search("zorbax bassin", as_of="2025-01-01", k=2, languages=("fr",)):
            print(f"   {format_result_line(hit)}")

        print("5. Dense search AR ('شمس قمر', as_of=2025-01-01):")
        for hit in retriever.search("شمس قمر", as_of="2025-01-01", k=2, languages=("ar",)):
            print(f"   {format_result_line(hit)}")

        print("6. Dense temporal check ('beryl', 1991-12-31 vs 1992-01-01):")
        h_old = retriever.search("beryl ancien", as_of="1991-12-31", k=1)[0]
        h_new = retriever.search("beryl nouveau", as_of="1992-01-01", k=1)[0]
        print(f"   1991-12-31 -> v{h_old.version_id} ({h_old.snippet})")
        print(f"   1992-01-01 -> v{h_new.version_id} ({h_new.snippet})")
    print("F4.2 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
