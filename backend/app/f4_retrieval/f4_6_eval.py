"""Evaluation runner for legal retrieval engines (Feature F4.6)."""

from collections.abc import Callable, Iterable
from datetime import date
from typing import Any

from app.f4_retrieval.f4_6_metrics import Case, first_rank


# @feature F4.6  to_version_id - extracts integer version id from retriever result
# @tests   backend/tests/f4_retrieval/test_eval.py
# @demo    make demo F=F4.6
def to_version_id(result: Any) -> int:
    """Extract an integer article_version ID from a raw result item.

    Accepts an int, or an object/dict exposing version_id or id.

    Inputs:
        result: An int, an object with attribute version_id/id, or a dict.

    Outputs:
        The extracted version ID as an int. Raises ValueError if invalid.

    Example:
        >>> to_version_id(42)
        42
    """
    if type(result) is int and not isinstance(result, bool):
        return result
    if isinstance(result, dict):
        for key in ("version_id", "id", "article_version_id"):
            val = result.get(key)
            if type(val) is int and not isinstance(val, bool):
                return val
    for attr in ("version_id", "id", "article_version_id"):
        if hasattr(result, attr):
            val = getattr(result, attr)
            if type(val) is int and not isinstance(val, bool):
                return val
    raise ValueError(f"Cannot extract integer version_id from {result!r}")


# @feature F4.6  evaluate_retriever - runs retrieval evaluation across test questions
# @tests   backend/tests/f4_retrieval/test_eval.py
# @demo    make demo F=F4.6
def evaluate_retriever(
    search: Callable[[str, str | None, int], list[Any]],
    tests: Iterable[dict],
    k_retrieve: int = 20,
    today: str | None = None,
) -> list[Case]:
    """Evaluate a search function against test questions and produce Cases.

    Refusal questions are not searched and become should_refuse Cases.
    Search errors propagate without silent suppression.

    Inputs:
        search: Callable taking (query, as_of_date, k) returning result items.
        tests: Iterable of test question dictionaries.
        k_retrieve: Number of items to retrieve (default 20).
        today: Fallback ISO date string if question has no as_of_date.

    Outputs:
        List of Case instances ready for metric computation.

    Example:
        >>> q = {"id": 1, "question": "Q?", "expected_version_ids": [10], "should_refuse": False}
        >>> cases = evaluate_retriever(lambda q, d, k: [10], [q])
        >>> len(cases)
        1
    """
    default_date = today if today is not None else date.today().isoformat()
    cases: list[Case] = []
    for test in tests:
        qid = test["id"]
        expected = frozenset(test.get("expected_version_ids", []))
        if test.get("should_refuse", False):
            cases.append(
                Case(
                    question_id=qid,
                    expected=expected,
                    retrieved=(),
                    should_refuse=True,
                )
            )
            continue

        query = test["question"]
        as_of = test.get("as_of_date") or default_date
        raw_results = search(query, as_of, k_retrieve)
        retrieved = tuple(to_version_id(item) for item in raw_results)
        cases.append(
            Case(
                question_id=qid,
                expected=expected,
                retrieved=retrieved,
                should_refuse=False,
            )
        )
    return cases


# @feature F4.6  question_rows - builds detailed diagnostic rows for evaluated questions
# @tests   backend/tests/f4_retrieval/test_eval.py
# @demo    make demo F=F4.6
def question_rows(cases: Iterable[Case], tests: Iterable[dict]) -> list[dict]:
    """Produce detailed per-question diagnostic summary rows.

    Inputs:
        cases: Iterable of Case instances.
        tests: Iterable of corresponding test question dictionaries.

    Outputs:
        List of diagnostic dictionaries for reporting.

    Example:
        >>> c = Case(1, frozenset({10}), (10, 11))
        >>> t = {"id": 1, "level": "direct", "question": "Q?", "expected_version_ids": [10]}
        >>> rows = question_rows([c], [t])
        >>> rows[0]["hit_at_5"]
        True
    """
    tests_by_id = {t["id"]: t for t in tests}
    rows: list[dict] = []
    for case in cases:
        t = tests_by_id[case.question_id]
        rank = first_rank(case)
        hit_at_5: bool | None
        if case.should_refuse:
            hit_at_5 = None
        else:
            hit_at_5 = rank is not None and rank <= 5
        rows.append(
            {
                "id": case.question_id,
                "level": t.get("level", ""),
                "question": t.get("question", ""),
                "should_refuse": case.should_refuse,
                "expected_version_ids": list(t.get("expected_version_ids", [])),
                "top_retrieved": list(case.retrieved[:5]),
                "rank_of_expected": rank,
                "hit_at_5": hit_at_5,
            }
        )
    return rows
