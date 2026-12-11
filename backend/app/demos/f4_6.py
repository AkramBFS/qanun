"""Offline console demo for Feature F4.6: Retrieval evaluation metrics."""

import sys

from app.f4_retrieval.f4_6_metrics import Case, metrics_report


def main(argv: list[str] | None = None) -> int:
    """Compute Recall@1/3/5 and MRR on a synthetic retrieval benchmark sample.

    Inputs: optional argv list (unused). Outputs: exit code 0.
    Example: main()
    """
    _ = argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    cases = [
        Case(
            question_id=1,
            expected=frozenset({10}),
            retrieved=(10, 11, 12),
            should_refuse=False,
        ),
        Case(
            question_id=2,
            expected=frozenset({20}),
            retrieved=(21, 20, 22),
            should_refuse=False,
        ),
        Case(
            question_id=3,
            expected=frozenset(),
            retrieved=(),
            should_refuse=True,
        ),
    ]
    report = metrics_report(cases, ks=(1, 3, 5))
    print(f"F4.6 synthetic retrieval report: {report}")
    print("F4.6 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
