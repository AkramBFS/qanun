"""Tests for tools/amendment_check.py. FAKE strings only, no database and no OCR files."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from app.common.models import AmendmentOperation

from tools.amendment_check import (
    OperationCheck,
    check_text,
    compare_operation,
    extract_amending_text,
    load_consolidated,
    normalize_ocr_quotes,
    to_markdown,
)


def _op(kind: str, number: str, content: str | None) -> AmendmentOperation:
    """Build a FAKE operation on article `number`."""
    return AmendmentOperation(
        kind=kind,
        target_number=number,
        new_content=content,
        effective_date=None,
        evidence="x",
    )


def test_extract_skips_the_cover_index() -> None:
    issue = (
        "SOMMAIRE\nLoi n° 00-99 du 1er janvier 2000 ... 3\n"
        "Lois\nLoi n° 00-99 du 1er janvier 2000 modifiant la loi n° 00-11.\n"
        "Article 1er. — corps.\nFait à Alger, le 1er janvier 2000.\nAutre texte."
    )
    text = extract_amending_text(issue, "00-99")
    assert text.startswith("Loi n° 00-99 du 1er janvier 2000 modifiant")
    assert "corps" in text and "Fait à Alger" not in text and "SOMMAIRE" not in text


def test_extract_reads_ocr_dash_and_colon() -> None:
    issue = "Ordonnance :n° 00—98 du 2 mars 2000 corps"
    assert extract_amending_text(issue, "00-98").endswith("corps")


def test_extract_missing_title_raises() -> None:
    with pytest.raises(ValueError):
        extract_amending_text("rien ici", "00-99")


def test_normalize_pairs_quotes_and_drops_noise() -> None:
    cleaned, dropped = normalize_ocr_quotes('x ” y\n"Art. 5. — z".')
    assert cleaned == "x  y\n«Art. 5. — z»."
    assert dropped == 1


def test_normalize_drops_opener_never_closed() -> None:
    cleaned, dropped = normalize_ocr_quotes('"Art. 5. — a\nb\n"Art. 6. — c".')
    assert cleaned == "Art. 5. — a\nb\n«Art. 6. — c»."
    assert dropped == 1


def test_compare_verdicts() -> None:
    same = "Le texte FAKE de cet article."
    assert compare_operation(_op("modify", "5", same), same) == ("matches", 1.0)
    assert compare_operation(_op("modify", "5", same), None) == ("absent", None)
    assert compare_operation(_op("modify", "5", None), same) == ("no wording", None)
    assert compare_operation(_op("abrogate", "5", None), same) == (
        "not reflected",
        None,
    )
    assert compare_operation(_op("abrogate", "5", None), None) == (
        "abrogation reflected",
        None,
    )
    verdict, ratio = compare_operation(
        _op("modify", "5", "un deux trois"), "quatre cinq six"
    )
    assert verdict == "differs" and ratio == 0.0


def test_check_text_on_fake_amendment() -> None:
    text = (
        "L'article 5 de la loi n° 90-11 du 21 avril 1990 est modifié comme suit :\n"
        '"Art. 5. — Texte FAKE nouveau".'
    )
    rows = check_text("loi-00-99", text, {"5": "Texte FAKE nouveau"})
    assert [(r.kind, r.target, r.verdict) for r in rows] == [("modify", "5", "matches")]


def test_load_consolidated_skips_abrogated(tmp_path: Path) -> None:
    db = tmp_path / "fake.sqlite"
    with sqlite3.connect(db) as conn:
        conn.executescript(
            "CREATE TABLE legal_text (id INTEGER, ref_key TEXT);"
            "CREATE TABLE article (id INTEGER, legal_text_id INTEGER, number TEXT, abrogated_on TEXT);"
            "CREATE TABLE article_version (article_id INTEGER, content TEXT, is_abrogated_marker INTEGER);"
            "INSERT INTO legal_text VALUES (1, 'loi-90-11');"
            "INSERT INTO article VALUES (1, 1, '5', NULL), (2, 1, '6', '2000-01-01');"
            "INSERT INTO article_version VALUES (1, 'cinq', 0), (2, 'six', 0);"
        )
    assert load_consolidated(db) == {"5": "cinq"}


def test_to_markdown_row() -> None:
    row = OperationCheck("loi-00-99", "modify", "5", 1.0, "matches", 0.95)
    table = to_markdown([row])
    assert table.startswith("| text |")
    assert table.endswith("| loi-00-99 | modify | 5 | 1.0 | matches | 0.950 |")
