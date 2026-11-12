"""Tests for corpus document database loader (Feature F2.1)."""

import json
import sqlite3
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.common.db import connect
from app.common.migrate import db_init
from app.common.models import ArticleDraft
from app.common.repository import ALLOWED_TABLES, count_rows, resolve_article_ref
from app.f2_structure.loader import (
    AlreadyLoaded,
    LoadError,
    ManifestMismatch,
    load_document,
)
from app.f2_structure.manifest import (
    AmendingText,
    DocumentMeta,
    Manifest,
    SourceMeta,
    TextMeta,
)
from app.f2_structure.models import (
    DocumentSegmentation,
    Heading,
    SegmentationResult,
)


def _build_fake_doc() -> DocumentSegmentation:
    """Build a fake DocumentSegmentation with front (2 articles) and main (5 articles)."""
    # Front unit: 2 articles, 1 heading
    front_headings = [
        Heading(level=1, label="CONSTITUTION DISPOSITIONS", page=1, title_line_count=1)
    ]
    front_articles = [
        ArticleDraft(
            number="53",
            base_number=53,
            unit="front",
            content="Droit syndical garanti.",
            paragraphs=["Droit syndical garanti."],
            heading_path=["CONSTITUTION DISPOSITIONS"],
            page_start=1,
            page_end=1,
        ),
        ArticleDraft(
            number="54",
            base_number=54,
            unit="front",
            content="Droit de grève garanti.",
            paragraphs=["Droit de grève garanti."],
            heading_path=[],  # Empty heading_path -> unit_id NULL
            page_start=1,
            page_end=1,
        ),
    ]
    front_unit = SegmentationResult(
        articles=front_articles,
        headings=front_headings,
        preamble="Preamble front",
        n_pages=1,
        unit="front",
    )

    # Main unit: TITRE I > CHAPITRE I, TITRE II > CHAPITRE I
    # (identical label under different parent)
    main_headings = [
        Heading(level=1, label="TITRE I", page=2, title_line_count=1),
        Heading(level=2, label="CHAPITRE I", page=2, title_line_count=1),
        Heading(level=1, label="TITRE II", page=3, title_line_count=1),
        Heading(level=2, label="CHAPITRE I", page=3, title_line_count=1),
    ]
    main_articles = [
        ArticleDraft(
            number="1",
            base_number=1,
            unit="main",
            content="Article 1 content.",
            paragraphs=["Article 1 content."],
            heading_path=["TITRE I", "CHAPITRE I"],
            page_start=2,
            page_end=2,
        ),
        ArticleDraft(
            number="2",
            base_number=2,
            unit="main",
            content="Article 2 content.",
            paragraphs=["Article 2 content."],
            heading_path=["TITRE I", "CHAPITRE I"],
            page_start=2,
            page_end=2,
        ),
        ArticleDraft(
            number="2 bis",
            base_number=2,
            suffix="bis",
            unit="main",
            content="Article 2 bis content.",
            paragraphs=["Article 2 bis content."],
            heading_path=["TITRE I", "CHAPITRE I"],
            page_start=2,
            page_end=2,
        ),
        ArticleDraft(
            number="3",
            base_number=3,
            unit="main",
            content="Article 3 content in Titre II Chapitre I.",
            paragraphs=["Article 3 content in Titre II Chapitre I."],
            heading_path=["TITRE II", "CHAPITRE I"],
            page_start=3,
            page_end=3,
        ),
        ArticleDraft(
            number="3-1",
            base_number=3,
            sub_number=1,
            unit="main",
            content="Article 3-1 content.",
            paragraphs=["Article 3-1 content."],
            heading_path=["TITRE II", "CHAPITRE I"],
            page_start=3,
            page_end=3,
        ),
    ]
    main_preamble = (
        "Loi n° 90-01 du 1990 modifiée par:\n"
        "- la loi n° 91-02 du 15 janvier 1991 relative aux congés\n"
    )
    main_unit = SegmentationResult(
        articles=main_articles,
        headings=main_headings,
        preamble=main_preamble,
        n_pages=2,
        unit="main",
    )
    return DocumentSegmentation(front=front_unit, main=main_unit)


