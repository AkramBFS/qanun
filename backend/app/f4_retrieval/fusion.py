"""Reciprocal Rank Fusion and hybrid retriever contract (Feature F4.3)."""

from collections.abc import Sequence

from app.common.models import Language, RetrievedArticle
from app.f4_retrieval.retriever import Retriever


# @feature F4.3  rrf_fuse - combines multiple id rankings with Reciprocal Rank Fusion
# @tests   backend/tests/f4_retrieval/test_fusion.py
# @demo    make demo F=F4.3
def rrf_fuse(
    rankings: Sequence[Sequence[int]],
    *,
    k: int = 60,
    limit: int | None = None,
) -> list[tuple[int, float]]:
    """Fuse ranked lists of integer version ids using Reciprocal Rank Fusion.

    Inputs: rankings (best id first per list), smoothing constant k >= 1, optional limit >= 1.
    Outputs: sorted (id, score) pairs descending by score, then hit count, best rank, id.
    Example: rrf_fuse([[1, 2], [2, 3]], k=60) -> [(2, ...), (1, ...), (3, ...)]
    """
    if k < 1:
        raise ValueError("k must be >= 1")
    if limit is not None and limit < 1:
        raise ValueError("limit must be >= 1 or None")
    scores: dict[int, float] = {}
    counts: dict[int, int] = {}
    best_pos: dict[int, int] = {}
    for ranking in rankings:
        seen_in_rank: set[int] = set()
        for pos, item_id in enumerate(ranking, start=1):
            if item_id in seen_in_rank:
                raise ValueError(f"Duplicate id {item_id} inside a single ranking")
            seen_in_rank.add(item_id)
            scores[item_id] = scores.get(item_id, 0.0) + 1.0 / (k + pos)
            counts[item_id] = counts.get(item_id, 0) + 1
            best_pos[item_id] = min(best_pos.get(item_id, pos), pos)
    ranked = sorted(
        scores,
        key=lambda doc_id: (-scores[doc_id], -counts[doc_id], best_pos[doc_id], doc_id),
    )
    if limit is not None:
        ranked = ranked[:limit]
    return [(doc_id, scores[doc_id]) for doc_id in ranked]


# @feature F4.3  HybridRetriever - merges multiple retrievers via RRF
# @tests   backend/tests/f4_retrieval/test_fusion.py
# @demo    make demo F=F4.3
class HybridRetriever:
    """Stub hybrid retriever combining child retrievers via Reciprocal Rank Fusion.

    Owner: Lead. Feature F4.3.
    Inputs: sequence of Retriever instances and RRF constant rrf_k.
    Outputs: HybridRetriever instance conforming to Retriever protocol.
    Example: HybridRetriever([bm25, dense], rrf_k=60)
    """

    name: str = "hybrid"

    def __init__(self, retrievers: Sequence[Retriever], *, rrf_k: int = 60) -> None:
        """Store child retrievers and fusion constant without executing retrieval."""
        self.retrievers = tuple(retrievers)
        self.rrf_k = rrf_k

    # @feature F4.3  HybridRetriever.search - fans out to retrievers and fuses with RRF
    # @tests   backend/tests/f4_retrieval/test_fusion.py
    # @demo    make demo F=F4.3
    def search(
        self,
        query: str,
        *,
        as_of: str | None = None,
        k: int = 10,
        languages: tuple[Language, ...] | None = None,
    ) -> list[RetrievedArticle]:
        """Search all child retrievers with k * 3 and merge rankings via rrf_fuse.

        Owner: Lead. Feature F4.3. Real implementation guarantees: calls every retriever
        with the same arguments and k * 3, fuses with rrf_fuse on version ids, fills
        found_by, method_scores, method_ranks and rank, returns at most k.
        Example: retriever.search("conge annuel", k=5)
        """
        raise NotImplementedError("HybridRetriever.search: not implemented yet (Lead, F4.3)")
