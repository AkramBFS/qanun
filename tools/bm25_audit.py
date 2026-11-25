"""Run BM25 baseline, stop-word ablation, and prefix-stemming audits (Feature F4.1)."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.common.config import get_settings, resolve_db_path
from app.f4_retrieval import bm25 as bm25_mod
from app.f4_retrieval.f4_6_eval import (
    build_report,
    evaluate_retriever,
    report_to_markdown,
    save_report,
)
from app.f7_eval.f7_3_testset import load_tests

DEFAULT_TESTS = REPO_ROOT / "data" / "questions" / "pilot7.json"
DEFAULT_OUT = REPO_ROOT / "docs" / "measures"
DEFAULT_VARIANTS: tuple[str, ...] = (
    "bm25_before",
    "bm25_ablation_nostop",
    "bm25_ablation_keep_negations",
    "bm25_prefix5",
    "bm25_prefix6",
    "bm25_prefix7",
)
ALL_VARIANTS: tuple[str, ...] = (*DEFAULT_VARIANTS, "bm25_after_fix")


def _stopword_override(label: str, base: frozenset[str]) -> frozenset[str]:
    """Return the French stop-word set to use for a given audit variant."""
    if label == "bm25_ablation_nostop":
        return frozenset()
    if label == "bm25_ablation_keep_negations":
        return base - frozenset({"pas", "sans"})
    return base


def _prefix_len_for(label: str) -> int | None:
    """Return the prefix_len setting associated with a variant label."""
    if label.startswith("bm25_prefix"):
        return int(label.removeprefix("bm25_prefix"))
    return None


def _make_search_fn(
    db_path: Path, prefix_len: int | None
) -> Callable[[str, str | None, int], list[Any]]:
    """Build a retriever search callable passing prefix_len to Bm25Retriever."""
    retriever = bm25_mod.Bm25Retriever(db_path, prefix_len=prefix_len)
    return lambda query, as_of, k: retriever.search(query, as_of=as_of, k=k)


def _evaluate_with_override(
    label: str,
    tests: list[dict[str, Any]],
    db_path: Path,
    k_retrieve: int,
) -> tuple[list[Any], int | None, int]:
    """Run evaluate_retriever under temporary FRENCH_STOPWORDS override."""
    prefix_len = _prefix_len_for(label)
    orig_stopwords = bm25_mod.FRENCH_STOPWORDS
    override = _stopword_override(label, orig_stopwords)
    bm25_mod.FRENCH_STOPWORDS = override
    try:
        search_fn = _make_search_fn(db_path, prefix_len)
        cases = evaluate_retriever(search_fn, tests, k_retrieve=k_retrieve)
    finally:
        bm25_mod.FRENCH_STOPWORDS = orig_stopwords
    return cases, prefix_len, len(override)


# @feature F4.1  run_variant - runs one BM25 audit variant without overwriting existing files
# @tests   tools/tests/test_bm25_audit.py
# @demo    python tools/run.py bm25-audit --tests data/questions/pilot7.json
def run_variant(
    label: str,
    tests: list[dict[str, Any]],
    db_path: Path,
    out_dir: Path,
    *,
    k_retrieve: int = 20,
) -> tuple[dict[str, Any], bool]:
    """Run and save one BM25 variant, or skip if its output files already exist.

    Inputs: variant label, loaded test dicts, SQLite db_path, out_dir, k_retrieve.
    Outputs: (report_dict, created_bool). Never overwrites existing JSON/MD files.
    Example: report, created = run_variant("bm25_before", tests, db_path, out_dir)
    """
    if label not in ALL_VARIANTS:
        raise ValueError(f"Unknown variant {label!r}; expected one of {ALL_VARIANTS}")
    json_path = out_dir / f"{label}.json"
    md_path = out_dir / f"{label}.md"
    if json_path.exists() or md_path.exists():
        print(f"Skipping {label}: report already exists in {out_dir}")
        return json.loads(json_path.read_text(encoding="utf-8")), False
    cases, prefix_len, sw_count = _evaluate_with_override(
        label, tests, db_path, k_retrieve
    )
    info = {
        "retriever": "bm25",
        "variant": label,
        "db": str(db_path),
        "k_retrieve": k_retrieve,
        "prefix_len": prefix_len,
        "stopword_count": sw_count,
    }
    report = build_report(label, cases, tests, retriever_info=info)
    _ = report_to_markdown(report)
    save_report(report, out_dir, overwrite=False)
    return report, True


def _rank_cell(q: dict[str, Any]) -> str:
    """Format one per-question table cell as 'refuse', 1-based rank, or '-'."""
    if q["should_refuse"]:
        return "refuse"
    return str(q["rank_of_expected"]) if q["rank_of_expected"] is not None else "-"


# @feature F4.1  format_summary_table - formats metrics dicts and per-question ranks cleanly
# @tests   tools/tests/test_bm25_audit.py
# @demo    python tools/run.py bm25-audit --tests data/questions/pilot7.json
def format_summary_table(reports: Sequence[dict[str, Any]]) -> str:
    """Format compact comparison Markdown table using exact keys from report['metrics'].

    Inputs: sequence of evaluation report dicts returned by build_report.
    Outputs: Markdown table with metric dict keys and per-question first ranks.
    Example: md = format_summary_table([report])
    """
    if not reports:
        return ""
    metric_keys = list(reports[0]["metrics"].keys())
    qids = [int(q["id"]) for q in reports[0]["questions"]]
    headers = ["label", *metric_keys, *[f"Q{qid}" for qid in qids]]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for rep in reports:
        metrics = rep["metrics"]
        m_cells = [
            f"{val:.4f}" if isinstance(val, float) else str(val)
            for val in (metrics[k] for k in metric_keys)
        ]
        q_cells = [_rank_cell(q) for q in rep["questions"]]
        lines.append("| " + " | ".join([str(rep["label"]), *m_cells, *q_cells]) + " |")
    return "\n".join(lines)


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Parse CLI arguments for the BM25 audit runner."""
    parser = argparse.ArgumentParser(prog="python tools/bm25_audit.py")
    parser.add_argument("--tests", type=Path, default=DEFAULT_TESTS)
    parser.add_argument("--db", type=Path, default=None)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--k-retrieve", type=int, default=20)
    parser.add_argument(
        "--variants", nargs="+", choices=ALL_VARIANTS, default=list(DEFAULT_VARIANTS)
    )
    return parser.parse_args(argv)


# @feature F4.1  main - CLI entry point running BM25 audit variants
# @tests   tools/tests/test_bm25_audit.py
# @demo    python tools/run.py bm25-audit --tests data/questions/pilot7.json
def main(argv: list[str] | None = None) -> int:
    """Run configured BM25 audit variants, save reports, and print raw metrics dicts.

    Inputs: optional argv list. Outputs: exit code 0 on success, 1 on missing inputs.
    Example: main(["--tests", "data/questions/pilot7.json"])
    """
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ns = _parse_args(argv)
    if not ns.tests.is_file():
        print(f"Error: tests file not found: {ns.tests}", file=sys.stderr)
        return 1
    db_path = ns.db if ns.db is not None else resolve_db_path(get_settings())
    if not db_path.is_file():
        print(f"Error: database not found: {db_path}", file=sys.stderr)
        return 1
    tests = load_tests(ns.tests)
    reports: list[dict[str, Any]] = []
    for label in ns.variants:
        report, _created = run_variant(
            label, tests, db_path, ns.out, k_retrieve=ns.k_retrieve
        )
        print(f"{label}: {report['metrics']}")
        reports.append(report)
    print()
    print(format_summary_table(reports))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
