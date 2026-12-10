"""Tests for legal document metadata extraction (Feature F2.3)."""

from __future__ import annotations

from pathlib import Path

from app.f2_structure.manifest import ALLOWED_KINDS
from app.f2_structure.metadata import DocumentMetadata, extract_document_metadata, main, parse_visas


def test_parse_visas_french_and_arabic() -> None:
    """Extract French and Arabic preamble visas while ignoring non-visa lines."""
    fr_lines = [
        "Loi n° 90-11 du 21 avril 1990",
        "Le Président de la République,",
        "Vu la Constitution ;",
        "Considérant les dispositions applicables.",
        "Article 1er. — ...",
    ]
    assert parse_visas(fr_lines, lang="fra") == [
        "Vu la Constitution",
        "Considérant les dispositions applicables",
    ]

    ar_lines = [
        "قانون رقم 90-11",
        "بناء على الدستور؛",
        "وبمقتضى الأمر رقم 75-31.",
        "المادة الأولى : ...",
    ]
    assert parse_visas(ar_lines, lang="ara") == [
        "بناء على الدستور؛",
        "وبمقتضى الأمر رقم 75-31",
    ]


def test_extract_document_metadata_french_and_arabic_kinds() -> None:
    """Extract schema-valid doc_type, number, date, title, authority, and visas."""
    fr = [
        "Ordonnance n° 97-03 du 11 janvier 1997 fixant la durée légale du travail.",
        "Le Président de la République,",
        "Vu la Constitution ;",
        "Vu la loi n° 90-11 ;",
    ]
    meta_fr = extract_document_metadata(fr, lang="fra")
    assert isinstance(meta_fr, DocumentMetadata)
    assert meta_fr.doc_type == "ordonnance"
    assert meta_fr.doc_type in ALLOWED_KINDS
    assert meta_fr.number == "97-03"
    assert meta_fr.date_signed == "1997-01-11"
    assert meta_fr.authority == "Le Président de la République"
    assert len(meta_fr.visas) == 2

    dec = extract_document_metadata(
        ["Décret exécutif n° 26-351 du 3 novembre 2026 portant création"], lang="fra"
    )
    assert dec.doc_type == "decret_executif"
    assert dec.doc_type in ALLOWED_KINDS

    ar = [
        "مرسوم رئاسي رقم ٢٦ - ٣٥٢ مؤرخ في ٤ نوفمبر سنة ٢٠٢٦ يتضمن إنشاء الوكالة",
        "إن رئيس الجمهورية،",
        "بناء على الدستور",
    ]
    meta_ar = extract_document_metadata(ar, lang="ara")
    assert meta_ar.doc_type == "decret_presidentiel"
    assert meta_ar.doc_type in ALLOWED_KINDS
    assert meta_ar.number == "26-352"
    assert meta_ar.date_signed == "2026-11-04"
    assert meta_ar.authority == "رئيس الجمهورية"
    assert len(meta_ar.visas) == 1


def test_metadata_empty_and_cli(tmp_path: Path, capsys) -> None:
    """Handle empty inputs gracefully and exercise metadata CLI."""
    empty_meta = extract_document_metadata([], lang="fra")
    assert empty_meta.doc_type == "other"
    assert empty_meta.number is None
    assert empty_meta.visas == []

    assert main(["--file", str(tmp_path / "missing.txt")]) == 1

    sample = tmp_path / "sample.txt"
    sample.write_text(
        "Loi n° 90-11 du 21 avril 1990 relative aux relations de travail\nVu la Constitution ;\n",
        encoding="utf-8",
    )
    assert main(["--file", str(sample), "--lang", "fra"]) == 0
    out = capsys.readouterr().out
    assert '"doc_type": "loi"' in out
    assert '"number": "90-11"' in out
