"""Contract tests for F7 evaluation questions, metrics, runner and tables stubs."""

from pathlib import Path

import pytest

from app.common.models import (
    EvalQuestion,
    MetricSummary,
    QuestionOutcome,
    RunConfig,
    RunReport,
)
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


def test_questions_and_tables_contracts() -> None:
    """Verify F7.1 questions and F7.4 tables signatures and implementation."""
    assert_params(load_questions_csv, ["path"])
    assert_params(import_questions, ["db_path", "questions", "replace"])
    assert_params(assign_split, ["questions", "heldout_fraction", "seed"])
    assert_params(comparison_table, ["reports", "fmt"])

    # Implemented F7.4 comparison_table formatting
    rep = RunReport(
        config=RunConfig(name="test-run", retriever="bm25"),
        outcomes=[],
        summary=MetricSummary(
            n=3,
            hit_at_1=0.333,
            hit_at_3=0.667,
            hit_at_5=0.667,
            mrr=0.444,
            refusal_accuracy=1.0,
            citation_validity=0.95,
        ),
    )
    md_table = comparison_table([rep], fmt="markdown")
    expected_header = (
        "| Run | Retriever | n | Hit@1 | Hit@3 | Hit@5 | MRR | Refusal Acc | Citation Val |"
    )
    assert expected_header in md_table
    assert "| test-run | bm25 | 3 | 0.333 | 0.667 | 0.667 | 0.444 | 1.000 | 0.950 |" in md_table

    csv_table = comparison_table([rep], fmt="csv")
    assert "Run,Retriever,n,Hit@1,Hit@3,Hit@5,MRR,Refusal Acc,Citation Val" in csv_table
    assert "test-run,bm25,3,0.333,0.667,0.667,0.444,1.000,0.950" in csv_table

    # Empty reports list returns header
    empty_md = comparison_table([], fmt="markdown")
    assert expected_header in empty_md

    with pytest.raises(ValueError, match="Unknown format"):
        comparison_table([rep], fmt="html")  # type: ignore[arg-type]


def test_eval_metrics_contracts() -> None:
    """Verify F7.3 metric signatures, parameter validation and hand-checked values."""
    assert_params(hit_at_k, ["expected", "retrieved", "k"])
    assert_params(recall_at_k, ["expected", "retrieved", "k"])
    assert_params(reciprocal_rank, ["expected", "retrieved"])
    assert_params(rank_of_first_expected, ["expected", "retrieved"])
    assert_params(summarize, ["outcomes", "questions"])

    # Parameter validation
    with pytest.raises(ValueError, match="k must be an integer >= 1"):
        hit_at_k(["a#1"], ["a#1"], 0)
    with pytest.raises(ValueError, match="k must be an integer >= 1"):
        recall_at_k(["a#1"], ["a#1"], -1)

    # Empty expected returns 0.0 or None
    assert hit_at_k([], ["a#1"], 3) == 0.0
    assert recall_at_k([], ["a#1"], 3) == 0.0
    assert reciprocal_rank([], ["a#1"]) == 0.0
    assert rank_of_first_expected([], ["a#1"]) is None

    # Hand-checked toy cases: ranks 1, 3, and absent
    # Q1: expected 'a#1', retrieved ['a#1', 'a#2'] -> rank 1
    assert rank_of_first_expected(["a#1"], ["a#1", "a#2"]) == 1
    assert hit_at_k(["a#1"], ["a#1", "a#2"], 1) == 1.0
    assert hit_at_k(["a#1"], ["a#1", "a#2"], 3) == 1.0
    assert reciprocal_rank(["a#1"], ["a#1", "a#2"]) == 1.0

    # Q2: expected 'a#3', retrieved ['a#1', 'a#2', 'a#3'] -> rank 3
    assert rank_of_first_expected(["a#3"], ["a#1", "a#2", "a#3"]) == 3
    assert hit_at_k(["a#3"], ["a#1", "a#2", "a#3"], 1) == 0.0
    assert hit_at_k(["a#3"], ["a#1", "a#2", "a#3"], 3) == 1.0
    assert reciprocal_rank(["a#3"], ["a#1", "a#2", "a#3"]) == pytest.approx(1 / 3)

    # Q3: expected 'a#9', retrieved ['a#1', 'a#2', 'a#3'] -> absent
    assert rank_of_first_expected(["a#9"], ["a#1", "a#2", "a#3"]) is None
    assert hit_at_k(["a#9"], ["a#1", "a#2", "a#3"], 1) == 0.0
    assert hit_at_k(["a#9"], ["a#1", "a#2", "a#3"], 3) == 0.0
    assert reciprocal_rank(["a#9"], ["a#1", "a#2", "a#3"]) == 0.0

    # Hand-checked aggregate numbers for ranks 1, 3, absent:
    # Recall@1: (1 + 0 + 0) / 3 = 0.333
    # Recall@3: (1 + 1 + 0) / 3 = 0.667
    # MRR: (1.0 + 1/3 + 0.0) / 3 = 4/9 = 0.444
    q1 = EvalQuestion(
        external_id="Q1",
        question="Q1",
        language="fr",
        level="direct",
        expected_article_refs=["a#1"],
    )
    q2 = EvalQuestion(
        external_id="Q2",
        question="Q2",
        language="fr",
        level="direct",
        expected_article_refs=["a#3"],
    )
    q3 = EvalQuestion(
        external_id="Q3",
        question="Q3",
        language="fr",
        level="direct",
        expected_article_refs=["a#9"],
    )

    o1 = QuestionOutcome(
        external_id="Q1", status="ok", retrieved_refs=["a#1", "a#2"], rank_of_expected=1
    )
    o2 = QuestionOutcome(
        external_id="Q2", status="ok", retrieved_refs=["a#1", "a#2", "a#3"], rank_of_expected=3
    )
    o3 = QuestionOutcome(
        external_id="Q3", status="ok", retrieved_refs=["a#1", "a#2", "a#3"], rank_of_expected=None
    )

    summary = summarize([o1, o2, o3], [q1, q2, q3])
    assert summary.n == 3
    assert summary.hit_at_1 == pytest.approx(0.3333, abs=1e-3)
    assert summary.hit_at_3 == pytest.approx(0.6667, abs=1e-3)
    assert summary.hit_at_5 == pytest.approx(0.6667, abs=1e-3)
    assert summary.mrr == pytest.approx(0.4444, abs=1e-3)


def test_eval_runner_contract(tmp_path: Path) -> None:
    """Verify EvalRunner signatures and real run_all/store contract return types."""
    from app.common.migrate import db_init
    from app.f4_retrieval.bm25 import Bm25Retriever

    assert_params(EvalRunner.__init__, ["db_path", "retrievers", "pipeline"])
    assert_params(EvalRunner.run_all, ["config", "questions"])
    assert_params(EvalRunner.store, ["report"])
    db_file = tmp_path / "db.sqlite"
    db_init(db_file)
    runner = EvalRunner(db_file, {"bm25": Bm25Retriever(db_file)})
    cfg = RunConfig(name="fake-run", retriever="bm25")
    rep = runner.run_all(cfg, [])
    assert isinstance(rep, RunReport)
    assert isinstance(rep.summary, MetricSummary)
    run_id = runner.store(rep)
    assert isinstance(run_id, int) and run_id >= 1
