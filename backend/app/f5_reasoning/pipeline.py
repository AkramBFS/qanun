"""End-to-end Q0..Q8 question-answering pipeline (Feature F5.5)."""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, TypeVar

from pydantic import ValidationError

from app.common.config import Settings, get_settings, resolve_db_path
from app.common.db import connect
from app.common.llm_gateway import LLMGateway, make_gateway
from app.common.llm_types import DailyBudgetExceeded, LLMError, PromptTooLarge, QuotaExhausted
from app.common.models import (
    Analysis,
    Answer,
    ArticleVersionView,
    AskRequest,
    ConfidenceSignals,
    GeneratedAnswer,
    Language,
    RetrievedArticle,
    StageTrace,
    VerificationReport,
)
from app.common.repository import fetch_version_views
from app.common.temporal import today_iso
from app.common.textutil import detect_language
from app.f3_versions.version_manager import VersionManager
from app.f4_retrieval.bm25 import Bm25Retriever
from app.f4_retrieval.graph import GraphService
from app.f4_retrieval.ontology import OntologyService
from app.f4_retrieval.retriever import Retriever
from app.f5_reasoning.composer import AnswerComposer
from app.f5_reasoning.confidence import ConfidenceScorer
from app.f5_reasoning.generator import AnswerGenerator
from app.f5_reasoning.query_analyzer import QueryAnalyzer
from app.f5_reasoning.rule_engine import RuleEngine
from app.f5_reasoning.verifier import CitationVerifier

STAGES: tuple[tuple[str, str, str], ...] = (
    ("Q0", "normalize", "F5.1"),
    ("Q1", "query_analysis", "F5.1"),
    ("Q2", "ontology_expansion", "F4.4"),
    ("Q3", "hybrid_retrieval", "F4.3"),
    ("Q4", "graph_expansion", "F4.5"),
    ("Q5", "rules_and_calculator", "F5.4"),
    ("Q6", "generation", "F5.2"),
    ("Q7", "verification", "F5.3"),
    ("Q8", "composition", "F5.5"),
)

_STAGE_META: dict[str, tuple[str, str, str]] = {entry[0]: entry for entry in STAGES}
_T = TypeVar("_T")


# @feature F5.5  PipelineDeps - immutable dependency bundle injected into AnswerPipeline
# @tests   backend/tests/f5_reasoning/test_contracts.py
# @demo    make demo F=F5.5
@dataclass(frozen=True)
class PipelineDeps:
    """Explicit dependency container wired into AnswerPipeline without global state.

    Owner: Lead. Feature F5.5.
    Inputs: database path, LLM gateway, retrieval, version, ontology, graph and F5 services.
    Outputs: frozen PipelineDeps instance.
    Example: PipelineDeps(db_path=..., gateway=..., ...)
    """

    db_path: Path
    gateway: LLMGateway
    retriever: Retriever
    version_manager: VersionManager
    ontology: OntologyService
    graph: GraphService
    analyzer: QueryAnalyzer
    generator: AnswerGenerator
    verifier: CitationVerifier
    composer: AnswerComposer
    scorer: ConfidenceScorer
    rule_engine: RuleEngine


@dataclass
class _RunCtx:
    """Mutable per-run execution state shared across private pipeline stages."""

    question: str
    language: Language
    as_of: str | None
    today_str: str
    cfg: Settings
    run_t0: float
    traces: dict[str, StageTrace] = field(default_factory=dict)
    analysis: Analysis | None = None
    items: list[RetrievedArticle] = field(default_factory=list)


def _merge_traces(first: StageTrace, second: StageTrace, summary: str) -> StageTrace:
    """Combine durations and gateway call counters across retry attempts of one stage."""
    return second.model_copy(
        update={
            "duration_ms": first.duration_ms + second.duration_ms,
            "llm_calls": first.llm_calls + second.llm_calls,
            "cached_calls": first.cached_calls + second.cached_calls,
            "summary": summary,
        }
    )


def _compute_signals(
    items: Sequence[RetrievedArticle],
    context: Sequence[ArticleVersionView],
    generated: GeneratedAnswer,
    report: VerificationReport,
    *,
    retried: bool,
) -> ConfidenceSignals:
    """Derive deterministic ConfidenceSignals from retrieval, context, and verification."""
    margin: float | None = None
    if len(items) >= 2 and items[0].score > 0:
        margin = (items[0].score - items[1].score) / items[0].score
    used_refs = {claim.ref for claim in generated.claims}
    cited_views = [view for view in context if view.ref in used_refs]
    return ConfidenceSignals(
        score_margin=margin,
        verifier_passed=report.passed,
        retried=retried,
        n_sources=len(used_refs),
        interpretation_only=bool(cited_views) and all(v.is_interpretation for v in cited_views),
        calculation_used=False,
        outside_snapshot=False,
    )


