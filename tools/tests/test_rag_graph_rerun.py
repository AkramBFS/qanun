"""Tests for the pure helpers of tools/rag_graph_rerun.py (no database, no model)."""

import importlib.util
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location(
    "rag_graph_rerun", Path(__file__).resolve().parents[1] / "rag_graph_rerun.py"
)
assert _SPEC is not None and _SPEC.loader is not None
rerun = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rerun)


def test_first_ref_rank_finds_first_expected_ref() -> None:
    assert rerun.first_ref_rank(["law#2", "law#5", "law#7"], ["law#7", "law#5"]) == 2


def test_first_ref_rank_returns_none_when_missing() -> None:
    assert rerun.first_ref_rank(["law#2"], ["law#9"]) is None
    assert rerun.first_ref_rank([], ["law#9"]) is None


def test_summarize_counts_misses_as_zero() -> None:
    scores = rerun.summarize([1, 4, None, None])
    assert scores["Hit@1"] == 0.25
    assert scores["Hit@3"] == 0.25
    assert scores["Hit@5"] == 0.5
    assert scores["MRR"] == (1 + 1 / 4) / 4


def test_summarize_empty_list() -> None:
    assert rerun.summarize([]) == {
        "Hit@1": 0.0,
        "Hit@3": 0.0,
        "Hit@5": 0.0,
        "Hit@10": 0.0,
        "MRR": 0.0,
    }
