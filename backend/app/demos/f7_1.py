"""Offline console demo for Feature F7.1: Evaluation test set loading and split."""

import sys
from collections import Counter
from pathlib import Path

from app.f7_eval.questions import assign_split, load_questions_csv


def main(argv: list[str] | None = None) -> int:
    """Load data/questions/test_set_v1.csv and print deterministic D-019 split counts.

    Inputs: optional argv list (unused). Outputs: exit code 0.
    Example: main()
    """
    _ = argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    csv_path = Path(__file__).resolve().parents[3] / "data" / "questions" / "test_set_v1.csv"
    questions = assign_split(load_questions_csv(csv_path))
    by_split = Counter(q.split for q in questions)
    by_level = Counter(q.level for q in questions)
    print(f"F7.1 loaded {len(questions)} questions; splits={dict(by_split)}")
    print(f"F7.1 levels={dict(by_level)}")
    print("F7.1 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
