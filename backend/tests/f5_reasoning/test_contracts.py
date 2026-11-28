"""Contract tests for F5 reasoning, calculation, verification and pipeline stubs."""

from dataclasses import fields
from pathlib import Path
from typing import get_args

import pytest

from app.common.llm_backends import FakeBackend
from app.common.llm_gateway import LLMGateway
from app.common.models import (
    Analysis,
    Answer,
    AskRequest,
    ConfidenceDecision,
    ConfidenceSignals,
    GeneratedAnswer,
    StageTrace,
    VerificationReport,
)
from app.f3_versions.version_manager import VersionManager
from app.f4_retrieval.fusion import HybridRetriever
from app.f4_retrieval.graph import GraphService
from app.f4_retrieval.ontology import OntologyService
from app.f5_reasoning.calculator import add_period, elapsed, seniority_months
from app.f5_reasoning.composer import AnswerComposer
from app.f5_reasoning.confidence import ConfidenceScorer
from app.f5_reasoning.generator import AnswerGenerator
from app.f5_reasoning.pipeline import STAGES, AnswerPipeline, PipelineDeps, build_pipeline
from app.f5_reasoning.query_analyzer import QueryAnalyzer
from app.f5_reasoning.rule_engine import RuleEngine, load_rule_cards
from app.f5_reasoning.verifier import CitationVerifier, normalize_for_match
from tests.contract_utils import assert_params


def _fake_deps(tmp_path: Path) -> PipelineDeps:
    """Build valid PipelineDeps with FAKE objects without touching disk or network."""
    db = tmp_path / "fake.sqlite"
    gw = LLMGateway(backend=FakeBackend(), db_path=db)
    return PipelineDeps(
        db_path=db,
        gateway=gw,
        retriever=HybridRetriever([]),
        version_manager=VersionManager(db),
        ontology=OntologyService(db),
        graph=GraphService(db),
        analyzer=QueryAnalyzer(gw),
        generator=AnswerGenerator(gw),
        verifier=CitationVerifier(db),
        composer=AnswerComposer(),
        scorer=ConfidenceScorer(),
        rule_engine=RuleEngine(),
    )


def test_analyzer_generator_verifier_contracts(tmp_path: Path) -> None:
    """Verify QueryAnalyzer, AnswerGenerator and CitationVerifier contracts."""
    assert_params(QueryAnalyzer.__init__, ["gateway"])
    assert_params(QueryAnalyzer.analyze, ["question", "today"])
    assert_params(AnswerGenerator.__init__, ["gateway"])
    assert_params(
        AnswerGenerator.generate, ["question", "analysis", "articles", "trace", "failures"]
    )
    assert_params(normalize_for_match, ["text"])
    assert_params(CitationVerifier.__init__, ["db_path"])
    assert_params(
        CitationVerifier.verify, ["generated", "context", "as_of", "calc_outputs", "attempt"]
    )
    deps = _fake_deps(tmp_path)
    an = Analysis(question_language="fr", in_scope=True, difficulty="direct")
    ga = GeneratedAnswer(short_answer="s", explanation="e")
    for call in (
        lambda: deps.analyzer.analyze("q", today="2026-01-01"),
        lambda: deps.generator.generate("q", an, []),
    ):
        with pytest.raises(NotImplementedError, match="Anas"):
            call()
    assert isinstance(normalize_for_match("txt"), str)
    report = deps.verifier.verify(ga, context=[], as_of="2026-01-01")
    assert isinstance(report, VerificationReport)


def test_rules_and_calculator_contracts(tmp_path: Path) -> None:
    """Verify RuleEngine, load_rule_cards and calculator signatures and Moundji stubs."""
    assert_params(RuleEngine.forward_chain, ["facts", "rules"])
    assert_params(load_rule_cards, ["db_path", "article_version_ids", "validated_only"])
    assert_params(elapsed, ["start", "end"])
    assert_params(add_period, ["start", "amount", "unit"])
    assert_params(seniority_months, ["start", "end"])

    eng = RuleEngine()
    for call in (
        lambda: eng.forward_chain({}, []),
        lambda: load_rule_cards(tmp_path / "db.sqlite", [1]),
        lambda: elapsed("2020-01-01", "2021-01-01"),
        lambda: add_period("2020-01-01", 1, "day"),
        lambda: seniority_months("2020-01-01", "2021-01-01"),
    ):
        with pytest.raises(NotImplementedError, match="Moundji"):
            call()


def test_confidence_and_composer_contracts() -> None:
    """Verify ConfidenceScorer and AnswerComposer signatures and Lead stubs."""
    assert_params(ConfidenceScorer.score, ["signals"])
    assert_params(
        AnswerComposer.compose,
        [
            "question",
            "analysis",
            "generated",
            "verification",
            "context",
            "retrieved",
            "trace",
            "signals",
            "stages",
        ],
    )
    assert_params(AnswerComposer.refuse, ["question", "reason", "language", "closest", "stages"])
    assert_params(AnswerComposer.clarification, ["question", "analysis", "stages"])
    assert_params(
        AnswerComposer.retrieval_only, ["question", "language", "retrieved", "reason", "stages"]
    )


def test_composer_and_scorer_contracts_return_models() -> None:
    """Verify ConfidenceScorer and AnswerComposer return valid domain models."""
    sig = ConfidenceSignals(
        score_margin=0.1,
        verifier_passed=True,
        retried=False,
        n_sources=1,
        interpretation_only=False,
        calculation_used=False,
        outside_snapshot=False,
    )
    an = Analysis(question_language="fr", in_scope=True, difficulty="direct")
    ga = GeneratedAnswer(short_answer="s", explanation="e")
    comp = AnswerComposer()
    assert isinstance(ConfidenceScorer().score(sig), ConfidenceDecision)
    for out in (
        comp.compose(
            question="q",
            analysis=an,
            generated=ga,
            verification=VerificationReport(passed=True),
            context=[],
            retrieved=[],
            trace=None,
            signals=sig,
            stages=[],
        ),
        comp.refuse(question="q", reason="no_result", language="fr", closest=[], stages=[]),
        comp.clarification(question="q", analysis=an, stages=[]),
        comp.retrieval_only(
            question="q", language="fr", retrieved=[], reason="retrieval_only", stages=[]
        ),
    ):
        assert isinstance(out, Answer)


def test_pipeline_stages_deps_and_stubs(tmp_path: Path) -> None:
    """Verify STAGES Q0..Q8, exact 12 PipelineDeps fields, and AnswerPipeline stubs."""
    stage_ids = tuple(entry[0] for entry in STAGES)
    assert stage_ids == ("Q0", "Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "Q8")
    assert stage_ids == get_args(StageTrace.model_fields["stage"].annotation)
    assert [f.name for f in fields(PipelineDeps)] == [
        "db_path",
        "gateway",
        "retriever",
        "version_manager",
        "ontology",
        "graph",
        "analyzer",
        "generator",
        "verifier",
        "composer",
        "scorer",
        "rule_engine",
    ]
    assert_params(AnswerPipeline.__init__, ["deps"])
    assert_params(AnswerPipeline.run, ["request", "today"])
    assert_params(build_pipeline, ["settings"])
    pipe = AnswerPipeline(_fake_deps(tmp_path))
    ans = pipe.run(AskRequest(question="question test"))
    assert isinstance(ans, Answer)
    assert [s.stage for s in ans.stages] == list(stage_ids)
    assert isinstance(build_pipeline(), AnswerPipeline)
