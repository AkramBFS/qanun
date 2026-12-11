"""Offline console demo for Feature F7.4: Evaluation comparison report tables."""

import sys

from app.f7_eval.f7_4_report import comparison_table


def main(argv: list[str] | None = None) -> int:
    """Render a side-by-side Markdown comparison table for two synthetic evaluation runs.

    Inputs: optional argv list (unused). Outputs: exit code 0.
    Example: main()
    """
    _ = argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    run_a = {
        "name": "bm25_dev",
        "split": "dev",
        "testset_hash": "abc",
        "metrics": {"recall_at_1": 0.5, "recall_at_3": 0.7, "recall_at_5": 0.8, "mrr": 0.6},
        "cases": [],
    }
    run_b = {
        "name": "hybrid_dev",
        "split": "dev",
        "testset_hash": "abc",
        "metrics": {"recall_at_1": 0.7, "recall_at_3": 0.9, "recall_at_5": 0.95, "mrr": 0.8},
        "cases": [],
    }
    print(comparison_table([run_a, run_b]))
    print("F7.4 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
