"""SQLite-backed human review queue (F2.6).

Supported source kinds in the current schema: relation, rule_card, concept_tag.
The shared ReviewKind also contains ``boundary``, but the current migrations do not
define boundary_flag; boundary is therefore reported as an empty queue until that
source table is introduced.
"""

from __future__ import annotations

from contextlib import closing
from pathlib import Path
from typing import Any, get_args

from app.common.db import connect
from app.common.models import ReviewDecision, ReviewItem, ReviewKind

KINDS: tuple[str, ...] = get_args(ReviewKind)
STATUSES = ("open", "accepted", "rejected", "edited")
_SUPPORTED_KINDS = ("relation", "rule_card", "concept_tag")


def _status(base: str) -> str:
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
    return ReviewItem(
        kind=row["kind"],
        item_id=row["item_id"],
        status=row["status"],
        summary=row["summary"] or "",
        evidence=row["evidence"] or "",
        source_page=row["source_page"],
        source_document_id=row["source_document_id"],
    )


# @feature F2.6  ReviewQueue - human review queue over proposed relations, rules and tags
# @tests   backend/tests/f2_structure/test_review_queue.py
# @demo    make demo F=F2.6
class ReviewQueue:
    """Open a short-lived SQLite connection for each queue operation."""

    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)

    # @feature F2.6  list_items - lists review items filtered by kind and status
    # @tests   backend/tests/f2_structure/test_review_queue.py
    # @demo    make demo F=F2.6
    def list_items(
        self,
        kind: ReviewKind | None = None,
        status: str = "open",
        limit: int = 50,
    ) -> list[ReviewItem]:
        if kind is not None and kind not in KINDS:
            raise ValueError(f"unknown review kind: {kind!r}")
        if status not in STATUSES:
            raise ValueError(f"unknown review status: {status!r}")
        if limit < 1:
            raise ValueError("limit must be >= 1")
        if kind == "boundary":
            return []
        if kind is None:
            kind_filter = None
        else:
            kind_filter = kind
        with closing(connect(self.db_path)) as conn:
            rows = conn.execute(
                f"{_QUEUE_CTE} SELECT {_COLUMNS} FROM queue "
                "WHERE (:kind IS NULL OR kind = :kind) "
                "AND (:status IS NULL OR status = :status) "
                f"ORDER BY CASE status WHEN 'open' THEN 0 ELSE 1 END, "
                f"{_KIND_ORDER}, item_id LIMIT :limit",
                {"kind": kind_filter, "status": status, "limit": limit},
            ).fetchall()
        return [_to_item(row) for row in rows]

    # @feature F2.6  decide - records an accept, reject or edit decision
    # @tests   backend/tests/f2_structure/test_review_queue.py
    # @demo    make demo F=F2.6
    def decide(self, kind: ReviewKind, item_id: int, decision: ReviewDecision) -> ReviewItem:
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

    # @feature F2.6  progress - counts review items per kind and status
    # @tests   backend/tests/f2_structure/test_review_queue.py
    # @demo    make demo F=F2.6
    def progress(self) -> dict[str, Any]:
        counts = {kind: dict.fromkeys(STATUSES, 0) for kind in KINDS}
        with closing(connect(self.db_path)) as conn:
            rows = conn.execute(
                f"{_QUEUE_CTE} SELECT kind, status, COUNT(*) AS n FROM queue GROUP BY kind, status"
            ).fetchall()
        for row in rows:
            counts[row["kind"]][row["status"]] = row["n"]

        def summarize(values: dict[str, int]) -> dict[str, Any]:
            total = sum(values.values())
            done = total - values["open"]
            return {
                **values,
                "total": total,
                "done": done,
                "percent_done": round(100.0 * done / total, 1) if total else 0.0,
            }

        overall = {status: sum(counts[kind][status] for kind in KINDS) for status in STATUSES}
        return {
            **summarize(overall),
            "by_kind": {kind: summarize(counts[kind]) for kind in KINDS},
        }
