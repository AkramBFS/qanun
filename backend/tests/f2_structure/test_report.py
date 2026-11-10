"""Tests for report generator, invariant audits, and serialization (Feature F2.1)."""

import json
from pathlib import Path

from app.common.models import ArticleDraft
from app.f2_structure.models import Heading, RejectedCandidate, SegmentationResult
from app.f2_structure.report import (
    build_report,
    check_invariants,
    select_checklist,
    write_outputs,
)


def _make_sample_result() -> SegmentationResult:
    """Create a synthetic SegmentationResult with known metrics."""
    articles = [
        ArticleDraft(
            number="1",
            base_number=1,
            suffix=None,
            content="Contenu du premier article.",
            paragraphs=["Contenu du premier article."],
            heading_path=["TITRE I"],
            page_start=1,
            page_end=1,
            flags=[],
        ),
        ArticleDraft(
            number="2",
            base_number=2,
            suffix=None,
            content="Contenu du deuxième article court.",
            paragraphs=["Contenu du deuxième article court."],
            heading_path=["TITRE I"],
            page_start=1,
            page_end=2,
            flags=["weak_header"],
        ),
    ]
    headings = [Heading(level=1, label="TITRE I", page=1, title_line_count=1)]
    rejected = [
        RejectedCandidate(page=1, line_text="Art. 99", reason="isolated_jump", context="ctx")
    ]
    return SegmentationResult(
        articles=articles,
        preamble="Preamble text.",
        closing="Fait à Alger.",
        headings=headings,
        rejected=rejected,
        removed_lines=[],
        n_pages=2,
        dehyphenated_count=0,
    )


def test_build_report_counts() -> None:
    """build_report correctly computes summary counts on sample result."""
    res = _make_sample_result()
    rep = build_report(res)
    assert rep["n_articles"] == 2
    assert rep["n_pages"] == 2
    assert rep["base_min"] == 1
    assert rep["base_max"] == 2
    assert rep["missing_base_numbers"] == []
    assert rep["duplicate_numbers"] == []
    assert rep["flag_counts"] == {"weak_header": 1}
    assert rep["rejected_count_by_reason"] == {"isolated_jump": 1}
    assert rep["preamble_chars"] == len("Preamble text.")
    assert rep["closing_chars"] == len("Fait à Alger.")


def test_check_invariants_catches_all_violations() -> None:
    """check_invariants flags missing number, duplicate, embedded header/heading, and U+FFFD."""
    bad_articles = [
        # Base numbers 1, 1 (duplicate), missing 2, jumping to 3
        ArticleDraft(
            number="1",
            base_number=1,
            suffix=None,
            content="Texte normal.\nArt. 99 - Header imbriqué.\nCHAPITRE II - Titre",
            paragraphs=["Texte"],
            heading_path=[],
            page_start=1,
            page_end=1,
        ),
        ArticleDraft(
            number="1",
            base_number=1,
            suffix=None,
            content="Duplicate number draft.",
            paragraphs=["Duplicate"],
            heading_path=[],
            page_start=1,
            page_end=1,
        ),
        ArticleDraft(
            number="3",
            base_number=3,
            suffix=None,
            content="Contenu avec caractere \ufffd invalide.",
            paragraphs=["Invalide"],
            heading_path=[],
            page_start=2,
            page_end=2,
        ),
    ]
    res = SegmentationResult(
        articles=bad_articles,
        preamble="Preamble",
        closing="Fait à Alger",
    )
    violations = check_invariants(res)
    violation_str = " ".join(violations)

    assert "missing [2]" in violation_str
    assert "Duplicate article numbers" in violation_str
    assert "embedded article header" in violation_str
    assert "embedded heading" in violation_str
    assert "U+FFFD" in violation_str


def test_select_checklist_criteria() -> None:
    """select_checklist returns first, last, flagged, and respects minimum target."""
    articles = []
    for i in range(1, 51):
        flags = ["weak_header"] if i == 15 else []
        num_str = "20 bis" if i == 20 else str(i)
        articles.append(
            ArticleDraft(
                number=num_str,
                base_number=i,
                suffix="bis" if i == 20 else None,
                content=f"Contenu de l'article {i}." * (i % 5 + 1),
                paragraphs=[f"Contenu {i}"],
                heading_path=[],
                page_start=1,
                page_end=1,
                flags=flags,
            )
        )
    res = SegmentationResult(articles=articles)
    selected = select_checklist(res, minimum=20)
    numbers = [a.number for a in selected]

    assert "1" in numbers  # first
    assert "50" in numbers  # last
    assert "15" in numbers  # flagged
    assert "20 bis" in numbers  # suffix
    assert len(selected) >= 20


def test_write_outputs_roundtrip(tmp_path: Path) -> None:
    """write_outputs writes JSON and Markdown files and JSON round-trips cleanly."""
    res = _make_sample_result()
    json_path = tmp_path / "sub" / "output.json"
    checklist_path = tmp_path / "sub" / "checklist.md"

    write_outputs(res, json_path, checklist_path, source_name="fake.pdf")

    assert json_path.is_file()
    assert checklist_path.is_file()

    with json_path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    assert data["source_file"] == "fake.pdf"
    assert "main" in data
    assert len(data["main"]["articles"]) == 2
    assert "report" in data["main"]

    checklist_text = checklist_path.read_text(encoding="utf-8")
    assert checklist_text.startswith("Generated by F2.1.")
    assert "| main | 1 | 1 |" in checklist_text
    assert "[ ]" in checklist_text
