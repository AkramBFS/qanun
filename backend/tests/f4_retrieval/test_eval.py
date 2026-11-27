"""Unit tests for retrieval evaluation runner (Feature F4.6)."""

import json
from pathlib import Path
from typing import Any

import pytest

from app.f4_retrieval.f4_6_eval import (
    build_report,
    evaluate_retriever,
    question_rows,
    report_to_markdown,
    save_report,
    to_version_id,
)
from app.f4_retrieval.f4_6_metrics import Case


class FakeSearch:
    """Configurable fake search callable that records call arguments."""

    def __init__(self, mapping: dict[str, list[Any]] | None = None) -> None:
        self.mapping = mapping or {}
        self.calls: list[tuple[str, str | None, int]] = []

    def __call__(self, query: str, as_of: str | None, k: int) -> list[Any]:
        self.calls.append((query, as_of, k))
        if query in self.mapping:
            res = self.mapping[query]
            if isinstance(res, Exception):
                raise res
            return res
        return []


class _ObjWithAttr:
    def __init__(self, **kwargs: Any) -> None:
        for k, v in kwargs.items():
            setattr(self, k, v)


def test_to_version_id_formats() -> None:
    """Verify version ID extraction from ints, dicts, objects, and errors on bad inputs."""
    assert to_version_id(101) == 101
    assert to_version_id({"version_id": 102}) == 102
    assert to_version_id({"id": 103}) == 103
    assert to_version_id(_ObjWithAttr(version_id=104)) == 104
    assert to_version_id(_ObjWithAttr(id=105)) == 105

    for bad in ["not_an_id", {"version_id": "bad"}, None, True, False, 3.14]:
        with pytest.raises(ValueError, match="Cannot extract integer version_id"):
            to_version_id(bad)


def test_evaluate_retriever_builds_cases_and_checks_calls() -> None:
    """Verify evaluate_retriever queries search and populates Case correctly."""
    search = FakeSearch(
        {
            "toy question 1": [10, 11, 12],
            "toy question 2": [{"version_id": 20}, {"version_id": 21}],
        }
    )
    tests = [
        {
            "id": 1,
            "question": "toy question 1",
            "expected_version_ids": [10],
            "as_of_date": "2024-01-01",
            "should_refuse": False,
        },
        {
            "id": 2,
            "question": "toy question 2",
            "expected_version_ids": [20],
            "as_of_date": None,
            "should_refuse": False,
        },
    ]

    cases = evaluate_retriever(search, tests, k_retrieve=15, today="2024-05-01")
    assert len(cases) == 2
    assert cases[0].question_id == 1
    assert cases[0].expected == frozenset({10})
    assert cases[0].retrieved == (10, 11, 12)
    assert not cases[0].should_refuse

    assert cases[1].question_id == 2
    assert cases[1].expected == frozenset({20})
    assert cases[1].retrieved == (20, 21)

    assert search.calls == [
        ("toy question 1", "2024-01-01", 15),
        ("toy question 2", "2024-05-01", 15),
    ]


def test_refusal_question_is_not_searched() -> None:
    """Verify refusal questions are not passed to search and become should_refuse Cases."""
    search = FakeSearch()
    tests = [
        {
            "id": 99,
            "question": "Refusal question?",
            "expected_version_ids": [],
            "should_refuse": True,
        }
    ]
    cases = evaluate_retriever(search, tests)
    assert len(cases) == 1
    assert cases[0].should_refuse is True
    assert cases[0].retrieved == ()
    assert len(search.calls) == 0


def test_search_exception_propagates() -> None:
    """Verify exceptions from search callable propagate without silent suppression."""
    search = FakeSearch({"failing query": RuntimeError("Database connection exploded")})
    tests = [
        {
            "id": 1,
            "question": "failing query",
            "expected_version_ids": [1],
            "should_refuse": False,
        }
    ]
    with pytest.raises(RuntimeError, match="Database connection exploded"):
        evaluate_retriever(search, tests)


def test_question_rows_diagnostics() -> None:
    """Verify question_rows handles rank 1, rank 3, absent, refusal, and rank 8."""
    cases = [
        Case(1, frozenset({10}), (10, 11, 12)),
        Case(2, frozenset({20}), (21, 22, 20)),
        Case(3, frozenset({30}), (31, 32, 33)),
        Case(4, frozenset(), (), should_refuse=True),
        Case(5, frozenset({50}), (51, 52, 53, 54, 55, 56, 57, 50, 59)),
    ]
    tests = [
        {"id": 1, "level": "direct", "question": "q1", "expected_version_ids": [10]},
        {"id": 2, "level": "combined", "question": "q2", "expected_version_ids": [20]},
        {"id": 3, "level": "practical", "question": "q3", "expected_version_ids": [30]},
        {"id": 4, "level": "out_of_scope", "question": "q4", "expected_version_ids": []},
        {"id": 5, "level": "direct", "question": "q5", "expected_version_ids": [50]},
    ]

    rows = question_rows(cases, tests)
    assert len(rows) == 5

    # Case 1: rank 1, hit_at_5 True
    assert rows[0]["rank_of_expected"] == 1
    assert rows[0]["hit_at_5"] is True
    assert rows[0]["top_retrieved"] == [10, 11, 12]

    # Case 2: rank 3, hit_at_5 True
    assert rows[1]["rank_of_expected"] == 3
    assert rows[1]["hit_at_5"] is True

    # Case 3: absent, rank None, hit_at_5 False
    assert rows[2]["rank_of_expected"] is None
    assert rows[2]["hit_at_5"] is False

    # Case 4: refusal, rank None, hit_at_5 None
    assert rows[3]["rank_of_expected"] is None
    assert rows[3]["hit_at_5"] is None
    assert rows[3]["should_refuse"] is True

    # Case 5: rank 8, hit_at_5 False
    assert rows[4]["rank_of_expected"] == 8
    assert rows[4]["hit_at_5"] is False
    assert len(rows[4]["top_retrieved"]) == 5


