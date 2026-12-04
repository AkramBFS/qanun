"""DEV-only multilingual retrieval evaluation runner and stored-run reporter (F7.2)."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from datetime import date
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.common.app_logging import configure_logging
from app.common.config import get_settings, resolve_db_path
from app.common.db import connect
from app.common.llm_backends import CacheOnlyBackend
from app.common.llm_gateway import LLMGateway, make_gateway
from app.common.models import Analysis, EvalQuestion
from app.common.repository import list_qa_tests, llm_real_call_total
from app.f3_versions.version_manager import VersionManager
from app.f4_retrieval import f4_6_metrics as retrieval_metrics
from app.f4_retrieval.bm25 import Bm25Retriever
from app.f4_retrieval.dense import DenseRetriever, make_embedder
from app.f4_retrieval.fusion import HybridRetriever
from app.f5_reasoning.query_analyzer import QueryAnalyzer
from app.f7_eval.questions import load_questions_csv

DEFAULT_CHECK_CSV = REPO_ROOT / "data" / "questions" / "dev_multilingual_check.csv"
DEFAULT_VECTORS_PATH = REPO_ROOT / "data" / "embeddings" / "bge-m3.npz"
DEFAULT_RUNS_JSON = REPO_ROOT / "docs" / "results" / "multilingual_dev_runs.json"
DEFAULT_REPORT_MD = REPO_ROOT / "docs" / "results" / "multilingual_dev_eval.md"
_DEFAULT_TODAY = "2026-11-30"


def _intern_refs(
    expected_refs: Sequence[str],
    retrieved_refs: Sequence[str],
    pool: dict[str, int],
) -> tuple[frozenset[int], tuple[int, ...]]:
    """Map canonical '<ref_key>#<num>' strings to positive integers for f4_6_metrics."""

    def _idx(ref: str) -> int:
        if ref not in pool:
            pool[ref] = len(pool) + 1
        return pool[ref]

    return frozenset(_idx(r) for r in expected_refs), tuple(
        _idx(r) for r in retrieved_refs
    )


def _compute_metrics(
    items: Sequence[Mapping[str, Any]], *, include_dated: bool
) -> dict[str, Any]:
    """Compute Hit@1, Hit@3, Hit@5, and MRR using f4_6_metrics on stored per-question records."""
    pool: dict[str, int] = {}
    cases: list[retrieval_metrics.Case] = []
    for idx, row in enumerate(items, start=1):
        if row["should_refuse"]:
            continue
        if not include_dated and row["as_of_date"] is not None:
            continue
        exp_ids, ret_ids = _intern_refs(
            row["expected_refs"], row["retrieved_refs"], pool
        )
        cases.append(
            retrieval_metrics.Case(
                question_id=idx,
                expected=exp_ids,
                retrieved=ret_ids,
                should_refuse=False,
                skipped=False,
            )
        )
    valid = retrieval_metrics.scorable(cases)
    if not valid:
        return {"n": 0, "hit_at_1": 0.0, "hit_at_3": 0.0, "hit_at_5": 0.0, "mrr": 0.0}
    rep = retrieval_metrics.metrics_report(valid, ks=(1, 3, 5))
    return {
        "n": int(rep["n"]),
        "hit_at_1": round(float(rep["recall@1"]), 3),
        "hit_at_3": round(float(rep["recall@3"]), 3),
        "hit_at_5": round(float(rep["recall@5"]), 3),
        "mrr": round(float(rep["mrr"]), 3),
    }


def _first_rank(
    expected_refs: Sequence[str], retrieved_refs: Sequence[str]
) -> int | None:
    """Return 1-based rank of the first expected ref, or None if not retrieved."""
    if not expected_refs or not retrieved_refs:
        return None
    pool: dict[str, int] = {}
    exp_ids, ret_ids = _intern_refs(expected_refs, retrieved_refs, pool)
    return retrieval_metrics.first_rank(
        retrieval_metrics.Case(question_id=1, expected=exp_ids, retrieved=ret_ids)
    )


def _build_retrievers(db_path: Path, vectors_path: Path) -> dict[str, Any]:
    """Build real BM25, Dense, and Hybrid retrievers wired with VersionManager."""
    vm = VersionManager(db_path)
    bm25 = Bm25Retriever(db_path, version_manager=vm)
    embedder = make_embedder()
    dense = DenseRetriever(db_path, embedder, vectors_path, version_manager=vm)
    hybrid = HybridRetriever([bm25, dense])
    return {"bm25": bm25, "dense": dense, "hybrid": hybrid}


def _analyze_questions(
    analyzer: QueryAnalyzer,
    questions: Sequence[EvalQuestion],
    today: str,
) -> dict[str, dict[str, Any]]:
    """Run Q1 QueryAnalyzer (cached through LLMGateway) for each question."""
    out: dict[str, dict[str, Any]] = {}
    for q in questions:
        analysis: Analysis = analyzer.analyze(q.question, today=today)
        out[q.external_id] = {
            "question_language": analysis.question_language,
            "reply_language": analysis.reply_language,
            "search_query_fr": analysis.search_query_fr,
            "in_scope": analysis.in_scope,
            "scope_reason": analysis.scope_reason,
            "difficulty": analysis.difficulty,
        }
    return out


def _evaluate_slice(
    retriever: Any,
    questions: Sequence[EvalQuestion],
    analyses: Mapping[str, Mapping[str, Any]] | None,
    *,
    use_translation: bool,
    k: int = 10,
) -> dict[str, Any]:
    """Run retrieval over one DEV question slice and return stored per-question + metric results."""
    records: list[dict[str, Any]] = []
    for q in questions:
        q1 = analyses.get(q.external_id) if analyses else None
        query = q.question
        if use_translation and q1 and q1.get("search_query_fr"):
            query = str(q1["search_query_fr"])
        hits = retriever.search(query, as_of=q.as_of_date, k=k)
        refs = [h.ref for h in hits]
        rank = _first_rank(q.expected_article_refs, refs)
        records.append(
            {
                "external_id": q.external_id,
                "language": q.language,
                "level": q.level,
                "as_of_date": q.as_of_date,
                "should_refuse": q.should_refuse,
                "question": q.question,
                "search_query": query,
                "expected_refs": list(q.expected_article_refs),
                "retrieved_refs": refs[:k],
                "first_rank": rank,
                "q1": dict(q1) if q1 else None,
            }
        )
    return {
        "metrics_all_scorable": _compute_metrics(records, include_dated=True),
        "metrics_non_dated": _compute_metrics(records, include_dated=False),
        "items": records,
    }


def _evaluate_existing_dev_ar(
    retrievers: Mapping[str, Any],
    dev_ar: Sequence[EvalQuestion],
    analyses: Mapping[str, Mapping[str, Any]],
    k: int = 5,
) -> list[dict[str, Any]]:
    """Inspect retrieval behavior on the 3 existing DEV Arabic questions (diagnostic only)."""
    rows: list[dict[str, Any]] = []
    for q in dev_ar:
        q1 = analyses[q.external_id]
        query_fr = str(q1.get("search_query_fr") or q.question)
        raw_hits = [
            h.ref
            for h in retrievers["hybrid"].search(q.question, as_of=q.as_of_date, k=k)
        ]
        tr_hits = [
            h.ref
            for h in retrievers["hybrid"].search(query_fr, as_of=q.as_of_date, k=k)
        ]
        rows.append(
            {
                "external_id": q.external_id,
                "question": q.question,
                "q1_language": q1["question_language"],
                "q1_in_scope": q1["in_scope"],
                "search_query_fr": query_fr,
                "hybrid_raw_top5": raw_hits,
                "hybrid_translated_top5": tr_hits,
                "note": q.notes or "expected_article_refs not ingested yet",
            }
        )
    return rows


def _format_metric_table(
    title: str,
    runs: Mapping[str, Any],
    methods: Sequence[str],
    metric_key: str,
) -> list[str]:
    """Build one Markdown table of Hit@1, Hit@3, Hit@5, and MRR from stored runs."""
    ordered = [
        ("fr_raw", "Original FR (raw)"),
        ("en_raw", "EN raw (no translation)"),
        ("en_translated", "EN translated (Q1 search_query_fr)"),
        ("ar_raw", "AR raw (no translation)"),
        ("ar_translated", "AR translated (Q1 search_query_fr)"),
    ]
    lines = [
        f"## {title}",
        "",
        "| Run | Method | n | Hit@1 | Hit@3 | Hit@5 | MRR |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for key, label in ordered:
        for method in methods:
            m = runs[key][method][metric_key]
            lines.append(
                f"| {label} | {method} | {m['n']} | {m['hit_at_1']:.3f} | "
                f"{m['hit_at_3']:.3f} | {m['hit_at_5']:.3f} | {m['mrr']:.3f} |"
            )
    lines.append("")
    return lines


def _format_refusals_and_ar(payload: Mapping[str, Any]) -> list[str]:
    """Build refusal check and existing DEV Arabic diagnostic tables."""
    lines = [
        "## Out-of-Scope Refusal Check on DEV (Q020, Q022)",
        "",
        "| External ID | Lang | in_scope | scope_reason | search_query_fr |",
        "| --- | --- | --- | --- | --- |",
    ]
    for row in payload["refusal_checks"]:
        lines.append(
            f"| {row['external_id']} | {row['language']} | {row['in_scope']} | "
            f"{row['scope_reason'] or '-'} | {row['search_query_fr'] or '-'} |"
        )
    lines.extend(
        [
            "",
            "## Existing DEV Arabic Questions (Q026, Q028, Q030 — Diagnostic Only)",
            "",
            "Expected Arabic articles (`constitution-2020-ar`) are not ingested yet.",
            "",
            (
                "| ID | Q1 lang | in_scope | search_query_fr | Hybrid raw top-3 | "
                "Hybrid translated top-3 |"
            ),
            "| --- | --- | --- | --- | --- | --- |",
        ]
    )
    for row in payload["existing_dev_ar"]:
        raw3 = ", ".join(row["hybrid_raw_top5"][:3]) or "-"
        tr3 = ", ".join(row["hybrid_translated_top5"][:3]) or "-"
        lines.append(
            f"| {row['external_id']} | {row['q1_language']} | {row['q1_in_scope']} | "
            f"{row['search_query_fr']} | {raw3} | {tr3} |"
        )
    lines.append("")
    return lines


def _format_markdown(payload: Mapping[str, Any]) -> str:
    """Render a concise Markdown evaluation report strictly from stored JSON run data."""
    runs = payload["runs"]
    lines = [
        "# Multilingual DEV-Only Retrieval Evaluation",
        "",
        "- **Split**: `dev` ONLY (never `heldout`).",
        (
            "- **Check set**: `data/questions/dev_multilingual_check.csv` "
            "(all EN/AR translations marked `UNREVIEWED` for Lead manual review)."
        ),
        "- **Stored runs JSON**: `docs/results/multilingual_dev_runs.json`.",
        f"- **Model**: `{payload['model']}` via `LLMGateway` (cached in SQLite `llm_cache`).",
        (
            f"- **Real LLM calls**: before={payload['real_calls_before']}, "
            f"after={payload['real_calls_after']}, delta={payload['real_calls_delta']}."
        ),
        "",
    ]
    lines.extend(
        _format_metric_table(
            "Hybrid Retrieval — All Scorable DEV Questions (n=13, matches EvalRunner)",
            runs,
            ("hybrid",),
            "metrics_all_scorable",
        )
    )
    lines.extend(
        _format_metric_table(
            "All Retrievers — Non-Dated Scorable DEV Questions (n=11)",
            runs,
            ("hybrid", "bm25", "dense"),
            "metrics_non_dated",
        )
    )
    lines.extend(_format_refusals_and_ar(payload))
    return "\n".join(lines)


def _make_eval_gateway(settings: Any, db_path: Path, *, cache_only: bool) -> LLMGateway:
    """Build an LLMGateway in real mode or cache-only replay mode."""
    if cache_only:
        opts = {
            "reasoning_effort": settings.llm_reasoning_effort,
            "native_schema": settings.llm_native_schema,
            "include_reasoning": False,
        }
        backend = CacheOnlyBackend(settings.llm_model, cache_options=opts)
        return make_gateway(settings=settings, db_path=db_path, backend=backend)
    return make_gateway(settings=settings, db_path=db_path)


def run_evaluation(
    *,
    db_path: Path,
    check_csv: Path,
    vectors_path: Path,
    out_json: Path,
    out_md: Path,
    cache_only: bool = False,
    today: str = _DEFAULT_TODAY,
) -> dict[str, Any]:
    """Execute the DEV-only multilingual evaluation and write stored JSON + Markdown reports."""
    settings = get_settings()
    conn = connect(db_path)
    try:
        real_before = llm_real_call_total(conn)
        dev_all = list_qa_tests(conn, split="dev")
        dev_fr = [q for q in dev_all if q.language == "fr"]
        dev_ar_existing = [q for q in dev_all if q.language == "ar"]

        check_all = load_questions_csv(check_csv)
        check_en = [q for q in check_all if q.language == "en"]
        check_ar = [q for q in check_all if q.language == "ar"]

        gateway = _make_eval_gateway(settings, db_path, cache_only=cache_only)
        analyzer = QueryAnalyzer(gateway)

        en_analyses = _analyze_questions(analyzer, check_en, today)
        ar_analyses = _analyze_questions(analyzer, check_ar, today)
        dev_ar_analyses = _analyze_questions(analyzer, dev_ar_existing, today)

        retrievers = _build_retrievers(db_path, vectors_path)
        runs: dict[str, dict[str, Any]] = {}
        slices = [
            ("fr_raw", dev_fr, None, False),
            ("en_raw", check_en, en_analyses, False),
            ("en_translated", check_en, en_analyses, True),
            ("ar_raw", check_ar, ar_analyses, False),
            ("ar_translated", check_ar, ar_analyses, True),
        ]
        for label, qs, q1_map, use_tr in slices:
            runs[label] = {
                method: _evaluate_slice(ret, qs, q1_map, use_translation=use_tr, k=10)
                for method, ret in retrievers.items()
            }

        refusal_checks = [
            {
                "external_id": q.external_id,
                "language": q.language,
                "in_scope": q1_map[q.external_id]["in_scope"],
                "scope_reason": q1_map[q.external_id]["scope_reason"],
                "search_query_fr": q1_map[q.external_id]["search_query_fr"],
            }
            for qs, q1_map in ((check_en, en_analyses), (check_ar, ar_analyses))
            for q in qs
            if q.should_refuse
        ]
        existing_ar_diag = _evaluate_existing_dev_ar(
            retrievers, dev_ar_existing, dev_ar_analyses
        )
        real_after = llm_real_call_total(conn)
    finally:
        conn.close()

    payload = {
        "generated_on": date.today().isoformat(),
        "split": "dev",
        "model": settings.llm_model,
        "cache_only": cache_only,
        "real_calls_before": real_before,
        "real_calls_after": real_after,
        "real_calls_delta": real_after - real_before,
        "runs": runs,
        "refusal_checks": refusal_checks,
        "existing_dev_ar": existing_ar_diag,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    out_md.write_text(_format_markdown(payload), encoding="utf-8")
    return payload


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for running the DEV-only multilingual retrieval evaluation."""
    configure_logging()
    parser = argparse.ArgumentParser(
        description="DEV-only multilingual retrieval evaluation"
    )
    parser.add_argument("--db", type=Path, default=None)
    parser.add_argument("--csv", type=Path, default=DEFAULT_CHECK_CSV)
    parser.add_argument("--vectors", type=Path, default=DEFAULT_VECTORS_PATH)
    parser.add_argument("--out-json", type=Path, default=DEFAULT_RUNS_JSON)
    parser.add_argument("--out-md", type=Path, default=DEFAULT_REPORT_MD)
    parser.add_argument("--cache-only", action="store_true")
    parser.add_argument("--today", type=str, default=_DEFAULT_TODAY)
    args = parser.parse_args(argv)

    db_path = args.db or resolve_db_path(get_settings())
    payload = run_evaluation(
        db_path=db_path,
        check_csv=args.csv,
        vectors_path=args.vectors,
        out_json=args.out_json,
        out_md=args.out_md,
        cache_only=args.cache_only,
        today=args.today,
    )
    print(_format_markdown(payload))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
