"""Integration test loading real document into database (Feature F2.1)."""

import hashlib
from pathlib import Path

import pytest

from app.common.db import connect
from app.common.migrate import db_init
from app.common.repository import article_ref, count_rows, resolve_article_ref
from app.f2_structure.article_segmenter import segment_pdf
from app.f2_structure.loader import load_document
from app.f2_structure.manifest import load_manifest

REPO_ROOT = Path(__file__).resolve().parents[3]
PDF_PATH = REPO_ROOT / "data" / "raw" / "loi90-11_1990.pdf"
MANIFEST_PATH = REPO_ROOT / "data" / "manifests" / "loi90-11.manifest.json"

CONDITION = PDF_PATH.is_file() and MANIFEST_PATH.is_file()


@pytest.mark.skipif(not CONDITION, reason="Real PDF and manifest must both exist")
def test_load_real_document(tmp_path: Path) -> None:
    """Verify loading real loi 90-11 PDF matches structural invariants."""
    db_file = tmp_path / "real_doc.sqlite"
    db_init(db_file)
    conn = connect(db_file)

    try:
        manifest = load_manifest(MANIFEST_PATH)
        doc = segment_pdf(PDF_PATH)
        pdf_sha256 = hashlib.sha256(PDF_PATH.read_bytes()).hexdigest()

        report = load_document(conn, doc, manifest, pdf_sha256=pdf_sha256, pdf_path=str(PDF_PATH))
        assert report.source_document_id > 0

        # Invariant 1: article row count == len(front.articles) + len(main.articles)
        expected_articles = (len(doc.front.articles) if doc.front else 0) + len(doc.main.articles)
        assert count_rows(conn, "article") == expected_articles

        # Invariant 2: structural_unit count == len(front.headings) + len(main.headings)
        expected_headings = (len(doc.front.headings) if doc.front else 0) + len(doc.main.headings)
        assert count_rows(conn, "structural_unit") == expected_headings

        # Invariant 3: articles whose unit_id is NULL == articles with empty heading_path
        all_drafts = (doc.front.articles if doc.front else []) + doc.main.articles
        expected_null_units = sum(1 for d in all_drafts if not d.heading_path)
        actual_null_units = conn.execute(
            "SELECT COUNT(*) FROM article WHERE unit_id IS NULL;"
        ).fetchone()[0]
        assert actual_null_units == expected_null_units

        # Invariant 4: foreign_key_check returns no rows
        fk_violations = conn.execute("PRAGMA foreign_key_check;").fetchall()
        assert len(fk_violations) == 0

        # Invariant 5: every resolve_article_ref for every article's own ref returns its id
        articles = conn.execute("SELECT id FROM article;").fetchall()
        for a in articles:
            aid = a["id"]
            ref = article_ref(conn, aid)
            assert ref is not None
            assert resolve_article_ref(conn, ref) == aid

        # Invariant 6: fts rows == version rows
        assert count_rows(conn, "fts_article") == count_rows(conn, "article_version")
    finally:
        conn.close()
