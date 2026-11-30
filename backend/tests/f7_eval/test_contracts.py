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


def test_questions_and_tables_contracts(tmp_path: Path) -> None:
    """Verify F7.1 questions stubs and F7.4 tables formatting contract."""
    assert_params(load_questions_csv, ["path"])
    assert_params(import_questions, ["db_path", "questions", "replace"])
    assert_params(assign_split, ["questions", "heldout_fraction", "seed"])
    assert_params(comparison_table, ["reports", "fmt"])

    # Unimplemented F7.1 stubs raise NotImplementedError
    for call in (
        lambda: load_questions_csv(tmp_path / "q.csv"),
        lambda: import_questions(tmp_path / "db.sqlite", []),
        lambda: assign_split([]),
    ):
        with pytest.raises(NotImplementedError, match="Moundji"):
            call()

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

    with pytest.raises(ValueError, match="Unknown format"):
        comparison_table([rep], fmt="html")  # type: ignore[arg-type]


def test_eval_metrics_contracts() -> None:
    """Verify F7.3 metric signatures, boundary checks and exact toy aggregation."""
    assert_params(hit_at_k, ["expected", "retrieved", "k"])
    assert_params(recall_at_k, ["expected", "retrieved", "k"])
    assert_params(reciprocal_rank, ["expected", "retrieved"])
    assert_params(rank_of_first_expected, ["expected", "retrieved"])
    assert_params(summarize, ["outcomes", "questions"])

    # Boundary and input guards
    with pytest.raises(ValueError, match="k must be an integer >= 1"):
        hit_at_k(["a#1"], ["a#1"], 0)
    with pytest.raises(ValueError, match="k must be an integer >= 1"):
        recall_at_k(["a#1"], ["a#1"], -1)

    assert hit_at_k([], ["a#1"], 5) == 0.0
    assert hit_at_k(["a#1"], ["x#1", "a#1"], 2) == 1.0
    assert hit_at_k(["a#1"], ["x#1", "a#1"], 1) == 0.0
    assert recall_at_k([], ["a#1"], 5) == 0.0
    assert recall_at_k(["a#1", "a#2"], ["x#1", "a#1"], 2) == 0.5
    assert reciprocal_rank([], ["a#1"]) == 0.0
    assert reciprocal_rank(["a#1"], ["x#1", "a#1"]) == 0.5
    assert rank_of_first_expected([], ["a#1"]) is None
    assert rank_of_first_expected(["a#1"], ["x#1", "a#1"]) == 2

    # Toy dataset: ranks 1, 3, absent
    # Q1: hit at rank 1
    # Q2: hit at rank 3
    # Q3: not retrieved
    # Q4: refusal question, correctly refused
    # Q5: skipped question
    questions = [
        EvalQuestion(
            external_id="Q1",
            question="Question 1?",
            language="fr",
            level="direct",
            expected_article_refs=["law#1"],
        ),
        EvalQuestion(
            external_id="Q2",
            question="Question 2?",
            language="fr",
            level="direct",
            expected_article_refs=["law#2"],
        ),
        EvalQuestion(
            external_id="Q3",
            question="Question 3?",
            language="fr",
            level="direct",
            expected_article_refs=["law#3"],
        ),
        EvalQuestion(
            external_id="Q4",
            question="Question 4 out?",
            language="fr",
            level="out_of_scope",
            should_refuse=True,
            expected_article_refs=[],
        ),
        EvalQuestion(
            external_id="Q5",
            question="Question 5 skip?",
            language="fr",
            level="direct",
            expected_article_refs=["law#5"],
        ),
    ]

    outcomes = [
        QuestionOutcome(
            external_id="Q1",
            status="ok",
            retrieved_refs=["law#1", "law#10"],
            rank_of_expected=1,
            citation_valid=True,
        ),
        QuestionOutcome(
            external_id="Q2",
            status="ok",
            retrieved_refs=["law#20", "law#21", "law#2"],
            rank_of_expected=3,
            citation_valid=True,
        ),
        QuestionOutcome(
            external_id="Q3",
            status="ok",
            retrieved_refs=["law#30", "law#31"],
            rank_of_expected=None,
            citation_valid=False,
        ),
        QuestionOutcome(
            external_id="Q4",
            status="ok",
            retrieved_refs=[],
            refused=True,
        ),
        QuestionOutcome(
            external_id="Q5",
            status="skipped",
            retrieved_refs=[],
        ),
    ]

    summary = summarize(outcomes, questions)
    assert summary.n == 3
    assert summary.skipped == 1
    assert pytest.approx(summary.hit_at_1, abs=1e-3) == 0.333
    assert pytest.approx(summary.hit_at_3, abs=1e-3) == 0.667
    assert pytest.approx(summary.hit_at_5, abs=1e-3) == 0.667
    # MRR: (1/1 + 1/3 + 0) / 3 = 1.3333 / 3 = 0.4444...
    assert pytest.approx(summary.mrr, abs=1e-3) == 0.444
    assert summary.refusal_accuracy == 1.0
    # Citation validity: 2 valid out of 3 scorable = 0.6667
    assert pytest.approx(summary.citation_validity, abs=1e-3) == 0.667


def test_eval_runner_contract(tmp_path: Path) -> None:
    """Verify EvalRunner signatures and Lead NotImplementedError stubs."""
    assert_params(EvalRunner.__init__, ["db_path", "retrievers", "pipeline"])
    assert_params(EvalRunner.run_all, ["config", "questions"])
    assert_params(EvalRunner.store, ["report"])
    runner = EvalRunner(tmp_path / "db.sqlite", {})
    with pytest.raises(NotImplementedError, match="Lead"):
        runner.run_all(RunConfig(name="dev", retriever="bm25"), [])
    with pytest.raises(NotImplementedError, match="Lead"):
        runner.store(
            RunReport(
                config=RunConfig(name="dev", retriever="bm25"),
                outcomes=[],
                summary=MetricSummary(n=0, hit_at_1=0.0, hit_at_3=0.0, hit_at_5=0.0, mrr=0.0),
            )
        )