def _build_fake_manifest() -> Manifest:
    """Build a matching valid Manifest for the fake document."""
    return Manifest(
        manifest_version=1,
        source=SourceMeta(name="FAKE_SOURCE"),
        document=DocumentMeta(
            kind="consolidated_text",
            language="fr",
            extraction_method="text_layer",
            title="Fake Test Law",
        ),
        texts={
            "front": TextMeta(
                ref_key="const-extract",
                kind="constitution",
                norm_rank=1,
                title="Constitutional dispositions",
            ),
            "main": TextMeta(
                ref_key="loi-90-01",
                kind="loi",
                number="90-01",
                date_signed="1990-01-01",
                title="Loi Fake",
                norm_rank=2,
                is_consolidated=True,
            ),
        },
        amended_by=[
            AmendingText(
                ref_key="loi-91-02",
                kind="loi",
                number="91-02",
                date_signed="1991-01-15",
                norm_rank=2,
                evidence="la loi n° 91-02 du 15 janvier 1991",
            )
        ],
    )


def test_loader_record_counts_and_unit_mapping(tmp_path: Path) -> None:
    """Verify table row counts and hierarchical unit mapping after loading."""
    db_file = tmp_path / "loader_test.sqlite"
    db_init(db_file)
    conn = connect(db_file)
    doc = _build_fake_doc()
    manifest = _build_fake_manifest()

    try:
        report = load_document(conn, doc, manifest, pdf_sha256="fake_sha_1", pdf_path="test.pdf")
        # legal_text = front (1) + main (1) + stubs (1) = 3
        assert count_rows(conn, "legal_text") == 3
        # article = 2 (front) + 5 (main) = 7
        assert count_rows(conn, "article") == 7
        assert count_rows(conn, "article_version") == 7
        # structural_unit = 1 (front) + 4 (main) = 5
        assert count_rows(conn, "structural_unit") == 5
        # relations = 1 (amended_by stub)
        assert count_rows(conn, "text_relation") == 1
        assert report.stubs_created == ["loi-91-02"]

        # Unit mapping check: article 3 must be under TITRE II > CHAPITRE I
        row = conn.execute(
            "SELECT su.label, su.parent_id FROM article a "
            "JOIN structural_unit su ON a.unit_id = su.id "
            "WHERE a.number = '3';"
        ).fetchone()
        assert row["label"] == "CHAPITRE I"
        parent_row = conn.execute(
            "SELECT label FROM structural_unit WHERE id = ?;", (row["parent_id"],)
        ).fetchone()
        assert parent_row["label"] == "TITRE II"

        # Article 54 had empty heading_path -> unit_id is NULL
        a54 = conn.execute("SELECT unit_id FROM article WHERE number = '54';").fetchone()
        assert a54["unit_id"] is None
    finally:
        conn.close()


def test_loader_refs_and_paragraphs_roundtrip(tmp_path: Path) -> None:
    """Verify resolve_article_ref works for sub-number/suffix and paragraphs_json roundtrips."""
    db_file = tmp_path / "refs_test.sqlite"
    db_init(db_file)
    conn = connect(db_file)
    doc = _build_fake_doc()
    manifest = _build_fake_manifest()

    try:
        load_document(conn, doc, manifest, pdf_sha256="fake_sha_2", pdf_path="test.pdf")
        # resolve_article_ref
        id_3_1 = resolve_article_ref(conn, "loi-90-01#3-1")
        assert id_3_1 is not None
        id_2_bis = resolve_article_ref(conn, "loi-90-01#2 bis")
        assert id_2_bis is not None

        # paragraphs_json roundtrip
        v_row = conn.execute(
            "SELECT paragraphs_json FROM article_version WHERE article_id = ?;", (id_3_1,)
        ).fetchone()
        paragraphs = json.loads(v_row["paragraphs_json"])
        assert paragraphs == ["Article 3-1 content."]
    finally:
        conn.close()


