"""Evaluation benchmark execution and persistence contracts (Feature F7.2)."""

from collections.abc import Mapping, Sequence
from pathlib import Path

from app.common.models import EvalQuestion, RunConfig, RunReport
from app.f4_retrieval.retriever import Retriever
from app.f5_reasoning.pipeline import AnswerPipeline


# @feature F7.2  EvalRunner - runs retrieval or end-to-end QA benchmarks reproducibly
# @tests   backend/tests/f7_eval/test_contracts.py
# @demo    make demo F=F7.2
class EvalRunner:
    """Stub benchmark runner executing retrieval or full AnswerPipeline evaluations.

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
        self.db_path = db_path
        self.retrievers = dict(retrievers)
        self.pipeline = pipeline

    # @feature F7.2  EvalRunner.run_all - evaluates RunConfig across EvalQuestions
    # @tests   backend/tests/f7_eval/test_contracts.py
    # @demo    make demo F=F7.2
    def run_all(self, config: RunConfig, questions: Sequence[EvalQuestion]) -> RunReport:
        """Execute configured retriever/pipeline across questions and aggregate metrics.

        Owner: Lead. Feature F7.2. Guarantees stratified MetricSummary by language and level.
        Inputs: RunConfig and sequence of EvalQuestion. Outputs: RunReport.
        Example: runner.run_all(RunConfig(name="dev-bm25", retriever="bm25"), questions)
        """
        raise NotImplementedError("EvalRunner.run_all: not implemented yet (Lead, F7.2)")

    # @feature F7.2  EvalRunner.store - persists RunReport into qa_run and qa_result tables
    # @tests   backend/tests/f7_eval/test_contracts.py
    # @demo    make demo F=F7.2
    def store(self, report: RunReport) -> int:
        """Persist a completed RunReport and per-question outcomes into SQLite.

        Owner: Lead. Feature F7.2. Guarantees transactional write returning qa_run.id.
        Inputs: RunReport. Outputs: inserted run_id integer.
        Example: runner.store(report)
        """
        raise NotImplementedError("EvalRunner.store: not implemented yet (Lead, F7.2)")
