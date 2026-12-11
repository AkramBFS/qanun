"""SQLite-backed human review queue (Feature F2.6).

Supported source kinds in migration 0003: relation, rule_card, concept_tag.
Boundary review rows are added in migration 0004 (reported empty when table is absent).
"""

from contextlib import closing
from pathlib import Path
from typing import Any, get_args

from app.common.db import connect
from app.common.models import ReviewDecision, ReviewItem, ReviewKind

KINDS: tuple[str, ...] = get_args(ReviewKind)
STATUSES = ("open", "accepted", "rejected", "edited")
_SUPPORTED_KINDS = ("relation", "rule_card", "concept_tag")


def _status(base: str) -> str:
    """Build SQL status expression where logged review_decision overrides source state."""
    return (
        "CASE d.decision WHEN 'edit' THEN 'edited' "
        "WHEN 'reject' THEN 'rejected' WHEN 'accept' THEN 'accepted' "
        f"ELSE {base} END"
    )


_QUEUE_CTE = f"""
WITH queue AS (
    SELECT 'relation' AS kind, r.id AS item_id,
           {
    _status(
        "CASE r.status WHEN 'validated' THEN 'accepted' "
        "WHEN 'rejected' THEN 'rejected' ELSE 'open' END"
    )
} AS status,
           ft.ref_key || ' ' || r.relation_type || ' ' ||
               COALESCE(tt.ref_key, tat.ref_key || '#' || ta.number, '?') AS summary,
           COALESCE(r.evidence_snippet, '') AS evidence,
           ft.page_start AS source_page,
           ft.source_document_id AS source_document_id
    FROM text_relation r
    JOIN legal_text ft ON ft.id = r.from_text_id
    LEFT JOIN legal_text tt ON tt.id = r.to_text_id
    LEFT JOIN article ta ON ta.id = r.to_article_id
    LEFT JOIN legal_text tat ON tat.id = ta.legal_text_id
    LEFT JOIN review_decision d ON d.kind = 'relation' AND d.item_id = r.id

    UNION ALL

    SELECT 'rule_card', c.id,
           {_status("CASE c.validated WHEN 1 THEN 'accepted' ELSE 'open' END")},
           COALESCE(c.name, '') || ' (article_version ' || c.article_version_id || ')',
           COALESCE(c.conditions_json, '') || ' => ' || COALESCE(c.conclusion_json, ''),
           v.page_start, lt.source_document_id
    FROM rule_card c
    JOIN article_version v ON v.id = c.article_version_id
    JOIN article a ON a.id = v.article_id
    JOIN legal_text lt ON lt.id = a.legal_text_id
    LEFT JOIN review_decision d ON d.kind = 'rule_card' AND d.item_id = c.id

    UNION ALL

    SELECT 'concept_tag', ac.rowid,
           {_status("CASE ac.validated WHEN 1 THEN 'accepted' ELSE 'open' END")},
           COALESCE(cn.label_fr, cn.label_ar, '') || ' <- art. ' ||
               a.number || ' (' || lt.ref_key || ')',
           'source: ' || COALESCE(ac.source, ''),
           (SELECT MIN(v.page_start) FROM article_version v WHERE v.article_id = a.id),
           lt.source_document_id
    FROM article_concept ac
    JOIN concept cn ON cn.id = ac.concept_id
    JOIN article a ON a.id = ac.article_id
    JOIN legal_text lt ON lt.id = a.legal_text_id
    LEFT JOIN review_decision d ON d.kind = 'concept_tag' AND d.item_id = ac.rowid
)
"""
_COLUMNS = "kind, item_id, status, summary, evidence, source_page, source_document_id"
_KIND_ORDER = (
    "CASE kind WHEN 'relation' THEN 1 WHEN 'rule_card' THEN 2 WHEN 'concept_tag' THEN 3 ELSE 4 END"
)


def _to_item(row: Any) -> ReviewItem:
    """Convert one SQLite row into a ReviewItem Pydantic model."""
    return ReviewItem(
        kind=row["kind"],
        item_id=row["item_id"],
        status=row["status"],
        summary=row["summary"] or "",
        evidence=row["evidence"] or "",
        source_page=row["source_page"],
        source_document_id=row["source_document_id"],
    )


