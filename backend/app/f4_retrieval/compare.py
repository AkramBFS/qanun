"""Retrieval method comparison CLI across BM25, dense and hybrid (Feature F4.6)."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.common.config import get_settings, resolve_db_path
from app.common.db import connect
from app.common.models import RetrievedArticle
from app.common.repository import fetch_version_views
from app.common.textutil import detect_language
from app.f3_versions.version_manager import VersionManager
from app.f4_retrieval.bm25 import Bm25Retriever
from app.f4_retrieval.dense import (
    DenseRetriever,
    EmbedderUnavailable,
    EmbeddingsMissing,
    make_embedder,
)
from app.f4_retrieval.f4_6_metrics import Case, first_rank, metrics_report, recall_at_k
from app.f4_retrieval.fusion import HybridRetriever
from app.f4_retrieval.retriever import Retriever
from app.f7_eval.f7_3_testset import load_tests

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_QUESTIONS_PATH = REPO_ROOT / "data" / "questions" / "testset.json"
DEFAULT_OUT_PATH = REPO_ROOT / "docs" / "results" / "retrieval_comparison.md"
DEFAULT_VECTORS_PATH = REPO_ROOT / "data" / "embeddings" / "bge-m3.npz"
METHODS: tuple[str, ...] = ("bm25", "dense", "hybrid")
LEVELS: tuple[str, ...] = ("direct", "combined", "practical")
UNVERIFIED_ORIGIN_TEXTS: frozenset[str] = frozenset({"constitution-1996-extract"})


@dataclass(frozen=True)
class _MethodRun:
    """Result bundle for one retrieval method over all scorable questions."""

    name: str
    status: str | None
    cases: list[Case]
    hits_by_qid: dict[int, list[RetrievedArticle]]


def _build_retrievers(db_path: Path) -> dict[str, Retriever]:
    """Construct default bm25, dense and hybrid retrievers for db_path."""
    vm = VersionManager(db_path)
    bm25 = Bm25Retriever(db_path, version_manager=vm)
    dense = DenseRetriever(db_path, make_embedder(), DEFAULT_VECTORS_PATH, version_manager=vm)
    return {"bm25": bm25, "dense": dense, "hybrid": HybridRetriever([bm25, dense])}


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Parse CLI options for retrieval comparison."""
    parser = argparse.ArgumentParser(prog="python -m app.f4_retrieval.compare")
    parser.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS_PATH)
    parser.add_argument("--k", type=int, default=10)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_PATH)
    return parser.parse_args(argv)


def _classify_questions(
    questions: Sequence[dict[str, Any]],
    ref_map: dict[int, str] | None = None,
) -> tuple[list[dict[str, Any]], list[tuple[int, str, str]]]:
    """Split loaded questions into French scorable items and skipped (id, level, reason)."""
    scorable_qs: list[dict[str, Any]] = []
    skipped: list[tuple[int, str, str]] = []
    for item in questions:
        qid, level = int(item["id"]), str(item["level"])
        expected_vids = [int(v) for v in item["expected_version_ids"]]
        if detect_language(str(item["question"])) == "ar":
            skipped.append((qid, level, "not ingested yet"))
        elif item["as_of_date"] is not None:
            skipped.append((qid, level, "needs F3"))
        elif item["should_refuse"] or not expected_vids:
            skipped.append((qid, level, "should_refuse"))
        elif ref_map is not None and all(
            ref_map.get(v, "").split("#", 1)[0] in UNVERIFIED_ORIGIN_TEXTS for v in expected_vids
        ):
            skipped.append((qid, level, "unverified_origin"))
        else:
            scorable_qs.append(item)
    return scorable_qs, skipped


