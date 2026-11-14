"""Tests for Reciprocal Rank Fusion and HybridRetriever contract (Feature F4.3)."""

import pytest

from app.f4_retrieval.fusion import HybridRetriever, rrf_fuse
from app.f4_retrieval.retriever import Retriever
from tests.contract_utils import assert_params


def test_rrf_fuse_two_rankings_scores_and_order() -> None:
    """Fuse two rankings with k=60 matching exact RRF sums and tie breaks."""
    fused = rrf_fuse([[1, 2, 3], [3, 1, 4]], k=60)
    assert [doc_id for doc_id, _ in fused] == [1, 3, 2, 4]
    scores = dict(fused)
    assert scores[1] == pytest.approx(1 / 61 + 1 / 62)
    assert scores[3] == pytest.approx(1 / 63 + 1 / 61)
    assert scores[2] == pytest.approx(1 / 62)
    assert scores[4] == pytest.approx(1 / 63)


def test_rrf_fuse_ties_overlap_and_single_ranking() -> None:
    """Verify tie-breaking by smaller id, overlap preference, and single ranking order."""
    assert [doc_id for doc_id, _ in rrf_fuse([[1], [2]])] == [1, 2]
    assert [doc_id for doc_id, _ in rrf_fuse([[1, 2], [2, 3]])] == [2, 1, 3]
    assert [doc_id for doc_id, _ in rrf_fuse([[9, 4, 7]])] == [9, 4, 7]


def test_rrf_fuse_limit_k1_and_empty_inputs() -> None:
    """Verify limit truncation, k=1 scoring formula, and empty ranking lists."""
    limited = rrf_fuse([[1, 2, 3], [3, 1, 4]], k=60, limit=2)
    assert [doc_id for doc_id, _ in limited] == [1, 3]
    k1 = dict(rrf_fuse([[10, 20]], k=1))
    assert k1[10] == pytest.approx(1 / 2)
    assert k1[20] == pytest.approx(1 / 3)
    assert rrf_fuse([]) == []
    assert rrf_fuse([[], []]) == []


def test_rrf_fuse_invalid_inputs_raise_value_error() -> None:
    """Reject duplicate ids within one ranking, k < 1, or limit < 1."""
    with pytest.raises(ValueError):
        rrf_fuse([[1, 1]])
    with pytest.raises(ValueError):
        rrf_fuse([[1]], k=0)
    with pytest.raises(ValueError):
        rrf_fuse([[1]], limit=0)


def test_hybrid_retriever_contract() -> None:
    """Verify HybridRetriever params, protocol membership, name and stub raise."""
    assert_params(HybridRetriever.__init__, ["retrievers", "rrf_k"])
    assert_params(HybridRetriever.search, ["query", "as_of", "k", "languages"])
    hybrid = HybridRetriever([], rrf_k=60)
    assert hybrid.name == "hybrid"
    assert isinstance(hybrid, Retriever)
    with pytest.raises(NotImplementedError, match="Lead"):
        hybrid.search("conge")
