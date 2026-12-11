"""Tests for JORADP archive catalog and reference cross-index (Feature F1.1)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.f1_collect.jo_index import (
    GazetteArchiveEntry,
    JoArchive,
    JoRefIndex,
    load_jo_archive,
    load_ref_index,
    lookup_amendments,
    main,
)


def test_jo_archive_lookup_and_validation() -> None:
    """Verify JoArchive lookup, edition URLs, available_years, and invalid edition handling."""
    entries = [
        GazetteArchiveEntry(
            2026, 77, 1, 1, "https://ex/F2026077.pdf", "https://ex/A2026077.pdf", 1
        ),
        GazetteArchiveEntry(1990, 17, 1, 0, "https://ex/F1990017.pdf", "", 1),
    ]
    archive = JoArchive(entries)
    assert len(archive) == 2
    assert archive.available_years() == [1990, 2026]
    assert archive.get_issue(1990, 17) == entries[1]
    assert archive.get_issue(1990, 999) is None
    assert archive.get_url(2026, 77, "ar") == "https://ex/A2026077.pdf"
    assert archive.get_url(2026, 77, "fr") == "https://ex/F2026077.pdf"
    assert archive.get_url(1990, 17, "ar") is None
    assert archive.get_url(1999, 1, "fr") is None
    with pytest.raises(ValueError, match="Unsupported edition"):
        archive.get_url(2026, 77, "en")


def test_jo_ref_index_and_loaders(tmp_path: Path) -> None:
    """Load CSV archive and JSON reference index cleanly, skipping malformed rows."""
    csv_path = tmp_path / "archive.csv"
    csv_path.write_text(
        "year,issue,edition_fr,edition_ar,url_fr,url_ar,year_fully_probed\n"
        "1990,17,1,1,https://ex/f17.pdf,https://ex/a17.pdf,1\n"
        "bad_year,1,1,1,,,0\n",
        encoding="utf-8",
    )
    archive = load_jo_archive(csv_path)
    assert len(archive) == 1
    assert archive.get_url(1990, 17, "fr") == "https://ex/f17.pdf"
    assert len(load_jo_archive(tmp_path / "missing.csv")) == 0

    idx_path = tmp_path / "refs.json"
    idx_path.write_text(
        json.dumps(
            {
                "coverage": {"firstYear": 1990, "lastYear": 2026, "issuesIndexed": 10},
                "refs": {"90-11": [[1991, 68, "m"], ["bad"], [1997, 3, "m"]]},
            }
        ),
        encoding="utf-8",
    )
    idx = load_ref_index(idx_path)
    assert idx.total_references() == 1
    assert idx.coverage()["firstYear"] == 1990
    assert idx.find_mentions("loi-90-11") == [(1991, 68, "m"), (1997, 3, "m")]
    assert idx.find_mentions("99-99") == []
    assert lookup_amendments("90-11", index_path=idx_path) == [(1991, 68, "m"), (1997, 3, "m")]
    assert JoRefIndex({}).total_references() == 0
    assert len(load_ref_index(tmp_path / "missing.json").find_mentions("90-11")) == 0


def test_jo_index_cli(capsys: pytest.CaptureFixture[str]) -> None:
    """Exercise jo_index CLI --coverage, --ref, --issue, and invalid arguments."""
    assert main([]) == 1
    assert main(["--coverage"]) == 0
    out_cov = capsys.readouterr().out
    assert "Coverage:" in out_cov

    assert main(["--ref", "90-11"]) == 0
    out_ref = capsys.readouterr().out
    assert "90-11" in out_ref

    assert main(["--issue", "bad_format"]) == 2
    assert main(["--issue", "1800:999"]) == 1
    assert main(["--issue", "1990:17"]) == 0
