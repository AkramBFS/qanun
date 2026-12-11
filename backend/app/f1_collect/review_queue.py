"""Human review queue (F2.6): list pending items, record decisions, measure progress.

The queue is a read model over rows other features already write (text_relation, rule_card,
article_concept) plus ``boundary_flag`` for uncertain text boundaries. A reviewer decision is
logged in ``review_decision`` and, where the source table has a validation state, applied to it.

Decision semantics (same for every kind):
    accept -> item validated.
    reject -> item rejected (rows are kept, never deleted, so the decision stays auditable).
    edit   -> item validated AND the reviewer's correction is stored in ``edited_text``
              (appended to ``notes`` for rule cards and boundaries). Applying a correction to
              the underlying data is a separate, explicit step.
"""

import sqlite3
from typing import Any, get_args

from app.common.models import ReviewDecision, ReviewItem, ReviewKind

KINDS: tuple[str, ...] = get_args(ReviewKind)
STATUSES: tuple[str, ...] = ("open", "accepted", "rejected", "edited")


def _status(base: str) -> str:
    """SQL expression: a logged decision wins, otherwise the source table's own state."""
    return (
        "CASE d.decision WHEN 'edit' THEN 'edited' WHEN 'reject' THEN 'rejected' "
        f"WHEN 'accept' THEN 'accepted' ELSE {base} END"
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
           ft.ref_key || ' ' || r.relation_type || ' '
               || COALESCE(tt.ref_key, tat.ref_key || '#' || ta.number, '?') AS summary,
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
           c.name || ' (article_version ' || c.article_version_id || ')',
           c.conditions_json || ' => ' || c.conclusion_json,
           v.page_start, lt.source_document_id
    FROM rule_card c
    JOIN article_version v ON v.id = c.article_version_id
    JOIN article a ON a.id = v.article_id
    JOIN legal_text lt ON lt.id = a.legal_text_id
    LEFT JOIN review_decision d ON d.kind = 'rule_card' AND d.item_id = c.id
    UNION ALL
    SELECT 'concept_tag', ac.rowid,
           {_status("CASE ac.validated WHEN 1 THEN 'accepted' ELSE 'open' END")},
           cn.label_fr || ' <- art. ' || a.number || ' (' || lt.ref_key || ')',
           'source: ' || ac.source,
           (SELECT MIN(v.page_start) FROM article_version v WHERE v.article_id = a.id),
           lt.source_document_id
    FROM article_concept ac
    JOIN concept cn ON cn.id = ac.concept_id
    JOIN article a ON a.id = ac.article_id
    JOIN legal_text lt ON lt.id = a.legal_text_id
    LEFT JOIN review_decision d ON d.kind = 'concept_tag' AND d.item_id = ac.rowid
    UNION ALL
    SELECT 'boundary', b.legal_text_id,
           {_status("'open'")},
           lt.ref_key || ': pp. ' || COALESCE(lt.page_start, '?')
               || '-' || COALESCE(lt.page_end, '?'),
           b.reason,
           lt.page_start, lt.source_document_id
    FROM boundary_flag b
    JOIN legal_text lt ON lt.id = b.legal_text_id
    LEFT JOIN review_decision d ON d.kind = 'boundary' AND d.item_id = b.legal_text_id
)
"""

_COLUMNS = "kind, item_id, status, summary, evidence, source_page, source_document_id"
_KIND_ORDER = (
    "CASE kind WHEN 'relation' THEN 1 WHEN 'rule_card' THEN 2 WHEN 'concept_tag' THEN 3 ELSE 4 END"
)


def _to_item(row: Any) -> ReviewItem:
    return ReviewItem(
        kind=row[0],
        item_id=row[1],
        status=row[2],
        summary=row[3],
        evidence=row[4] or "",
        source_page=row[5],
        source_document_id=row[6],
    )


# @feature F2.6 list_items - paginated review queue, open items first
# @tests   backend/tests/f2_structure/test_review_queue.py
# @demo    make demo F=F2.6
def list_items(
    conn: sqlite3.Connection,
    kind: ReviewKind | None = None,
    status: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[ReviewItem]:
    """List review items, open ones first, then by kind (relation, rule_card, ...) and id.

    Inputs: SQLite connection, optional kind and status filters, limit/offset for paging.
    Outputs: list of ReviewItem. Raises ValueError for an unknown kind/status or negative paging.
    Example: list_items(conn, kind="relation", status="open", limit=20)
    """
    if kind is not None and kind not in KINDS:
        raise ValueError(f"unknown review kind: {kind!r}")
    if status is not None and status not in STATUSES:
        raise ValueError(f"unknown review status: {status!r}")
    if limit < 0 or offset < 0:
        raise ValueError("limit and offset must be >= 0")
    rows = conn.execute(
        f"{_QUEUE_CTE} SELECT {_COLUMNS} FROM queue "
        "WHERE (:kind IS NULL OR kind = :kind) AND (:status IS NULL OR status = :status) "
        f"ORDER BY CASE status WHEN 'open' THEN 0 ELSE 1 END, {_KIND_ORDER}, item_id "
        "LIMIT :limit OFFSET :offset",
        {"kind": kind, "status": status, "limit": limit, "offset": offset},
    ).fetchall()
    return [_to_item(r) for r in rows]


def _get_item(conn: sqlite3.Connection, kind: str, item_id: int) -> ReviewItem:
    row = conn.execute(
        f"{_QUEUE_CTE} SELECT {_COLUMNS} FROM queue WHERE kind = ? AND item_id = ?",
        (kind, item_id),
    ).fetchone()
    if row is None:
        raise LookupError(f"no review item {kind}#{item_id}")
    return _to_item(row)


def _apply(conn: sqlite3.Connection, kind: str, item_id: int, d: ReviewDecision) -> None:
    """Propagate the decision to the source table (only where it has a state to update)."""
    ok = 0 if d.decision == "reject" else 1
    note = f"edit by {d.reviewer}: {d.edited_text}" if d.decision == "edit" else None
    if kind == "relation":
        conn.execute(
            "UPDATE text_relation SET status = ?, validated_by = ?, validated_at = datetime('now') "
            "WHERE id = ?",
            ("validated" if ok else "rejected", d.reviewer, item_id),
        )
    elif kind == "rule_card":
        conn.execute(
            "UPDATE rule_card SET validated = ?, validated_by = ? WHERE id = ?",
            (ok, d.reviewer, item_id),
        )
        if note is not None:
            conn.execute(
                "UPDATE rule_card SET notes = CASE WHEN notes IS NULL OR notes = '' THEN ? "
                "ELSE notes || char(10) || ? END WHERE id = ?",
                (note, note, item_id),
            )
    elif kind == "concept_tag":
        conn.execute("UPDATE article_concept SET validated = ? WHERE rowid = ?", (ok, item_id))
    elif kind == "boundary" and note is not None:
        conn.execute(
            "UPDATE legal_text SET notes = CASE WHEN notes IS NULL OR notes = '' THEN ? "
            "ELSE notes || char(10) || ? END WHERE id = ?",
            (note, note, item_id),
        )


# @feature F2.6 decide - record a reviewer decision and propagate it to the source table
# @tests   backend/tests/f2_structure/test_review_queue.py
# @demo    make demo F=F2.6
def decide(
    conn: sqlite3.Connection, kind: ReviewKind, item_id: int, decision: ReviewDecision
) -> ReviewItem:
    """Record (or revise) the reviewer's decision on one item, atomically.

    Inputs: SQLite connection, item kind and id, ReviewDecision (accept / reject / edit).
    Outputs: the refreshed ReviewItem. Raises LookupError if the item does not exist and
        ValueError for an unknown kind or an 'edit' without edited_text.
    Example: decide(conn, "relation", 7, ReviewDecision(decision="accept", reviewer="souki"))
    """
    if kind not in KINDS:
        raise ValueError(f"unknown review kind: {kind!r}")
    if decision.decision == "edit" and not (decision.edited_text or "").strip():
        raise ValueError("an 'edit' decision requires edited_text")
    _get_item(conn, kind, item_id)  # existence check before any write
    with conn:
        _apply(conn, kind, item_id, decision)
        conn.execute(
            "INSERT INTO review_decision (kind, item_id, decision, reviewer, edited_text) "
            "VALUES (?, ?, ?, ?, ?) ON CONFLICT (kind, item_id) DO UPDATE SET "
            "decision = excluded.decision, reviewer = excluded.reviewer, "
            "edited_text = excluded.edited_text, decided_at = datetime('now')",
            (kind, item_id, decision.decision, decision.reviewer, decision.edited_text),
        )
    return _get_item(conn, kind, item_id)


# @feature F2.6 progress - review completion counters overall and per kind
# @tests   backend/tests/f2_structure/test_review_queue.py
# @demo    make demo F=F2.6
def progress(conn: sqlite3.Connection) -> dict[str, Any]:
    """Count queue items by status, overall and per kind.

    Inputs: SQLite connection.
    Outputs: {open, accepted, rejected, edited, total, done, percent_done, by_kind: {kind: {...}}}
        where done = total - open and percent_done is 0.0 for an empty queue.
    Example: progress(conn)["by_kind"]["relation"]["percent_done"]
    """
    counts = {k: dict.fromkeys(STATUSES, 0) for k in KINDS}
    for kind, status, n in conn.execute(
        f"{_QUEUE_CTE} SELECT kind, status, COUNT(*) FROM queue GROUP BY kind, status"
    ):
        counts[kind][status] = n

    def summarize(c: dict[str, int]) -> dict[str, Any]:
        total = sum(c.values())
        done = total - c["open"]
        return {
            **c,
            "total": total,
            "done": done,
            "percent_done": round(100.0 * done / total, 1) if total else 0.0,
        }

    overall = {s: sum(counts[k][s] for k in KINDS) for s in STATUSES}
    return {**summarize(overall), "by_kind": {k: summarize(counts[k]) for k in KINDS}}
