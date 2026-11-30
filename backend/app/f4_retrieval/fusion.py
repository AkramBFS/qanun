"""Reciprocal Rank Fusion and hybrid retriever contract (Feature F4.3)."""

from collections.abc import Sequence

from app.common.models import CorpusLanguage, RetrievedArticle
from app.f4_retrieval.dense import EmbedderUnavailable, EmbeddingsMissing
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
    """Hybrid retriever combining child retrievers via Reciprocal Rank Fusion.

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
        self.skipped: list[str] = []
        self.skip_reasons: dict[str, str] = {}

    def _collect_hits(
        self,
        query: str,
        *,
        as_of: str | None,
        k_each: int,
        languages: tuple[CorpusLanguage, ...] | None,
    ) -> list[tuple[str, list[RetrievedArticle]]]:
        """Run each child retriever, skipping EmbeddingsMissing and EmbedderUnavailable."""
        collected: list[tuple[str, list[RetrievedArticle]]] = []
        for retriever in self.retrievers:
            try:
                hits = retriever.search(query, as_of=as_of, k=k_each, languages=languages)
            except (EmbeddingsMissing, EmbedderUnavailable) as exc:
                self.skipped.append(retriever.name)
                msg = str(exc).strip()
                self.skip_reasons[retriever.name] = (
                    f"{type(exc).__name__}: {msg}" if msg else type(exc).__name__
                )
                continue
            collected.append((retriever.name, hits))
        return collected

    def _merge_hits(
        self,
        collected: list[tuple[str, list[RetrievedArticle]]],
        fused: list[tuple[int, float]],
    ) -> list[RetrievedArticle]:
        """Build fused RetrievedArticle items preserving constructor order for ties."""
        by_vid: dict[int, list[tuple[str, RetrievedArticle]]] = {}
        for rname, hits in collected:
            for hit in hits:
                by_vid.setdefault(hit.version_id, []).append((rname, hit))
        merged: list[RetrievedArticle] = []
        for rank, (vid, fused_score) in enumerate(fused, start=1):
            entries = by_vid[vid]
            found_by = list(dict.fromkeys(rname for rname, _ in entries))
            scores: dict[str, float] = {}
            ranks: dict[str, int] = {}
            for _, hit in entries:
                scores.update(hit.method_scores)
                ranks.update(hit.method_ranks)
            merged.append(
                entries[0][1].model_copy(
                    update={
                        "rank": rank,
                        "score": fused_score,
                        "found_by": found_by,
                        "method_scores": scores,
                        "method_ranks": ranks,
                    }
                )
            )
        return merged

    # @feature F4.3  HybridRetriever.search - fans out to retrievers and fuses with RRF
    # @tests   backend/tests/f4_retrieval/test_fusion.py
    # @demo    make demo F=F4.3
    def search(
        self,
        query: str,
        *,
        as_of: str | None = None,
        k: int = 10,
        languages: tuple[CorpusLanguage, ...] | None = None,
    ) -> list[RetrievedArticle]:
        """Search all child retrievers with min(100, k * 3) and merge via rrf_fuse.

        Owner: Lead. Feature F4.3. Skips retrievers raising EmbeddingsMissing or
        EmbedderUnavailable (recorded in self.skipped and self.skip_reasons); propagates
        all other exceptions.
        Example: retriever.search("conge annuel", k=5)
        """
        if isinstance(k, bool) or not isinstance(k, int) or not 1 <= k <= 100:
            raise ValueError(f"k must be an int from 1 to 100, got {k!r}")
        self.skipped = []
        self.skip_reasons = {}
        k_each = min(100, k * 3)
        collected = self._collect_hits(query, as_of=as_of, k_each=k_each, languages=languages)
        rankings = [[hit.version_id for hit in hits] for _, hits in collected]
        fused = rrf_fuse(rankings, k=self.rrf_k, limit=k)
        return self._merge_hits(collected, fused)
