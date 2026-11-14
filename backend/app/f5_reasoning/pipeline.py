"""End-to-end Q0..Q8 question-answering pipeline contract (Feature F5.5)."""

from dataclasses import dataclass
from pathlib import Path

from app.common.config import Settings
from app.common.llm_gateway import LLMGateway
from app.common.models import Answer, AskRequest
from app.f3_versions.version_manager import VersionManager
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


# @feature F5.5  AnswerPipeline - orchestrates Q0..Q8 deterministic/LLM answer stages
# @tests   backend/tests/f5_reasoning/test_contracts.py
# @demo    make demo F=F5.5
class AnswerPipeline:
    """Stub orchestrator running stages Q0 through Q8 in strict sequence.

    Owner: Lead. Feature F5.5.
    Inputs: deps (PipelineDeps).
    Outputs: AnswerPipeline instance.
    Example: AnswerPipeline(deps)
    """

    def __init__(self, deps: PipelineDeps) -> None:
        """Store injected pipeline dependencies."""
        self.deps = deps

    # @feature F5.5  AnswerPipeline.run - executes Q0..Q8 for an AskRequest
    # @tests   backend/tests/f5_reasoning/test_contracts.py
    # @demo    make demo F=F5.5
    def run(self, request: AskRequest, *, today: str | None = None) -> Answer:
        """Run Q0..Q8 in order and return Answer without raising for model failures.

        Owner: Lead. Feature F5.5. Guarantees: every stage appends a StageTrace;
        QuotaExhausted/DailyBudgetExceeded -> 'retrieval_only'; PromptTooLarge shortens
        context once; out_of_scope, low retrieval score, or two failed verifications ->
        'refused'; missing calculation facts -> 'needs_clarification'.
        Example: pipeline.run(AskRequest(question="Duree du conge ?"))
        """
        raise NotImplementedError("AnswerPipeline.run: not implemented yet (Lead, F5.5)")


# @feature F5.5  build_pipeline - constructs an AnswerPipeline from Settings
# @tests   backend/tests/f5_reasoning/test_contracts.py
# @demo    make demo F=F5.5
def build_pipeline(settings: Settings | None = None) -> AnswerPipeline:
    """Wire default concrete services from Settings into an AnswerPipeline.

    Owner: Lead. Feature F5.5. Loads Settings via get_settings() when settings is None.
    Inputs: optional Settings. Outputs: configured AnswerPipeline.
    Example: pipeline = build_pipeline()
    """
    raise NotImplementedError("build_pipeline: not implemented yet (Lead, F5.5)")
