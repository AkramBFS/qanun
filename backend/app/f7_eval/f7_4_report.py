"""Comparison report generator for retrieval evaluation runs (Feature F7.4)."""

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

REQUIRED_REPORT_KEYS: frozenset[str] = frozenset({"label", "metrics", "questions"})


# @feature F7.4  load_report - loads and validates a saved evaluation report JSON
# @tests   backend/tests/f7_eval/test_report.py
# @demo    make demo F=F7.4
def load_report(path: str | Path) -> dict[str, Any]:
    """Read a JSON evaluation report file and validate its top-level schema.

    Inputs:
        path: Path to the JSON report file.

    Outputs:
        Dictionary containing report contents.
        Raises ValueError if required keys are missing or root is not a dict.

    Example:
        >>> r = load_report("docs/measures/bm25_before.json")  # doctest: +SKIP
        >>> r["label"]
        'bm25_before'
    """
    file_path = Path(path)
    if not file_path.is_file():
        raise FileNotFoundError(f"Report file not found: {path}")

    content = file_path.read_text(encoding="utf-8-sig")
    try:
        data = json.loads(content)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in report {path}: {exc}") from exc

    if not isinstance(data, dict):
        raise ValueError(f"Report root must be a dict, got {type(data).__name__} in {path}")

    missing = [k for k in sorted(REQUIRED_REPORT_KEYS) if k not in data]
    if missing:
        raise ValueError(f"Report {path} is missing required key(s): {', '.join(missing)}")

    return data


# @feature F7.4  check_comparable - verifies reports share identical question IDs
# @tests   backend/tests/f7_eval/test_report.py
# @demo    make demo F=F7.4
def check_comparable(reports: Sequence[dict[str, Any]]) -> None:
    """Verify that reports are suitable for comparative evaluation.

    Requires at least two reports, unique labels, and exactly matching question IDs.

    Inputs:
        reports: Sequence of report dictionaries to compare.

    Outputs:
        None. Raises ValueError if reports cannot be compared.

    Example:
        >>> r1 = {"label": "a", "metrics": {}, "questions": [{"id": 1}]}
        >>> r2 = {"label": "b", "metrics": {}, "questions": [{"id": 1}]}
        >>> check_comparable([r1, r2])
    """
    if len(reports) < 2:
        raise ValueError("At least two reports are required for comparison")

    seen_labels: set[str] = set()
    for rep in reports:
        label = str(rep.get("label", ""))
        if label in seen_labels:
            raise ValueError(f"Duplicate report label found: {label!r}")
        seen_labels.add(label)

    base_ids = {q["id"] for q in reports[0].get("questions", [])}
    for rep in reports[1:]:
        rep_ids = {q["id"] for q in rep.get("questions", [])}
        if rep_ids != base_ids:
            diff = sorted(base_ids ^ rep_ids)
            label = rep.get("label", "<unknown>")
            raise ValueError(
                f"Reports are not comparable: label {label!r} has differing question ids {diff}"
            )


# @feature F7.4  delta_row - computes signed metric differences between two runs
# @tests   backend/tests/f7_eval/test_report.py
# @demo    make demo F=F7.4
def delta_row(
    before: dict[str, Any],
    after: dict[str, Any],
    ks: Sequence[int] = (1, 3, 5),
) -> dict[str, float]:
    """Compute (after - before) differences for each recall metric and MRR.

    Inputs:
        before: Baseline report dictionary.
        after: Comparison report dictionary.
        ks: Sequence of cutoff ranks k.

    Outputs:
        Dictionary mapping metric keys to signed differences rounded to 3 decimals.

    Example:
        >>> b = {"metrics": {"recall@1": 0.333, "mrr": 0.444}}
        >>> a = {"metrics": {"recall@1": 0.667, "mrr": 0.833}}
        >>> d = delta_row(b, a, ks=(1,))
        >>> d["recall@1"]
        0.334
    """
    bm = before.get("metrics", {})
    am = after.get("metrics", {})
    deltas: dict[str, float] = {}

    for k in ks:
        key = f"recall@{k}"
        deltas[key] = round(float(am.get(key, 0.0)) - float(bm.get(key, 0.0)), 3)

    deltas["mrr"] = round(float(am.get("mrr", 0.0)) - float(bm.get("mrr", 0.0)), 3)
    return deltas


