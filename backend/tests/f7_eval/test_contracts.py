"""Contract tests for F7 evaluation questions, metrics, runner and tables stubs."""

from pathlib import Path

import pytest

from app.common.models import MetricSummary, RunConfig, RunReport
from app.f7_eval.metrics import (
    hit_at_k,
    rank_of_first_expected,
    recall_at_k,
    reciprocal_rank,
    summarize,
)
from app.f7_eval.questions import assign_split, import_questions, load_questions_csv
from app.f7_eval.runner import EvalRunner
from app.f7_eval.tables import comparison_table
from tests.contract_utils import assert_params


def test_questions_and_tables_contracts(tmp_path: Path) -> None:
    """Verify F7.1 questions and F7.4 tables signatures and Moundji stubs."""
    assert_params(load_questions_csv, ["path"])
    assert_params(import_questions, ["db_path", "questions", "replace"])
    assert_params(assign_split, ["questions", "heldout_fraction", "seed"])
    assert_params(comparison_table, ["reports", "fmt"])
    for call in (
        lambda: load_questions_csv(tmp_path / "q.csv"),
        lambda: import_questions(tmp_path / "db.sqlite", []),
        lambda: assign_split([]),
        lambda: comparison_table([]),
    ):
        with pytest.raises(NotImplementedError, match="Moundji"):
            call()


def test_eval_metrics_contracts() -> None:
    """Verify F7.3 metric signatures and Moundji NotImplementedError stubs."""
    assert_params(hit_at_k, ["expected", "retrieved", "k"])
    assert_params(recall_at_k, ["expected", "retrieved", "k"])
    assert_params(reciprocal_rank, ["expected", "retrieved"])
    assert_params(rank_of_first_expected, ["expected", "retrieved"])
    assert_params(summarize, ["outcomes", "questions"])
    for call in (
        lambda: hit_at_k(["a#1"], ["a#1"], 1),
        lambda: recall_at_k(["a#1"], ["a#1"], 1),
        lambda: reciprocal_rank(["a#1"], ["a#1"]),
        lambda: rank_of_first_expected(["a#1"], ["a#1"]),
        lambda: summarize([], []),
    ):
        with pytest.raises(NotImplementedError, match="Moundji"):
            call()


def test_eval_runner_contract(tmp_path: Path) -> None:
    """Verify EvalRunner signatures and Lead NotImplementedError stubs."""
    assert_params(EvalRunner.__init__, ["db_path", "retrievers", "pipeline"])
    assert_params(EvalRunner.run_all, ["config", "questions"])
    assert_params(EvalRunner.store, ["report"])
    runner = EvalRunner(tmp_path / "db.sqlite", {})
    cfg = RunConfig(name="fake-run", retriever="bm25")
    rep = RunReport(
        config=cfg,
        outcomes=[],
        summary=MetricSummary(n=0, hit_at_1=0.0, hit_at_3=0.0, hit_at_5=0.0, mrr=0.0),
    )
    with pytest.raises(NotImplementedError, match="Lead"):
        runner.run_all(cfg, [])
    with pytest.raises(NotImplementedError, match="Lead"):
        runner.store(rep)
