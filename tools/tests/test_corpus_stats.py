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


def _add_article(
    conn: object,
    law_id: int,
    *,
    num: str,
    base: int,
    sub: int | None = None,
    suffix: str | None = None,
    order_idx: int,
) -> None:
    """Insert one synthetic article and version row."""
    art_id = insert_article(
        conn,  # type: ignore[arg-type]
        legal_text_id=law_id,
        unit_id=None,
        number=num,
        base_number=base,
        sub_number=sub,
        suffix=suffix,
        order_idx=order_idx,
    )
    insert_article_version(
        conn,  # type: ignore[arg-type]
        article_id=art_id,
        content=f"Fake article {num}",
        paragraphs=[f"Fake article {num}"],
    )


def _populate_db(conn: object, pdf_path: Path, sha_text: str) -> None:
    """Populate synthetic source, 10-page document, 2 texts, and 5 articles."""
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
        ref_key="constitution-1996-extract",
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
    _add_article(conn, t1, num="54", base=54, order_idx=1)
    _add_article(conn, t1, num="55", base=55, order_idx=2)
    for idx in range(1, 4):
        _add_article(conn, t2, num=str(idx), base=idx, order_idx=idx)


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


def test_build_corpus_stats_markdown_and_jo_counts(tmp_path: Path) -> None:
    """Verify read-only queries, numbering PASS/FAIL, PDF scan/text, and JO counts."""
    db_path, raw_dir = _seed_corpus(tmp_path)
    csv_sample = (
        "fichier,label,mentionne_90_11,page_90_11\n"
        "A1.pdf,non_pertinent,non,\n"
        "A2.pdf,pertinent,oui,4\n"
        "A3.pdf,non_pertinent,non,\n"
    )
    md1 = corpus_stats.build_corpus_stats_markdown(
        db_path, raw_dir, expected_max={"fake-law": 3}, jo_csv_text=csv_sample
    )
    md2 = corpus_stats.build_corpus_stats_markdown(
        db_path, raw_dir, expected_max={"fake-law": 3}, jo_csv_text=csv_sample
    )
    assert md1 == md2
    assert "| Fake Source | 1 | 10 | 5 |" in md1
    assert "| fake-law | loi | 99-01 | fr | 2000-01-01 | 3 | 3 |" in md1
    assert "Article numbers: 54, 55" in md1
    assert (
        "Check 1 (plain articles contiguous min..max): **PASS** "
        "(range 54..55, starts at 1: no, extract; missing=[])" in md1
    )
    assert (
        "Check 1 (plain articles contiguous min..max): **PASS** "
        "(range 1..3, starts at 1: yes, expected=3; missing=[])" in md1
    )
    assert "| non_pertinent | 2 |" in md1 and "| oui | 1 |" in md1
    assert "Non-empty `page_90_11` rows: 1" in md1


def test_numbering_extract_and_full_law_behaviours(tmp_path: Path) -> None:
    """Verify (a) extract 54..59 passes, (b) 54,55,57 fails, (c) full law unchanged."""
    db_path = tmp_path / "extracts.sqlite"
    db_init(db_path)
    conn = connect(db_path)
    try:
        t_ok = insert_legal_text(
            conn, ref_key="ext-ok", kind="constitution", norm_rank=1
        )
        for idx, num in enumerate(range(54, 60), start=1):
            _add_article(conn, t_ok, num=str(num), base=num, order_idx=idx)
        t_gap = insert_legal_text(
            conn, ref_key="ext-gap", kind="constitution", norm_rank=1
        )
        for idx, num in enumerate((54, 55, 57), start=1):
            _add_article(conn, t_gap, num=str(num), base=num, order_idx=idx)
        t_full = insert_legal_text(conn, ref_key="full-law", kind="loi", norm_rank=2)
        for idx in range(1, 5):
            _add_article(conn, t_full, num=str(idx), base=idx, order_idx=idx)
        conn.commit()
        res = {
            r["ref_key"]: r
            for r in corpus_stats.check_article_numbering(conn, {"full-law": 4})
        }
        assert res["ext-ok"]["check1_ok"] is True
        assert res["ext-ok"]["starts_at_1"] is False
        assert res["ext-ok"]["actual_min"] == 54 and res["ext-ok"]["actual_max"] == 59
        assert res["ext-gap"]["check1_ok"] is False and res["ext-gap"]["missing"] == [
            56
        ]
        assert (
            res["full-law"]["check1_ok"] is True
            and res["full-law"]["starts_at_1"] is True
        )
    finally:
        conn.close()


