"""Tests for Reciprocal Rank Fusion and HybridRetriever contract (Feature F4.3)."""

import pytest

from app.common.models import Language, RetrievedArticle
from app.f4_retrieval.dense import EmbedderUnavailable, EmbeddingsMissing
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
    """Verify HybridRetriever params, protocol membership, name and empty search."""
    assert_params(HybridRetriever.__init__, ["retrievers", "rrf_k"])
    assert_params(HybridRetriever.search, ["query", "as_of", "k", "languages"])
    hybrid = HybridRetriever([], rrf_k=60)
    assert hybrid.name == "hybrid"
    assert isinstance(hybrid, Retriever)
    assert hybrid.search("conge") == []


class _FakeChildRetriever:
    """Minimal fake Retriever returning fixed RetrievedArticle hits and recording calls."""

    def __init__(
        self,
        name: str,
        ids: list[int] | None = None,
        *,
        error: Exception | None = None,
    ) -> None:
        self.name = name
        self.ids = ids or []
        self.error = error
        self.calls: list[tuple[str, str | None, int, tuple[Language, ...] | None]] = []

    def search(
        self,
        query: str,
        *,
        as_of: str | None = None,
        k: int = 10,
        languages: tuple[Language, ...] | None = None,
    ) -> list[RetrievedArticle]:
        """Record args and return fixed hits or raise configured exception."""
        self.calls.append((query, as_of, k, languages))
        if self.error is not None:
            raise self.error
        return [
            RetrievedArticle(
                version_id=vid,
                ref=f"fake-law#{vid}",
                language="fr",
                rank=pos,
                score=1.0 / pos,
                found_by=[self.name],
                method_scores={self.name: 1.0 / pos},
                method_ranks={self.name: pos},
                snippet=f"text-{self.name}-{vid}",
            )
            for pos, vid in enumerate(self.ids, start=1)
        ]


def test_hybrid_fusion_order_provenance_and_determinism() -> None:
    """Verify RRF order [1,3,2,4], found_by, method_scores/ranks unions, and determinism."""
    r_bm25 = _FakeChildRetriever("bm25", [1, 2, 3])
    r_dense = _FakeChildRetriever("dense", [3, 1, 4])
    hybrid = HybridRetriever([r_bm25, r_dense], rrf_k=60)
    assert isinstance(hybrid, Retriever)

    res = hybrid.search("conge", k=10)
    assert [r.version_id for r in res] == [1, 3, 2, 4]
    assert [r.rank for r in res] == [1, 2, 3, 4]
    assert res[0].found_by == ["bm25", "dense"]
    assert res[0].method_ranks == {"bm25": 1, "dense": 2}
    assert res[0].method_scores == {"bm25": 1.0, "dense": 0.5}
    assert res[0].score == pytest.approx(1 / 61 + 1 / 62)
    assert res[2].found_by == ["bm25"] and res[2].method_ranks == {"bm25": 2}
    assert res[3].found_by == ["dense"] and res[3].method_ranks == {"dense": 3}
    assert res[0].snippet == "text-bm25-1"
    assert hybrid.search("conge", k=10) == res


def test_hybrid_limits_empty_and_forwarded_args() -> None:
    """Verify k limit, k_each=min(100, k*3), empty child/all-empty, and forwarded args."""
    r1 = _FakeChildRetriever("bm25", [1, 2, 3])
    r2 = _FakeChildRetriever("dense", [])
    hybrid = HybridRetriever([r1, r2])

    hits = hybrid.search("q", as_of="2024-05-01", k=2, languages=("fr",))
    assert [h.version_id for h in hits] == [1, 2]
    assert r1.calls == [("q", "2024-05-01", 6, ("fr",))]
    assert r2.calls == [("q", "2024-05-01", 6, ("fr",))]

    hybrid.search("q2", as_of=None, k=50, languages=None)
    assert r1.calls[-1] == ("q2", None, 100, None)

    both_empty = HybridRetriever([_FakeChildRetriever("bm25"), _FakeChildRetriever("dense")])
    assert both_empty.search("q") == []


def test_hybrid_skipped_embeddings_errors_and_k_validation() -> None:
    """Verify EmbeddingsMissing is skipped & recorded, other errors raise, and k validated."""
    r_bm25 = _FakeChildRetriever("bm25", [10, 20])
    r_dense_missing = _FakeChildRetriever("dense", error=EmbeddingsMissing("run embed"))
    hybrid = HybridRetriever([r_bm25, r_dense_missing])

    res = hybrid.search("test", k=5)
    assert [r.version_id for r in res] == [10, 20]
    assert hybrid.skipped == ["dense"]

    hybrid_ok = HybridRetriever([r_bm25, _FakeChildRetriever("dense", [20])])
    hybrid_ok.search("test", k=5)
    assert hybrid_ok.skipped == []

    r_broken = _FakeChildRetriever("dense", error=RuntimeError("boom"))
    with pytest.raises(RuntimeError, match="boom"):
        HybridRetriever([r_bm25, r_broken]).search("test")

    for bad_k in (0, 101, True, "5"):
        with pytest.raises(ValueError, match="k must be an int"):
            hybrid.search("test", k=bad_k)  # type: ignore[arg-type]


def test_hybrid_skips_embedder_unavailable_with_reason() -> None:
    """Verify EmbedderUnavailable is skipped and recorded in skipped and skip_reasons."""
    r_bm25 = _FakeChildRetriever("bm25", [10, 20])
    r_no_pkg = _FakeChildRetriever(
        "dense", error=EmbedderUnavailable("sentence-transformers missing")
    )
    hybrid = HybridRetriever([r_bm25, r_no_pkg])
    res = hybrid.search("test", k=5)
    assert [r.version_id for r in res] == [10, 20]
    assert hybrid.skipped == ["dense"]
    assert hybrid.skip_reasons == {"dense": "EmbedderUnavailable: sentence-transformers missing"}
