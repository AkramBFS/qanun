"""SQLite-backed human review queue (Feature F2.6).

All SQL queries live in app.common.repository; this module handles validation,
concurrent-write lock retry (E24), and S8->S6 version timeline triggering.
"""

import sqlite3
import time
from contextlib import closing
from pathlib import Path
from typing import Any, get_args

from app.common.app_logging import get_logger
from app.common.db import connect
from app.common.models import ReviewDecision, ReviewItem, ReviewKind
from app.common.repository import (
    apply_review_decision,
    count_review_progress,
    fetch_review_row,
    fetch_text_relation,
    list_review_rows,
)
from app.f3_versions.timeline import TimelineConflict
from app.f3_versions.version_manager import VersionManager

KINDS: tuple[str, ...] = get_args(ReviewKind)
STATUSES = ("open", "accepted", "rejected", "edited")
_LOCK_RETRIES = 3
_LOCK_DELAY_S = 0.05
_logger = get_logger("review_queue")


def _to_item(row: dict[str, Any]) -> ReviewItem:
    """Convert one repository row dictionary into a ReviewItem Pydantic model."""
    return ReviewItem(
        kind=row["kind"],
        item_id=int(row["item_id"]),
        status=str(row["status"]),
        summary=str(row["summary"] or ""),
        evidence=str(row["evidence"] or ""),
        source_page=row["source_page"],
        source_document_id=row["source_document_id"],
    )


def _maybe_apply_relation_timeline(db_path: Path, item_id: int) -> None:
    """Trigger VersionManager.apply_relation on accepted amending relations (S8 -> S6)."""
    with closing(connect(db_path)) as conn:
        rel = fetch_text_relation(conn, item_id)
    if rel is None or rel.get("status") != "validated":
        return
    if rel.get("relation_type") not in ("modifies", "abrogates", "completes"):
        return
    if not rel.get("effective_date"):
        return
    if rel.get("to_text_id") is None and rel.get("to_article_id") is None:
        return
    try:
        VersionManager(db_path).apply_relation(item_id)
    except (TimelineConflict, ValueError) as exc:
        _logger.warning("review_queue timeline skipped relation=%d reason=%s", item_id, exc)


# @feature F2.6  ReviewQueue - lists and records human validation decisions on extractions
# @tests   backend/tests/f2_structure/test_review_queue.py
# @demo    make demo F=F2.6
class ReviewQueue:
    """SQLite-backed human-in-the-loop review queue for relations, rules, tags and boundaries.

    Owner: Souki. Feature F2.6.
    Inputs: db_path to SQLite corpus database.
    Outputs: ReviewQueue instance.
    Example: ReviewQueue(Path("data/db/jurideazor.sqlite"))
    """

    def __init__(self, db_path: Path) -> None:
        """Store database path without opening connections."""
        self.db_path = Path(db_path)

    # @feature F2.6  ReviewQueue.list_items - retrieves review queue entries by kind and status
    # @tests   backend/tests/f2_structure/test_review_queue.py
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
        Inputs: optional kind, status ('open'/'accepted'/'rejected'/'edited'/'all'), limit.
        Outputs: list[ReviewItem].
        Example: queue.list_items(kind="relation", status="open", limit=20)
        """
        if kind is not None and kind not in KINDS:
            raise ValueError(f"unknown review kind: {kind!r}")
        if status != "all" and status not in STATUSES:
            raise ValueError(f"unknown review status: {status!r}")
        if limit < 1:
            raise ValueError("limit must be >= 1")
        if not self.db_path.is_file():
            return []
        status_filter = None if status == "all" else status
        with closing(connect(self.db_path)) as conn:
            rows = list_review_rows(conn, kind=kind, status=status_filter, limit=limit)
        return [_to_item(row) for row in rows]

    # @feature F2.6  ReviewQueue.decide - persists accept, reject or edit decision on an item
    # @tests   backend/tests/f2_structure/test_review_queue.py
    # @demo    make demo F=F2.6
    def decide(
        self,
        kind: ReviewKind,
        item_id: int,
        decision: ReviewDecision,
    ) -> ReviewItem:
        """Apply a reviewer's accept, reject or edit decision and return updated ReviewItem.

        Owner: Souki. Feature F2.6. Persists edited_text and reviewer attribution with lock retry.
        Inputs: kind, item_id, ReviewDecision. Outputs: updated ReviewItem.
        Example: queue.decide("relation", 5, ReviewDecision(decision="accept", reviewer="s"))
        """
        if kind not in KINDS:
            raise ValueError(f"unknown review kind: {kind!r}")
        if item_id < 1:
            raise ValueError("item_id must be >= 1")
        if not decision.reviewer.strip():
            raise ValueError("reviewer must not be empty")
        if decision.decision == "edit" and not (decision.edited_text or "").strip():
            raise ValueError("an 'edit' decision requires edited_text")

        updated_row = self._commit_with_retry(kind, item_id, decision)
        if kind == "relation" and decision.decision in ("accept", "edit"):
            _maybe_apply_relation_timeline(self.db_path, item_id)
        return _to_item(updated_row)

    def _commit_with_retry(
        self, kind: ReviewKind, item_id: int, decision: ReviewDecision
    ) -> dict[str, Any]:
        """Persist decision inside a transaction, retrying briefly on SQLite lock contention."""
        last_err: sqlite3.OperationalError | None = None
        for attempt in range(_LOCK_RETRIES):
            try:
                with closing(connect(self.db_path)) as conn:
                    existing = fetch_review_row(conn, kind=kind, item_id=item_id)
                    if existing is None:
                        raise LookupError(f"no review item {kind}#{item_id}")
                    with conn:
                        apply_review_decision(
                            conn,
                            kind=kind,
                            item_id=item_id,
                            decision=decision.decision,
                            reviewer=decision.reviewer.strip(),
                            edited_text=decision.edited_text,
                        )
                    refreshed = fetch_review_row(conn, kind=kind, item_id=item_id)
                if refreshed is None:
                    raise LookupError(f"review item disappeared: {kind}#{item_id}")
                return refreshed
            except sqlite3.OperationalError as exc:
                if "locked" not in str(exc).lower() and "busy" not in str(exc).lower():
                    raise
                last_err = exc
                time.sleep(_LOCK_DELAY_S * (attempt + 1))
        assert last_err is not None
        raise last_err

    # @feature F2.6  ReviewQueue.progress - returns per-kind status counts across review items
    # @tests   backend/tests/f2_structure/test_review_queue.py
    # @demo    make demo F=F2.6
    def progress(self) -> dict[str, dict[str, int]]:
        """Summarize counts of review items grouped by ReviewKind and review status.

        Owner: Souki. Feature F2.6. Returns deterministic nested counts for UI dashboards.
        Inputs: none. Outputs: dict[kind, dict[status, count]].
        Example: queue.progress()
        """
        counts: dict[str, dict[str, int]] = {
            kind: {**dict.fromkeys(STATUSES, 0), "total": 0} for kind in KINDS
        }
        if not self.db_path.is_file():
            return counts
        with closing(connect(self.db_path)) as conn:
            grouped = count_review_progress(conn)
        for kind, status, count in grouped:
            if kind in counts and status in counts[kind]:
                counts[kind][status] = count
        for kind in KINDS:
            counts[kind]["total"] = sum(counts[kind][st] for st in STATUSES)
        return counts
