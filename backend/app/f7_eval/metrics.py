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
    if not isinstance(k, int) or isinstance(k, bool) or k < 1:
        raise ValueError(f"k must be an integer >= 1, got {k!r}")
    if not expected:
        return 0.0
    expected_set = set(expected)
    for ref in retrieved[:k]:
        if ref in expected_set:
            return 1.0
    return 0.0


# @feature F7.3  recall_at_k - fraction of expected refs found within the first k hits
# @tests   backend/tests/f7_eval/test_contracts.py
# @demo    make demo F=F7.3
def recall_at_k(expected: Sequence[str], retrieved: Sequence[str], k: int) -> float:
    """Return the fraction of expected refs present in the first k retrieved refs.

    Owner: Moundji. Feature F7.3. Returns 0.0 when expected is empty. Raises ValueError if k < 1.
    Inputs: expected refs, retrieved refs, cutoff k >= 1. Outputs: float in [0.0, 1.0].
    Example: recall_at_k(["a#1", "a#2"], ["a#1"], 5)
    """
    if not isinstance(k, int) or isinstance(k, bool) or k < 1:
        raise ValueError(f"k must be an integer >= 1, got {k!r}")
    if not expected:
        return 0.0
    expected_set = set(expected)
    retrieved_set = set(retrieved[:k])
    return len(expected_set & retrieved_set) / len(expected_set)


# @feature F7.3  reciprocal_rank - inverse 1-based rank of first expected ref found
# @tests   backend/tests/f7_eval/test_contracts.py
# @demo    make demo F=F7.3
def reciprocal_rank(expected: Sequence[str], retrieved: Sequence[str]) -> float:
    """Return 1 / rank of the first expected ref in retrieved, or 0.0 if absent/empty.

    Owner: Moundji. Feature F7.3. Uses 1-based rank matching rank_of_first_expected.
    Inputs: expected refs, retrieved refs. Outputs: float in [0.0, 1.0].
    Example: reciprocal_rank(["fake-law#3"], ["fake-law#1", "fake-law#3"])
    """
    rank = rank_of_first_expected(expected, retrieved)
    return (1.0 / rank) if rank is not None else 0.0


# @feature F7.3  rank_of_first_expected - 1-based position of first relevant retrieved ref
# @tests   backend/tests/f7_eval/test_contracts.py
# @demo    make demo F=F7.3
def rank_of_first_expected(expected: Sequence[str], retrieved: Sequence[str]) -> int | None:
    """Return the 1-based rank of the first expected ref found in retrieved, or None.

    Owner: Moundji. Feature F7.3.
    Inputs: expected refs, retrieved refs. Outputs: positive 1-based integer or None.
    Example: rank_of_first_expected(["fake-law#3"], ["fake-law#1", "fake-law#3"])
    """
    if not expected:
        return None
    expected_set = set(expected)
    for rank, ref in enumerate(retrieved, start=1):
        if ref in expected_set:
            return rank
    return None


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
    q_by_id = {q.external_id: q for q in questions}

    skipped_count = 0
    scorable_count = 0
    hits_1 = 0
    hits_3 = 0
    hits_5 = 0
    rr_sum = 0.0

    refusal_total = 0
    refusal_correct = 0

    citations_total = 0
    citations_valid = 0

    for outcome in outcomes:
        if outcome.status == "skipped":
            skipped_count += 1
            continue

        q = q_by_id.get(outcome.external_id)
        is_refusal = q is not None and (
            q.should_refuse or len(q.expected_article_refs) == 0 or q.level == "out_of_scope"
        )

        if is_refusal:
            refusal_total += 1
            is_refused = outcome.refused is True or outcome.answer_status == "refused"
            if is_refused:
                refusal_correct += 1
            continue

        scorable_count += 1
        expected_refs = q.expected_article_refs if q is not None else []
        retrieved_refs = outcome.retrieved_refs

        if outcome.rank_of_expected is not None:
            rank = outcome.rank_of_expected
            if rank <= 1:
                hits_1 += 1
            if rank <= 3:
                hits_3 += 1
            if rank <= 5:
                hits_5 += 1
            rr_sum += 1.0 / rank
        else:
            hits_1 += int(hit_at_k(expected_refs, retrieved_refs, 1))
            hits_3 += int(hit_at_k(expected_refs, retrieved_refs, 3))
            hits_5 += int(hit_at_k(expected_refs, retrieved_refs, 5))
            rr_sum += reciprocal_rank(expected_refs, retrieved_refs)

        if outcome.citation_valid is not None:
            citations_total += 1
            if outcome.citation_valid:
                citations_valid += 1

    hit_at_1 = (hits_1 / scorable_count) if scorable_count > 0 else 0.0
    hit_at_3 = (hits_3 / scorable_count) if scorable_count > 0 else 0.0
    hit_at_5 = (hits_5 / scorable_count) if scorable_count > 0 else 0.0
    mrr_val = (rr_sum / scorable_count) if scorable_count > 0 else 0.0

    refusal_acc = (refusal_correct / refusal_total) if refusal_total > 0 else None
    citation_val = (citations_valid / citations_total) if citations_total > 0 else None

    return MetricSummary(
        n=scorable_count,
        hit_at_1=round(hit_at_1, 4),
        hit_at_3=round(hit_at_3, 4),
        hit_at_5=round(hit_at_5, 4),
        mrr=round(mrr_val, 4),
        skipped=skipped_count,
        refusal_accuracy=round(refusal_acc, 4) if refusal_acc is not None else None,
        citation_validity=round(citation_val, 4) if citation_val is not None else None,
    )
