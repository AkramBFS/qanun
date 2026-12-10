"""Tests for article validation report and CLI (Feature F2.6)."""

from __future__ import annotations

import json
from pathlib import Path

from app.common.models import ArticleDraft
from app.f2_structure.validation import (
    ValidationReport,
    export_validation_reports,
    main,
    validate_articles,
)


def _draft(num: str, base: int, page: int = 1, content: str = "Texte") -> ArticleDraft:
    return ArticleDraft(
        number=num,
        base_number=base,
        content=content,
        paragraphs=[content] if content else [],
        heading_path=[],
        page_start=page,
        page_end=page,
    )


def test_validate_articles_empty_valid_gaps_and_duplicates() -> None:
    """Validate continuity, gaps, duplicates, empty content, and anomaly flags."""
    empty_rep = validate_articles([])
    assert isinstance(empty_rep, ValidationReport)
    assert empty_rep.total_articles == 0
    assert empty_rep.anomaly_flags == ["empty_articles_list"]
    assert empty_rep.is_valid is True

    valid = [_draft("1", 1, 1), _draft("2", 2, 2)]
    rep_ok = validate_articles(valid, expected_count=2)
    assert rep_ok.is_valid is True
    assert rep_ok.missing_numbers == []
    assert rep_ok.duplicate_numbers == []
    assert rep_ok.articles_per_page == {1: 1, 2: 1}

    bad = [
        _draft("1", 1, 1),
        _draft("1", 1, 1, content="  "),
        ArticleDraft(
            number="3",
            base_number=3,
            content="Ok",
            paragraphs=["Ok"],
            heading_path=[],
            page_start=2,
            page_end=2,
            flags=["weak_header"],
        ),
    ]
    rep_bad = validate_articles(bad, expected_count=4)
    assert rep_bad.is_valid is False
    assert rep_bad.missing_numbers == [2, 4]
    assert rep_bad.duplicate_numbers == ["1"]
    assert "article_1_empty_content" in rep_bad.anomaly_flags
    assert "article_3_weak_header" in rep_bad.anomaly_flags


def test_export_and_cli_with_suffixed_and_tree_json(tmp_path: Path) -> None:
    """Export JSON/CSV reports and parse both flat articles and nested tree JSONs via CLI."""
    rep = validate_articles([_draft("1", 1, 1)], expected_count=1)
    j_p, c_p = export_validation_reports(rep, tmp_path / "exports")
    assert j_p.is_file() and c_p.is_file()
    assert json.loads(j_p.read_text(encoding="utf-8"))["is_valid"] is True
    assert "1,1" in c_p.read_text(encoding="utf-8")

    assert main(["--json", str(tmp_path / "absent.json")]) == 1

    # Handle suffixed numbers like '33 bis' without base_number
    flat_json = tmp_path / "flat.json"
    flat_json.write_text(
        json.dumps(
            {
                "articles": [
                    {"number": "1", "content": "Art 1", "page": 1},
                    {"number": "33 bis", "content": "Art 33 bis", "page": 2},
                ]
            }
        ),
        encoding="utf-8",
    )
    out_dir = tmp_path / "cli_out"
    assert main(["--json", str(flat_json), "--expected-max", "2", "--out-dir", str(out_dir)]) == 0
    rep_data = json.loads((out_dir / "validation_report.json").read_text(encoding="utf-8"))
    assert rep_data["total_articles"] == 2
    assert rep_data["missing_numbers"] == [2]

    # Handle nested tree JSON format
    tree_json = tmp_path / "tree.json"
    tree_json.write_text(
        json.dumps(
            {
                "tree": {
                    "type": "root",
                    "children": [{"type": "article", "article_number": "1", "text": "Texte"}],
                }
            }
        ),
        encoding="utf-8",
    )
    out_tree = tmp_path / "tree_out"
    assert main(["--json", str(tree_json), "--expected-max", "1", "--out-dir", str(out_tree)]) == 0
    assert json.loads((out_tree / "validation_report.json").read_text(encoding="utf-8"))["is_valid"]