# @feature F5.5  AnswerPipeline - orchestrates Q0..Q8 deterministic/LLM answer stages
# @tests   backend/tests/f5_reasoning/test_pipeline.py
# @demo    make demo F=F5.5
class AnswerPipeline:
    """Walking-skeleton orchestrator running stages Q0 through Q8 in strict sequence.

    Owner: Lead. Feature F5.5.
    Inputs: deps (PipelineDeps).
    Outputs: AnswerPipeline instance.
    Example: AnswerPipeline(deps)
    """

    clock: Callable[[], float] = time.perf_counter

    def __init__(self, deps: PipelineDeps) -> None:
        """Store injected pipeline dependencies."""
        self.deps = deps
        self._settings: Settings | None = None

    def _get_settings(self) -> Settings:
        """Return injected Settings when wired by build_pipeline, else global settings."""
        return self._settings if self._settings is not None else get_settings()

    def _skip_trace(self, stage_id: str, reason: str) -> StageTrace:
        """Create a skipped StageTrace for a stage that was not executed."""
        sid, name, feature = _STAGE_META[stage_id]
        return StageTrace(stage=sid, name=name, feature=feature, status="skipped", summary=reason)

    def _stage(
        self,
        stage_id: str,
        fn: Callable[[], tuple[_T, str, dict[str, Any]]],
    ) -> tuple[_T | None, StageTrace, Exception | None]:
        """Run one stage, capturing timing, gateway delta, and graceful status."""
        sid, name, feature = _STAGE_META[stage_id]
        t0, before = self.clock(), self.deps.gateway.stats()
        value: _T | None = None
        err: Exception | None = None
        status, summary, data = "ok", "", {}
        try:
            value, summary, data = fn()
        except NotImplementedError as exc:
            err, status, summary = exc, "skipped", "not implemented yet"
        except LLMError as exc:
            err, status, summary = exc, "failed", str(exc) or type(exc).__name__
            data = {"error_type": type(exc).__name__}
        except Exception as exc:
            err, status, summary = exc, "failed", type(exc).__name__
        after = self.deps.gateway.stats()
        ms = max(0, int(round((self.clock() - t0) * 1000)))
        trace = StageTrace(
            stage=sid,
            name=name,
            feature=feature,
            status=status,
            duration_ms=ms,
            summary=summary,
            data=data,
            llm_calls=after["backend_calls"] - before["backend_calls"],
            cached_calls=after["cache_hits"] - before["cache_hits"],
        )
        return value, trace, err

    def _compose_step(self, ctx: _RunCtx, fn: Callable[[], Answer]) -> Answer:
        """Run Q8 composition inside _stage and record its StageTrace."""

        def _do() -> tuple[Answer, str, dict[str, Any]]:
            ans = fn()
            return ans, f"status={ans.status}, confidence={ans.confidence}", {}

        ans, trace, err = self._stage("Q8", _do)
        ctx.traces["Q8"] = trace
        if ans is not None:
            return ans
        return Answer(
            question=ctx.question,
            language=ctx.language,
            status="error",
            confidence="insufficient",
            refusal_reason=type(err).__name__ if err is not None else "composition error",
        )

    def _finalize(self, answer: Answer, ctx: _RunCtx) -> Answer:
        """Pad all 9 traces in order and set final timing and call-count fields."""
        ordered = [
            ctx.traces.get(sid) or self._skip_trace(sid, "not reached") for sid, _, _ in STAGES
        ]
        elapsed_ms = max(0, int(round((self.clock() - ctx.run_t0) * 1000)))
        return answer.model_copy(
            update={
                "question": ctx.question,
                "language": ctx.language,
                "as_of_date": ctx.as_of,
                "retrieved": list(ctx.items),
                "stages": ordered,
                "llm_calls": sum(t.llm_calls for t in ordered),
                "cached_calls": sum(t.cached_calls for t in ordered),
                "elapsed_ms": elapsed_ms,
            }
        )

    def _error_answer(self, ctx: _RunCtx, reason: str) -> Answer:
        """Build a finalized error Answer when retrieval or context loading fails."""
        err_ans = Answer(
            question=ctx.question,
            language=ctx.language,
            status="error",
            confidence="insufficient",
            refusal_reason=reason,
        )
        return self._finalize(err_ans, ctx)

    def _run_q0(
        self, request: AskRequest, traces: dict[str, StageTrace]
    ) -> tuple[str, Language, str | None]:
        """Run Q0 normalization, language detection, and initial as_of resolution."""
        fallback = (
            " ".join(request.question.split()),
            request.language or "fr",
            request.as_of_date,
        )

        def _norm() -> tuple[tuple[str, Language, str | None], str, dict[str, Any]]:
            q = " ".join(request.question.split())
            lang = request.language or detect_language(q)
            as_of = request.as_of_date
            return (q, lang, as_of), f"lang={lang}", {"language": lang, "as_of": as_of}

        res, trace, _ = self._stage("Q0", _norm)
        traces["Q0"] = trace
        return res if res is not None else fallback

    def _run_q1(self, ctx: _RunCtx) -> Analysis | None:
        """Run Q1 query analysis, tolerating stubs and failures."""

        def _analyze() -> tuple[Analysis, str, dict[str, Any]]:
            an = self.deps.analyzer.analyze(ctx.question, today=ctx.today_str)
            summary = f"in_scope={an.in_scope}, difficulty={an.difficulty}"
            return an, summary, {"in_scope": an.in_scope, "date_explicit": an.date_explicit}

        analysis, trace, _ = self._stage("Q1", _analyze)
        ctx.traces["Q1"] = trace
        return analysis

    def _run_q2(self, ctx: _RunCtx) -> list[str]:
        """Run Q2 ontology expansion, returning extra terms or [] when skipped."""

        def _expand() -> tuple[list[str], str, dict[str, Any]]:
            exp = self.deps.ontology.expand(ctx.question, language=ctx.language)
            terms = [t.term for t in exp.added_terms]
            return terms, f"{len(terms)} term(s)", {"added_terms": terms}

        terms, trace, _ = self._stage("Q2", _expand)
        ctx.traces["Q2"] = trace
        return terms or []

    def _run_q3(self, query: str, ctx: _RunCtx) -> tuple[list[RetrievedArticle] | None, str]:
        """Run Q3 retrieval, returning (items, '') or (None, failure_summary)."""

        def _search() -> tuple[list[RetrievedArticle], str, dict[str, Any]]:
            hits = self.deps.retriever.search(query, as_of=ctx.as_of, k=10, languages=None)
            top = f"{hits[0].score:.3f}" if hits else "none"
            data = {"query": query, "count": len(hits), "top_refs": [h.ref for h in hits[:3]]}
            return hits, f"{len(hits)} hit(s), top={top}", data

        items, trace, err = self._stage("Q3", _search)
        ctx.traces["Q3"] = trace
        if err is not None or items is None:
            return None, trace.summary or "retrieval failed"
        return items, ""

    def _load_context(
        self, items: Sequence[RetrievedArticle], limit: int
    ) -> list[ArticleVersionView]:
        """Fetch top N ArticleVersionView records through a short-lived connection."""
        conn = connect(self.deps.db_path)
        try:
            return fetch_version_views(conn, [item.version_id for item in items[:limit]])
        finally:
            conn.close()

    def _load_context_safe(self, ctx: _RunCtx) -> list[ArticleVersionView] | None:
        """Load ArticleVersionView context without letting DB errors escape run()."""
        try:
            return self._load_context(ctx.items, ctx.cfg.pipeline_context_articles)
        except Exception as exc:
            ctx.traces["Q3"] = ctx.traces["Q3"].model_copy(
                update={"status": "failed", "summary": type(exc).__name__}
            )
            return None

    def _post_q3_refusal(self, ctx: _RunCtx) -> str | None:
        """Return refusal reason key in strict order, or None to proceed."""
        if ctx.analysis is not None and not ctx.analysis.in_scope:
            return "out_of_scope"
        if not ctx.items:
            return "no_result"
        threshold = ctx.cfg.pipeline_min_top_score
        if threshold > 0 and ctx.items[0].score < threshold:
            return "threshold"
        return None

    def _run_q4_q5(self, ctx: _RunCtx) -> None:
        """Run Q4 graph expansion (trace only) and mark Q5 rules skipped."""

        def _graph() -> tuple[list[RetrievedArticle], str, dict[str, Any]]:
            added = self.deps.graph.expand(ctx.items, as_of=ctx.as_of)
            summary = f"{len(added)} addition(s); rank_by_norm: not wired yet"
            data = {
                "method": getattr(self.deps.retriever, "name", "bm25"),
                "as_of_date": ctx.as_of,
                "items": [i.model_dump() for i in ctx.items],
                "graph_additions": [a.model_dump() for a in added],
                "conflicts": [],
                "rank_by_norm": "not wired yet",
            }
            return added, summary, data

        _, ctx.traces["Q4"], _ = self._stage("Q4", _graph)
        ctx.traces["Q5"] = self._skip_trace("Q5", "not wired yet")

    def _generate_once(
        self,
        question: str,
        analysis: Analysis,
        context: Sequence[ArticleVersionView],
        failures: Sequence[str],
    ) -> tuple[GeneratedAnswer | None, list[ArticleVersionView], StageTrace, Exception | None]:
        """Run Q6 once, retrying with halved context once on PromptTooLarge."""

        def _call(
            ctx_views: Sequence[ArticleVersionView],
        ) -> tuple[GeneratedAnswer, str, dict[str, Any]]:
            gen = self.deps.generator.generate(
                question, analysis, ctx_views, trace=None, failures=failures
            )
            return gen, f"{len(gen.claims)} claim(s)", {"cannot_answer": gen.cannot_answer}

        gen, tr1, err1 = self._stage("Q6", lambda: _call(context))
        if not isinstance(err1, PromptTooLarge):
            return gen, list(context), tr1, err1
        shrunk = list(context[: max(1, len(context) // 2)])
        gen2, tr2, err2 = self._stage("Q6", lambda: _call(shrunk))
        note = f"{tr2.summary}; shrunk context {len(context)}->{len(shrunk)}"
        return gen2, shrunk, _merge_traces(tr1, tr2, note), err2

    def _verify_once(
        self,
        generated: GeneratedAnswer,
        context: Sequence[ArticleVersionView],
        as_of_str: str,
        attempt: int,
    ) -> tuple[VerificationReport | None, StageTrace, Exception | None]:
        """Run Q7 CitationVerifier once for the given attempt number."""

        def _call() -> tuple[VerificationReport, str, dict[str, Any]]:
            rep = self.deps.verifier.verify(
                generated, context=context, as_of=as_of_str, calc_outputs=(), attempt=attempt
            )
            state = "passed" if rep.passed else f"failed ({len(rep.failures)})"
            return rep, f"attempt {attempt}: {state}", {"passed": rep.passed}

        return self._stage("Q7", _call)

    def _run_q6_q7(
        self,
        ctx: _RunCtx,
        eff_analysis: Analysis,
        views: Sequence[ArticleVersionView],
    ) -> tuple[GeneratedAnswer, list[ArticleVersionView], VerificationReport, bool] | Answer:
        """Execute Q6 generation and Q7 verification with at most one retry."""
        gen, used, tr6, err6 = self._generate_once(ctx.question, eff_analysis, views, ())
        ctx.traces["Q6"] = tr6
        if gen is None:
            return self._degrade_q6(ctx, err6, tr6)
        rep, tr7, _ = self._verify_once(gen, used, ctx.as_of or ctx.today_str, 1)
        ctx.traces["Q7"] = tr7
        if rep is None:
            return self._degrade_q7(ctx, tr7)
        if rep.passed:
            return gen, used, rep, False
        gen2, used2, tr6_r, err6_r = self._generate_once(
            ctx.question, eff_analysis, used, rep.failures
        )
        ctx.traces["Q6"] = _merge_traces(tr6, tr6_r, f"2 attempts (retry); {tr6_r.summary}")
        if gen2 is None:
            return self._degrade_q6(ctx, err6_r, tr6_r)
        rep2, tr7_r, _ = self._verify_once(gen2, used2, ctx.as_of or ctx.today_str, 2)
        ctx.traces["Q7"] = _merge_traces(tr7, tr7_r, f"2 attempts; {tr7_r.summary}")
        if rep2 is None:
            return self._degrade_q7(ctx, tr7_r)
        return (gen2, used2, rep2, True) if rep2.passed else self._refuse_unverified(ctx, rep2)

    def _degrade_q6(self, ctx: _RunCtx, err: Exception | None, trace: StageTrace) -> Answer:
        """Return retrieval_only when Q6 is skipped or raises a model/output error."""
        if trace.status == "skipped":
            reason = "not_implemented"
        elif isinstance(err, (QuotaExhausted, DailyBudgetExceeded, LLMError)):
            reason = str(err)
        else:
            reason = trace.summary or "retrieval_only"
        return self._compose_step(
            ctx,
            lambda: self.deps.composer.retrieval_only(
                question=ctx.question,
                language=ctx.language,
                retrieved=ctx.items,
                reason=reason,
                stages=[],
            ),
        )

    def _degrade_q7(self, ctx: _RunCtx, trace: StageTrace) -> Answer:
        """Never show generated text when verifier is skipped or fails."""
        if trace.status == "skipped":
            return self._compose_step(
                ctx,
                lambda: self.deps.composer.retrieval_only(
                    question=ctx.question,
                    language=ctx.language,
                    retrieved=ctx.items,
                    reason="unverified",
                    stages=[],
                ),
            )
        return self._refuse_unverified(ctx, None)

    def _refuse_unverified(self, ctx: _RunCtx, report: VerificationReport | None) -> Answer:
        """Return unverified refusal Answer after verification fails."""
        ans = self._compose_step(
            ctx,
            lambda: self.deps.composer.refuse(
                question=ctx.question,
                reason="unverified",
                language=ctx.language,
                closest=ctx.items[:3],
                stages=[],
            ),
        )
        return ans.model_copy(update={"verification": report}) if report is not None else ans

    def _run_tail(self, ctx: _RunCtx) -> Answer:
        """Load context and execute Q4 through Q8."""
        views = self._load_context_safe(ctx)
        if views is None:
            return self._error_answer(ctx, ctx.traces["Q3"].summary)
        self._run_q4_q5(ctx)
        eff = (
            ctx.analysis.model_copy(update={"question_language": ctx.language})
            if ctx.analysis is not None
            else Analysis(question_language=ctx.language, in_scope=True, difficulty="direct")
        )
        outcome = self._run_q6_q7(ctx, eff, views)
        if isinstance(outcome, Answer):
            return self._finalize(outcome, ctx)
        gen, used_views, rep, retried = outcome
        sig = _compute_signals(ctx.items, used_views, gen, rep, retried=retried)
        ans = self._compose_step(
            ctx,
            lambda: self.deps.composer.compose(
                question=ctx.question,
                analysis=eff,
                generated=gen,
                verification=rep,
                context=used_views,
                retrieved=ctx.items,
                trace=None,
                signals=sig,
                stages=[],
            ),
        )
        return self._finalize(ans, ctx)

    # @feature F5.5  AnswerPipeline.run - executes Q0..Q8 for an AskRequest
    # @tests   backend/tests/f5_reasoning/test_pipeline.py
    # @demo    make demo F=F5.5
    def run(self, request: AskRequest, *, today: str | None = None) -> Answer:
        """Run Q0..Q8 in order and return Answer without raising for model failures.

        Owner: Lead. Feature F5.5. Guarantees: every stage appends a StageTrace;
        QuotaExhausted/DailyBudgetExceeded -> 'retrieval_only'; PromptTooLarge shortens
        context once; out_of_scope, low retrieval score, or two failed verifications ->
        'refused'; missing calculation facts -> 'needs_clarification'.
        Example: pipeline.run(AskRequest(question="Duree du conge ?"))
        """
        run_t0 = self.clock()
        traces: dict[str, StageTrace] = {}
        question, language, as_of = self._run_q0(request, traces)
        ctx = _RunCtx(
            question=question,
            language=language,
            as_of=as_of,
            today_str=today or today_iso(),
            cfg=self._get_settings(),
            run_t0=run_t0,
            traces=traces,
        )
        ctx.analysis = self._run_q1(ctx)
        if ctx.analysis is not None and ctx.analysis.needs_clarification:
            eff = ctx.analysis.model_copy(update={"question_language": ctx.language})
            ans = self._compose_step(
                ctx,
                lambda: self.deps.composer.clarification(
                    question=ctx.question, analysis=eff, stages=[]
                ),
            )
            return self._finalize(ans, ctx)
        if ctx.as_of is None and ctx.analysis is not None and ctx.analysis.date_explicit:
            ctx.as_of = ctx.analysis.as_of_date
        return self._run_after_analysis(ctx)

    def _run_after_analysis(self, ctx: _RunCtx) -> Answer:
        """Continue pipeline execution from Q2 through Q8."""
        terms = self._run_q2(ctx)
        query = " ".join([ctx.question, *terms]) if terms else ctx.question
        items, err_summary = self._run_q3(query, ctx)
        if items is None:
            return self._error_answer(ctx, err_summary)
        ctx.items = items
        reason = self._post_q3_refusal(ctx)
        if reason is not None:
            ref = self._compose_step(
                ctx,
                lambda: self.deps.composer.refuse(
                    question=ctx.question,
                    reason=reason,
                    language=ctx.language,
                    closest=ctx.items[:3],
                    stages=[],
                ),
            )
            return self._finalize(ref, ctx)
        return self._run_tail(ctx)


# @feature F5.5  build_pipeline - constructs an AnswerPipeline from Settings
# @tests   backend/tests/f5_reasoning/test_pipeline.py
# @demo    make demo F=F5.5
def build_pipeline(settings: Settings | None = None) -> AnswerPipeline:
    """Wire default concrete services from Settings into an AnswerPipeline.

    Owner: Lead. Feature F5.5. Loads Settings via get_settings() when settings is None.
    Inputs: optional Settings. Outputs: configured AnswerPipeline.
    Example: pipeline = build_pipeline()
    """
    cfg = settings if settings is not None else get_settings()
    gateway = make_gateway(cfg)
    db_path = resolve_db_path(cfg)
    deps = PipelineDeps(
        db_path=db_path,
        gateway=gateway,
        retriever=Bm25Retriever(db_path),
        version_manager=VersionManager(db_path),
        ontology=OntologyService(db_path),
        graph=GraphService(db_path),
        analyzer=QueryAnalyzer(gateway),
        generator=AnswerGenerator(gateway),
        verifier=CitationVerifier(db_path),
        composer=AnswerComposer(),
        scorer=ConfidenceScorer(),
        rule_engine=RuleEngine(),
    )
    pipeline = AnswerPipeline(deps)
    pipeline._settings = cfg
    return pipeline


def _parse_cli_args(argv: list[str] | None) -> argparse.Namespace:
    """Parse CLI arguments for the F5.5 question-answering command."""
    parser = argparse.ArgumentParser(prog="python -m app.f5_reasoning.pipeline")
    parser.add_argument("question", help="User question in French or Arabic")
    parser.add_argument("--as-of", dest="as_of", default=None, help="ISO date YYYY-MM-DD")
    parser.add_argument("--debug", action="store_true", help="Show per-stage debug payloads")
    return parser.parse_args(argv)


def _print_stage_table(stages: Sequence[StageTrace], *, debug: bool) -> None:
    """Print pipe-delimited stage trace table for CLI inspection."""
    print("stage | name | status | ms | llm | summary")
    for trace in stages:
        print(
            f"{trace.stage} | {trace.name} | {trace.status} | "
            f"{trace.duration_ms} | {trace.llm_calls} | {trace.summary}"
        )
        if debug and trace.data:
            print(f"  data: {json.dumps(trace.data, ensure_ascii=False)}")


def _print_answer(answer: Answer, *, debug: bool) -> None:
    """Print structured pipeline Answer fields and stage traces to stdout."""
    print(f"status={answer.status} | confidence={answer.confidence} | language={answer.language}")
    if answer.short_answer:
        print(f"short_answer: {answer.short_answer}")
    if answer.explanation:
        print(f"explanation: {answer.explanation}")
    if answer.cited_articles:
        print("cited_articles:")
        for cited in answer.cited_articles:
            print(f"  - {cited.ref}: {cited.text[:100]}")
    if answer.closest_articles:
        print("closest_articles:")
        for hit in answer.closest_articles:
            print(f"  - {hit.ref} (score={hit.score:.3f}): {hit.snippet[:100]}")
    if answer.limitations:
        print("limitations:")
        for note in answer.limitations:
            print(f"  - {note}")
    _print_stage_table(answer.stages, debug=debug)


# @feature F5.5  main - CLI entry point for answering questions via AnswerPipeline
# @tests   backend/tests/f5_reasoning/test_pipeline.py
# @demo    make demo F=F5.5
def main(argv: list[str] | None = None) -> int:
    """Run AnswerPipeline from the CLI against the configured SQLite database.

    Owner: Lead. Feature F5.5.
    Inputs: optional CLI argument list. Outputs: exit code 0 or 2 on missing DB/bad input.
    Example: main(["Quel est le jour de repos ?", "--debug"])
    """
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ns = _parse_cli_args(argv)
    try:
        req = AskRequest(question=ns.question, as_of_date=ns.as_of, debug=ns.debug)
    except ValidationError as exc:
        print(str(exc))
        return 2
    db_path = resolve_db_path(get_settings())
    if not db_path.is_file():
        print("database not found: run python tools/run.py db-init and db-load")
        return 2
    answer = build_pipeline().run(req)
    _print_answer(answer, debug=req.debug)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
