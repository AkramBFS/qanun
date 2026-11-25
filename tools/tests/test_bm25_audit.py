"""Unit tests for tools/bm25_audit.py using a tiny synthetic SQLite FTS5 DB."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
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
from app.f4_retrieval import bm25 as bm25_mod

from tools import bm25_audit


def _insert_sample_article(conn: object, doc_id: int) -> int:
    """Insert one fake law, article, version and rebuild FTS5 index."""
    law_id = insert_legal_text(
        conn,  # type: ignore[arg-type]
        ref_key="fake-law",
        kind="loi",
        norm_rank=2,
        source_document_id=doc_id,
        snapshot_not_before="2000-01-01",
    )
    a1 = insert_article(
        conn,  # type: ignore[arg-type]
        legal_text_id=law_id,
        unit_id=None,
        number="1",
        base_number=1,
        sub_number=None,
        suffix=None,
        order_idx=1,
    )
    v1 = insert_article_version(
        conn,  # type: ignore[arg-type]
        article_id=a1,
        content="Les obligations de sécurité sans retard sont respectées.",
        paragraphs=["Les obligations de sécurité sans retard sont respectées."],
        version_kind="consolidated_snapshot",
    )
    rebuild_fts(conn)  # type: ignore[arg-type]
    return v1


def _write_sample_questions(tests_path: Path, version_id: int) -> None:
    """Write a minimal 2-question JSON test set for unit tests."""
    payload = [
        {
            "id": 1,
            "question": "obligation sans retard ?",
            "level": "direct",
            "expected_version_ids": [version_id],
            "as_of_date": None,
            "should_refuse": False,
        },
        {
            "id": 2,
            "question": "hors champ",
            "level": "direct",
            "expected_version_ids": [],
            "as_of_date": None,
            "should_refuse": True,
        },
    ]
    tests_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _seed_tiny_audit_corpus(tmp_path: Path) -> tuple[Path, Path]:
    """Create a tiny FAKE SQLite DB and 2-question JSON test file in tmp_path."""
    db_path = tmp_path / "audit.sqlite"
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
        v1 = _insert_sample_article(conn, doc_id)
        conn.commit()
    finally:
        conn.close()
    tests_path = tmp_path / "tests.json"
    _write_sample_questions(tests_path, v1)
    return db_path, tests_path


def test_bm25_audit_writes_reports_and_restores_stopwords(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify reports are created for requested variants and stopwords restore intact."""
    db_path, tests_path = _seed_tiny_audit_corpus(tmp_path)
    out_dir = tmp_path / "measures"
    orig_stopwords = bm25_mod.FRENCH_STOPWORDS
    variants = ["bm25_before", "bm25_ablation_nostop", "bm25_prefix5"]
    argv = ["--tests", str(tests_path), "--db", str(db_path), "--out", str(out_dir)]
    rc = bm25_audit.main([*argv, "--variants", *variants])
    assert rc == 0 and bm25_mod.FRENCH_STOPWORDS is orig_stopwords
    out = capsys.readouterr().out
    assert "recall@5" in out
    for label in variants:
        assert (out_dir / f"{label}.json").is_file()
        assert (out_dir / f"{label}.md").is_file()


def test_bm25_audit_never_overwrites_existing_label(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify re-running a label skips without overwriting existing JSON or MD."""
    db_path, tests_path = _seed_tiny_audit_corpus(tmp_path)
    out_dir = tmp_path / "measures"
    argv = ["--tests", str(tests_path), "--db", str(db_path), "--out", str(out_dir)]
    assert bm25_audit.main([*argv, "--variants", "bm25_before"]) == 0
    capsys.readouterr()

    before_json, before_md = out_dir / "bm25_before.json", out_dir / "bm25_before.md"
    saved = json.loads(before_json.read_text(encoding="utf-8"))
    saved["custom_marker"] = "keep_me"
    before_json.write_text(json.dumps(saved), encoding="utf-8")
    before_md.write_text("sentinel\n", encoding="utf-8")

    assert bm25_audit.main([*argv, "--variants", "bm25_before"]) == 0
    assert "Skipping bm25_before" in capsys.readouterr().out
    assert (
        json.loads(before_json.read_text(encoding="utf-8"))["custom_marker"]
        == "keep_me"
    )
    assert before_md.read_text(encoding="utf-8") == "sentinel\n"
