"""Knowledge-graph expansion and norm hierarchy ranking contract (Feature F4.5)."""

from collections.abc import Sequence
from pathlib import Path

from app.common.models import ConflictNote, GraphData, RetrievedArticle, TextRelationView


# @feature F4.5  GraphService - legal relation graph expansion and norm conflict resolution
# @tests   backend/tests/f4_retrieval/test_contracts.py
# @demo    make demo F=F4.5
class GraphService:
    """Stub legal relation graph traversal, norm ranking and export service.

    Owner: Moundji. Feature F4.5.
    Inputs: db_path to SQLite corpus containing text_relation and legal_text tables.
    Outputs: GraphService instance.
    Example: GraphService(Path("data/db/jurideazor.sqlite"))
    """

    def __init__(self, db_path: Path) -> None:
        """Store database path."""
        self.db_path = db_path

    # @feature F4.5  GraphService.neighbors - returns outgoing/incoming relations for an article
    # @tests   backend/tests/f4_retrieval/test_contracts.py
    # @demo    make demo F=F4.5
    def neighbors(self, article_ref: str) -> list[TextRelationView]:
        """List direct legal relations touching article_ref.

        Owner: Moundji. Feature F4.5. Guarantees canonical ref keys and deterministic order.
        Inputs: article_ref ('<ref_key>#<number>'). Outputs: list[TextRelationView].
        Example: graph.neighbors("fake-law#33")
        """
        raise NotImplementedError("GraphService.neighbors: not implemented yet (Moundji, F4.5)")

    # @feature F4.5  GraphService.expand - adds applying/modifying texts for retrieved hits
    # @tests   backend/tests/f4_retrieval/test_contracts.py
    # @demo    make demo F=F4.5
    def expand(
        self,
        items: Sequence[RetrievedArticle],
        *,
        as_of: str | None = None,
    ) -> list[RetrievedArticle]:
        """Add texts that apply or modify retrieved articles while respecting as_of reliability.

        Owner: Moundji. Feature F4.5. Expand adds texts applying/modifying retrieved hits.
        Inputs: retrieved articles and optional ISO date as_of. Outputs: added articles list.
        Example: graph.expand(hits, as_of="2025-01-01")
        """
        raise NotImplementedError("GraphService.expand: not implemented yet (Moundji, F4.5)")

    # @feature F4.5  GraphService.rank_by_norm - orders items and records norm conflicts
    # @tests   backend/tests/f4_retrieval/test_contracts.py
    # @demo    make demo F=F4.5
    def rank_by_norm(
        self, items: Sequence[RetrievedArticle]
    ) -> tuple[list[RetrievedArticle], list[ConflictNote]]:
        """Rank items by norm hierarchy and report any lower-norm conflicts.

        Owner: Moundji. Feature F4.5. Orders conflicts by norm_rank (lower number wins),
        and a circulaire (rank 5) never wins over a rule.
        Example: ranked, conflicts = graph.rank_by_norm(items)
        """
        raise NotImplementedError("GraphService.rank_by_norm: not implemented yet (Moundji, F4.5)")

    # @feature F4.5  GraphService.export - builds GraphData payload for UI visualization
    # @tests   backend/tests/f4_retrieval/test_contracts.py
    # @demo    make demo F=F4.5
    def export(self, *, ref_key: str | None = None, as_of: str | None = None) -> GraphData:
        """Export legal text nodes and relation edges optionally scoped to ref_key and as_of.

        Owner: Moundji. Feature F4.5. Guarantees consistent node/edge ids without stubs dangling.
        Inputs: optional ref_key and ISO date as_of. Outputs: GraphData model.
        Example: graph.export(ref_key="fake-law")
        """
        raise NotImplementedError("GraphService.export: not implemented yet (Moundji, F4.5)")