# @feature F2.6  ReviewQueue - lists and records human validation decisions on extractions
# @tests   backend/tests/f2_structure/test_review_queue.py
# @demo    make demo F=F2.6
class ReviewQueue:
    """SQLite-backed human-in-the-loop review queue for relations, rule cards and tags.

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
        Inputs: optional kind, status string ('open'/'accepted'/'rejected'/'edited'/'all'), limit.
        Outputs: list[ReviewItem].
        Example: queue.list_items(kind="relation", status="open", limit=20)
        """
        if kind is not None and kind not in KINDS:
            raise ValueError(f"unknown review kind: {kind!r}")
        if status != "all" and status not in STATUSES:
            raise ValueError(f"unknown review status: {status!r}")
        if limit < 1:
            raise ValueError("limit must be >= 1")
        if kind == "boundary" or not self.db_path.is_file():
            return []
        status_filter = None if status == "all" else status
        with closing(connect(self.db_path)) as conn:
            rows = conn.execute(
                f"{_QUEUE_CTE} SELECT {_COLUMNS} FROM queue "
                "WHERE (:kind IS NULL OR kind = :kind) "
                "AND (:status IS NULL OR status = :status) "
                f"ORDER BY CASE status WHEN 'open' THEN 0 ELSE 1 END, "
                f"{_KIND_ORDER}, item_id LIMIT :limit",
                {"kind": kind, "status": status_filter, "limit": limit},
            ).fetchall()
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

        Owner: Souki. Feature F2.6. Persists edited_text and reviewer attribution safely.
        Inputs: kind, item_id, ReviewDecision. Outputs: updated ReviewItem.
        Example: queue.decide("relation", 5, ReviewDecision(decision="accept", reviewer="s"))
        """
        if kind not in KINDS:
            raise ValueError(f"unknown review kind: {kind!r}")
        if kind not in _SUPPORTED_KINDS:
            raise ValueError(f"review kind {kind!r} is not supported by the current schema")
        if item_id < 1:
            raise ValueError("item_id must be >= 1")
        if decision.decision == "edit" and not (decision.edited_text or "").strip():
            raise ValueError("an 'edit' decision requires edited_text")

        with closing(connect(self.db_path)) as conn:
            existing = conn.execute(
                f"{_QUEUE_CTE} SELECT {_COLUMNS} FROM queue WHERE kind = ? AND item_id = ?",
                (kind, item_id),
            ).fetchone()
            if existing is None:
                raise LookupError(f"no review item {kind}#{item_id}")

            accepted = 0 if decision.decision == "reject" else 1
            note = (
                f"edit by {decision.reviewer}: {decision.edited_text}"
                if decision.decision == "edit"
                else None
            )
            with conn:
                if kind == "relation":
                    conn.execute(
                        "UPDATE text_relation SET status = ?, validated_by = ?, "
                        "validated_at = datetime('now') WHERE id = ?",
                        (
                            "rejected" if not accepted else "validated",
                            decision.reviewer,
                            item_id,
                        ),
                    )
                elif kind == "rule_card":
                    conn.execute(
                        "UPDATE rule_card SET validated = ?, validated_by = ? WHERE id = ?",
                        (accepted, decision.reviewer, item_id),
                    )
                    if note:
                        conn.execute(
                            "UPDATE rule_card SET notes = CASE "
                            "WHEN notes IS NULL OR notes = '' THEN ? "
                            "ELSE notes || char(10) || ? END WHERE id = ?",
                            (note, note, item_id),
                        )
                elif kind == "concept_tag":
                    conn.execute(
                        "UPDATE article_concept SET validated = ? WHERE rowid = ?",
                        (accepted, item_id),
                    )

                conn.execute(
                    "INSERT INTO review_decision "
                    "(kind, item_id, decision, reviewer, edited_text) "
                    "VALUES (?, ?, ?, ?, ?) "
                    "ON CONFLICT(kind, item_id) DO UPDATE SET "
                    "decision = excluded.decision, reviewer = excluded.reviewer, "
                    "edited_text = excluded.edited_text, decided_at = datetime('now')",
                    (
                        kind,
                        item_id,
                        decision.decision,
                        decision.reviewer,
                        decision.edited_text,
                    ),
                )

            row = conn.execute(
                f"{_QUEUE_CTE} SELECT {_COLUMNS} FROM queue WHERE kind = ? AND item_id = ?",
                (kind, item_id),
            ).fetchone()
        if row is None:
            raise LookupError(f"review item disappeared: {kind}#{item_id}")
        return _to_item(row)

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
            rows = conn.execute(
                f"{_QUEUE_CTE} SELECT kind, status, COUNT(*) AS n FROM queue GROUP BY kind, status"
            ).fetchall()
        for row in rows:
            counts[row["kind"]][row["status"]] = int(row["n"])
        for kind in KINDS:
            counts[kind]["total"] = sum(counts[kind][st] for st in STATUSES)
        return counts
