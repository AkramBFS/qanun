"""Unit tests for tools/hybrid_depth_check.py on a temp DB with HashingEmbedder."""

from __future__ import annotations

from pathlib import Path

from app.common.db import connect
from app.common.migrate import db_init
from app.common.repository import (
    get_or_create_source,
    insert_article,
    insert_article_version,
    insert_legal_text,
    insert_source_document,
    rebuild_fts,
)
from app.f4_retrieval.bm25 import Bm25Retriever
from app.f4_retrieval.dense import DenseRetriever, HashingEmbedder, embed_corpus

from tools.hybrid_depth_check import main, run_depth_check


def _seed_temp_db(tmp_path: Path) -> tuple[Path, int]:
    """Create a tiny SQLite DB with two articles and HashingEmbedder vectors."""
    db_path = tmp_path / "depth.sqlite"
    db_init(db_path)
    conn = connect(db_path)
    try:
        src_id = get_or_create_source(conn, name="Fake")
        doc_id = insert_source_document(
            conn,
            source_id=src_id,
            kind="consolidated_text",
            title="Fake",
            language="fr",
            url=None,
            local_path="data/fixtures/fake.pdf",
            sha256="a" * 64,
            extraction_method="text_layer",
            page_count=1,
        )
        law_id = insert_legal_text(
            conn,
            ref_key="fake-law",
            kind="loi",
            norm_rank=2,
            source_document_id=doc_id,
            snapshot_not_before="2000-01-01",
        )
        a1 = insert_article(
            conn,
            legal_text_id=law_id,
            unit_id=None,
            number="1",
            base_number=1,
            sub_number=None,
            suffix=None,
            order_idx=1,
        )
        a2 = insert_article(
            conn,
            legal_text_id=law_id,
            unit_id=None,
            number="2",
            base_number=2,
            sub_number=None,
            suffix=None,
            order_idx=2,
        )
        v1 = insert_article_version(
            conn,
            article_id=a1,
            content="Le repos hebdomadaire est de un jour complet.",
            paragraphs=["Le repos hebdomadaire est de un jour complet."],
            version_kind="consolidated_snapshot",
        )
        insert_article_version(
            conn,
            article_id=a2,
            content="Les dispositions administratives generales.",
            paragraphs=["Les dispositions administratives generales."],
            version_kind="consolidated_snapshot",
        )
        rebuild_fts(conn)
        conn.commit()
    finally:
        conn.close()
    embed_corpus(db_path, HashingEmbedder(64))
    return db_path, v1


def test_run_depth_check_reports_fused_ranks_and_skips_refusals(tmp_path: Path) -> None:
    """run_depth_check computes RRF ranks across depths and excludes refusal questions."""
    db_path, v1 = _seed_temp_db(tmp_path)
    tests = [
        {
            "id": 1,
            "question": "repos hebdomadaire",
            "expected_version_ids": [v1],
            "as_of_date": None,
            "should_refuse": False,
        },
        {
            "id": 2,
            "question": "hors champ",
            "expected_version_ids": [],
            "as_of_date": None,
            "should_refuse": True,
        },
    ]
    bm25 = Bm25Retriever(db_path)
    dense = DenseRetriever(db_path, HashingEmbedder(64), tmp_path / "missing.npz")
    md = run_depth_check(tests, bm25, dense)
    assert (
        "hybrid pulls 3*k candidates from each retriever, so its ranking changes with k"
        in md
    )
    assert f"| Q1 | {v1} | 1 | 1 | 1 | 1 | 1 | 1 | 1 |" in md
    assert "Q2" not in md


def test_main_returns_nonzero_when_tests_missing(tmp_path: Path) -> None:
    """main exits 1 when the requested tests file does not exist."""
    rc = main(
        [
            "--tests",
            str(tmp_path / "missing.json"),
            "--db",
            str(tmp_path / "none.sqlite"),
        ]
    )
    assert rc == 1
