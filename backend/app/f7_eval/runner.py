"""Evaluation benchmark execution, persistence, and DB comparison (Feature F7.2)."""

from __future__ import annotations

import argparse
import copy
import json
import subprocess
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any, Literal

from app.common.app_logging import configure_logging
from app.common.config import Settings, get_settings, resolve_db_path
from app.common.db import connect
from app.common.llm_backends import CacheOnlyBackend
from app.common.llm_gateway import LLMGateway, make_gateway
from app.common.models import (
    Analysis,
    Answer,
    ArticleVersionView,
    AskRequest,
    CorpusLanguage,
    EvalQuestion,
    GeneratedAnswer,
    Language,
    MetricSummary,
    QuestionOutcome,
    RetrievedArticle,
    RuleTrace,
    RunConfig,
    RunReport,
)
from app.common.repository import (
    count_rows,
    fetch_qa_results,
    fetch_qa_run,
    insert_qa_results,
    insert_qa_run,
    list_qa_runs,
    list_qa_tests,
    resolve_qa_test_ids,
)
from app.f3_versions.version_manager import VersionManager
from app.f4_retrieval import f4_6_metrics as retrieval_metrics
from app.f4_retrieval.bm25 import Bm25Retriever
from app.f4_retrieval.dense import DenseRetriever, make_embedder
from app.f4_retrieval.fusion import HybridRetriever
from app.f4_retrieval.graph import GraphService
from app.f4_retrieval.ontology import OntologyService
from app.f4_retrieval.retriever import Retriever
from app.f5_reasoning.composer import AnswerComposer
from app.f5_reasoning.confidence import ConfidenceScorer
from app.f5_reasoning.generator import AnswerGenerator
from app.f5_reasoning.pipeline import AnswerPipeline, PipelineDeps, build_pipeline
from app.f5_reasoning.query_analyzer import QueryAnalyzer
from app.f5_reasoning.rule_engine import RuleEngine
from app.f5_reasoning.verifier import CitationVerifier
from app.f7_eval import f7_4_report
from app.f7_eval import metrics as f7_metrics
from app.f7_eval.questions import assign_split, import_questions, load_questions_csv

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_VECTORS_PATH = REPO_ROOT / "data" / "embeddings" / "bge-m3.npz"
DEFAULT_QUESTIONS_CSV = REPO_ROOT / "data" / "questions" / "test_set_v1.csv"
_QUOTA_ERROR_TYPES = frozenset({"QuotaExhausted", "DailyBudgetExceeded", "LLMConfigError"})
UNVERIFIED_ORIGIN_TEXTS: frozenset[str] = frozenset({"constitution-1996-extract"})


def _is_unverified_origin_question(q: EvalQuestion) -> bool:
    """Return True when all expected refs belong to texts marked unverified-origin."""
    return (
        not q.should_refuse
        and bool(q.expected_article_refs)
        and all(ref.split("#", 1)[0] in UNVERIFIED_ORIGIN_TEXTS for ref in q.expected_article_refs)
    )


class _TopKRetriever:
    """Adapter forwarding search() with the configured RunConfig.k."""

    def __init__(self, inner: Retriever, k: int) -> None:
        self._inner = inner
        self._k = k
        self.name = getattr(inner, "name", "retriever")
        self.skipped: list[str] = list(getattr(inner, "skipped", []))

    def search(
        self,
        query: str,
        *,
        as_of: str | None = None,
        k: int = 10,
        languages: tuple[CorpusLanguage, ...] | None = None,
    ) -> list[RetrievedArticle]:
        _ = k
        hits = self._inner.search(query, as_of=as_of, k=self._k, languages=languages)
        self.skipped = list(getattr(self._inner, "skipped", []))
        return hits


class _DisabledOntology(OntologyService):
    """Stub ontology adapter raising NotImplementedError when disabled by RunConfig."""

    def expand(self, query: str, *, language: Language = "fr", max_terms: int = 8) -> Any:
        _ = query, language, max_terms
        raise NotImplementedError("ontology expansion disabled by RunConfig")


class _DisabledGraph(GraphService):
    """Stub graph adapter raising NotImplementedError when disabled by RunConfig."""

    def expand(
        self, items: Sequence[RetrievedArticle], *, as_of: str | None = None
    ) -> list[RetrievedArticle]:
        _ = items, as_of
        raise NotImplementedError("graph expansion disabled by RunConfig")


class _DisabledAnalyzer(QueryAnalyzer):
    """Stub analyzer raising NotImplementedError when use_llm=False."""

    def analyze(self, question: str, *, today: str) -> Analysis:
        _ = question, today
        raise NotImplementedError("query analysis disabled (use_llm=False)")


class _DisabledGenerator(AnswerGenerator):
    """Stub generator raising NotImplementedError when use_llm=False."""

    def generate(
        self,
        question: str,
        analysis: Analysis,
        articles: Sequence[ArticleVersionView],
        *,
        trace: RuleTrace | None = None,
        failures: Sequence[str] = (),
    ) -> GeneratedAnswer:
        _ = question, analysis, articles, trace, failures
        raise NotImplementedError("answer generation disabled (use_llm=False)")


def _intern_refs(
    expected_refs: Sequence[str],
    retrieved_refs: Sequence[str],
    pool: dict[str, int],
) -> tuple[frozenset[int], tuple[int, ...]]:
    """Map canonical '<ref_key>#<num>' strings to positive integers for f4_6_metrics.Case."""

    def _idx(ref: str) -> int:
        if ref not in pool:
            pool[ref] = len(pool) + 1
        return pool[ref]

    return frozenset(_idx(r) for r in expected_refs), tuple(_idx(r) for r in retrieved_refs)


def _rank_expected(expected_refs: Sequence[str], retrieved_refs: Sequence[str]) -> int | None:
    """Compute 1-based rank of first expected ref using Moundji's f4_6_metrics.first_rank."""
    if not expected_refs or not retrieved_refs:
        return None
    pool: dict[str, int] = {}
    exp_ids, ret_ids = _intern_refs(expected_refs, retrieved_refs, pool)
    return retrieval_metrics.first_rank(
        retrieval_metrics.Case(question_id=1, expected=exp_ids, retrieved=ret_ids)
    )


