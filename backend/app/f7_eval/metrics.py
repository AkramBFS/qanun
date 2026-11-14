"""Evaluation metric contracts for retrieval, citations and refusals (Feature F7.3)."""

from collections.abc import Sequence

from app.common.models import EvalQuestion, MetricSummary, QuestionOutcome


# @feature F7.3  hit_at_k - binary indicator whether any expected ref appears in top k
# @tests   backend/tests/f7_eval/test_contracts.py
# @demo    make demo F=F7.3
def hit_at_k(expected: Sequence[str], retrieved: Sequence[str], k: int) -> float:
    """Return 1.0 when any expected ref appears in the first k retrieved refs, else 0.0.

    Owner: Moundji. Feature F7.3. Returns 0.0 when expected is empty. Raises ValueError if k < 1.
    Inputs: expected ref sequence, retrieved ref sequence, cutoff k >= 1. Outputs: 0.0 or 1.0.
    Example: hit_at_k(["fake-law#1"], ["fake-law#2", "fake-law#1"], 3)
    """
    raise NotImplementedError("hit_at_k: not implemented yet (Moundji, F7.3)")


# @feature F7.3  recall_at_k - fraction of expected refs found within the first k hits
# @tests   backend/tests/f7_eval/test_contracts.py
# @demo    make demo F=F7.3
def recall_at_k(expected: Sequence[str], retrieved: Sequence[str], k: int) -> float:
    """Return the fraction of expected refs present in the first k retrieved refs.

    Owner: Moundji. Feature F7.3. Returns 0.0 when expected is empty. Raises ValueError if k < 1.
    Inputs: expected refs, retrieved refs, cutoff k >= 1. Outputs: float in [0.0, 1.0].
    Example: recall_at_k(["a#1", "a#2"], ["a#1"], 5)
    """
    raise NotImplementedError("recall_at_k: not implemented yet (Moundji, F7.3)")


# @feature F7.3  reciprocal_rank - inverse 1-based rank of first expected ref found
# @tests   backend/tests/f7_eval/test_contracts.py
# @demo    make demo F=F7.3
def reciprocal_rank(expected: Sequence[str], retrieved: Sequence[str]) -> float:
    """Return 1 / rank of the first expected ref in retrieved, or 0.0 if absent/empty.

    Owner: Moundji. Feature F7.3. Uses 1-based rank matching rank_of_first_expected.
    Inputs: expected refs, retrieved refs. Outputs: float in [0.0, 1.0].
    Example: reciprocal_rank(["fake-law#3"], ["fake-law#1", "fake-law#3"])
    """
    raise NotImplementedError("reciprocal_rank: not implemented yet (Moundji, F7.3)")


# @feature F7.3  rank_of_first_expected - 1-based position of first relevant retrieved ref
# @tests   backend/tests/f7_eval/test_contracts.py
# @demo    make demo F=F7.3
def rank_of_first_expected(expected: Sequence[str], retrieved: Sequence[str]) -> int | None:
    """Return the 1-based rank of the first expected ref found in retrieved, or None.

    Owner: Moundji. Feature F7.3.
    Inputs: expected refs, retrieved refs. Outputs: positive 1-based integer or None.
    Example: rank_of_first_expected(["fake-law#3"], ["fake-law#1", "fake-law#3"])
    """
    raise NotImplementedError("rank_of_first_expected: not implemented yet (Moundji, F7.3)")


# @feature F7.3  summarize - aggregates QuestionOutcomes into MetricSummary statistics
# @tests   backend/tests/f7_eval/test_contracts.py
# @demo    make demo F=F7.3
def summarize(
    outcomes: Sequence[QuestionOutcome], questions: Sequence[EvalQuestion]
) -> MetricSummary:
    """Aggregate evaluation outcomes into hit@1/3/5, MRR, refusal_accuracy and validity.

    Owner: Moundji. Feature F7.3. Skipped outcomes are counted in skipped and excluded from
    every average; refusal questions are excluded from hit and MRR averages and scored in
    refusal_accuracy.
    """
    raise NotImplementedError("summarize: not implemented yet (Moundji, F7.3)")
