"""End-to-end Q0..Q8 question-answering pipeline (Feature F5.5)."""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections.abc import Callable, Sequence
from contextlib import nullcontext
from contextvars import ContextVar
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, TypeVar

from pydantic import ValidationError

from app.common.app_logging import configure_logging, get_logger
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
    ConflictNote,
    GeneratedAnswer,
    Language,
    RetrievedArticle,
    RuleTrace,
    Scalar,
    StageTrace,
    Turn,
    VerificationReport,
)
from app.common.repository import (
    fetch_unapplied_amendments_for_texts,
    fetch_version_views,
    list_corpus_languages,
)
from app.common.temporal import parse_iso_date, today_iso
from app.common.textutil import detect_language_offline
from app.f3_versions.version_manager import VersionManager
from app.f4_retrieval.bm25 import Bm25Retriever
from app.f4_retrieval.dense import DenseRetriever, make_embedder
from app.f4_retrieval.fusion import HybridRetriever
from app.f4_retrieval.graph import GraphService
from app.f4_retrieval.ontology import OntologyService
from app.f4_retrieval.retriever import Retriever
from app.f5_reasoning.composer import AnswerComposer
from app.f5_reasoning.condenser import CondenseResult, QuestionCondenser
from app.f5_reasoning.confidence import ConfidenceScorer
from app.f5_reasoning.date_mentions import InvalidDateMention, find_date_mentions
from app.f5_reasoning.fixed_messages import (
    FixedMessagesBundle,
    active_fixed_messages,
    resolve_fixed_messages,
    using_fixed_messages,
)
from app.f5_reasoning.generator import AnswerGenerator
from app.f5_reasoning.query_analyzer import _DATE_QUESTIONS, QueryAnalyzer
from app.f5_reasoning.rule_engine import RuleEngine, load_rule_cards
from app.f5_reasoning.rule_loader import apply_rule_computations, enrich_facts_with_dates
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
_REPO_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_VECTORS_PATH = _REPO_ROOT / "data" / "embeddings" / "bge-m3.npz"
_pipeline_logger = get_logger("pipeline")
_STAGE_OBSERVER: ContextVar[Callable[[dict[str, Any]], None] | None] = ContextVar(
    "_pipeline_stage_observer", default=None
)


def _emit_stage_event(event: dict[str, Any]) -> None:
    """Deliver a stage lifecycle event to the active observer, swallowing any exception."""
    observer = _STAGE_OBSERVER.get()
    if observer is None:
        return
    try:
        observer(event)
    except Exception:
        pass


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
    condenser: QuestionCondenser | None = None


@dataclass(frozen=True)
class _Q0Result:
    """Normalized question, condensed query, language guess, as_of date, and follow-up flag."""

    raw_question: str
    standalone_question: str
    offline_language: Language
    as_of: str | None
    follow_up: bool


@dataclass
class _RunCtx:
    """Mutable per-run execution state shared across private pipeline stages."""

    question: str
    language: Language
    detected_language: Language
    explicit_language: Language | None
    as_of: str | None
    today_str: str
    cfg: Settings
    run_t0: float
    raw_question: str = ""
    follow_up: bool = False
    prev_language: Language | None = None
    conversation_id: str | None = None
    scope_ref_keys: tuple[str, ...] | None = None
    scope_conflict: bool = False
    traces: dict[str, StageTrace] = field(default_factory=dict)
    analysis: Analysis | None = None
    search_query: str = ""
    translated: bool = False
    translation_cached: bool | None = None
    language_fallback: bool = False
    translation_fallback: bool = False
    fallback_reason: str | None = None
    loc_llm_calls: int = 0
    loc_cached_calls: int = 0
    items: list[RetrievedArticle] = field(default_factory=list)
    q3_items: list[RetrievedArticle] = field(default_factory=list)
    conflicts: list[ConflictNote] = field(default_factory=list)
    rule_trace: RuleTrace | None = None


_WORD_TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)


def _word_token_count(text: str) -> int:
    """Count Unicode word tokens in text for short-message fallback checks."""
    return len(_WORD_TOKEN_RE.findall(text))


def _has_date_mention(message: str, today_str: str) -> bool:
    """Return True when message mentions any valid or invalid date via date_mentions."""
    try:
        return bool(find_date_mentions(message, today=today_str))
    except InvalidDateMention:
        return True


def _has_scope_conflict(ctx: _RunCtx) -> bool:
    """Return True when Q1 marked out_of_scope yet Q3 top hit matched both bm25 and dense."""
    if ctx.analysis is None or ctx.analysis.in_scope or not ctx.q3_items:
        return False
    return {"bm25", "dense"}.issubset(set(ctx.q3_items[0].found_by))


def _parse_fact_scalar(raw: str) -> Scalar:
    """Convert a string Fact.value into bool, int, float, or keep str."""
    lowered = raw.strip().lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    try:
        return int(raw)
    except ValueError:
        pass
    try:
        return float(raw)
    except ValueError:
        return raw


def _merge_stage_telemetry(data: dict[str, Any], events: list[dict[str, Any]]) -> dict[str, Any]:
    """Attach captured B-002 gateway telemetry fields to a stage's trace data."""
    if not events:
        return data
    merged = dict(data)
    last = events[-1]
    merged["model_name"] = last["model_name"]
    merged["cache_hit"] = all(bool(e["cache_hit"]) for e in events)
    merged["prompt_file"] = last["prompt_file"]
    merged["schema_name"] = last["schema_name"]
    merged["repair_attempts"] = sum(int(e["repair_attempts"]) for e in events)
    return merged