def _retrieval_stats(
    outcomes: Sequence[QuestionOutcome],
    q_by_id: Mapping[str, EvalQuestion],
) -> tuple[int, float, float, float, float]:
    """Compute (n, r1, r3, r5, mrr) using Moundji's f4_6_metrics."""
    pool: dict[str, int] = {}
    cases = [
        retrieval_metrics.Case(
            question_id=idx,
            expected=_intern_refs(q_by_id[o.external_id].expected_article_refs, (), pool)[0],
            retrieved=_intern_refs((), o.retrieved_refs, pool)[1],
            should_refuse=q_by_id[o.external_id].should_refuse,
            skipped=(o.status != "ok"),
        )
        for idx, o in enumerate(outcomes, start=1)
    ]
    valid = retrieval_metrics.scorable(cases)
    if not valid:
        return 0, 0.0, 0.0, 0.0, 0.0
    rep = retrieval_metrics.metrics_report(valid, ks=(1, 3, 5))
    return (
        int(rep["n"]),
        float(rep["recall@1"]),
        float(rep["recall@3"]),
        float(rep["recall@5"]),
        float(rep["mrr"]),
    )


def _compute_summary(
    outcomes: Sequence[QuestionOutcome],
    questions: Sequence[EvalQuestion],
) -> MetricSummary:
    """Aggregate MetricSummary, delegating to F7.3 summarize or reusing F4.6 metrics."""
    try:
        return f7_metrics.summarize(outcomes, questions)
    except NotImplementedError:
        pass
    q_by_id = {q.external_id: q for q in questions}
    n_val, r1, r3, r5, mrr_val = _retrieval_stats(outcomes, q_by_id)
    skipped_cnt = sum(1 for o in outcomes if o.status == "skipped")
    ref_pairs = [
        (o, q_by_id[o.external_id]) for o in outcomes if o.status == "ok" and o.refused is not None
    ]
    ref_acc = (
        sum(1 for o, q in ref_pairs if o.refused == q.should_refuse) / len(ref_pairs)
        if ref_pairs
        else None
    )
    cit_vals = [
        o.citation_valid for o in outcomes if o.status == "ok" and o.citation_valid is not None
    ]
    cit_acc = sum(1 for v in cit_vals if v) / len(cit_vals) if cit_vals else None
    return MetricSummary(
        n=n_val,
        hit_at_1=r1,
        hit_at_3=r3,
        hit_at_5=r5,
        mrr=mrr_val,
        skipped=skipped_cnt,
        refusal_accuracy=ref_acc,
        citation_validity=cit_acc,
    )


def _stratify(
    outcomes: Sequence[QuestionOutcome],
    questions: Sequence[EvalQuestion],
) -> tuple[dict[str, MetricSummary], dict[str, MetricSummary]]:
    """Compute stratified MetricSummary maps by language and difficulty level."""
    o_by_id = {o.external_id: o for o in outcomes}
    by_lang = {
        lang: _compute_summary(
            [o_by_id[q.external_id] for q in questions if q.language == lang],
            [q for q in questions if q.language == lang],
        )
        for lang in sorted({q.language for q in questions})
    }
    by_level = {
        lvl: _compute_summary(
            [o_by_id[q.external_id] for q in questions if q.level == lvl],
            [q for q in questions if q.level == lvl],
        )
        for lvl in sorted({q.level for q in questions})
    }
    return by_lang, by_level


def _filter_questions(
    questions: Sequence[EvalQuestion],
    split: Literal["dev", "heldout", "all"],
) -> list[EvalQuestion]:
    """Filter EvalQuestions according to RunConfig.split."""
    return list(questions) if split == "all" else [q for q in questions if q.split == split]


def _quota_skip_reason(answer: Answer) -> str | None:
    """Return skip reason when an LLM stage failed due to quota/budget/offline miss."""
    for trace in answer.stages:
        if trace.status != "failed":
            continue
        err_type = trace.data.get("error_type")
        if err_type in _QUOTA_ERROR_TYPES:
            return str(err_type)
        msg = trace.summary.lower()
        if "quota" in msg or "daily budget" in msg or "offline cache" in msg:
            return "QuotaExhausted"
    return None


def _switch_to_cache_only(pipeline: AnswerPipeline, db_path: Path) -> AnswerPipeline:
    """Clone pipeline with CacheOnlyBackend so remaining cached questions still replay."""
    deps = pipeline.deps
    gw = deps.gateway
    backend = CacheOnlyBackend(
        model=gw._backend.model,
        cache_options=gw._backend.cache_options(),
        mode="real",
    )
    cache_gw = LLMGateway(backend, db_path=db_path, daily_requests=0)
    analyzer = copy.copy(deps.analyzer)
    if hasattr(analyzer, "gateway"):
        analyzer.gateway = cache_gw
    generator = copy.copy(deps.generator)
    if hasattr(generator, "gateway"):
        generator.gateway = cache_gw
    new_deps = replace(deps, gateway=cache_gw, analyzer=analyzer, generator=generator)
    cloned = AnswerPipeline(new_deps)
    cloned._settings = pipeline._settings
    cloned.clock = pipeline.clock
    return cloned


def _git_commit() -> str | None:
    """Return current HEAD SHA if git is available, else None."""
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], stderr=subprocess.DEVNULL, text=True, timeout=2
        ).strip()
        return out or None
    except Exception:
        return None


