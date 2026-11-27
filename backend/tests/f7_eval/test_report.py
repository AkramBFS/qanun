"""Unit tests for retrieval evaluation report comparison (Feature F7.4)."""

import json
from pathlib import Path
from typing import Any

import pytest

from app.f7_eval.f7_4_report import (
    build_comparison_markdown,
    changes_to_markdown,
    check_comparable,
    comparison_table,
    delta_row,
    load_report,
    main,
    question_changes,
)


def _make_report(
    label: str,
    metrics: dict[str, Any],
    questions: list[dict[str, Any]],
    date: str = "2026-11-27",
) -> dict[str, Any]:
    """Assemble a realistic report dictionary matching f4_6_eval output structure."""
    return {
        "label": label,
        "date": date,
        "git_commit": "abc1234",
        "retriever_info": {"retriever": "bm25", "k_retrieve": 20},
        "metrics": metrics,
        "questions": questions,
    }


@pytest.fixture
def sample_reports() -> tuple[dict[str, Any], dict[str, Any]]:
    """Return standard before/after reports with hand-checked metrics."""
    # Before: Q1 rank 1, Q2 rank 3, Q3 absent -> Recall@1=0.333, Recall@3=0.667, MRR=0.444
    before_metrics = {
        "n": 3,
        "recall@1": 0.333,
        "recall@3": 0.667,
        "recall@5": 0.667,
        "mrr": 0.444,
    }
    before_questions = [
        {
            "id": 1,
            "level": "direct",
            "question": "Question 1",
            "should_refuse": False,
            "expected_version_ids": [10],
            "top_retrieved": [10, 11, 12],
            "rank_of_expected": 1,
            "hit_at_5": True,
        },
        {
            "id": 2,
            "level": "combined",
            "question": "Question 2",
            "should_refuse": False,
            "expected_version_ids": [20],
            "top_retrieved": [21, 22, 20],
            "rank_of_expected": 3,
            "hit_at_5": True,
        },
        {
            "id": 3,
            "level": "practical",
            "question": "Question 3",
            "should_refuse": False,
            "expected_version_ids": [30],
            "top_retrieved": [31, 32, 33],
            "rank_of_expected": None,
            "hit_at_5": False,
        },
        {
            "id": 4,
            "level": "direct",
            "question": "Question 4 (Refusal)",
            "should_refuse": True,
            "expected_version_ids": [],
            "top_retrieved": [],
            "rank_of_expected": None,
            "hit_at_5": None,
        },
    ]

    # After: Q1 rank 1, Q2 rank 1, Q3 rank 2 -> Recall@1=0.667, Recall@3=1.000, MRR=0.833
    after_metrics = {
        "n": 3,
        "recall@1": 0.667,
        "recall@3": 1.000,
        "recall@5": 1.000,
        "mrr": 0.833,
    }
    after_questions = [
        {
            "id": 1,
            "level": "direct",
            "question": "Question 1",
            "should_refuse": False,
            "expected_version_ids": [10],
            "top_retrieved": [10, 11, 12],
            "rank_of_expected": 1,
            "hit_at_5": True,
        },
        {
            "id": 2,
            "level": "combined",
            "question": "Question 2",
            "should_refuse": False,
            "expected_version_ids": [20],
            "top_retrieved": [20, 21, 22],
            "rank_of_expected": 1,
            "hit_at_5": True,
        },
        {
            "id": 3,
            "level": "practical",
            "question": "Question 3",
            "should_refuse": False,
            "expected_version_ids": [30],
            "top_retrieved": [31, 30, 32],
            "rank_of_expected": 2,
            "hit_at_5": True,
        },
        {
            "id": 4,
            "level": "direct",
            "question": "Question 4 (Refusal)",
            "should_refuse": True,
            "expected_version_ids": [],
            "top_retrieved": [],
            "rank_of_expected": None,
            "hit_at_5": None,
        },
    ]

    return (
        _make_report("bm25_before", before_metrics, before_questions),
        _make_report("bm25_after", after_metrics, after_questions),
    )


