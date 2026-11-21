"""Evaluation runner for legal retrieval engines (Feature F4.6)."""

import json
import subprocess
from collections.abc import Callable, Iterable, Sequence
from datetime import date
from pathlib import Path
from typing import Any

from app.f4_retrieval.f4_6_metrics import Case, first_rank, metrics_report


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


def _get_git_commit() -> str | None:
    """Return HEAD commit hash if git is available, else None."""
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2,
        ).strip()
        return out if out else None
    except Exception:
        return None


# @feature F4.6  build_report - builds structured report dictionary from evaluation run
# @tests   backend/tests/f4_retrieval/test_eval.py
# @demo    make demo F=F4.6
def build_report(
    label: str,
    cases: list[Case],
    tests: list[dict],
    ks: Sequence[int] = (1, 3, 5),
    retriever_info: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Assemble evaluation cases and question details into a summary report.

    Inputs:
        label: Descriptive identifier for this evaluation run.
        cases: List of Case instances evaluated.
        tests: List of question dictionaries corresponding to cases.
        ks: Cutoff ranks for Recall@k metrics.
        retriever_info: Optional metadata about the tested retriever.

    Outputs:
        Deterministic, JSON-serializable report dictionary.

    Example:
        >>> c = [Case(1, frozenset({10}), (10,))]
        >>> t = [{"id": 1, "level": "direct", "question": "Q?", "expected_version_ids": [10]}]
        >>> rep = build_report("toy", c, t)
        >>> rep["metrics"]["recall@1"]
        1.0
    """
    return {
        "label": label,
        "date": date.today().isoformat(),
        "git_commit": _get_git_commit(),
        "retriever_info": retriever_info or {},
        "metrics": metrics_report(cases, ks),
        "questions": question_rows(cases, tests),
    }


# @feature F4.6  report_to_markdown - formats evaluation report as readable markdown
# @tests   backend/tests/f4_retrieval/test_eval.py
# @demo    make demo F=F4.6
def report_to_markdown(report: dict[str, Any]) -> str:
    """Format an evaluation report dictionary into human-readable Markdown.

    Inputs:
        report: Report dictionary produced by build_report.

    Outputs:
        Markdown string with summary metrics table and per-question table.

    Example:
        >>> m = {"n": 1, "recall@1": 1.0, "recall@3": 1.0, "recall@5": 1.0, "mrr": 1.0}
        >>> md = report_to_markdown({"label": "demo", "metrics": m, "questions": []})
        >>> "Recall@1" in md
        True
    """
    metrics = report.get("metrics", {})
    label = report.get("label", "Evaluation")
    n = metrics.get("n", 0)
    r1 = metrics.get("recall@1", 0.0)
    r3 = metrics.get("recall@3", 0.0)
    r5 = metrics.get("recall@5", 0.0)
    mrr_val = metrics.get("mrr", 0.0)

    lines = [
        f"# Retrieval Evaluation Report: {label}",
        "",
        "## Summary Metrics",
        "",
        "| Label | n | Recall@1 | Recall@3 | Recall@5 (Hit@5) | MRR |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
        f"| {label} | {n} | {r1:.3f} | {r3:.3f} | {r5:.3f} | {mrr_val:.3f} |",
        "",
        "## Per-Question Diagnostics",
        "",
        "| ID | Level | Expected IDs | Rank of Expected | Top-3 Retrieved |",
        "| :--- | :--- | :--- | :--- | :--- |",
    ]

    for q in report.get("questions", []):
        qid = q["id"]
        level = q.get("level", "-") or "-"
        expected_list = q.get("expected_version_ids", [])
        expected_str = ", ".join(str(i) for i in expected_list) if expected_list else "-"
        rank = q.get("rank_of_expected")
        rank_str = str(rank) if rank is not None else "-"
        top3 = q.get("top_retrieved", [])[:3]
        top3_str = ", ".join(str(i) for i in top3) if top3 else "-"
        lines.append(f"| {qid} | {level} | {expected_str} | {rank_str} | {top3_str} |")

    return "\n".join(lines)


# @feature F4.6  save_report - writes report to json and markdown files
# @tests   backend/tests/f4_retrieval/test_eval.py
# @demo    make demo F=F4.6
def save_report(
    report: dict[str, Any],
    out_dir: str | Path,
    *,
    overwrite: bool = False,
) -> tuple[str, str]:
    """Persist an evaluation report as both JSON and Markdown files.

    Inputs:
        report: Report dictionary produced by build_report.
        out_dir: Destination folder path.
        overwrite: When False, raises FileExistsError if target files exist.

    Outputs:
        Tuple of (json_path_str, markdown_path_str).

    Example:
        >>> r = {"label": "run", "metrics": {"n": 0}, "questions": []}
        >>> # save_report(r, "/tmp/out")
    """
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    label = report["label"]
    json_path = out_path / f"{label}.json"
    md_path = out_path / f"{label}.md"

    if not overwrite and (json_path.exists() or md_path.exists()):
        raise FileExistsError(
            f"Report file(s) for label {label!r} already exist in {out_path} and overwrite is False"
        )

    json_text = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    json_path.write_text(json_text, encoding="utf-8")

    md_text = report_to_markdown(report) + "\n"
    md_path.write_text(md_text, encoding="utf-8")

    return str(json_path), str(md_path)