def _calc_accuracy(
    outcomes: Sequence[QuestionOutcome],
    questions: Sequence[EvalQuestion],
    details: Mapping[str, Mapping[str, Any]] | None,
) -> tuple[float | None, str]:
    """Compute calculation accuracy from Q5/derivation traces or return reason unavailable."""
    if not details:
        return None, "F5.4 rules/calculator waiting on F5.4"
    q_by_id = {q.external_id: q for q in questions}
    checked, correct = 0, 0
    for o in outcomes:
        if o.status != "ok":
            continue
        ans_raw = (details.get(o.external_id) or {}).get("answer") or {}
        q5 = next((s for s in (ans_raw.get("stages") or []) if s.get("stage") == "Q5"), None)
        if not q5 or q5.get("status") != "ok":
            continue
        results = [
            str(st.get("output", "")).strip()
            for st in (ans_raw.get("derivation") or [])
            if st.get("kind") == "result"
        ]
        expected = (q_by_id[o.external_id].expected_answer or "").strip()
        if results and expected:
            checked += 1
            correct += int(any(res and res in expected for res in results))
    if checked == 0:
        return None, "F5.4 rules/calculator waiting on F5.4"
    return correct / checked, ""


def _citation_reason(config: RunConfig, summary: MetricSummary) -> str:
    """Explain why citation_validity is None."""
    if not config.use_llm:
        return "use_llm=False (retrieval-only)"
    if summary.skipped > 0 and summary.n == 0:
        return "all LLM questions skipped (quota/cache miss)"
    return "Q6 generation or Q7 verifier unavailable/unverified"


def _fmt_metric(value: float | None, reason: str) -> str:
    """Format a metric value as 3-decimal float or 'not computable (reason)'."""
    return f"not computable ({reason})" if value is None else f"{value:.3f}"


