"""Offline console demo for Feature F7.3: Evaluation metrics aggregation."""

import sys

from app.common.models import EvalQuestion, QuestionOutcome
from app.f7_eval.metrics import hit_at_k, reciprocal_rank, summarize


def main(argv: list[str] | None = None) -> int:
    """Compute Hit@k, MRR, and MetricSummary on synthetic QuestionOutcome records.

    Inputs: optional argv list (unused). Outputs: exit code 0.
    Example: main()
    """
    _ = argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    questions = [
        EvalQuestion(
            external_id="Q001",
            question="Question fictive ?",
            language="fr",
            level="direct",
            expected_article_refs=["fake-law#1"],
            should_refuse=False,
            split="dev",
        ),
        EvalQuestion(
            external_id="Q002",
            question="Question hors sujet ?",
            language="fr",
            level="out_of_scope",
            expected_article_refs=[],
            should_refuse=True,
            split="dev",
        ),
    ]
    outcomes = [
        QuestionOutcome(
            external_id="Q001",
            status="ok",
            retrieved_refs=["fake-law#1", "fake-law#2"],
            rank_of_expected=1,
            answer_status="answered",
            citation_valid=True,
            refused=False,
        ),
        QuestionOutcome(
            external_id="Q002",
            status="ok",
            retrieved_refs=[],
            rank_of_expected=None,
            answer_status="refused",
            citation_valid=None,
            refused=True,
        ),
    ]
    summary = summarize(outcomes, questions)
    print(
        f"F7.3 hit@1={hit_at_k(['fake-law#1'], ['fake-law#1'], 1):.2f} "
        f"rr={reciprocal_rank(['fake-law#1'], ['fake-law#1']):.2f}"
    )
    print(f"F7.3 summary={summary.model_dump()}")
    print("F7.3 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
