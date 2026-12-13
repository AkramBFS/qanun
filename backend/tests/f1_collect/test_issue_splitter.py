"""Tests for JORADP gazette issue splitting and date extraction (Feature F1.4)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.f1_collect.issue_splitter import (
    LegalEnactment,
    main,
    parse_enactment_dates,
    split_gazette,
)
from app.f1_collect.pdf_text import PageText


def test_parse_enactment_dates_french_and_arabic() -> None:
    """Parse Gregorian dates from French and Arabic enactment headers."""
    assert parse_enactment_dates("Loi n° 90-11 du 21 avril 1990", lang="fra") == {
        "gregorian": "1990-04-21",
        "hijri": None,
    }
    assert parse_enactment_dates("Décret du 1er janvier 2024", lang="fra") == {
        "gregorian": "2024-01-01",
        "hijri": None,
    }
    assert parse_enactment_dates(
        "Décret exécutif n° 21-204 du 8 Chaoual 1442 correspondant au 20 mai 2021", lang="fra"
    ) == {
        "gregorian": "2021-05-20",
        "hijri": None,
    }
    ar = "قانون رقم 90-11 مؤرخ في 26 رمضان عام 1410 الموافق 21 ابريل سنة 1990"
    assert parse_enactment_dates(ar, lang="ara") == {
        "gregorian": "1990-04-21",
        "hijri": None,
    }
    ar_hamza = "مرسوم مؤرخ في أول نوفمبر سنة 2026"
    assert parse_enactment_dates(ar_hamza, lang="ara") == {
        "gregorian": "2026-11-01",
        "hijri": None,
    }
    # Invalid month or empty input should return None safely
    assert parse_enactment_dates("", lang="fra")["gregorian"] is None
    assert parse_enactment_dates("du 15 mois_inconnu 1990", lang="fra")["gregorian"] is None


def test_split_gazette_french_multiple_enactments_and_signing_stop() -> None:
    """Split French gazette pages into distinct enactments respecting signing lines."""
    pages = [
        PageText(
            number=1,
            text=(
                "Loi n° 90-11 du 21 avril 1990 relative aux relations de travail\n"
                "Article 1er. — Contenu de la loi.\n"
                "Note sur la loi n° 90-11 dans le texte.\n"
                "Fait à Alger, le 21 avril 1990.\n"
                "Chadli BENDJEDID.\n"
                "Texte parasite après signature à ignorer.\n"
            ),
        ),
        PageText(
            number=2,
            text=(
                "Décret exécutif n° 9O-l2 du 15 mai 1990 portant application\n"
                "Article 1er. — Décret.\n"
                "Fait à Alger, le 15 mai 1990.\n"
            ),
        ),
    ]
    enactments = split_gazette(pages, lang="fra")
    assert len(enactments) == 2
    assert isinstance(enactments[0], LegalEnactment)
    assert enactments[0].doc_id == "01_90-11"
    assert enactments[0].type_code == "law"
    assert enactments[0].number == "90-11"
    assert enactments[0].date_signed == "1990-04-21"
    assert enactments[0].start_page == 1
    assert enactments[0].end_page == 1
    assert "Texte parasite" not in enactments[0].raw_text

    assert enactments[1].type_code == "executive_decree"
    assert enactments[1].number == "90-12"
    assert enactments[1].date_signed == "1990-05-15"
    assert enactments[1].start_page == 2


def test_split_gazette_arabic_and_body_lowercase_guard() -> None:
    """Split Arabic gazette headings with spaces/digits and avoid lowercase French body splits."""
    ar_pages = [
        PageText(
            number=1,
            text=(
                "قانون رقم ٩٠ - ١١ مؤرخ في ٢١ ابريل سنة ١٩٩٠ يتعلق بعلاقات العمل\n"
                "المادة الأولى : نص.\n"
                "حرر بالجزائر في 21 ابريل 1990\n"
                "قرار وزاري مشترك رقم 26-01 مؤرخ في 4 أكتوبر سنة 2026\n"
                "المادة 1 : قرار.\n"
            ),
        )
    ]
    ar_res = split_gazette(ar_pages, lang="ara")
    assert len(ar_res) == 2
    assert ar_res[0].type_code == "law"
    assert ar_res[0].number == "90-11"
    assert ar_res[0].date_signed == "1990-04-21"
    assert ar_res[1].type_code == "joint_ministerial_order"
    assert ar_res[1].number == "26-01"
    assert ar_res[1].date_signed == "2026-10-04"

    # Lowercase wrapped French body line starting with 'loi relative' must not trigger a split
    body_pages = [
        PageText(
            number=1,
            text=(
                "Loi n° 90-11 du 21 avril 1990 relative aux relations de travail\n"
                "Article 1er. — En application de la\n"
                "loi relative à l'emploi.\n"
            ),
        )
    ]
    fr_res = split_gazette(body_pages, lang="fra")
    assert len(fr_res) == 1
    assert "loi relative à l'emploi." in fr_res[0].raw_text


def test_split_gazette_edge_cases_and_malformed_inputs() -> None:
    """Handle empty pages, whitespace-only pages, and fallback unnamed enactment."""
    assert split_gazette([]) == []
    empty_pages = [PageText(number=1, text="   \n\n  ")]
    fallback = split_gazette(empty_pages, lang="fra")
    assert len(fallback) == 1
    assert fallback[0].type_code == "unknown"
    assert fallback[0].raw_text == ""

    no_headers = [PageText(number=3, text="Texte sans titre officiel.\nDeuxième ligne.")]
    res = split_gazette(no_headers, lang="fra")
    assert len(res) == 1
    assert res[0].doc_id == "01_document"
    assert res[0].start_page == 3
    assert res[0].end_page == 3


def test_issue_splitter_cli_success_and_failures(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify CLI writes JSON outputs and returns non-zero on missing/empty directories."""
    missing_dir = tmp_path / "missing"
    assert main(["--input-dir", str(missing_dir)]) == 1
    assert "does not exist" in capsys.readouterr().out

    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()
    assert main(["--input-dir", str(empty_dir)]) == 1
    assert "No text files found" in capsys.readouterr().out

    in_dir = tmp_path / "pages"
    in_dir.mkdir()
    (in_dir / "p001.txt").write_text(
        "Ordonnance n° 97-03 du 11 janvier 1997 fixant la durée légale du travail\nArt. 1er.\n",
        encoding="utf-8",
    )
    out_dir = tmp_path / "out"
    rc = main(["--input-dir", str(in_dir), "--out-dir", str(out_dir), "--lang", "fra"])
    assert rc == 0
    written = list(out_dir.glob("*.json"))
    assert len(written) == 1
    payload = json.loads(written[0].read_text(encoding="utf-8"))
    assert payload["type_code"] == "ordinance"
    assert payload["number"] == "97-03"
    assert payload["date_signed"] == "1997-01-11"