def _build_qa_result_rows(
    outcomes: Sequence[QuestionOutcome],
    test_ids: Mapping[str, int],
    refusal_by_id: Mapping[str, bool],
    details_map: Mapping[str, Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Build parameter rows for repository.insert_qa_results."""
    rows: list[dict[str, Any]] = []
    for o in outcomes:
        det = details_map.get(o.external_id)
        payload = (
            dict(det)
            if det is not None
            else {
                "answer_status": o.answer_status,
                "should_refuse": refusal_by_id.get(o.external_id, False),
                "llm_calls": 0,
                "cached_calls": 0,
                "skip_reason": None,
            }
        )
        rows.append(
            {
                "test_id": test_ids[o.external_id],
                "retrieved_refs": o.retrieved_refs,
                "rank_of_expected": o.rank_of_expected,
                "answer_json": json.dumps(payload, ensure_ascii=False),
                "citation_valid": o.citation_valid,
                "refused": o.refused,
                "status": o.status,
                "score": o.score,
            }
        )
    return rows


# @feature F7.2  EvalRunner - runs end-to-end QA benchmarks, stores and compares runs
# @tests   backend/tests/f7_eval/test_runner.py
# @demo    make demo F=F7.2
class EvalRunner:
    """Benchmark runner executing retrieval or full AnswerPipeline evaluations.

    Owner: Lead. Feature F7.2.
    Inputs: db_path, mapping of named Retrievers, optional AnswerPipeline.
    Outputs: EvalRunner instance.
    Example: EvalRunner(db_path, {"bm25": bm25}, pipeline=None)
    """

    def __init__(
        self,
        db_path: Path,
        retrievers: Mapping[str, Retriever],
        pipeline: AnswerPipeline | None = None,
    ) -> None:
        """Store database path, retriever registry and optional QA pipeline."""
        self.db_path = Path(db_path)
        self.retrievers = dict(retrievers)
        self.pipeline = pipeline
        self._last_run_details: dict[str, dict[str, Any]] = {}
        self._last_run_meta: dict[str, Any] = {}

    def _resolve_retriever(self, name: str) -> Retriever:
        """Look up retriever by name, mapping hybrid_* variants to 'hybrid' when needed."""
        if name in self.retrievers:
            return self.retrievers[name]
        if name in ("hybrid_ontology", "hybrid_graph") and "hybrid" in self.retrievers:
            return self.retrievers["hybrid"]
        raise ValueError(
            f"Retriever {name!r} is not configured (available: {sorted(self.retrievers)})"
        )

    def _prepare_pipeline(self, config: RunConfig) -> AnswerPipeline:
        """Clone base pipeline with RunConfig retriever, k, and stage enable flags."""
        if isinstance(config.k, bool) or not 1 <= config.k <= 100:
            raise ValueError(f"config.k must be between 1 and 100, got {config.k!r}")
        base = self.pipeline or build_pipeline(Settings(db_path=str(self.db_path)))
        selected = _TopKRetriever(self._resolve_retriever(config.retriever), config.k)
        deps = base.deps
        new_deps = replace(
            deps,
            retriever=selected,
            ontology=(
                deps.ontology
                if config.retriever in ("hybrid_ontology", "hybrid_graph")
                else _DisabledOntology(deps.db_path)
            ),
            graph=(
                deps.graph if config.retriever == "hybrid_graph" else _DisabledGraph(deps.db_path)
            ),
            analyzer=deps.analyzer if config.use_llm else _DisabledAnalyzer(deps.gateway),
            generator=deps.generator if config.use_llm else _DisabledGenerator(deps.gateway),
        )
        run_pipe = AnswerPipeline(new_deps)
        run_pipe._settings = base._settings
        run_pipe.clock = base.clock
        return run_pipe

    def _eval_one(
        self,
        q: EvalQuestion,
        run_pipe: AnswerPipeline,
        config: RunConfig,
    ) -> tuple[QuestionOutcome, dict[str, Any], bool]:
        """Run one EvalQuestion through AnswerPipeline and build its QuestionOutcome."""
        answer = run_pipe.run(
            AskRequest(
                question=q.question,
                as_of_date=q.as_of_date,
                language=q.language,
                debug=True,
            )
        )
        retrieved_refs = [item.ref for item in answer.retrieved]
        rank = None if q.should_refuse else _rank_expected(q.expected_article_refs, retrieved_refs)
        skip_reason = _quota_skip_reason(answer) if config.use_llm else None
        outcome = _outcome_from_answer(q, answer, retrieved_refs, rank, skip_reason)
        detail = {
            "answer_status": answer.status,
            "should_refuse": q.should_refuse,
            "llm_calls": answer.llm_calls,
            "cached_calls": answer.cached_calls,
            "skip_reason": skip_reason,
            "answer": answer.model_dump(mode="json"),
        }
        return outcome, detail, (skip_reason is not None)

    # @feature F7.2  EvalRunner.run_all - evaluates RunConfig across EvalQuestions
    # @tests   backend/tests/f7_eval/test_runner.py
    # @demo    make demo F=F7.2
    def run_all(self, config: RunConfig, questions: Sequence[EvalQuestion]) -> RunReport:
        """Execute configured retriever/pipeline across questions and aggregate metrics.

        Owner: Lead. Feature F7.2. Guarantees stratified MetricSummary by language and level.
        Inputs: RunConfig and sequence of EvalQuestion. Outputs: RunReport.
        Example: runner.run_all(RunConfig(name="dev-bm25", retriever="bm25"), questions)
        """
        run_pipe = self._prepare_pipeline(config)
        selected_qs = _filter_questions(questions, config.split)
        outcomes: list[QuestionOutcome] = []
        details: dict[str, dict[str, Any]] = {}
        switched_offline = False
        for q in selected_qs:
            if _is_unverified_origin_question(q):
                outcome = QuestionOutcome(
                    external_id=q.external_id,
                    status="skipped",
                    retrieved_refs=[],
                    rank_of_expected=None,
                    citation_valid=None,
                    refused=None,
                )
                detail = {
                    "answer_status": "skipped",
                    "should_refuse": q.should_refuse,
                    "llm_calls": 0,
                    "cached_calls": 0,
                    "skip_reason": "unverified_origin (constitution-1996-extract)",
                    "answer": None,
                }
                outcomes.append(outcome)
                details[q.external_id] = detail
                continue
            outcome, detail, hit_quota = self._eval_one(q, run_pipe, config)
            outcomes.append(outcome)
            details[q.external_id] = detail
            if hit_quota and not switched_offline:
                run_pipe = _switch_to_cache_only(run_pipe, self.db_path)
                switched_offline = True
        summary = _compute_summary(outcomes, selected_qs)
        by_lang, by_level = _stratify(outcomes, selected_qs)
        self._last_run_details = details
        self._last_run_meta = {
            "llm_model": run_pipe.deps.gateway._backend.model,
            "llm_mode": run_pipe.deps.gateway._backend.mode,
            "offline_replay": (
                isinstance(run_pipe.deps.gateway._backend, CacheOnlyBackend) or switched_offline
            ),
            "git_commit": _git_commit(),
        }
        return RunReport(
            config=config,
            outcomes=outcomes,
            summary=summary,
            llm_calls=sum(int(d["llm_calls"]) for d in details.values()),
            run_id=None,
            by_language=by_lang,
            by_level=by_level,
        )

    # @feature F7.2  EvalRunner.store - persists RunReport into qa_run and qa_result tables
    # @tests   backend/tests/f7_eval/test_runner.py
    # @demo    make demo F=F7.2
    def store(self, report: RunReport) -> int:
        """Persist a completed RunReport and per-question outcomes into SQLite.

        Owner: Lead. Feature F7.2. Guarantees transactional write returning qa_run.id.
        Inputs: RunReport. Outputs: inserted run_id integer.
        Example: runner.store(report)
        """
        conn = connect(self.db_path)
        try:
            with conn:
                ext_ids = [o.external_id for o in report.outcomes]
                test_ids = resolve_qa_test_ids(conn, ext_ids)
                missing = [eid for eid in ext_ids if eid not in test_ids]
                if missing:
                    raise ValueError(f"Unknown qa_test external_id(s): {', '.join(missing)}")
                refusal_by_id = {q.external_id: q.should_refuse for q in list_qa_tests(conn)}
                cfg_payload = report.config.model_dump(mode="json")
                if self._last_run_meta:
                    cfg_payload["runtime"] = dict(self._last_run_meta)
                db_split = None if report.config.split == "all" else report.config.split
                run_id = insert_qa_run(
                    conn,
                    config_json=json.dumps(cfg_payload, ensure_ascii=False),
                    split=db_split,
                    llm_calls=report.llm_calls,
                    notes=report.config.notes,
                )
                rows = _build_qa_result_rows(
                    report.outcomes, test_ids, refusal_by_id, self._last_run_details
                )
                insert_qa_results(conn, run_id, rows)
                return run_id
        finally:
            conn.close()

    # @feature F7.2  EvalRunner.list_runs - lists stored evaluation runs from SQLite
    # @tests   backend/tests/f7_eval/test_runner.py
    # @demo    make demo F=F7.2
    def list_runs(
        self,
        *,
        split: Literal["dev", "heldout"] | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        """List stored evaluation runs newest-first from SQLite qa_run.

        Owner: Lead. Feature F7.2.
        Inputs: optional split filter ('dev' or 'heldout') and positive limit.
        Outputs: list of run summary dictionaries.
        Example: runner.list_runs(split="dev", limit=10)
        """
        conn = connect(self.db_path)
        try:
            return list_qa_runs(conn, split=split, limit=limit)
        finally:
            conn.close()

    def _load_run_bundle(
        self, run_id: int
    ) -> tuple[RunReport, list[EvalQuestion], dict[str, dict[str, Any]], dict[str, Any]]:
        """Load RunReport, EvalQuestions, per-question details and run metadata by run_id."""
        conn = connect(self.db_path)
        try:
            run_row = fetch_qa_run(conn, run_id)
            if run_row is None:
                raise KeyError(f"Evaluation run #{run_id} not found")
            result_rows = fetch_qa_results(conn, run_id)
        finally:
            conn.close()
        raw_cfg = dict(run_row["config"])
        runtime = raw_cfg.pop("runtime", {})
        config = RunConfig(**{k: v for k, v in raw_cfg.items() if k in RunConfig.model_fields})
        questions, outcomes, details = _rows_to_run_objects(result_rows)
        summary = _compute_summary(outcomes, questions)
        by_lang, by_level = _stratify(outcomes, questions)
        report = RunReport(
            config=config,
            outcomes=outcomes,
            summary=summary,
            llm_calls=run_row["llm_calls"],
            run_id=run_id,
            by_language=by_lang,
            by_level=by_level,
        )
        meta = {"started_at": run_row["started_at"], "runtime": runtime, "notes": run_row["notes"]}
        return report, questions, details, meta

    # @feature F7.2  EvalRunner.load_run - reloads one stored RunReport from SQLite
    # @tests   backend/tests/f7_eval/test_runner.py
    # @demo    make demo F=F7.2
    def load_run(self, run_id: int) -> RunReport:
        """Reload a stored RunReport and recompute summaries from SQLite qa_run/qa_result.

        Owner: Lead. Feature F7.2. Raises KeyError when run_id is absent.
        Inputs: integer run_id. Outputs: RunReport with run_id populated.
        Example: runner.load_run(1)
        """
        report, _, _, _ = self._load_run_bundle(run_id)
        return report

    # @feature F7.2  EvalRunner.compare_runs - compares two stored DB runs via F7.4
    # @tests   backend/tests/f7_eval/test_runner.py
    # @demo    make demo F=F7.2
    def compare_runs(self, before_run_id: int, after_run_id: int) -> str:
        """Compare two stored evaluation runs from SQLite using F7.4 comparison tables.

        Owner: Lead. Feature F7.2. Never types tables by hand; keeps dev and heldout separate.
        Inputs: before_run_id and after_run_id integers. Outputs: Markdown comparison str.
        Example: runner.compare_runs(1, 2)
        """
        rep_b, qs_b, det_b, meta_b = self._load_run_bundle(before_run_id)
        rep_a, qs_a, det_a, meta_a = self._load_run_bundle(after_run_id)
        if rep_b.config.split != rep_a.config.split:
            raise ValueError(
                f"Cannot compare runs with different splits: "
                f"{rep_b.config.split!r} vs {rep_a.config.split!r}"
            )
        splits = ("dev", "heldout") if rep_b.config.split == "all" else (rep_b.config.split,)
        sections = [
            _compare_split_section(
                sp,
                (before_run_id, rep_b, qs_b, det_b, meta_b),
                (after_run_id, rep_a, qs_a, det_a, meta_a),
            )
            for sp in splits
        ]
        return "\n\n".join(sections)


def _outcome_from_answer(
    q: EvalQuestion,
    answer: Answer,
    retrieved_refs: list[str],
    rank: int | None,
    skip_reason: str | None,
) -> QuestionOutcome:
    """Convert pipeline Answer into a QuestionOutcome."""
    if skip_reason is not None or answer.status == "error":
        return QuestionOutcome(
            external_id=q.external_id,
            status="skipped" if skip_reason is not None else "failed",
            retrieved_refs=retrieved_refs,
            rank_of_expected=rank,
            answer_status=answer.status,
            citation_valid=None,
            refused=None,
            score=None,
        )
    score: float | None = None
    if not q.should_refuse and q.expected_article_refs:
        score = 1.0 / rank if rank is not None else 0.0
    return QuestionOutcome(
        external_id=q.external_id,
        status="ok",
        retrieved_refs=retrieved_refs,
        rank_of_expected=rank,
        answer_status=answer.status,
        citation_valid=answer.verification.passed if answer.verification is not None else None,
        refused=(answer.status == "refused"),
        score=score,
    )


def _rows_to_run_objects(
    result_rows: Sequence[Mapping[str, Any]],
) -> tuple[list[EvalQuestion], list[QuestionOutcome], dict[str, dict[str, Any]]]:
    """Reconstruct EvalQuestion, QuestionOutcome, and detail dicts from DB rows."""
    questions: list[EvalQuestion] = []
    outcomes: list[QuestionOutcome] = []
    details: dict[str, dict[str, Any]] = {}
    for row in result_rows:
        payload = dict(row["answer_payload"] or {})
        questions.append(
            EvalQuestion(
                external_id=row["external_id"],
                question=row["question"],
                language=row["language"],
                level=row["level"],
                split=row["split"],
                expected_answer=row["expected_answer"],
                expected_article_refs=row["expected_article_refs"],
                as_of_date=row["as_of_date"],
                should_refuse=row["should_refuse"],
                annotated_by=row["annotated_by"],
                notes=row["notes"],
            )
        )
        outcomes.append(
            QuestionOutcome(
                external_id=row["external_id"],
                status=row["status"],
                retrieved_refs=row["retrieved_refs"],
                rank_of_expected=row["rank_of_expected"],
                answer_status=payload.get("answer_status"),
                citation_valid=row["citation_valid"],
                refused=row["refused"],
                score=row["score"],
            )
        )
        details[row["external_id"]] = payload
    return questions, outcomes, details


def _to_f7_4_dict(
    run_id: int,
    report: RunReport,
    outcomes: Sequence[QuestionOutcome],
    questions: Sequence[EvalQuestion],
    started_at: str,
) -> dict[str, Any]:
    """Convert a DB run slice into the report dictionary expected by f7_4_report."""
    summary = _compute_summary(outcomes, questions)
    q_by_id = {q.external_id: q for q in questions}
    return {
        "label": f"run#{run_id}:{report.config.name}",
        "date": started_at,
        "metrics": {
            "n": summary.n,
            "recall@1": summary.hit_at_1,
            "recall@3": summary.hit_at_3,
            "recall@5": summary.hit_at_5,
            "mrr": summary.mrr,
        },
        "questions": [
            {
                "id": o.external_id,
                "question": q_by_id[o.external_id].question,
                "rank_of_expected": o.rank_of_expected,
                "should_refuse": q_by_id[o.external_id].should_refuse,
            }
            for o in outcomes
        ],
    }


def _e2e_comparison_table(
    before_entry: tuple[str, RunReport, list[QuestionOutcome], list[EvalQuestion], dict[str, Any]],
    after_entry: tuple[str, RunReport, list[QuestionOutcome], list[EvalQuestion], dict[str, Any]],
) -> list[str]:
    """Render end-to-end citation, refusal, calculation, skipped and LLM call rows."""
    lines = [
        "",
        "## End-to-End Metrics",
        "",
        "| Run | Retriever | use_llm | Citation Validity | Refusal Accuracy | "
        "Calculation Accuracy | Skipped | Real LLM Calls |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | ---: | ---: |",
    ]
    for label, rep, outs, qs, det in (before_entry, after_entry):
        s = _compute_summary(outs, qs)
        calc, calc_rsn = _calc_accuracy(outs, qs, det)
        calls = sum(int((det.get(o.external_id) or {}).get("llm_calls", 0)) for o in outs)
        lines.append(
            f"| {label} | {rep.config.retriever} | {rep.config.use_llm} | "
            f"{_fmt_metric(s.citation_validity, _citation_reason(rep.config, s))} | "
            f"{_fmt_metric(s.refusal_accuracy, 'no evaluated questions')} | "
            f"{_fmt_metric(calc, calc_rsn)} | {s.skipped} | {calls} |"
        )
    return lines


def _compare_split_section(
    split: str,
    before: tuple[int, RunReport, list[EvalQuestion], dict[str, dict[str, Any]], dict[str, Any]],
    after: tuple[int, RunReport, list[EvalQuestion], dict[str, dict[str, Any]], dict[str, Any]],
) -> str:
    """Compare one split slice using Moundji's f7_4_report and append end-to-end metrics."""
    id_b, rep_b, qs_b, det_b, meta_b = before
    id_a, rep_a, qs_a, det_a, meta_a = after
    qs_b_sp = [q for q in qs_b if q.split == split]
    qs_a_sp = [q for q in qs_a if q.split == split]
    out_b = [o for o in rep_b.outcomes if o.external_id in {q.external_id for q in qs_b_sp}]
    out_a = [o for o in rep_a.outcomes if o.external_id in {q.external_id for q in qs_a_sp}]
    dict_b = _to_f7_4_dict(id_b, rep_b, out_b, qs_b_sp, str(meta_b["started_at"]))
    dict_a = _to_f7_4_dict(id_a, rep_a, out_a, qs_a_sp, str(meta_a["started_at"]))
    f7_4_report.check_comparable([dict_b, dict_a])
    md = f7_4_report.build_comparison_markdown(dict_b, dict_a)
    if split == "heldout":
        md = "### [HELD-OUT SPLIT — FINAL EVALUATION ONLY, DO NOT USE FOR TUNING]\n\n" + md
    e2e = _e2e_comparison_table(
        (dict_b["label"], rep_b, out_b, qs_b_sp, det_b),
        (dict_a["label"], rep_a, out_a, qs_a_sp, det_a),
    )
    return md + "\n" + "\n".join(e2e)


def _format_slice_table(title: str, col: str, slices: Mapping[str, MetricSummary]) -> list[str]:
    """Render a stratified Recall@k + MRR Markdown table by level or language."""
    reason = "no scorable retrieval questions"
    lines = [
        "",
        f"### {title}",
        "",
        f"| {col} | n | Recall@1 | Recall@3 | Recall@5 | MRR |",
        "| :--- | ---: | :--- | :--- | :--- | :--- |",
    ]
    for key, sub in slices.items():
        lines.append(
            f"| {key} | {sub.n} | {_fmt_metric(sub.hit_at_1 if sub.n else None, reason)} | "
            f"{_fmt_metric(sub.hit_at_3 if sub.n else None, reason)} | "
            f"{_fmt_metric(sub.hit_at_5 if sub.n else None, reason)} | "
            f"{_fmt_metric(sub.mrr if sub.n else None, reason)} |"
        )
    return lines


def _format_question_table(
    outcomes: Sequence[QuestionOutcome],
    questions: Sequence[EvalQuestion],
    details: Mapping[str, Mapping[str, Any]] | None,
) -> list[str]:
    """Render per-question outcomes Markdown table."""
    lines = [
        "",
        "### Per-Question Results",
        "",
        "| ID | Level | Lang | Status | Should Refuse | Refused | Rank | Citation Valid | "
        "LLM Calls | Top-3 Retrieved |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | ---: | :--- |",
    ]
    q_by_id = {q.external_id: q for q in questions}
    for o in outcomes:
        q = q_by_id[o.external_id]
        det = (details or {}).get(o.external_id, {})
        rk = str(o.rank_of_expected) if o.rank_of_expected is not None else "-"
        cit = "-" if o.citation_valid is None else str(o.citation_valid)
        ref = "-" if o.refused is None else str(o.refused)
        calls = int(det.get("llm_calls", 0))
        top3 = ", ".join(o.retrieved_refs[:3]) or "-"
        lines.append(
            f"| {o.external_id} | {q.level} | {q.language} | {o.status} | "
            f"{q.should_refuse} | {ref} | {rk} | {cit} | {calls} | {top3} |"
        )
    return lines


def _format_split_section(
    split_name: str,
    report: RunReport,
    questions: Sequence[EvalQuestion],
    outcomes: Sequence[QuestionOutcome],
    details: Mapping[str, Mapping[str, Any]] | None,
    started_at: str | None,
) -> list[str]:
    """Render one split section (dev or heldout) without mixing splits."""
    summary = _compute_summary(outcomes, questions)
    by_lang, by_level = _stratify(outcomes, questions)
    calc_acc, calc_reason = _calc_accuracy(outcomes, questions, details)
    cit_reason = _citation_reason(report.config, summary)
    det_map = details or {}
    cached = sum(int(det_map.get(o.external_id, {}).get("cached_calls", 0)) for o in outcomes)
    llm_total = (
        sum(int(det_map.get(o.external_id, {}).get("llm_calls", 0)) for o in outcomes)
        if details
        else report.llm_calls
    )
    skip_cnts = Counter(
        str((details or {}).get(o.external_id, {}).get("skip_reason") or "skipped")
        for o in outcomes
        if o.status == "skipped"
    )
    skip_note = ", ".join(f"{k}: {v}" for k, v in sorted(skip_cnts.items())) or "none"
    header = (
        "## [HELD-OUT] Held-out Split (FINAL — DO NOT USE FOR TUNING)"
        if split_name == "heldout"
        else "## Dev Split (held-out NOT evaluated)"
        if report.config.split == "dev"
        else "## Dev Split"
    )
    ret_rsn = "no scorable retrieval questions"
    lines = [
        header,
        "",
        f"- **Run ID**: {report.run_id if report.run_id is not None else 'unsaved'}",
        f"- **Name**: `{report.config.name}` | **Retriever**: `{report.config.retriever}` "
        f"| **k**: {report.config.k} | **use_llm**: `{report.config.use_llm}`",
        *(["- **Started**: " + started_at] if started_at else []),
        *(["- **Notes**: " + report.config.notes] if report.config.notes else []),
        "",
        "| Metric | Value |",
        "| :--- | :--- |",
        f"| Recall@1 | {_fmt_metric(summary.hit_at_1 if summary.n else None, ret_rsn)} |",
        f"| Recall@3 | {_fmt_metric(summary.hit_at_3 if summary.n else None, ret_rsn)} |",
        f"| Recall@5 (Hit@5) | {_fmt_metric(summary.hit_at_5 if summary.n else None, ret_rsn)} |",
        f"| MRR | {_fmt_metric(summary.mrr if summary.n else None, ret_rsn)} |",
        f"| Scorable retrieval n | {summary.n} |",
        f"| Citation validity | {_fmt_metric(summary.citation_validity, cit_reason)} |",
        f"| Refusal accuracy | {_fmt_metric(summary.refusal_accuracy, 'no evaluated questions')} |",
        f"| Calculation accuracy | {_fmt_metric(calc_acc, calc_reason)} |",
        f"| Real LLM calls | {llm_total} (cached hits: {cached}) |",
        f"| Skipped questions | {summary.skipped} ({skip_note}) |",
    ]
    lines.extend(_format_slice_table("By Level", "Level", by_level))
    lines.extend(_format_slice_table("By Language", "Language", by_lang))
    lines.extend(_format_question_table(outcomes, questions, details))
    return lines


# @feature F7.2  format_run_report - formats RunReport as Markdown with strict split separation
# @tests   backend/tests/f7_eval/test_runner.py
# @demo    make demo F=F7.2
def format_run_report(
    report: RunReport,
    questions: Sequence[EvalQuestion],
    *,
    details: Mapping[str, Mapping[str, Any]] | None = None,
    started_at: str | None = None,
) -> str:
    """Format a RunReport into Markdown separating dev and held-out splits explicitly.

    Inputs: RunReport, EvalQuestion sequence, optional per-question details and timestamp.
    Outputs: Markdown report string showing 'not computable' for unavailable metrics.
    Example: format_run_report(report, questions)
    """
    if report.config.split == "heldout":
        body = ["=== HELD-OUT EVALUATION REPORT (FINAL — DO NOT USE FOR TUNING) ===", ""]
    elif report.config.split == "all":
        body = ["=== COMBINED EVALUATION REPORT (DEV AND HELD-OUT SHOWN SEPARATELY) ===", ""]
    else:
        body = ["# Evaluation Report", ""]

    splits = ("dev", "heldout") if report.config.split == "all" else (report.config.split,)
    for sp in splits:
        sp_qs = [q for q in questions if q.split == sp]
        sp_ids = {q.external_id for q in sp_qs}
        sp_out = [o for o in report.outcomes if o.external_id in sp_ids]
        body.extend(_format_split_section(sp, report, sp_qs, sp_out, details, started_at))
        body.append("")
    return "\n".join(body).rstrip() + "\n"


# @feature F7.2  build_runner - constructs EvalRunner with configured retrievers and pipeline
# @tests   backend/tests/f7_eval/test_runner.py
# @demo    make demo F=F7.2
def build_runner(
    db_path: Path,
    *,
    settings: Settings | None = None,
    offline: bool = False,
) -> EvalRunner:
    """Build an EvalRunner with BM25, dense, hybrid retrievers and AnswerPipeline.

    Inputs: SQLite db_path, optional Settings, offline flag (uses CacheOnlyBackend).
    Outputs: configured EvalRunner instance.
    Example: build_runner(Path("data/db/jurideazor.sqlite"), offline=True)
    """
    cfg = settings if settings is not None else get_settings()
    resolved_db = Path(db_path)
    vm = VersionManager(resolved_db)
    bm25 = Bm25Retriever(resolved_db, version_manager=vm)
    dense = DenseRetriever(
        resolved_db, make_embedder(cfg), DEFAULT_VECTORS_PATH, version_manager=vm
    )
    hybrid = HybridRetriever([bm25, dense])
    retrievers: dict[str, Retriever] = {
        "bm25": bm25,
        "dense": dense,
        "hybrid": hybrid,
    }
    if offline:
        opts = {
            "reasoning_effort": cfg.llm_reasoning_effort,
            "native_schema": cfg.llm_native_schema,
            "include_reasoning": False,
        }
        gateway = LLMGateway(
            CacheOnlyBackend(cfg.llm_model, cache_options=opts, mode="real"),
            db_path=resolved_db,
            daily_requests=0,
        )
    else:
        gateway = make_gateway(cfg, db_path=resolved_db)
    deps = PipelineDeps(
        db_path=resolved_db,
        gateway=gateway,
        retriever=hybrid,
        version_manager=vm,
        ontology=OntologyService(resolved_db),
        graph=GraphService(resolved_db),
        analyzer=QueryAnalyzer(gateway),
        generator=AnswerGenerator(gateway),
        verifier=CitationVerifier(resolved_db),
        composer=AnswerComposer(),
        scorer=ConfidenceScorer(),
        rule_engine=RuleEngine(),
    )
    pipeline = AnswerPipeline(deps)
    pipeline._settings = cfg
    return EvalRunner(resolved_db, retrievers, pipeline=pipeline)


def _ensure_questions_seeded(db_path: Path, csv_path: Path) -> None:
    """Seed qa_test from test_set_v1.csv via F7.1 only if qa_test is currently empty."""
    conn = connect(db_path)
    try:
        empty = count_rows(conn, "qa_test") == 0
    finally:
        conn.close()
    if empty and csv_path.is_file():
        loaded = assign_split(load_questions_csv(csv_path))
        import_questions(db_path, loaded, replace=False)


def _format_runs_list(runs: Sequence[Mapping[str, Any]]) -> str:
    """Format stored qa_run rows as a Markdown table."""
    if not runs:
        return "No saved evaluation runs in database.\n"
    lines = [
        "| Run ID | Started | Name | Retriever | Split | use_llm | "
        "Total | OK | Skipped | Failed | LLM Calls |",
        "| ---: | :--- | :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in runs:
        cfg = r["config"]
        sp = r["split"] or cfg.get("split", "all")
        lines.append(
            f"| {r['id']} | {r['started_at']} | {cfg.get('name', '-')} | "
            f"{cfg.get('retriever', '-')} | {sp} | {cfg.get('use_llm', False)} | "
            f"{r['total_questions']} | {r['ok_count']} | {r['skipped_count']} | "
            f"{r['failed_count']} | {r['llm_calls']} |"
        )
    return "\n".join(lines) + "\n"


def _parse_cli_args(argv: list[str] | None) -> argparse.Namespace:
    """Parse CLI arguments for python -m app.f7_eval.runner."""
    parser = argparse.ArgumentParser(prog="python -m app.f7_eval.runner")
    parser.add_argument(
        "--retriever",
        choices=("bm25", "dense", "hybrid", "hybrid_ontology", "hybrid_graph"),
        default="bm25",
    )
    parser.add_argument("--split", choices=("dev", "heldout", "all"), default="dev")
    parser.add_argument("--allow-heldout", action="store_true")
    parser.add_argument("--k", type=int, default=10)
    parser.add_argument("--name", default=None)
    parser.add_argument("--notes", default=None)
    parser.add_argument("--use-llm", action="store_true")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--no-store", action="store_true")
    parser.add_argument("--db", type=Path, default=None)
    parser.add_argument("--questions-csv", type=Path, default=DEFAULT_QUESTIONS_CSV)
    parser.add_argument("--list", action="store_true", dest="list_runs")
    parser.add_argument("--show", type=int, default=None, metavar="RUN_ID")
    parser.add_argument("--compare", type=int, nargs=2, default=None, metavar=("BEFORE", "AFTER"))
    parser.add_argument("--out", type=Path, default=None)
    return parser.parse_args(argv)


def _write_or_print(text: str, out_path: Path | None) -> None:
    """Print output text and optionally write it to out_path."""
    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8", newline="\n")
    print(text, end="")


def _run_cli_eval(ns: argparse.Namespace, db_path: Path, runner: EvalRunner) -> int:
    """Execute an evaluation run from parsed CLI arguments."""
    if ns.split in ("heldout", "all") and not ns.allow_heldout:
        print(
            "Refusing held-out evaluation without explicit --allow-heldout flag.",
            file=sys.stderr,
        )
        return 2
    _ensure_questions_seeded(db_path, ns.questions_csv)
    conn = connect(db_path)
    try:
        questions = list_qa_tests(conn, split=None if ns.split == "all" else ns.split)
    finally:
        conn.close()
    if not questions:
        print("No evaluation questions found in qa_test.", file=sys.stderr)
        return 2
    cfg = RunConfig(
        name=ns.name or f"{ns.split}-{ns.retriever}",
        retriever=ns.retriever,
        split=ns.split,
        k=ns.k,
        use_llm=ns.use_llm,
        notes=ns.notes,
    )
    report = runner.run_all(cfg, questions)
    if not ns.no_store:
        report = report.model_copy(update={"run_id": runner.store(report)})
    _write_or_print(format_run_report(report, questions, details=runner._last_run_details), ns.out)
    return 0


# @feature F7.2  main - CLI entrypoint for running, listing and comparing evaluations
# @tests   backend/tests/f7_eval/test_runner.py
# @demo    make demo F=F7.2
def main(argv: list[str] | None = None) -> int:
    """Run, list, inspect, or compare end-to-end evaluations from SQLite.

    Owner: Lead. Feature F7.2. Defaults to dev split only; heldout requires --allow-heldout.
    Inputs: optional CLI argument list. Outputs: exit code 0 or 2 on bad args/missing DB.
    Example: main(["--retriever", "bm25", "--name", "dev-bm25"])
    """
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    configure_logging()
    ns = _parse_cli_args(argv)
    db_path = ns.db if ns.db is not None else resolve_db_path(get_settings())
    if not db_path.is_file():
        print("database not found: run python tools/run.py db-init and db-load", file=sys.stderr)
        return 2
    runner = build_runner(db_path, offline=ns.offline)
    if ns.list_runs:
        _write_or_print(_format_runs_list(runner.list_runs()), ns.out)
        return 0
    if ns.show is not None:
        try:
            rep, qs, det, meta = runner._load_run_bundle(ns.show)
        except KeyError as exc:
            print(str(exc), file=sys.stderr)
            return 2
        _write_or_print(
            format_run_report(rep, qs, details=det, started_at=str(meta["started_at"])), ns.out
        )
        return 0
    if ns.compare is not None:
        try:
            _write_or_print(runner.compare_runs(ns.compare[0], ns.compare[1]) + "\n", ns.out)
        except (KeyError, ValueError) as exc:
            print(str(exc), file=sys.stderr)
            return 2
        return 0
    return _run_cli_eval(ns, db_path, runner)


if __name__ == "__main__":
    raise SystemExit(main())