def test_loader_fts_search(tmp_path: Path) -> None:
    """Verify FTS finds words in article body and in structural unit headings."""
    db_file = tmp_path / "fts_test.sqlite"
    db_init(db_file)
    conn = connect(db_file)
    doc = _build_fake_doc()
    manifest = _build_fake_manifest()

    try:
        load_document(conn, doc, manifest, pdf_sha256="fake_sha_3", pdf_path="test.pdf")
        # Word in body: "syndical"
        m1 = conn.execute(
            "SELECT rowid FROM fts_article WHERE fts_article MATCH 'syndical';"
        ).fetchall()
        assert len(m1) == 1

        # Word in heading: "CONSTITUTION"
        m2 = conn.execute(
            "SELECT rowid FROM fts_article WHERE fts_article MATCH 'constitution';"
        ).fetchall()
        assert len(m2) >= 1
    finally:
        conn.close()


def test_loader_idempotency_and_replace(tmp_path: Path) -> None:
    """Verify second load raises AlreadyLoaded, and replace=True replaces cleanly."""
    db_file = tmp_path / "idempotent.sqlite"
    db_init(db_file)
    conn = connect(db_file)
    doc = _build_fake_doc()
    manifest = _build_fake_manifest()

    try:
        load_document(conn, doc, manifest, pdf_sha256="sha_idem", pdf_path="test.pdf")

        with pytest.raises(AlreadyLoaded):
            load_document(conn, doc, manifest, pdf_sha256="sha_idem", pdf_path="test.pdf")

        # Reload with replace=True
        load_document(conn, doc, manifest, pdf_sha256="sha_idem", pdf_path="test.pdf", replace=True)
        assert count_rows(conn, "legal_text") == 3
        assert count_rows(conn, "article") == 7
        assert count_rows(conn, "text_relation") == 1
    finally:
        conn.close()


def test_manifest_mismatch_raises(tmp_path: Path) -> None:
    """Verify amending text number not in preamble raises ManifestMismatch."""
    db_file = tmp_path / "mismatch.sqlite"
    db_init(db_file)
    conn = connect(db_file)
    doc = _build_fake_doc()
    manifest = _build_fake_manifest()
    # Add amending text absent from preamble
    manifest.amended_by.append(
        AmendingText(
            ref_key="missing-amd",
            kind="loi",
            number="99-99",
            date_signed="1999-01-01",
            norm_rank=2,
            evidence="absent",
        )
    )

    try:
        with pytest.raises(ManifestMismatch) as exc:
            load_document(conn, doc, manifest, pdf_sha256="sha_mis", pdf_path="test.pdf")
        assert "99-99" in str(exc.value)
    finally:
        conn.close()


def test_loader_duplicate_label_under_same_parent(tmp_path: Path) -> None:
    """Verify duplicate heading label under the same parent raises LoadError."""
    db_file = tmp_path / "dup_label.sqlite"
    db_init(db_file)
    conn = connect(db_file)
    doc = _build_fake_doc()
    manifest = _build_fake_manifest()
    # Introduce duplicate CHAPITRE I under TITRE I
    doc.main.headings.insert(2, Heading(level=2, label="CHAPITRE I", page=2, title_line_count=1))

    try:
        with pytest.raises(LoadError) as exc:
            load_document(conn, doc, manifest, pdf_sha256="sha_dup", pdf_path="test.pdf")
        assert "multiple structural units" in str(exc.value).lower()
    finally:
        conn.close()