def _merge_traces(first: StageTrace, second: StageTrace, summary: str) -> StageTrace:
    """Combine durations, gateway call counters, and B-002 telemetry across retries."""
    merged_data = {**first.data, **second.data}
    if "repair_attempts" in first.data or "repair_attempts" in second.data:
        merged_data["repair_attempts"] = int(first.data.get("repair_attempts", 0)) + int(
            second.data.get("repair_attempts", 0)
        )
    if "cache_hit" in first.data and "cache_hit" in second.data:
        merged_data["cache_hit"] = bool(first.data["cache_hit"]) and bool(second.data["cache_hit"])
    return second.model_copy(
        update={
            "duration_ms": first.duration_ms + second.duration_ms,
            "llm_calls": first.llm_calls + second.llm_calls,
            "cached_calls": first.cached_calls + second.cached_calls,
            "summary": summary,
            "data": merged_data,
        }
    )


def _compute_score_margin(items: Sequence[RetrievedArticle]) -> float | None:
    """Compute relative top-1 vs top-2 score margin using shared underlying scores."""
    if len(items) < 2:
        return None
    top1, top2 = items[0], items[1]
    shared = [
        m for m in top1.method_scores if m in top2.method_scores and top1.method_scores[m] > 0
    ]
    if shared:
        return min(
            (top1.method_scores[m] - top2.method_scores[m]) / top1.method_scores[m] for m in shared
        )
    return (top1.score - top2.score) / top1.score if top1.score > 0 else None


def _is_outside_snapshot(
    cited_views: Sequence[ArticleVersionView],
    as_of_date: str,
    version_manager: VersionManager | None,
) -> bool:
    """Return True if any cited view is unreliable or before_snapshot on as_of_date."""
    if not cited_views:
        return False
    query_date = parse_iso_date(as_of_date)
    for view in cited_views:
        if version_manager is not None:
            try:
                lookup = version_manager.as_of(view.ref, on=as_of_date)
                if lookup.status == "before_snapshot" or not lookup.reliable:
                    return True
                continue
            except NotImplementedError:
                pass
        if (
            view.valid_from is None
            and view.version_kind == "consolidated_snapshot"
            and view.snapshot_not_before is not None
            and query_date < parse_iso_date(view.snapshot_not_before)
        ):
            return True
    return False


def _compute_signals(
    items: Sequence[RetrievedArticle],
    context: Sequence[ArticleVersionView],
    generated: GeneratedAnswer,
    report: VerificationReport,
    *,
    retried: bool,
    rule_trace: RuleTrace | None = None,
    as_of_date: str = "",
    version_manager: VersionManager | None = None,
) -> ConfidenceSignals:
    """Derive deterministic ConfidenceSignals from retrieval, context, rules, and verifier."""
    used_refs = {claim.ref for claim in generated.claims}
    cited_views = [view for view in context if view.ref in used_refs]
    distinct_sources = len({v.version_id for v in cited_views})
    calc_used = bool(
        rule_trace is not None
        and (rule_trace.fired or any(s.kind in ("rule", "computation") for s in rule_trace.steps))
    )
    outside_snap = (
        _is_outside_snapshot(cited_views, as_of_date, version_manager) if as_of_date else False
    )
    return ConfidenceSignals(
        score_margin=_compute_score_margin(items),
        verifier_passed=report.passed,
        retried=retried,
        n_sources=distinct_sources,
        interpretation_only=(
            bool(cited_views) and all(v.is_interpretation or v.norm_rank == 5 for v in cited_views)
        ),
        calculation_used=calc_used,
        outside_snapshot=outside_snap,
    )


def _conflict_limitation(note: ConflictNote, language: Language) -> str:
    """Format one norm-hierarchy ranking note in the active localized bundle."""
    bundle, _ = active_fixed_messages(language)
    return bundle.conflict_note.format(
        higher=note.higher_ref, lower=note.lower_ref, reason=note.reason
    )


def _select_relevant_norm_pairs(
    conflicts: Sequence[ConflictNote],
    *,
    focus_refs: Sequence[str],
    limit: int = 3,
) -> list[ConflictNote]:
    """Keep only relevant, deduplicated higher-over-lower norm ranking pairs."""
    if not conflicts:
        return []
    focus_set = set(focus_refs)
    prioritized = [c for c in conflicts if c.higher_ref in focus_set]
    pool = prioritized if prioritized else list(conflicts)
    selected: list[ConflictNote] = []
    seen_text_pairs: set[tuple[str, str]] = set()
    for note in pool:
        lower_key = note.lower_ref.split("#", 1)[0]
        pair_key = (note.higher_ref, lower_key)
        if pair_key in seen_text_pairs:
            continue
        seen_text_pairs.add(pair_key)
        selected.append(note)
        if len(selected) >= limit:
            break
    return selected