# @feature F7.4  comparison_table - renders Markdown metrics table with Delta row
# @tests   backend/tests/f7_eval/test_report.py
# @demo    make demo F=F7.4
def comparison_table(
    reports: Sequence[dict[str, Any]],
    ks: Sequence[int] = (1, 3, 5),
) -> str:
    """Format comparative evaluation metrics as a Markdown summary table.

    Includes one row per report and a signed Delta row when comparing two reports.

    Inputs:
        reports: Sequence of report dictionaries.
        ks: Sequence of cutoff ranks k (default (1, 3, 5)).

    Outputs:
        Markdown table string.

    Example:
        >>> r1 = {"label": "b", "metrics": {"n": 1, "recall@1": 0.5, "mrr": 0.5}}
        >>> r2 = {"label": "a", "metrics": {"n": 1, "recall@1": 1.0, "mrr": 1.0}}
        >>> "Delta" in comparison_table([r1, r2])
        True
    """
    lines = [
        "| Config | n | Recall@1 | Recall@3 | Recall@5 (Hit@5) | MRR |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ]

    for rep in reports:
        lbl = rep.get("label", "-")
        m = rep.get("metrics", {})
        n = m.get("n", 0)
        r1 = float(m.get("recall@1", 0.0))
        r3 = float(m.get("recall@3", 0.0))
        r5 = float(m.get("recall@5", 0.0))
        mrr_val = float(m.get("mrr", 0.0))
        lines.append(f"| {lbl} | {n} | {r1:.3f} | {r3:.3f} | {r5:.3f} | {mrr_val:.3f} |")

    if len(reports) == 2:
        deltas = delta_row(reports[0], reports[1], ks=ks)
        dr1 = deltas.get("recall@1", 0.0)
        dr3 = deltas.get("recall@3", 0.0)
        dr5 = deltas.get("recall@5", 0.0)
        dmrr = deltas.get("mrr", 0.0)
        lines.append(
            f"| Delta ({reports[1].get('label')} - {reports[0].get('label')}) | - | "
            f"{dr1:+.3f} | {dr3:+.3f} | {dr5:+.3f} | {dmrr:+.3f} |"
        )

    return "\n".join(lines)


# @feature F7.4  question_changes - computes per-question rank changes between runs
# @tests   backend/tests/f7_eval/test_report.py
# @demo    make demo F=F7.4
def question_changes(
    before: dict[str, Any],
    after: dict[str, Any],
) -> list[dict[str, Any]]:
    """Determine per-question rank trajectory between two evaluation runs.

    Refusal questions are excluded. Status is exactly one of:
    'improved', 'worse', 'same', or 'still missing'.

    Inputs:
        before: Baseline report dictionary.
        after: Comparison report dictionary.

    Outputs:
        List of change dictionaries with id, question, rank_before, rank_after, status.

    Example:
        >>> q1 = {"id": 1, "question": "Q?", "rank_of_expected": 3, "should_refuse": False}
        >>> q2 = {"id": 1, "question": "Q?", "rank_of_expected": 1, "should_refuse": False}
        >>> changes = question_changes({"questions": [q1]}, {"questions": [q2]})
        >>> changes[0]["status"]
        'improved'
    """
    after_by_id = {q["id"]: q for q in after.get("questions", [])}
    changes: list[dict[str, Any]] = []

    for qb in before.get("questions", []):
        qid = qb["id"]
        qa = after_by_id.get(qid, {})

        if qb.get("should_refuse", False) or qa.get("should_refuse", False):
            continue

        rb = qb.get("rank_of_expected")
        ra = qa.get("rank_of_expected")

        status: str
        if rb is None and ra is None:
            status = "still missing"
        elif rb is None and ra is not None:
            status = "improved"
        elif rb is not None and ra is None:
            status = "worse"
        elif ra is not None and rb is not None:
            if ra < rb:
                status = "improved"
            elif ra > rb:
                status = "worse"
            else:
                status = "same"

        changes.append(
            {
                "id": qid,
                "question": qb.get("question", ""),
                "rank_before": rb,
                "rank_after": ra,
                "status": status,
            }
        )

    return changes


# @feature F7.4  changes_to_markdown - formats per-question changes as Markdown table
# @tests   backend/tests/f7_eval/test_report.py
# @demo    make demo F=F7.4
def changes_to_markdown(changes: Sequence[dict[str, Any]]) -> str:
    """Format per-question rank changes as a Markdown table.

    Inputs:
        changes: Sequence of change dictionaries from question_changes.

    Outputs:
        Markdown table string.

    Example:
        >>> c = [{"id": 1, "question": "Q?", "rank_before": 3, "rank_after": 1, "status": "ok"}]
        >>> "| ok |" in changes_to_markdown(c)
        True
    """
    lines = [
        "| ID | Question | Rank Before | Rank After | Status |",
        "| :--- | :--- | :--- | :--- | :--- |",
    ]

    for item in changes:
        qid = item["id"]
        q_text = item.get("question", "-") or "-"
        rb_str = str(item["rank_before"]) if item.get("rank_before") is not None else "-"
        ra_str = str(item["rank_after"]) if item.get("rank_after") is not None else "-"
        status = item.get("status", "-")
        lines.append(f"| {qid} | {q_text} | {rb_str} | {ra_str} | {status} |")

    return "\n".join(lines)


# @feature F7.4  build_comparison_markdown - formats full comparison document
# @tests   backend/tests/f7_eval/test_report.py
# @demo    make demo F=F7.4
def build_comparison_markdown(
    before: dict[str, Any],
    after: dict[str, Any],
    ks: Sequence[int] = (1, 3, 5),
) -> str:
    """Build a comprehensive before/after comparison document in Markdown.

    Inputs:
        before: Baseline report dictionary.
        after: Comparison report dictionary.
        ks: Sequence of cutoff ranks k (default (1, 3, 5)).

    Outputs:
        Formatted Markdown document string.

    Example:
        >>> b = {"label": "before", "date": "2026-01-01", "metrics": {}, "questions": []}
        >>> a = {"label": "after", "date": "2026-01-02", "metrics": {}, "questions": []}
        >>> doc = build_comparison_markdown(b, a)
        >>> "Comparison" in doc
        True
    """
    lbl_b = before.get("label", "Before")
    lbl_a = after.get("label", "After")
    date_b = before.get("date", "-")
    date_a = after.get("date", "-")

    table_md = comparison_table([before, after], ks=ks)
    changes = question_changes(before, after)
    changes_md = changes_to_markdown(changes)

    lines = [
        f"# Retrieval Comparison: {lbl_a} vs {lbl_b}",
        "",
        f"- **Baseline (Before)**: `{lbl_b}` ({date_b})",
        f"- **Comparison (After)**: `{lbl_a}` ({date_a})",
        "",
        "## Summary Metrics",
        "",
        table_md,
        "",
        "## Per-Question Changes",
        "",
        changes_md,
    ]
    return "\n".join(lines)


# @feature F7.4  main - CLI entry point for evaluation run comparison
# @tests   backend/tests/f7_eval/test_report.py
# @demo    make demo F=F7.4
def main(argv: list[str] | None = None) -> int:
    """Run comparison report CLI comparing two evaluation runs.

    Inputs:
        argv: Optional command-line arguments.

    Outputs:
        Exit code 0 on success, non-zero on failure.

    Example:
        >>> main(["--help"])  # doctest: +SKIP
        0
    """
    parser = argparse.ArgumentParser(prog="python -m app.f7_eval.f7_4_report")
    parser.add_argument("--before", required=True, type=Path, help="Path to baseline report JSON")
    parser.add_argument("--after", required=True, type=Path, help="Path to after-fix report JSON")
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("docs/measures/comparison.md"),
        help="Output Markdown file path",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite output file if it exists",
    )

    args = parser.parse_args(argv)

    if not args.before.is_file():
        print(f"Error: before report not found: {args.before}", file=sys.stderr)
        return 1
    if not args.after.is_file():
        print(f"Error: after report not found: {args.after}", file=sys.stderr)
        return 1

    try:
        before = load_report(args.before)
        after = load_report(args.after)
        check_comparable([before, after])
    except Exception as exc:
        print(f"Error validating reports: {exc}", file=sys.stderr)
        return 1

    out_path = args.out
    if out_path.exists() and not args.overwrite:
        print(
            f"Error: output file {out_path} already exists and --overwrite is False",
            file=sys.stderr,
        )
        return 1

    out_path.parent.mkdir(parents=True, exist_ok=True)
    report_md = build_comparison_markdown(before, after) + "\n"
    out_path.write_text(report_md, encoding="utf-8")

    print(f"Comparison report saved to {out_path}:")
    print(report_md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