def _run_method(
    name: str,
    retriever: Retriever,
    questions: Sequence[dict[str, Any]],
    k: int,
) -> _MethodRun:
    """Evaluate one retriever over all scorable questions, catching missing embeddings."""
    cases: list[Case] = []
    hits_by_qid: dict[int, list[RetrievedArticle]] = {}
    for q in questions:
        try:
            hits = retriever.search(str(q["question"]), as_of=None, k=k, languages=None)
        except EmbeddingsMissing:
            return _MethodRun(name, "unavailable (embeddings missing)", [], {})
        except EmbedderUnavailable:
            return _MethodRun(name, "unavailable (embedder unavailable)", [], {})
        if name == "hybrid" and "dense" in getattr(retriever, "skipped", []):
            reason = getattr(retriever, "skip_reasons", {}).get("dense", "")
            status = (
                "unavailable (embedder unavailable)"
                if "EmbedderUnavailable" in reason
                else "unavailable (embeddings missing)"
            )
            return _MethodRun(name, status, [], {})
        qid = int(q["id"])
        hits_by_qid[qid] = hits
        cases.append(
            Case(
                question_id=qid,
                expected=frozenset(int(v) for v in q["expected_version_ids"]),
                retrieved=tuple(h.version_id for h in hits),
            )
        )
    return _MethodRun(name, None, cases, hits_by_qid)


def _resolve_ref_labels(db_path: Path, questions: Sequence[dict[str, Any]]) -> dict[int, str]:
    """Map expected version_ids to canonical <ref_key>#<number> strings via repository."""
    all_ids = sorted({int(v) for q in questions for v in q["expected_version_ids"]})
    if not all_ids:
        return {}
    conn = connect(db_path)
    try:
        views = fetch_version_views(conn, all_ids)
    finally:
        conn.close()
    ref_map = {view.version_id: view.ref for view in views}
    return {vid: ref_map.get(vid, f"#{vid}") for vid in all_ids}