def _provenance_and_unapplied_notes(
    db_path: Path, cited_refs: Sequence[str], language: Language
) -> list[str]:
    """Emit notices for unverified Constitution extract and unapplied amending laws."""
    notes: list[str] = []
    ref_keys = [r.split("#", 1)[0] for r in cited_refs if "#" in r]
    if "constitution-1996-extract" in ref_keys:
        if language.startswith("ar"):
            notes.append("مقتطف دستور 1996 (مصدر غير متحقق منه؛ D-039).")
        elif language.startswith("en"):
            notes.append("1996 constitutional extract (unverified origin; see D-039).")
        else:
            notes.append("Extrait constitutionnel de 1996 (origine non vérifiée ; D-039).")
    if db_path.is_file() and ref_keys:
        pending: list[dict[str, str]] = []
        conn = connect(db_path)
        try:
            pending = fetch_unapplied_amendments_for_texts(conn, ref_keys)
        except Exception:
            pending = []
        finally:
            conn.close()
        for row in pending:
            src, tgt = row["from_ref_key"], row["to_ref_key"]
            if language.startswith("en"):
                notes.append(
                    f"Newer amending law loaded but not yet applied ({src} -> {tgt}): "
                    "human approval required."
                )
            else:
                notes.append(
                    f"Texte modificatif plus récent chargé mais non encore appliqué "
                    f"({src} -> {tgt}) : validation humaine requise."
                )
    return notes


def _corpus_languages(db_path: Path) -> set[str]:
    """Return indexed corpus languages in db_path, defaulting to {'fr'} on missing/empty DB."""
    if not db_path.is_file():
        return {"fr"}
    conn = connect(db_path)
    try:
        langs = list_corpus_languages(conn)
        return langs or {"fr"}
    except Exception:
        return {"fr"}
    finally:
        conn.close()


