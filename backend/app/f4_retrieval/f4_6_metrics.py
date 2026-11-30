"""Retrieval evaluation metrics: Recall@k and Mean Reciprocal Rank (Feature F4.6)."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass


# @feature F4.6 Case - single retrieval evaluation case with expected and retrieved IDs
# @tests   backend/tests/f4_retrieval/test_metrics.py
# @demo    make demo F=F4.6
@dataclass(frozen=True)
class Case:
    """Represent one retrieval evaluation question and its retrieved results.

    Inputs:
        question_id: Unique integer identifier for the evaluation question.
        expected: Frozen set of expected article_version IDs considered correct.
        retrieved: Ordered tuple of article_version IDs returned, best first.
        should_refuse: True when the question should be refused rather than answered.
        skipped: True when the question could not be evaluated and must be excluded.

    Outputs:
        Immutable Case instance.

    Example:
        >>> c = Case(question_id=1, expected=frozenset({7}), retrieved=(3, 7, 9))
        >>> c.question_id
        1
    """

    question_id: int
    expected: frozenset[int]
    retrieved: tuple[int, ...]
    should_refuse: bool = False
    skipped: bool = False


# @feature F4.6 first_rank - find 1-based rank of first expected ID in retrieved results
# @tests   backend/tests/f4_retrieval/test_metrics.py
# @demo    make demo F=F4.6
def first_rank(case: Case) -> int | None:
    """Return 1-based position of the first retrieved ID present in case.expected.

    Inputs:
        case: A Case containing expected and retrieved article_version IDs.

    Outputs:
        1-based integer rank of the earliest hit, or None if no expected ID is found.

    Example:
        >>> c = Case(question_id=1, expected=frozenset({7}), retrieved=(3, 7, 9))
        >>> first_rank(c)
        2
    """
    for rank, article_version_id in enumerate(case.retrieved, start=1):
        if article_version_id in case.expected:
            return rank
    return None


# @feature F4.6 scorable - filter evaluation cases to keep only scorable ones
# @tests   backend/tests/f4_retrieval/test_metrics.py
# @demo    make demo F=F4.6
def scorable(cases: Iterable[Case]) -> list[Case]:
    """Keep only cases with non-empty expected IDs that are not refused or skipped.

    Refusal questions have no target article to retrieve and are evaluated separately.
    Skipped questions could not be run, so counting them would distort the scores.

    Inputs:
        cases: Iterable of Case objects to filter.

    Outputs:
        List of Case objects eligible for retrieval scoring.

    Example:
        >>> c1 = Case(question_id=1, expected=frozenset({10}), retrieved=(10,))
        >>> c2 = Case(
        ...     question_id=2,
        ...     expected=frozenset({20}),
        ...     retrieved=(20,),
        ...     should_refuse=True,
        ... )
        >>> len(scorable([c1, c2]))
        1
    """
    return [
        case
        for case in cases
        if bool(case.expected) and not case.should_refuse and not case.skipped
    ]


# @feature F4.6 recall_at_k - compute Recall@k across scorable retrieval cases
# @tests   backend/tests/f4_retrieval/test_metrics.py
# @demo    make demo F=F4.6
def recall_at_k(cases: Iterable[Case], k: int) -> float:
    """Compute share of scorable cases whose first_rank is not None and <= k.

    Inputs:
        cases: Iterable of Case objects.
        k: Positive cutoff rank (must be >= 1).

    Outputs:
        Recall@k score as a float between 0.0 and 1.0.
        Raises ValueError if k < 1 or if there are no scorable cases.

    Example:
        >>> c1 = Case(question_id=1, expected=frozenset({10}), retrieved=(10, 11))
        >>> c2 = Case(question_id=2, expected=frozenset({20}), retrieved=(21, 22))
        >>> recall_at_k([c1, c2], k=1)
        0.5
    """
    if type(k) is not int or isinstance(k, bool) or k < 1:
        raise ValueError(f"k must be at least 1, got {k}")
    valid_cases = scorable(cases)
    if not valid_cases:
        raise ValueError("No scorable cases available to compute recall_at_k")

    hits = 0
    for case in valid_cases:
        rank = first_rank(case)
        if rank is not None and rank <= k:
            hits += 1
    return hits / len(valid_cases)


# @feature F4.6 mrr - compute Mean Reciprocal Rank across scorable retrieval cases
# @tests   backend/tests/f4_retrieval/test_metrics.py
# @demo    make demo F=F4.6
def mrr(cases: Iterable[Case]) -> float:
    """Compute mean over scorable cases of 1/first_rank (0 when None).

    Inputs:
        cases: Iterable of Case objects.

    Outputs:
        Mean Reciprocal Rank as a float between 0.0 and 1.0.
        Raises ValueError if there are no scorable cases.

    Example:
        >>> c1 = Case(question_id=1, expected=frozenset({10}), retrieved=(10, 11))
        >>> c2 = Case(question_id=2, expected=frozenset({20}), retrieved=(21, 20))
        >>> mrr([c1, c2])
        0.75
    """
    valid_cases = scorable(cases)
    if not valid_cases:
        raise ValueError("No scorable cases available to compute mrr")

    total_reciprocal_rank = 0.0
    for case in valid_cases:
        rank = first_rank(case)
        if rank is not None:
            total_reciprocal_rank += 1 / rank
    return total_reciprocal_rank / len(valid_cases)


# @feature F4.6 metrics_report - build summary dict with count, Recall@k, and MRR
# @tests   backend/tests/f4_retrieval/test_metrics.py
# @demo    make demo F=F4.6
def metrics_report(cases: Iterable[Case], ks: Sequence[int] = (1, 3, 5)) -> dict[str, int | float]:
    """Build a summary dictionary with scorable count, Recall@k for each k, and MRR.

    Inputs:
        cases: Iterable of Case objects.
        ks: Sequence of cutoff ranks k for 'recall@<k>' keys (default (1, 3, 5)).

    Outputs:
        Dictionary with keys 'n', 'recall@<k>' for each k in ks, and 'mrr'.
        Raises ValueError if any k < 1 or if there are no scorable cases.

    Example:
        >>> c = Case(question_id=1, expected=frozenset({10}), retrieved=(10, 11, 12))
        >>> metrics_report([c], ks=(1, 3))
        {'n': 1, 'recall@1': 1.0, 'recall@3': 1.0, 'mrr': 1.0}
    """
    valid_cases = scorable(cases)
    report: dict[str, int | float] = {"n": len(valid_cases)}
    for k in ks:
        report[f"recall@{k}"] = recall_at_k(valid_cases, k)
    report["mrr"] = mrr(valid_cases)
    return report


def _demo() -> None:
    """Run a console demonstration on three toy cases (ranks 1, 3, and absent)."""
    toy_cases = [
        Case(question_id=1, expected=frozenset({10}), retrieved=(10, 11, 12)),
        Case(question_id=2, expected=frozenset({20}), retrieved=(21, 22, 20)),
        Case(question_id=3, expected=frozenset({30}), retrieved=(31, 32, 33)),
    ]
    print(metrics_report(toy_cases))


if __name__ == "__main__":
    _demo()