def test_build_report_metrics_and_json_serialization() -> None:
    """Verify build_report computes Recall@k and MRR on toy cases and serializes cleanly."""
    cases = [
        Case(1, frozenset({10}), (10, 11, 12)),
        Case(2, frozenset({20}), (21, 22, 20)),
        Case(3, frozenset({30}), (31, 32, 33)),
    ]
    tests = [
        {"id": 1, "level": "direct", "question": "q1", "expected_version_ids": [10]},
        {"id": 2, "level": "combined", "question": "q2", "expected_version_ids": [20]},
        {"id": 3, "level": "practical", "question": "q3", "expected_version_ids": [30]},
    ]

    report1 = build_report("bm25-toy", cases, tests, ks=(1, 3, 5))
    assert report1["label"] == "bm25-toy"
    assert "date" in report1
    assert len(report1["questions"]) == 3

    metrics = report1["metrics"]
    assert metrics["n"] == 3
    assert metrics["recall@1"] == pytest.approx(1 / 3)
    assert metrics["recall@3"] == pytest.approx(2 / 3)
    assert metrics["recall@5"] == pytest.approx(2 / 3)
    assert metrics["mrr"] == pytest.approx(4 / 9)

    json_str1 = json.dumps(report1, sort_keys=True)
    report2 = build_report("bm25-toy", cases, tests, ks=(1, 3, 5))
    json_str2 = json.dumps(report2, sort_keys=True)
    assert json_str1 == json_str2


def test_report_to_markdown_formatting() -> None:
    """Verify report_to_markdown formats label, three-decimal metrics, and '-' for absent."""
    cases = [
        Case(1, frozenset({10}), (10, 11, 12)),
        Case(2, frozenset({20}), (21, 22, 20)),
        Case(3, frozenset({30}), (31, 32, 33)),
    ]
    tests = [
        {"id": 1, "level": "direct", "question": "q1", "expected_version_ids": [10]},
        {"id": 2, "level": "combined", "question": "q2", "expected_version_ids": [20]},
        {"id": 3, "level": "practical", "question": "q3", "expected_version_ids": [30]},
    ]
    report = build_report("test-label", cases, tests)
    md = report_to_markdown(report)

    assert "test-label" in md
    assert "0.333" in md
    assert "0.667" in md
    assert "0.444" in md
    # Question 3 expected is absent, so rank is '-'
    assert "| 3 | practical | 30 | - | 31, 32, 33 |" in md


def test_save_report_lifecycle(tmp_path: Path) -> None:
    """Verify save_report file creation, overwrite prevention, and overwrite=True."""
    cases = [Case(1, frozenset({10}), (10,))]
    tests = [{"id": 1, "level": "direct", "question": "q", "expected_version_ids": [10]}]
    report = build_report("run1", cases, tests)

    out_dir = tmp_path / "reports"
    json_p, md_p = save_report(report, out_dir, overwrite=False)

    assert Path(json_p).is_file()
    assert Path(md_p).is_file()

    # Re-saving with overwrite=False must raise FileExistsError
    with pytest.raises(FileExistsError, match="already exist"):
        save_report(report, out_dir, overwrite=False)

    # Overwrite=True succeeds
    json_p2, md_p2 = save_report(report, out_dir, overwrite=True)
    assert json_p2 == json_p
    assert md_p2 == md_p


def test_main_cli_missing_files(tmp_path: Path) -> None:
    """Verify main returns 1 when tests or database files do not exist."""
    from app.f4_retrieval.f4_6_eval import main

    missing_tests = tmp_path / "missing_tests.json"
    assert main(["--tests", str(missing_tests), "--label", "test"]) == 1

    existing_tests = tmp_path / "tests.json"
    existing_tests.write_text(
        json.dumps(
            [
                {
                    "id": 1,
                    "level": "direct",
                    "question": "Q?",
                    "expected_version_ids": [10],
                    "as_of_date": "2024-01-01",
                    "should_refuse": False,
                }
            ]
        ),
        encoding="utf-8",
    )
    missing_db = tmp_path / "missing.sqlite"
    assert (
        main(
            [
                "--tests",
                str(existing_tests),
                "--label",
                "test",
                "--db",
                str(missing_db),
            ]
        )
        == 1
    )


def test_save_report_rejects_path_escape_and_empty(tmp_path: Path) -> None:
    """Verify save_report rejects labels with path separators, .., or empty names."""
    cases = [Case(1, frozenset({10}), (10,))]
    tests = [{"id": 1, "level": "direct", "question": "q", "expected_version_ids": [10]}]

    for bad_label in ["../escape", "sub/dir", "back\\slash", "", "   "]:
        rep = build_report(bad_label, cases, tests)
        with pytest.raises(ValueError, match="label"):
            save_report(rep, tmp_path)