def test_numbering_reports_base_gap_and_expected_max_mismatch(tmp_path: Path) -> None:
    """Verify missing plain base numbers and expected_max mismatches fail Check 1."""
    db_path = tmp_path / "gap.sqlite"
    db_init(db_path)
    conn = connect(db_path)
    try:
        law_id = insert_legal_text(conn, ref_key="gap-law", kind="loi", norm_rank=2)
        _add_article(conn, law_id, num="1", base=1, order_idx=1)
        _add_article(conn, law_id, num="3", base=3, order_idx=2)
        conn.commit()
        res_plain = corpus_stats.check_article_numbering(conn)
        assert res_plain[0]["check1_ok"] is False
        assert res_plain[0]["missing"] == [2]
        res_exp = corpus_stats.check_article_numbering(conn, {"gap-law": 5})
        assert res_exp[0]["missing"] == [2, 4, 5]
    finally:
        conn.close()


def test_numbering_fails_sub_article_without_plain_base(tmp_path: Path) -> None:
    """Verify a sub-numbered article whose base_number has no plain row fails Check 2."""
    db_path = tmp_path / "orphan.sqlite"
    db_init(db_path)
    conn = connect(db_path)
    try:
        law_id = insert_legal_text(conn, ref_key="orphan-law", kind="loi", norm_rank=2)
        _add_article(conn, law_id, num="1", base=1, order_idx=1)
        _add_article(conn, law_id, num="2-1", base=2, sub=1, order_idx=2)
        conn.commit()
        res = corpus_stats.check_article_numbering(conn)
        assert res[0]["check2_ok"] is False
        assert res[0]["orphans"] == ["2-1"]
    finally:
        conn.close()


def test_corpus_stats_cli_and_disk_csv_loader(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify disk-first CSV resolution, CLI output, and exit code 2 on bad args."""
    assert corpus_stats.main(["--db", str(tmp_path / "missing.sqlite")]) == 2
    assert "Database not found" in capsys.readouterr().err
    assert corpus_stats.main(["--expected-max", "badarg"]) == 2
    capsys.readouterr()

    db_path, raw_dir = _seed_corpus(tmp_path)
    csv_file = tmp_path / "data" / "labels" / "jo_text_inventory.csv"
    csv_file.parent.mkdir(parents=True, exist_ok=True)
    csv_file.write_text(
        "label,mentionne_90_11,page_90_11\npertinent,oui,2\n", encoding="utf-8"
    )
    text, src = corpus_stats._read_jo_inventory_csv(tmp_path)
    assert src == "disk: data/labels/jo_text_inventory.csv"
    assert corpus_stats.summarize_jo_inventory(text)["non_empty_page_90_11"] == 1

    out_md = tmp_path / "out" / "corpus_stats.md"
    orig_read = corpus_stats._read_jo_inventory_csv
    monkeypatch.setattr(
        corpus_stats, "_read_jo_inventory_csv", lambda: orig_read(tmp_path)
    )
    rc = corpus_stats.main(
        [
            "--db",
            str(db_path),
            "--raw-dir",
            str(raw_dir),
            "--out",
            str(out_md),
            "--expected-max",
            "fake-law=3",
        ]
    )
    assert rc == 0
    assert "| Fake Source | 1 | 10 | 5 |" in out_md.read_text(encoding="utf-8")