def test_loader_transaction_atomicity_on_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify forced failure inside transaction rolls back all tables."""
    db_file = tmp_path / "atomic.sqlite"
    db_init(db_file)
    conn = connect(db_file)
    doc = _build_fake_doc()
    manifest = _build_fake_manifest()

    # Pre-check: manifest with norm_rank 9 rejected by validator before any insert
    with pytest.raises(ValidationError):
        TextMeta(ref_key="loi-90-01", kind="loi", norm_rank=9)

    assert count_rows(conn, "source_document") == 0

    call_count = 0
    from app.common import repository

    orig_insert_article = repository.insert_article

    def failing_insert_article(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        if call_count == 2:
            raise RuntimeError("Forced explosion inside transaction")
        return orig_insert_article(*args, **kwargs)

    monkeypatch.setattr("app.f2_structure.loader.insert_article", failing_insert_article)

    try:
        with pytest.raises(RuntimeError):
            load_document(conn, doc, manifest, pdf_sha256="sha_atom", pdf_path="test.pdf")

        # Verify ALL tables empty
        assert count_rows(conn, "source_document") == 0
        assert count_rows(conn, "legal_text") == 0
        assert count_rows(conn, "structural_unit") == 0
        assert count_rows(conn, "article") == 0
        assert count_rows(conn, "article_version") == 0
        assert count_rows(conn, "text_relation") == 0
    finally:
        conn.close()


def test_loader_determinism(tmp_path: Path) -> None:
    """Verify loading identical input into two fresh DBs yields identical content_hash lists."""
    db1 = tmp_path / "db1.sqlite"
    db2 = tmp_path / "db2.sqlite"
    db_init(db1)
    db_init(db2)

    doc = _build_fake_doc()
    manifest = _build_fake_manifest()

    c1 = connect(db1)
    c2 = connect(db2)
    try:
        load_document(c1, doc, manifest, pdf_sha256="sha_det", pdf_path="test.pdf")
        load_document(c2, doc, manifest, pdf_sha256="sha_det", pdf_path="test.pdf")

        hashes1 = [
            r["content_hash"]
            for r in c1.execute("SELECT content_hash FROM article_version ORDER BY id;").fetchall()
        ]
        hashes2 = [
            r["content_hash"]
            for r in c2.execute("SELECT content_hash FROM article_version ORDER BY id;").fetchall()
        ]
        assert hashes1 == hashes2
    finally:
        c1.close()
        c2.close()


def _all_counts(conn: sqlite3.Connection) -> dict[str, int]:
    """Return row counts of every allowlisted schema table."""
    return {tbl: count_rows(conn, tbl) for tbl in sorted(ALLOWED_TABLES)}


def test_report_inserted_counts_fresh_load(tmp_path: Path) -> None:
    """A fresh load reports source 1, legal_text = front + main + stub, article = drafts."""
    db_file = tmp_path / "inserted_fresh.sqlite"
    db_init(db_file)
    conn = connect(db_file)
    try:
        doc = _build_fake_doc()
        report = load_document(
            conn, doc, _build_fake_manifest(), pdf_sha256="sha_ins_1", pdf_path="t.pdf"
        )
        n_drafts = len(doc.front.articles) + len(doc.main.articles)
        assert report.inserted["source"] == 1
        assert report.inserted["source_document"] == 1
        assert report.inserted["legal_text"] == 1 + 1 + 1
        assert report.inserted["article"] == n_drafts
        assert report.inserted["article_version"] == n_drafts
        assert report.inserted["text_relation"] == 1
    finally:
        conn.close()


def test_report_inserted_counts_replace_load(tmp_path: Path) -> None:
    """A replace-load reuses the source row (0) and re-inserts the same articles."""
    db_file = tmp_path / "inserted_replace.sqlite"
    db_init(db_file)
    conn = connect(db_file)
    try:
        doc = _build_fake_doc()
        manifest = _build_fake_manifest()
        first = load_document(conn, doc, manifest, pdf_sha256="sha_ins_2", pdf_path="t.pdf")
        counts_first = _all_counts(conn)
        second = load_document(
            conn, doc, manifest, pdf_sha256="sha_ins_2", pdf_path="t.pdf", replace=True
        )
        assert second.inserted["source"] == 0
        assert second.inserted["article"] == first.inserted["article"]
        assert second.inserted["fts_article"] == first.inserted["fts_article"]
        # (d) a replace-load ends with identical row counts per table
        assert _all_counts(conn) == counts_first
    finally:
        conn.close()