def _display_path(path: Path) -> str:
    """Return POSIX path relative to REPO_ROOT when possible, else str(path)."""
    try:
        return path.resolve().relative_to(REPO_ROOT.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _overall_table(runs: dict[str, _MethodRun]) -> list[str]:
    """Render Overall Metrics Markdown table using f4_6_metrics.metrics_report."""
    lines = [
        "## Overall Metrics",
        "",
        "| Method | n | Hit@1 | Hit@3 | Hit@5 | MRR |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for name in METHODS:
        run = runs[name]
        if run.status is not None:
            lines.append(f"| {name} | 0 | {run.status} | - | - | - |")
        elif not run.cases:
            lines.append(f"| {name} | 0 | - | - | - | - |")
        else:
            rep = metrics_report(run.cases, ks=(1, 3, 5))
            lines.append(
                f"| {name} | {rep['n']} | {rep['recall@1']:.3f} | "
                f"{rep['recall@3']:.3f} | {rep['recall@5']:.3f} | {rep['mrr']:.3f} |"
            )
    return lines


def _level_table(runs: dict[str, _MethodRun], questions: Sequence[dict[str, Any]]) -> list[str]:
    """Render Hit@5 breakdown by question level and method."""
    qids_by_level = {lvl: {int(q["id"]) for q in questions if q["level"] == lvl} for lvl in LEVELS}
    lines = [
        "",
        "## Metrics by Level",
        "",
        "| Level | Method | n | Hit@5 |",
        "| --- | --- | --- | --- |",
    ]
    for lvl in LEVELS:
        lvl_qids = qids_by_level[lvl]
        for name in METHODS:
            run = runs[name]
            if run.status is not None:
                lines.append(f"| {lvl} | {name} | {len(lvl_qids)} | {run.status} |")
                continue
            sub = [c for c in run.cases if c.question_id in lvl_qids]
            val = f"{recall_at_k(sub, 5):.3f}" if sub else "-"
            lines.append(f"| {lvl} | {name} | {len(sub)} | {val} |")
    return lines


def _skipped_section(skipped: Sequence[tuple[int, str, str]]) -> list[str]:
    """Render skipped question counts and reasons."""
    lines = ["", "## Skipped Questions", ""]
    if not skipped:
        lines.append("None (0 skipped).")
        return lines
    counts = Counter(reason for _, _, reason in skipped)
    summary = ", ".join(f"{reason}: {counts[reason]}" for reason in sorted(counts))
    lines.extend([f"Total skipped: {len(skipped)} ({summary})", ""])
    lines.extend(["| id | level | reason |", "| --- | --- | --- |"])
    for qid, lvl, reason in skipped:
        lines.append(f"| {qid} | {lvl} | {reason} |")
    return lines


def _appendix_section(
    questions: Sequence[dict[str, Any]],
    runs: dict[str, _MethodRun],
    ref_map: dict[int, str],
) -> list[str]:
    """Render per-question rank of first expected hit and top-3 refs per method."""
    lines = [
        "",
        "## Per-Question Appendix",
        "",
        "| id | level | expected refs | bm25 rank | bm25 top 3 | "
        "dense rank | dense top 3 | hybrid rank | hybrid top 3 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    cases_by = {name: {c.question_id: c for c in runs[name].cases} for name in METHODS}
    for q in questions:
        qid = int(q["id"])
        exp = ", ".join(ref_map[int(v)] for v in q["expected_version_ids"])
        cells = [str(qid), str(q["level"]), exp]
        for name in METHODS:
            run = runs[name]
            if run.status is not None:
                cells.extend(["-", "-"])
                continue
            rank = first_rank(cases_by[name][qid])
            top3 = ", ".join(h.ref for h in run.hits_by_qid[qid][:3]) or "-"
            cells.extend([str(rank) if rank is not None else "-", top3])
        lines.append("| " + " | ".join(c.replace("|", "\\|") for c in cells) + " |")
    return lines


def _render_report(
    questions_path: Path,
    questions: Sequence[dict[str, Any]],
    skipped: Sequence[tuple[int, str, str]],
    runs: dict[str, _MethodRun],
    ref_map: dict[int, str],
) -> str:
    """Assemble full deterministic Markdown retrieval comparison report."""
    header = (
        f"Generated by retrieval compare. Questions come from {_display_path(questions_path)} "
        "annotated by hand; no model call."
    )
    sections = [
        header,
        "",
        *_overall_table(runs),
        *_level_table(runs, questions),
        *_skipped_section(skipped),
        *_appendix_section(questions, runs, ref_map),
    ]
    return "\n".join(sections) + "\n"


# @feature F4.6  main - CLI entry point comparing BM25, dense and hybrid retrieval
# @tests   backend/tests/f4_retrieval/test_compare.py
# @demo    make demo F=F4.6
def main(argv: list[str] | None = None) -> int:
    """Compare bm25, dense and hybrid retrieval on annotated questions and write Markdown.

    Owner: Lead. Feature F4.6.
    Inputs: optional CLI args (--questions, --k, --out). Outputs: exit code 0 or 2.
    Example: main(["--questions", "data/questions/testset.json", "--k", "10"])
    """
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ns = _parse_args(argv)
    if isinstance(ns.k, bool) or not isinstance(ns.k, int) or not 1 <= ns.k <= 100:
        print(f"k must be an int from 1 to 100, got {ns.k!r}")
        return 2
    if not ns.questions.is_file():
        print(f"no question file: {ns.questions}")
        return 2
    try:
        questions = load_tests(ns.questions)
    except (ValueError, json.JSONDecodeError, OSError) as exc:
        print(str(exc))
        return 2
    db_path = resolve_db_path(get_settings())
    if not db_path.is_file():
        print("database not found: run python tools/run.py db-init and db-load")
        return 2
    all_ref_map = _resolve_ref_labels(db_path, questions)
    scorable_qs, skipped = _classify_questions(questions, ref_map=all_ref_map)
    retrievers = _build_retrievers(db_path)
    runs = {name: _run_method(name, retrievers[name], scorable_qs, ns.k) for name in METHODS}
    report = _render_report(ns.questions, scorable_qs, skipped, runs, all_ref_map)
    ns.out.parent.mkdir(parents=True, exist_ok=True)
    ns.out.write_text(report, encoding="utf-8", newline="\n")
    print(report, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