def _localize_date_clarification(
    analysis: Analysis, reply_language: Language, bundle: FixedMessagesBundle
) -> Analysis:
    """Replace English fallback date clarification with localized bundle wording when needed."""
    q_text = analysis.clarification_question
    if not q_text or reply_language.split("-", 1)[0].lower() in ("fr", "ar", "en"):
        return analysis
    if q_text == _DATE_QUESTIONS["invalid"]["en"]:
        return analysis.model_copy(update={"clarification_question": bundle.date_invalid})
    if q_text == _DATE_QUESTIONS["future"]["en"]:
        return analysis.model_copy(update={"clarification_question": bundle.date_future})
    return analysis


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
        self.translate_arabic_when_unindexed: bool = True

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
        _emit_stage_event({"type": "stage_started", "stage": sid, "name": name})
        t0, before = self.clock(), self.deps.gateway.stats()
        value: _T | None = None
        err: Exception | None = None
        status, summary, data = "ok", "", {}
        capture = getattr(self.deps.gateway, "capture_telemetry", None)
        with capture() if callable(capture) else nullcontext([]) as events:
            try:
                value, summary, data = fn()
            except NotImplementedError as exc:
                err, status, summary = exc, "skipped", str(exc) or "not implemented yet"
            except LLMError as exc:
                err, status, summary = exc, "failed", str(exc) or type(exc).__name__
                data = {"error_type": type(exc).__name__}
            except Exception as exc:
                err, status, summary = exc, "failed", type(exc).__name__
        data = _merge_stage_telemetry(data, events)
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
        _emit_stage_event({"type": "stage", "trace": trace.model_dump(mode="json")})
        return value, trace, err

    def _compose_step(self, ctx: _RunCtx, fn: Callable[[], Answer]) -> Answer:
        """Run Q8 composition inside _stage and record its StageTrace."""

        def _do() -> tuple[Answer, str, dict[str, Any]]:
            ans = fn()
            extra = {"scope_conflict": True} if ctx.scope_conflict else {}
            return ans, f"status={ans.status}, confidence={ans.confidence}", extra

        ans, trace, err = self._stage("Q8", _do)
        if ctx.loc_llm_calls or ctx.loc_cached_calls:
            trace = trace.model_copy(
                update={
                    "llm_calls": trace.llm_calls + ctx.loc_llm_calls,
                    "cached_calls": trace.cached_calls + ctx.loc_cached_calls,
                }
            )
            ctx.loc_llm_calls = 0
            ctx.loc_cached_calls = 0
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
        """Pad all 9 traces in order, set final timing/call counts, and emit safe summary log."""
        ordered = [
            ctx.traces.get(sid) or self._skip_trace(sid, "not reached") for sid, _, _ in STAGES
        ]
        elapsed_ms = max(0, int(round((self.clock() - ctx.run_t0) * 1000)))
        final = answer.model_copy(
            update={
                "question": ctx.raw_question or ctx.question,
                "standalone_question": ctx.question if ctx.follow_up else None,
                "follow_up": ctx.follow_up,
                "language": ctx.language,
                "as_of_date": ctx.as_of,
                "retrieved": list(ctx.items),
                "stages": ordered,
                "llm_calls": sum(t.llm_calls for t in ordered),
                "cached_calls": sum(t.cached_calls for t in ordered),
                "elapsed_ms": elapsed_ms,
            }
        )
        _pipeline_logger.info(
            "pipeline status=%s confidence=%s language=%s as_of=%s follow_up=%s conv=%s "
            "refusal=%s llm_calls=%d cached_calls=%d elapsed_ms=%d",
            final.status,
            final.confidence,
            final.language,
            final.as_of_date or "today",
            final.follow_up,
            ctx.conversation_id or "none",
            final.refusal_reason or "none",
            final.llm_calls,
            final.cached_calls,
            final.elapsed_ms,
        )
        return final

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

    def _resolve_q0_as_of(
        self, request: AskRequest, raw_q: str, *, follow_up: bool, today_str: str
    ) -> tuple[str | None, bool]:
        """Use explicit as_of_date or inherit history[-1].as_of_date when no date is named."""
        if request.as_of_date is not None:
            return request.as_of_date, False
        if (
            follow_up
            and request.history
            and request.history[-1].as_of_date is not None
            and not _has_date_mention(raw_q, today_str)
        ):
            return request.history[-1].as_of_date, True
        return None, False

    def _q0_trace_data(
        self,
        request: AskRequest,
        cres: CondenseResult,
        *,
        offline_lang: Language,
        as_of: str | None,
        inherited: bool,
    ) -> dict[str, Any]:
        """Build structured Q0 trace payload for normalization and condensation."""
        data: dict[str, Any] = {
            "language": request.language or offline_lang,
            "offline_language": offline_lang,
            "explicit_language": request.language,
            "as_of": as_of,
            "as_of_inherited": inherited,
            "follow_up": cres.follow_up,
            "standalone": cres.standalone_question if cres.follow_up else None,
            "method": cres.method,
            "note": cres.note,
            "history_turns_used": len(request.history),
        }
        if request.conversation_id is not None:
            data["conversation_id"] = request.conversation_id
        return data

    def _run_q0(
        self, request: AskRequest, traces: dict[str, StageTrace], *, today_str: str
    ) -> _Q0Result:
        """Run Q0 normalization, follow-up condensation, offline lang, and as_of resolution."""
        raw_default = " ".join(request.question.split())
        fallback = _Q0Result(
            raw_default, raw_default, request.language or "fr", request.as_of_date, False
        )

        def _norm() -> tuple[_Q0Result, str, dict[str, Any]]:
            raw_q = " ".join(request.question.split())
            if self.deps.condenser is not None and request.history:
                cres = self.deps.condenser.condense(
                    raw_q, request.history, db_path=self.deps.db_path
                )
            else:
                cres = CondenseResult(raw_q, False, "none", "")
            standalone = cres.standalone_question
            offline_lang = detect_language_offline(standalone)
            as_of, inherited = self._resolve_q0_as_of(
                request, raw_q, follow_up=cres.follow_up, today_str=today_str
            )
            data = self._q0_trace_data(
                request, cres, offline_lang=offline_lang, as_of=as_of, inherited=inherited
            )
            summary = f"lang={offline_lang} follow_up={cres.follow_up} method={cres.method}"
            return _Q0Result(raw_q, standalone, offline_lang, as_of, cres.follow_up), summary, data

        res, trace, _ = self._stage("Q0", _norm)
        traces["Q0"] = trace
        return res if res is not None else fallback

    def _run_q1(self, ctx: _RunCtx) -> Analysis | None:
        """Run Q1 query analysis, tolerating stubs and failures."""

        def _analyze() -> tuple[Analysis, str, dict[str, Any]]:
            an = self.deps.analyzer.analyze(ctx.question, today=ctx.today_str)
            summary = f"in_scope={an.in_scope}, difficulty={an.difficulty}"
            data = {
                "in_scope": an.in_scope,
                "date_explicit": an.date_explicit,
                "question_language": an.question_language,
                "reply_language": an.reply_language,
                "search_query_fr": an.search_query_fr,
            }
            return an, summary, data

        analysis, trace, _ = self._stage("Q1", _analyze)
        ctx.traces["Q1"] = trace
        return analysis

    def _apply_language_resolution(self, ctx: _RunCtx) -> None:
        """Set detected question language and effective reply language after Q1."""
        q1 = ctx.traces["Q1"]
        data = dict(q1.data)
        if ctx.analysis is not None:
            ctx.detected_language = ctx.analysis.question_language
            ctx.language = (
                ctx.explicit_language
                or ctx.analysis.reply_language
                or ctx.analysis.question_language
            )
            ctx.language_fallback = False
        else:
            ctx.language_fallback = True
            ctx.fallback_reason = str(data.get("error_type") or q1.summary or "q1_unavailable")
            raw_msg = ctx.raw_question or ctx.question
            if (
                ctx.explicit_language is None
                and ctx.prev_language is not None
                and _word_token_count(raw_msg) < 4
            ):
                ctx.detected_language = ctx.prev_language
            ctx.language = ctx.explicit_language or ctx.detected_language
        data["question_language"] = ctx.detected_language
        data["reply_language"] = ctx.language
        data["language_fallback"] = ctx.language_fallback
        if ctx.language_fallback and ctx.fallback_reason:
            data["translation_fallback_reason"] = ctx.fallback_reason
        ctx.traces["Q1"] = q1.model_copy(update={"data": data})

    def _prepare_fixed_messages(self, ctx: _RunCtx) -> tuple[FixedMessagesBundle, bool]:
        """Resolve localized fixed notices for ctx.language, tracking any gateway delta."""
        before = self.deps.gateway.stats()
        gw = None if ctx.language_fallback else self.deps.gateway
        bundle, english_fallback = resolve_fixed_messages(ctx.language, gateway=gw)
        after = self.deps.gateway.stats()
        ctx.loc_llm_calls += after["backend_calls"] - before["backend_calls"]
        ctx.loc_cached_calls += after["cache_hits"] - before["cache_hits"]
        return bundle, english_fallback

    def _select_search_query(self, ctx: _RunCtx) -> str:
        """Choose raw question or Q1 French search query based on indexed corpus languages."""
        corpus_langs = _corpus_languages(self.deps.db_path)
        q_base = ctx.detected_language.split("-", 1)[0].lower()
        if q_base == "fr" or q_base in corpus_langs:
            ctx.search_query = ctx.question
            ctx.translated = False
            ctx.translation_fallback = False
            return ctx.search_query
        if q_base == "ar" and not self.translate_arabic_when_unindexed:
            ctx.search_query = ctx.question
            ctx.translated = False
            ctx.translation_fallback = False
            return ctx.search_query
        fr_q = (ctx.analysis.search_query_fr if ctx.analysis is not None else "").strip()
        if fr_q:
            ctx.search_query = fr_q
            ctx.translated = True
            q1_hit = ctx.traces["Q1"].data.get("cache_hit")
            ctx.translation_cached = bool(q1_hit) if q1_hit is not None else None
            ctx.translation_fallback = False
            return ctx.search_query
        ctx.search_query = ctx.question
        ctx.translated = False
        ctx.translation_fallback = True
        ctx.fallback_reason = ctx.fallback_reason or "empty_search_query"
        return ctx.search_query

    def _effective_analysis(self, ctx: _RunCtx) -> Analysis:
        """Return Analysis preserving true question_language and effective reply_language."""
        reply_lang = None if ctx.language == ctx.detected_language else ctx.language
        if ctx.analysis is not None:
            return ctx.analysis.model_copy(
                update={
                    "question_language": ctx.detected_language,
                    "reply_language": reply_lang,
                }
            )
        return Analysis(
            question_language=ctx.detected_language,
            reply_language=reply_lang,
            in_scope=True,
            difficulty="direct",
        )

    def _run_q2(self, ctx: _RunCtx) -> list[str]:
        """Run Q2 ontology expansion, returning extra terms or [] when skipped."""

        def _expand() -> tuple[list[str], str, dict[str, Any]]:
            base = ctx.detected_language.split("-", 1)[0].lower()
            ont_lang = "fr" if ctx.translated or base not in ("fr", "ar") else base
            exp = self.deps.ontology.expand(ctx.search_query or ctx.question, language=ont_lang)
            terms = [t.term for t in exp.added_terms]
            return terms, f"{len(terms)} term(s)", {"added_terms": terms}

        terms, trace, _ = self._stage("Q2", _expand)
        ctx.traces["Q2"] = trace
        return terms or []

    def _run_q3(self, query: str, ctx: _RunCtx) -> tuple[list[RetrievedArticle] | None, str]:
        """Run Q3 retrieval, returning (items, '') or (None, failure_summary)."""

        def _search() -> tuple[list[RetrievedArticle], str, dict[str, Any]]:
            search_k = 30 if ctx.scope_ref_keys else 10
            hits = self.deps.retriever.search(query, as_of=ctx.as_of, k=search_k, languages=None)
            if ctx.scope_ref_keys:
                allowed_keys = set(ctx.scope_ref_keys)
                hits = [
                    h.model_copy(update={"rank": idx})
                    for idx, h in enumerate(
                        (item for item in hits if item.ref.split("#", 1)[0] in allowed_keys),
                        start=1,
                    )
                ][:10]
            method = getattr(self.deps.retriever, "name", "unknown")
            skipped = list(getattr(self.deps.retriever, "skipped", []))
            skip_reasons = dict(getattr(self.deps.retriever, "skip_reasons", {}))
            fallback = method == "hybrid" and "dense" in skipped
            effective_method = "bm25" if fallback else method
            top = f"{hits[0].score:.3f}" if hits else "none"
            data = {
                "query": query,
                "search_query": ctx.search_query or query,
                "question_language": ctx.detected_language,
                "reply_language": ctx.language,
                "translated": ctx.translated,
                "translation_cached": ctx.translation_cached,
                "translation_fallback": ctx.translation_fallback,
                "method": method,
                "effective_method": effective_method,
                "fallback": fallback,
                "skipped_retrievers": skipped,
                "skip_reasons": skip_reasons,
                "count": len(hits),
                "top_refs": [h.ref for h in hits[:3]],
            }
            if ctx.scope_ref_keys:
                data["scope_ref_keys"] = list(ctx.scope_ref_keys)
            if ctx.translation_fallback and ctx.fallback_reason:
                data["translation_fallback_reason"] = ctx.fallback_reason
            if fallback:
                reason = skip_reasons.get("dense", "dense unavailable")
                summary = (
                    f"method=bm25 (fallback from hybrid: {reason}), {len(hits)} hit(s), top={top}"
                )
            else:
                summary = f"method={method}, {len(hits)} hit(s), top={top}"
            return hits, summary, data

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
            views = fetch_version_views(conn, [item.version_id for item in items])
            return views[:limit]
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

    @staticmethod
    def _top_relevance_score(item: RetrievedArticle) -> float:
        """Return underlying cosine similarity when dense ran, else the top retriever score.

        RRF fusion compresses rank-only scores into [0.014, 0.033], making rank scores unsuitable
        for a semantic relevance cutoff. When dense retrieval scored the hit, use its cosine
        similarity from method_scores['dense']; otherwise fall back to item.score (BM25/custom).
        """
        if "dense" in item.method_scores:
            return float(item.method_scores["dense"])
        return float(item.score)

    def _post_q3_refusal(self, ctx: _RunCtx) -> str | None:
        """Return refusal reason key in strict order, or None to proceed.

        Policy (D-042): keep hard refusal when Q1 marks in_scope=False while preserving the
        trace-only scope_conflict signal on Q3/Q8 for auditability.
        """
        if ctx.analysis is not None and not ctx.analysis.in_scope:
            return "out_of_scope"
        if not ctx.items:
            return "no_result"
        threshold = ctx.cfg.pipeline_min_top_score
        if threshold > 0 and self._top_relevance_score(ctx.items[0]) < threshold:
            return "threshold"
        return None

    def _run_q4(self, ctx: _RunCtx) -> None:
        """Run Q4 graph expansion and norm ranking while tolerating F4.5 stubs."""

        def _graph() -> tuple[list[RetrievedArticle], str, dict[str, Any]]:
            added = self.deps.graph.expand(ctx.items, as_of=ctx.as_of)
            seen = {item.version_id for item in ctx.items}
            combined = list(ctx.items) + [a for a in added if a.version_id not in seen]
            conflicts: list[ConflictNote] = []
            try:
                ranked, conflicts = self.deps.graph.rank_by_norm(combined)
                ctx.items = list(ranked)
                ctx.conflicts = list(conflicts)
                rank_status = "ok"
            except NotImplementedError as exc:
                ctx.items = combined
                ctx.conflicts = []
                rank_status = f"skipped ({exc})"
            method = getattr(self.deps.retriever, "name", "hybrid")
            q3_top_refs = [i.ref for i in ctx.q3_items[:3]]
            dedup_q4 = _select_relevant_norm_pairs(
                conflicts,
                focus_refs=q3_top_refs or [i.ref for i in ctx.items[:3]],
                limit=5,
            )
            summary = (
                f"{len(added)} addition(s), {len(dedup_q4)} norm ranking pair(s); "
                f"rank_by_norm: {rank_status}"
            )
            data = {
                "method": method,
                "as_of_date": ctx.as_of,
                "items": [i.model_dump() for i in ctx.items],
                "graph_additions": [a.model_dump() for a in added],
                "conflicts": [c.model_dump() for c in dedup_q4],
                "norm_ranking": [c.model_dump() for c in dedup_q4],
                "rank_by_norm": rank_status,
            }
            return added, summary, data

        _, ctx.traces["Q4"], _ = self._stage("Q4", _graph)

    def _run_q5(
        self, ctx: _RunCtx, views: Sequence[ArticleVersionView]
    ) -> tuple[RuleTrace | None, Answer | None]:
        """Run Q5 rule loading and forward chaining, returning optional clarification Answer."""
        facts: dict[str, Scalar] = (
            {f.name: _parse_fact_scalar(f.value) for f in ctx.analysis.facts}
            if ctx.analysis is not None
            else {}
        )

        def _rules() -> tuple[RuleTrace | None, str, dict[str, Any]]:
            rules = load_rule_cards(
                self.deps.db_path, [v.version_id for v in views], validated_only=True
            )
            if not rules:
                return None, "no matching validated rule cards", {"rule_cards": 0, "fired": 0}
            enriched_facts, pre_steps = enrich_facts_with_dates(facts, question=ctx.question)
            rtrace = self.deps.rule_engine.forward_chain(enriched_facts, rules)
            rtrace = apply_rule_computations(rtrace, pre_steps=pre_steps)
            summary = (
                f"{len(rtrace.fired)} rule(s) fired, {len(rtrace.missing_facts)} missing fact(s)"
            )
            data = {
                "rule_cards": len(rules),
                "fired": len(rtrace.fired),
                "missing_facts": list(rtrace.missing_facts),
            }
            return rtrace, summary, data

        rtrace, ctx.traces["Q5"], _ = self._stage("Q5", _rules)
        ctx.rule_trace = rtrace
        is_practical = ctx.analysis is not None and ctx.analysis.difficulty == "practical"
        if is_practical and rtrace is not None and rtrace.missing_facts and not rtrace.fired:
            eff = self._effective_analysis(ctx).model_copy(
                update={
                    "difficulty": "practical",
                    "needs_clarification": True,
                    "missing_facts": list(rtrace.missing_facts),
                }
            )
            ans = self._compose_step(
                ctx,
                lambda: self.deps.composer.clarification(
                    question=ctx.question, analysis=eff, stages=[]
                ),
            )
            return rtrace, ans
        return rtrace, None

    def _generate_once(
        self,
        question: str,
        analysis: Analysis,
        context: Sequence[ArticleVersionView],
        failures: Sequence[str],
        *,
        rule_trace: RuleTrace | None = None,
    ) -> tuple[GeneratedAnswer | None, list[ArticleVersionView], StageTrace, Exception | None]:
        """Run Q6 once, retrying with halved context once on PromptTooLarge."""

        def _call(
            ctx_views: Sequence[ArticleVersionView],
        ) -> tuple[GeneratedAnswer, str, dict[str, Any]]:
            gen = self.deps.generator.generate(
                question, analysis, ctx_views, trace=rule_trace, failures=failures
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
        *,
        calc_outputs: Sequence[str] = (),
    ) -> tuple[VerificationReport | None, StageTrace, Exception | None]:
        """Run Q7 CitationVerifier once for the given attempt number."""

        def _call() -> tuple[VerificationReport, str, dict[str, Any]]:
            rep = self.deps.verifier.verify(
                generated,
                context=context,
                as_of=as_of_str,
                calc_outputs=calc_outputs,
                attempt=attempt,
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
        calc_outputs = (
            tuple(str(s.output) for s in ctx.rule_trace.steps if s.output is not None)
            if ctx.rule_trace is not None
            else ()
        )
        gen, used, tr6, err6 = self._generate_once(
            ctx.question, eff_analysis, views, (), rule_trace=ctx.rule_trace
        )
        ctx.traces["Q6"] = tr6
        if gen is None:
            return self._degrade_q6(ctx, err6, tr6)
        rep, tr7, _ = self._verify_once(
            gen, used, ctx.as_of or ctx.today_str, 1, calc_outputs=calc_outputs
        )
        ctx.traces["Q7"] = tr7
        if rep is None:
            return self._degrade_q7(ctx, tr7)
        if rep.passed:
            return gen, used, rep, False
        gen2, used2, tr6_r, err6_r = self._generate_once(
            ctx.question, eff_analysis, used, rep.failures, rule_trace=ctx.rule_trace
        )
        ctx.traces["Q6"] = _merge_traces(tr6, tr6_r, f"2 attempts (retry); {tr6_r.summary}")
        if gen2 is None:
            return self._degrade_q6(ctx, err6_r, tr6_r)
        rep2, tr7_r, _ = self._verify_once(
            gen2, used2, ctx.as_of or ctx.today_str, 2, calc_outputs=calc_outputs
        )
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
        self._run_q4(ctx)
        views = self._load_context_safe(ctx)
        if views is None:
            return self._error_answer(ctx, ctx.traces["Q3"].summary)
        rtrace, clar_ans = self._run_q5(ctx, views)
        if clar_ans is not None:
            return self._finalize(clar_ans, ctx)
        eff = self._effective_analysis(ctx)
        outcome = self._run_q6_q7(ctx, eff, views)
        if isinstance(outcome, Answer):
            return self._finalize(outcome, ctx)
        gen, used_views, rep, retried = outcome
        sig = _compute_signals(
            ctx.q3_items,
            used_views,
            gen,
            rep,
            retried=retried,
            rule_trace=rtrace,
            as_of_date=ctx.as_of or ctx.today_str,
            version_manager=self.deps.version_manager,
        )
        ans = self._compose_step(
            ctx,
            lambda: self.deps.composer.compose(
                question=ctx.question,
                analysis=eff,
                generated=gen,
                verification=rep,
                context=used_views,
                retrieved=ctx.items,
                trace=rtrace,
                signals=sig,
                stages=[],
            ),
        )
        if ans.status == "answered":
            notes = list(ans.limitations)
            cited_refs = [c.ref for c in ans.cited_articles]
            if ctx.conflicts:
                relevant_pairs = _select_relevant_norm_pairs(
                    ctx.conflicts,
                    focus_refs=cited_refs or [i.ref for i in ctx.items[:3]],
                    limit=3,
                )
                for conflict in relevant_pairs:
                    line = _conflict_limitation(conflict, ctx.language)
                    if line not in notes:
                        notes.append(line)
            for extra in _provenance_and_unapplied_notes(
                self.deps.db_path, cited_refs, ctx.language
            ):
                if extra not in notes:
                    notes.append(extra)
            if notes != ans.limitations:
                ans = ans.model_copy(update={"limitations": notes})
        return self._finalize(ans, ctx)

    def _new_ctx(self, request: AskRequest, today_str: str, run_t0: float) -> _RunCtx:
        """Run Q0 and construct the per-run _RunCtx container."""
        traces: dict[str, StageTrace] = {}
        q0 = self._run_q0(request, traces, today_str=today_str)
        prev_lang = request.history[-1].language if request.history else None
        return _RunCtx(
            question=q0.standalone_question,
            raw_question=q0.raw_question,
            follow_up=q0.follow_up,
            prev_language=prev_lang,
            conversation_id=request.conversation_id,
            scope_ref_keys=tuple(request.scope_ref_keys) if request.scope_ref_keys else None,
            language=request.language or q0.offline_language,
            detected_language=q0.offline_language,
            explicit_language=request.language,
            as_of=q0.as_of,
            today_str=today_str,
            cfg=self._get_settings(),
            run_t0=run_t0,
            traces=traces,
        )

    def _run_body(self, request: AskRequest, today_str: str) -> Answer:
        """Execute Q0..Q8 stages inside the active observer context."""
        ctx = self._new_ctx(request, today_str, self.clock())
        ctx.analysis = self._run_q1(ctx)
        self._apply_language_resolution(ctx)
        bundle, english_fallback = self._prepare_fixed_messages(ctx)
        with using_fixed_messages(ctx.language, bundle, english_fallback=english_fallback):
            if (
                ctx.analysis is not None
                and ctx.analysis.in_scope
                and ctx.analysis.needs_clarification
            ):
                eff = _localize_date_clarification(
                    self._effective_analysis(ctx), ctx.language, bundle
                )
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

    # @feature F5.5  AnswerPipeline.run - executes Q0..Q8 for an AskRequest
    # @tests   backend/tests/f5_reasoning/test_pipeline.py
    # @demo    make demo F=F5.5
    def run(
        self,
        request: AskRequest,
        *,
        today: str | None = None,
        on_event: Callable[[dict[str, Any]], None] | None = None,
    ) -> Answer:
        """Run Q0..Q8 in order and return Answer without raising for model failures.

        Owner: Lead. Feature F5.5. Guarantees: every stage appends a StageTrace;
        Q0 condenses follow-ups statelessly from history before Q1; optional on_event
        receives stage_started and stage events (observer errors are swallowed);
        QuotaExhausted/DailyBudgetExceeded -> 'retrieval_only'; PromptTooLarge shortens
        context once; out_of_scope, low retrieval score, or two failed verifications ->
        'refused'; missing calculation facts -> 'needs_clarification'.
        Example: pipeline.run(AskRequest(question="Duree du conge ?"))
        """
        token = _STAGE_OBSERVER.set(on_event)
        try:
            return self._run_body(request, today or today_iso())
        finally:
            _STAGE_OBSERVER.reset(token)

    def _run_after_analysis(self, ctx: _RunCtx) -> Answer:
        """Continue pipeline execution from Q2 through Q8."""
        base_query = self._select_search_query(ctx)
        terms = self._run_q2(ctx)
        query = " ".join([base_query, *terms]) if terms else base_query
        items, err_summary = self._run_q3(query, ctx)
        if items is None:
            return self._error_answer(ctx, err_summary)
        ctx.q3_items = list(items)
        ctx.items = list(items)
        if _has_scope_conflict(ctx):
            ctx.scope_conflict = True
            q3 = ctx.traces["Q3"]
            ctx.traces["Q3"] = q3.model_copy(update={"data": {**q3.data, "scope_conflict": True}})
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
    vm = VersionManager(db_path)
    bm25 = Bm25Retriever(db_path, version_manager=vm)
    dense = DenseRetriever(db_path, make_embedder(cfg), _DEFAULT_VECTORS_PATH, version_manager=vm)
    retrievers: dict[str, Retriever] = {
        "bm25": bm25,
        "dense": dense,
        "hybrid": HybridRetriever([bm25, dense]),
    }
    deps = PipelineDeps(
        db_path=db_path,
        gateway=gateway,
        retriever=retrievers[cfg.pipeline_retriever],
        version_manager=vm,
        ontology=OntologyService(db_path),
        graph=GraphService(db_path),
        analyzer=QueryAnalyzer(gateway),
        generator=AnswerGenerator(gateway),
        verifier=CitationVerifier(db_path),
        composer=AnswerComposer(),
        scorer=ConfidenceScorer(),
        rule_engine=RuleEngine(),
        condenser=QuestionCondenser(gateway, use_llm=(cfg.llm_mode == "real"), db_path=db_path),
    )
    pipeline = AnswerPipeline(deps)
    pipeline._settings = cfg
    return pipeline


def _parse_cli_args(argv: list[str] | None) -> argparse.Namespace:
    """Parse CLI arguments for the F5.5 question-answering command."""
    parser = argparse.ArgumentParser(prog="python -m app.f5_reasoning.pipeline")
    parser.add_argument("question", help="User question in any language")
    parser.add_argument("--as-of", dest="as_of", default=None, help="ISO date YYYY-MM-DD")
    parser.add_argument(
        "--retriever",
        choices=("bm25", "dense", "hybrid"),
        default=None,
        help="Override default retriever for this run",
    )
    parser.add_argument(
        "--history-file",
        dest="history_file",
        default=None,
        help="Path to a JSON file containing a list of Turn objects",
    )
    parser.add_argument("--debug", action="store_true", help="Show per-stage debug payloads")
    return parser.parse_args(argv)


def _load_history_file(path_str: str | None) -> list[Turn]:
    """Load and validate a JSON list of Turn objects from disk for CLI follow-ups."""
    if not path_str:
        return []
    raw = json.loads(Path(path_str).read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("history file must contain a JSON list of Turn objects")
    return [Turn.model_validate(item) for item in raw]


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
    q0 = next((tr for tr in answer.stages if tr.stage == "Q0"), None)
    method = (q0.data.get("method") if q0 else None) or "none"
    print(f"status={answer.status} | confidence={answer.confidence} | language={answer.language}")
    print(
        f"follow_up={answer.follow_up} | method={method} | "
        f"standalone_question={answer.standalone_question or answer.question}"
    )
    if answer.refusal_reason:
        print(f"refusal_reason: {answer.refusal_reason}")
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
    configure_logging()
    ns = _parse_cli_args(argv)
    try:
        history = _load_history_file(ns.history_file)
        req = AskRequest(question=ns.question, as_of_date=ns.as_of, debug=ns.debug, history=history)
    except (OSError, ValueError, ValidationError) as exc:
        print(str(exc))
        return 2
    db_path = resolve_db_path(get_settings())
    if not db_path.is_file():
        print("database not found: run python tools/run.py db-init and db-load")
        return 2
    pipe = (
        build_pipeline()
        if ns.retriever is None
        else build_pipeline(replace(get_settings(), pipeline_retriever=ns.retriever))
    )
    answer = pipe.run(req)
    _print_answer(answer, debug=req.debug)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
