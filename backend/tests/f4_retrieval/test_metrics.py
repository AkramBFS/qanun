"""Unit tests for retrieval evaluation metrics (Feature F4.6)."""

from collections.abc import Iterable

import pytest

from app.f4_retrieval.f4_6_metrics import (
    Case,
    first_rank,
    metrics_report,
    mrr,
    recall_at_k,
    scorable,
)


def make(
    qid: int,
    expected: Iterable[int],
    retrieved: Iterable[int],
    *,
    should_refuse: bool = False,
    skipped: bool = False,
) -> Case:
    """Build a Case instance from plain collections for concise test setup."""
    return Case(
        question_id=qid,
        expected=frozenset(expected),
        retrieved=tuple(retrieved),
        should_refuse=should_refuse,
        skipped=skipped,
    )


@pytest.fixture
def base_cases() -> list[Case]:
    """Provide the three standard cases with ranks 1, 3, and absent."""
    return [
        make(1, {10}, [10, 11, 12]),
        make(2, {20}, [21, 22, 20]),
        make(3, {30}, [31, 32, 33]),
    ]


def test_first_rank_found_absent_and_best_rank() -> None:
    """Verify first_rank when an expected ID is found, absent, or one of several hits."""
    assert first_rank(make(1, {7}, [3, 7, 9])) == 2
    assert first_rank(make(2, {30}, [31, 32, 33])) is None
    assert first_rank(make(3, {7, 9}, [3, 9, 7])) == 2


def test_recall_at_k_on_fixture(base_cases: list[Case]) -> None:
    """Verify Recall@1 is 1/3 and Recall@3 is 2/3 on the three-case fixture."""
    assert recall_at_k(base_cases, 1) == pytest.approx(1 / 3)
    assert recall_at_k(base_cases, 3) == pytest.approx(2 / 3)


def test_mrr_on_fixture(base_cases: list[Case]) -> None:
    """Verify MRR is (1/1 + 1/3 + 0) / 3 = 4/9 on the three-case fixture."""
    assert mrr(base_cases) == pytest.approx(4 / 9)


def test_refusal_case_changes_nothing(base_cases: list[Case]) -> None:
    """Verify that adding a refusal case does not change scorable count or metrics."""
    with_refusal = [*base_cases, make(4, {40}, [40, 41, 42], should_refuse=True)]
    assert len(scorable(with_refusal)) == 3
    assert recall_at_k(with_refusal, 1) == pytest.approx(recall_at_k(base_cases, 1))
    assert recall_at_k(with_refusal, 3) == pytest.approx(recall_at_k(base_cases, 3))
    assert mrr(with_refusal) == pytest.approx(mrr(base_cases))


def test_skipped_case_changes_nothing(base_cases: list[Case]) -> None:
    """Verify that adding a skipped case does not change scorable count or metrics."""
    with_skipped = [*base_cases, make(4, {40}, [40, 41, 42], skipped=True)]
    assert len(scorable(with_skipped)) == 3
    assert recall_at_k(with_skipped, 1) == pytest.approx(recall_at_k(base_cases, 1))
    assert recall_at_k(with_skipped, 3) == pytest.approx(recall_at_k(base_cases, 3))
    assert mrr(with_skipped) == pytest.approx(mrr(base_cases))


def test_no_scorable_case_raises_value_error() -> None:
    """Verify that recall_at_k and mrr raise ValueError when no scorable case exists."""
    non_scorable = [
        make(1, set(), [10, 11]),
        make(2, {20}, [20], should_refuse=True),
        make(3, {30}, [30], skipped=True),
    ]
    with pytest.raises(ValueError, match="scorable"):
        recall_at_k(non_scorable, 1)
    with pytest.raises(ValueError, match="scorable"):
        mrr(non_scorable)


def test_k_less_than_one_raises_value_error(base_cases: list[Case]) -> None:
    """Verify that recall_at_k raises ValueError when k < 1 or when k is not an int."""
    with pytest.raises(ValueError, match="at least 1"):
        recall_at_k(base_cases, 0)
    with pytest.raises(ValueError, match="at least 1"):
        recall_at_k(base_cases, -2)
    with pytest.raises(ValueError, match="at least 1"):
        recall_at_k(base_cases, True)
    with pytest.raises(ValueError, match="at least 1"):
        recall_at_k(base_cases, 2.5)  # type: ignore[arg-type]


def test_metrics_report_keys_and_values(base_cases: list[Case]) -> None:
    """Verify metrics_report returns exact keys and values for the base fixture."""
    report = metrics_report(base_cases)
    assert list(report.keys()) == ["n", "recall@1", "recall@3", "recall@5", "mrr"]
    assert report["n"] == 3
    assert report["recall@1"] == pytest.approx(1 / 3)
    assert report["recall@3"] == pytest.approx(2 / 3)
    assert report["recall@5"] == pytest.approx(2 / 3)
    assert report["mrr"] == pytest.approx(4 / 9)
