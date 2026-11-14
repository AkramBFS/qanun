"""Human review queue contract for extracted relations, rules and tags (Feature F2.6)."""

from pathlib import Path

from app.common.models import ReviewDecision, ReviewItem, ReviewKind


# @feature F2.6  ReviewQueue - lists and records human validation decisions on extractions
# @tests   backend/tests/f2_structure/test_contracts.py
# @demo    make demo F=F2.6
class ReviewQueue:
    """Stub human-in-the-loop review queue for relations, rule cards, concepts and boundaries.

    Owner: Souki. Feature F2.6.
    Inputs: db_path to SQLite corpus database.
    Outputs: ReviewQueue instance.
    Example: ReviewQueue(Path("data/db/jurideazor.sqlite"))
    """

    def __init__(self, db_path: Path) -> None:
        """Store database path without opening connections."""
        self.db_path = db_path

    # @feature F2.6  ReviewQueue.list_items - retrieves review queue entries by kind and status
    # @tests   backend/tests/f2_structure/test_contracts.py
    # @demo    make demo F=F2.6
    def list_items(
        self,
        *,
        kind: ReviewKind | None = None,
        status: str = "open",
        limit: int = 50,
    ) -> list[ReviewItem]:
        """List review items filtered optionally by kind and status up to limit.

        Owner: Souki. Feature F2.6. Deterministic order, preserves evidence and page context.
        Inputs: optional kind, status string, positive limit. Outputs: list[ReviewItem].
        Example: queue.list_items(kind="relation", status="open", limit=20)
        """
        raise NotImplementedError("ReviewQueue.list_items: not implemented yet (Souki, F2.6)")

    # @feature F2.6  ReviewQueue.decide - persists accept, reject or edit decision on an item
    # @tests   backend/tests/f2_structure/test_contracts.py
    # @demo    make demo F=F2.6
    def decide(
        self,
        kind: ReviewKind,
        item_id: int,
        decision: ReviewDecision,
    ) -> ReviewItem:
        """Apply a reviewer's accept, reject or edit decision and return updated ReviewItem.

        Owner: Souki. Feature F2.6. Persists edited_text and reviewer attribution safely.
        Inputs: kind, item_id, ReviewDecision. Outputs: updated ReviewItem.
        Example: queue.decide("relation", 5, ReviewDecision(decision="accept", reviewer="s"))
        """
        raise NotImplementedError("ReviewQueue.decide: not implemented yet (Souki, F2.6)")

    # @feature F2.6  ReviewQueue.progress - returns per-kind status counts across review items
    # @tests   backend/tests/f2_structure/test_contracts.py
    # @demo    make demo F=F2.6
    def progress(self) -> dict[str, dict[str, int]]:
        """Summarize counts of review items grouped by ReviewKind and review status.

        Owner: Souki. Feature F2.6. Returns deterministic nested counts for UI dashboards.
        Inputs: none. Outputs: dict[kind, dict[status, count]].
        Example: queue.progress()
        """
        raise NotImplementedError("ReviewQueue.progress: not implemented yet (Souki, F2.6)")