def test_load_report_success_and_validation(tmp_path: Path) -> None:
    """Verify loading valid report JSON, and raising ValueError on missing keys or bad JSON."""
    valid_file = tmp_path / "valid.json"
    rep = _make_report("test_run", {"n": 1}, [{"id": 1}])
    valid_file.write_text(json.dumps(rep), encoding="utf-8")
    loaded = load_report(valid_file)
    assert loaded["label"] == "test_run"

    # Missing file
    with pytest.raises(FileNotFoundError):
        load_report(tmp_path / "absent.json")

    # Missing required key
    bad_file = tmp_path / "bad.json"
    bad_rep = {"label": "only_label"}
    bad_file.write_text(json.dumps(bad_rep), encoding="utf-8")
    with pytest.raises(ValueError, match="missing required key"):
        load_report(bad_file)

    # Malformed JSON
    inv_file = tmp_path / "inv.json"
    inv_file.write_text("{invalid json", encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid JSON"):
        load_report(inv_file)


def test_check_comparable(sample_reports: tuple[dict[str, Any], dict[str, Any]]) -> None:
    """Verify comparability checks: matching IDs pass; differing IDs or duplicate labels fail."""
    before, after = sample_reports
    # Matching reports pass
    check_comparable([before, after])

    # Fewer than two reports
    with pytest.raises(ValueError, match="At least two reports"):
        check_comparable([before])

    # Duplicate labels
    with pytest.raises(ValueError, match="Duplicate report label"):
        check_comparable([before, before])

    # Differing question IDs
    incompatible = _make_report(
        "other",
        {"n": 1},
        [{"id": 99, "question": "Extra question"}],
    )
    with pytest.raises(ValueError, match="differing question ids"):
        check_comparable([before, incompatible])


def test_delta_row(sample_reports: tuple[dict[str, Any], dict[str, Any]]) -> None:
    """Verify delta_row calculates exact differences for recall and MRR."""
    before, after = sample_reports
    deltas = delta_row(before, after, ks=(1, 3, 5))
    # Recall@1: 0.667 - 0.333 = 0.334
    assert deltas["recall@1"] == pytest.approx(0.334, abs=1e-3)
    # Recall@3: 1.000 - 0.667 = 0.333
    assert deltas["recall@3"] == pytest.approx(0.333, abs=1e-3)
    # Recall@5: 1.000 - 0.667 = 0.333
    assert deltas["recall@5"] == pytest.approx(0.333, abs=1e-3)
    # MRR: 0.833 - 0.444 = 0.389
    assert deltas["mrr"] == pytest.approx(0.389, abs=1e-3)


def test_comparison_table_formatting(
    sample_reports: tuple[dict[str, Any], dict[str, Any]],
) -> None:
    """Verify comparison_table formats labels, decimals, and signed Delta row."""
    before, after = sample_reports
    table = comparison_table([before, after])
    assert "| Config | n | Recall@1 | Recall@3 | Recall@5 (Hit@5) | MRR |" in table
    assert "| bm25_before | 3 | 0.333 | 0.667 | 0.667 | 0.444 |" in table
    assert "| bm25_after | 3 | 0.667 | 1.000 | 1.000 | 0.833 |" in table
    assert "| Delta (bm25_after - bm25_before) | - | +0.334 | +0.333 | +0.333 | +0.389 |" in table


def test_question_changes(sample_reports: tuple[dict[str, Any], dict[str, Any]]) -> None:
    """Verify question_changes classifies improved/same/worse/missing, and skips refusal."""
    before, after = sample_reports
    changes = question_changes(before, after)
    assert len(changes) == 3  # Q4 refusal was skipped

    # Q1: rank 1 -> 1: same
    assert changes[0]["id"] == 1
    assert changes[0]["status"] == "same"
    assert changes[0]["rank_before"] == 1
    assert changes[0]["rank_after"] == 1

    # Q2: rank 3 -> 1: improved
    assert changes[1]["id"] == 2
    assert changes[1]["status"] == "improved"
    assert changes[1]["rank_before"] == 3
    assert changes[1]["rank_after"] == 1

    # Q3: absent -> 2: improved
    assert changes[2]["id"] == 3
    assert changes[2]["status"] == "improved"
    assert changes[2]["rank_before"] is None
    assert changes[2]["rank_after"] == 2


def test_question_changes_worse_and_still_missing() -> None:
    """Verify question_changes handles rank drop (worse) and persistent absence (still missing)."""
    b = {
        "questions": [
            {"id": 1, "question": "q1", "rank_of_expected": 2, "should_refuse": False},
            {"id": 2, "question": "q2", "rank_of_expected": None, "should_refuse": False},
            {"id": 3, "question": "q3", "rank_of_expected": 1, "should_refuse": False},
        ]
    }
    a = {
        "questions": [
            {"id": 1, "question": "q1", "rank_of_expected": 5, "should_refuse": False},
            {"id": 2, "question": "q2", "rank_of_expected": None, "should_refuse": False},
            {"id": 3, "question": "q3", "rank_of_expected": None, "should_refuse": False},
        ]
    }
    changes = question_changes(b, a)
    assert changes[0]["status"] == "worse"  # 2 -> 5
    assert changes[1]["status"] == "still missing"  # None -> None
    assert changes[2]["status"] == "worse"  # 1 -> None


def test_changes_to_markdown() -> None:
    """Verify changes_to_markdown table formatting with '-' for None."""
    items = [
        {"id": 1, "question": "Duree?", "rank_before": 1, "rank_after": 1, "status": "same"},
        {"id": 2, "question": "CDD?", "rank_before": None, "rank_after": 2, "status": "improved"},
    ]
    md = changes_to_markdown(items)
    assert "| 1 | Duree travail? | 1 | 1 | same |" in md
    assert "| 2 | CDD autorise? | - | 2 | improved |" in md


def test_build_comparison_markdown(sample_reports: tuple[dict[str, Any], dict[str, Any]]) -> None:
    """Verify build_comparison_markdown includes title, dates, metrics, and changes."""
    before, after = sample_reports
    doc = build_comparison_markdown(before, after)
    assert "# Retrieval Comparison: bm25_after vs bm25_before" in doc
    assert "## Summary Metrics" in doc
    assert "## Per-Question Changes" in doc
    assert "| Delta (bm25_after - bm25_before) |" in doc
    assert "| improved |" in doc


def test_main_cli_lifecycle(
    tmp_path: Path,
    sample_reports: tuple[dict[str, Any], dict[str, Any]],
) -> None:
    """Verify CLI argument handling, report saving, and overwrite protection."""
    before, after = sample_reports
    before_path = tmp_path / "before.json"
    after_path = tmp_path / "after.json"
    out_path = tmp_path / "comparison.md"

    before_path.write_text(json.dumps(before), encoding="utf-8")
    after_path.write_text(json.dumps(after), encoding="utf-8")

    # Success run
    rc = main(["--before", str(before_path), "--after", str(after_path), "--out", str(out_path)])
    assert rc == 0
    assert out_path.is_file()
    assert "Retrieval Comparison" in out_path.read_text(encoding="utf-8")

    # Refuse overwrite when already exists
    rc_exist = main(
        ["--before", str(before_path), "--after", str(after_path), "--out", str(out_path)]
    )
    assert rc_exist == 1

    # Overwrite flag succeeds
    rc_overwrite = main(
        [
            "--before",
            str(before_path),
            "--after",
            str(after_path),
            "--out",
            str(out_path),
            "--overwrite",
        ]
    )
    assert rc_overwrite == 0

    # Missing file returns 1
    assert main(["--before", str(tmp_path / "missing.json"), "--after", str(after_path)]) == 1
