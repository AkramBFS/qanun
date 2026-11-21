"""Unit tests for tools/corpus_stats.py using a tiny synthetic DB and fake PDFs."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pymupdf
import pytest
from app.common.db import connect
from app.common.migrate import db_init
from app.common.repository import (
    get_or_create_source,
    insert_article,
    insert_article_version,
    insert_legal_text,
    insert_source_document,
)

from tools import corpus_stats


def _make_pdf(path: Path, text: str) -> str:
    """Create a 1-page synthetic PDF and return its SHA-256 hex digest."""
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    page = doc.new_page()
    if text:
        page.insert_text((72, 72), text)
    doc.save(path)
    doc.close()
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _add_sample_articles(conn: object, law_id: int, count: int) -> None:
    """Insert `count` synthetic articles and versions under one legal_text."""
    for idx in range(1, count + 1):
        art_id = insert_article(
            conn,  # type: ignore[arg-type]
            legal_text_id=law_id,
            unit_id=None,
            number=str(idx),
            base_number=idx,
            sub_number=None,
            suffix=None,
            order_idx=idx,
        )
        insert_article_version(
            conn,  # type: ignore[arg-type]
            article_id=art_id,
            content=f"Fake article {idx}",
            paragraphs=[f"Fake article {idx}"],
        )


def _populate_db(conn: object, pdf_path: Path, sha_text: str) -> None:
    """Populate synthetic source, document (10 pages), 2 legal texts, and 5 articles."""
    src_id = get_or_create_source(conn, name="Fake Source")  # type: ignore[arg-type]
    doc_id = insert_source_document(
        conn,  # type: ignore[arg-type]
        source_id=src_id,
        kind="consolidated_text",
        title="Fake Doc",
        language="fr",
        url=None,
        local_path=str(pdf_path),
        sha256=sha_text,
        extraction_method="text_layer",
        page_count=10,
    )
    t1 = insert_legal_text(
        conn,  # type: ignore[arg-type]
        ref_key="fake-const",
        kind="constitution",
        norm_rank=1,
        source_document_id=doc_id,
    )
    t2 = insert_legal_text(
        conn,  # type: ignore[arg-type]
        ref_key="fake-law",
        kind="loi",
        number="99-01",
        norm_rank=2,
        source_document_id=doc_id,
        snapshot_not_before="2000-01-01",
    )
    _add_sample_articles(conn, t1, 2)
    _add_sample_articles(conn, t2, 3)


def _seed_corpus(tmp_path: Path) -> tuple[Path, Path]:
    """Create a tiny synthetic DB and raw PDF directory in tmp_path."""
    raw_dir = tmp_path / "raw"
    sha_text = _make_pdf(raw_dir / "Ftest.pdf", "Synthetic French legal text " * 4)
    _make_pdf(raw_dir / "Ascan.pdf", "")
    db_path = tmp_path / "tiny.sqlite"
    db_init(db_path)
    conn = connect(db_path)
    try:
        _populate_db(conn, raw_dir / "Ftest.pdf", sha_text)
        conn.commit()
    finally:
        conn.close()
    return db_path, raw_dir


def test_build_corpus_stats_markdown_and_no_page_double_count(tmp_path: Path) -> None:
    """Verify read-only queries, PDF scan/text detection, JO summary and determinism."""
    db_path, raw_dir = _seed_corpus(tmp_path)
    csv_sample = (
        "fichier,label\nA1.pdf,non_pertinent\nA2.pdf,pertinent\nA3.pdf,non_pertinent\n"
    )
    md1 = corpus_stats.build_corpus_stats_markdown(
        db_path, raw_dir, validate_help="usage: validation.py", jo_csv_text=csv_sample
    )
    md2 = corpus_stats.build_corpus_stats_markdown(
        db_path, raw_dir, validate_help="usage: validation.py", jo_csv_text=csv_sample
    )
    assert md1 == md2
    assert "| fake-const | constitution | - | fr | - | 2 | 2 |" in md1
    assert "| fake-law | loi | 99-01 | fr | 2000-01-01 | 3 | 3 |" in md1
    assert "| Fake Source | 1 | 10 | 5 |" in md1
    assert "| Ascan.pdf | Arabic | 1 | 0.0 | scan |" in md1
    assert (
        "| Ftest.pdf | French | 1 |" in md1 and "| text |" in md1 and "| yes |" in md1
    )
    assert "| non_pertinent | 2 |" in md1 and "| pertinent | 1 |" in md1


def test_corpus_stats_cli_writes_file_and_rejects_missing_db(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify CLI writes Markdown on success and returns exit code 2 when DB is missing."""
    missing = tmp_path / "missing.sqlite"
    assert corpus_stats.main(["--db", str(missing)]) == 2
    assert "Database not found" in capsys.readouterr().err

    db_path, raw_dir = _seed_corpus(tmp_path)
    out_md = tmp_path / "out" / "corpus_stats.md"
    monkeypatch.setattr(corpus_stats, "_run_validate_law_help", lambda: "usage: fake")
    monkeypatch.setattr(
        corpus_stats, "_read_jo_inventory_csv", lambda: "fichier,label\nx,p\n"
    )
    rc = corpus_stats.main(
        ["--db", str(db_path), "--raw-dir", str(raw_dir), "--out", str(out_md)]
    )
    assert rc == 0
    assert out_md.is_file()
    assert "| Fake Source | 1 | 10 | 5 |" in out_md.read_text(encoding="utf-8")
