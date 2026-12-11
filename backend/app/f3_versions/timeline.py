"""Apply a validated amending relation to the article timeline (Feature F3.2).

The corpus holds a consolidated snapshot: its wording already contains the listed amendments.
Closing it at the date of an old amendment would show the latest wording as the oldest one.
So an amendment that the snapshot already contains is placed before it, never after it.
"""

import datetime
import re
import sqlite3
import unicodedata
from dataclasses import dataclass
from typing import Any

from app.common.models import AmendmentOperation
from app.common.refs import article_sort_key
from app.common.repository import (
    date_article_version,
    fetch_article,
    fetch_article_versions,
    fetch_legal_text,
    fetch_text_jo_number,
    fetch_text_publication_date,
    fetch_text_relation,
    insert_article_in_order,
    insert_article_version,
    resolve_article_ref,
    set_article_abrogation,
    set_version_end,
)
from app.common.temporal import is_in_force, parse_iso_date
from app.f3_versions.amendment_parser import CONFIDENCE_CONTEXT, parse_amendment_text

_KINDS_BY_RELATION = {
    "modifies": ("modify", "complete"),
    "completes": ("insert", "complete", "modify"),
    "abrogates": ("abrogate",),
}


# @feature F3.2  TimelineConflict - an amendment cannot be applied without guessing
# @tests   backend/tests/f3_versions/test_apply_relation.py
# @demo    make demo F=F3.2
class TimelineConflict(ValueError):
    """Raised when applying a relation would need a guess; the database is left unchanged.

    Inputs: message for the reviewer. Outputs: exception.
    Example: raise TimelineConflict("fake-law#5: two amendments on the same day")
    """

    def __init__(self, message: str) -> None:
        """Store the message for the reviewer."""
        super().__init__(message)


@dataclass(frozen=True)
class _Change:
    """Everything needed to change one article.

    Inputs: target text row, amending text row, article row or None, operation.
    Outputs: _Change instance. Example: _Change(law, amending, article, operation)
    """

    law: dict[str, Any]
    amending: dict[str, Any]
    article: dict[str, Any] | None
    operation: AmendmentOperation
    flags: tuple[str, ...] = ()

    @property
    def date(self) -> str:
        """Return the effective date, checked by _check_date. Example: "2001-05-01"."""
        return str(self.operation.effective_date)

    @property
    def ref(self) -> str:
        """Return the article reference. Example: "fake-law#5"."""
        return f"{self.law['ref_key']}#{self.operation.target_number}"


def _day_before(date: str) -> str:
    """Return the previous day. Example: _day_before("2001-01-01") -> "2000-12-31"."""
    return (parse_iso_date(date) - datetime.timedelta(days=1)).isoformat()


def _same_wording(first: str, second: str) -> bool:
    """Compare two wordings, ignoring spacing, line breaks and apostrophe style.

    Inputs: two texts. Outputs: bool. Example: _same_wording("l’an  un", "l'an un") -> True
    """

    def key(text: str) -> str:
        text = re.sub("[’‘ʼ]", "'", unicodedata.normalize("NFC", text))
        return re.sub(r"\s+", " ", text).strip()

    return key(first) == key(second)


def _undated_snapshot(versions: list[dict[str, Any]], ref: str) -> dict[str, Any] | None:
    """Return the consolidated snapshot whose start is unknown, if any.

    Inputs: version rows, article reference. Outputs: row or None.
    Example: _undated_snapshot(rows, "fake-law#5")["id"] -> 3
    """
    undated = [row for row in versions if row["valid_from"] is None]
    if len(undated) > 1:
        raise TimelineConflict(f"{ref}: several versions have no start date")
    if undated and undated[0]["version_kind"] == "consolidated_snapshot":
        return undated[0]
    return None


def _snapshot_contains(change: _Change, snapshot: dict[str, Any] | None) -> bool:
    """Tell whether the snapshot wording already contains this amendment.

    snapshot_not_before is the date of the latest amending text listed in the consolidated
    document, so a text signed or effective up to that date is contained in it.
    Inputs: change, snapshot row or None. Outputs: bool.
    Example: snapshot of 1997, text signed in 1996 -> True
    """
    if snapshot is None:
        return False
    limit = change.law["snapshot_not_before"]
    if limit is None:
        raise TimelineConflict(f"{change.ref}: the snapshot has no date")
    signed = change.amending["date_signed"]
    return change.date <= limit or (signed is not None and signed <= limit)


def _covering(
    versions: list[dict[str, Any]], date: str, skip: dict[str, Any] | None, ref: str
) -> dict[str, Any] | None:
    """Return the only version in force on a date, leaving out one row.

    Inputs: version rows, ISO date, row to skip, article reference. Outputs: row or None.
    Example: _covering(rows, "1995-01-01", None, "fake-law#5")
    """
    found = [
        row
        for row in versions
        if row is not skip and is_in_force(row["valid_from"], row["valid_to"], date)
    ]
    if len(found) > 1:
        raise TimelineConflict(f"{ref}: versions overlap on {date}")
    return found[0] if found else None


def _parse_jo_number(raw: str | None) -> int | None:
    """Extract leading integer from a JO issue number string (e.g. '68' -> 68)."""
    if not raw:
        return None
    match = re.search(r"\d+", str(raw))
    return int(match.group()) if match else None


def _check_article_open(
    conn: sqlite3.Connection, change: _Change, versions: list[dict[str, Any]]
) -> dict[str, Any] | None:
    """Refuse a change after abrogation or on a day with an unorderable change (E08).

    If two amending texts share effective_date and carry distinct numeric JO issue numbers
    (new_jo > existing_jo), return the superseded same-day version for deterministic tie-break.
    Inputs: connection, change, version rows. Outputs: superseded same-day row or None.
    Example: _check_article_open(conn, change, rows)
    """
    abrogated = change.article["abrogated_on"] if change.article else None
    if abrogated is not None and change.date >= abrogated:
        raise TimelineConflict(f"{change.ref}: already abrogated on {abrogated}")
    same_day = [row for row in versions if row["valid_from"] == change.date]
    if not same_day:
        return None
    new_jo = _parse_jo_number(fetch_text_jo_number(conn, change.amending["id"]))
    prev_row = same_day[-1]
    prev_intro = prev_row.get("introduced_by_text_id")
    prev_jo = _parse_jo_number(fetch_text_jo_number(conn, int(prev_intro))) if prev_intro else None
    if new_jo is not None and prev_jo is not None and new_jo > prev_jo:
        return prev_row
    raise TimelineConflict(f"{change.ref}: another change already starts on {change.date}")


def _already_applied(change: _Change, versions: list[dict[str, Any]]) -> bool:
    """Tell whether this amending text already introduced this wording on this date.

    Inputs: change, version rows. Outputs: bool. Example: second call of the same relation
    """
    for row in versions:
        if row["introduced_by_text_id"] != change.amending["id"]:
            continue
        stored, new = str(row["content"]), str(change.operation.new_content)
        if change.operation.kind == "complete":
            stored = stored[-len(new) :]
        if row["valid_from"] == change.date and _same_wording(stored, new):
            return True
    return False


def _new_wording(change: _Change, previous: dict[str, Any] | None, has_later_versions: bool) -> str:
    """Return the full wording of the new version.

    Inputs: change, version in force just before, whether dated later versions exist.
    Outputs: wording. Example: 'complete' -> previous wording, then the added paragraph
    """
    content = str(change.operation.new_content)
    if change.operation.kind != "complete":
        return content
    if previous is None:
        raise TimelineConflict(f"{change.ref}: the wording to complete is unknown")
    if has_later_versions:
        raise TimelineConflict(f"{change.ref}: later versions do not contain this addition")
    return f"{previous['content']}\n{content}"


def _check_previous(change: _Change, previous: dict[str, Any] | None, has_history: bool) -> None:
    """Check that a changed article existed before, and that a new one did not.

    Inputs: change, version in force before it, whether any earlier version is known.
    Outputs: None, or TimelineConflict. Example: 'insert' of an existing article -> conflict
    """
    if change.operation.kind == "insert":
        if has_history:
            raise TimelineConflict(f"{change.ref}: the article to insert already exists")
    elif previous is None:
        # Without it, as_of would say that the article did not exist before the amendment.
        raise TimelineConflict(f"{change.ref}: the wording before {change.date} is not loaded")


def _apply_wording(conn: sqlite3.Connection, change: _Change) -> list[int]:
    """Apply a modify, complete or insert operation to an existing article row.

    Inputs: connection, change whose article is set. Outputs: ids of the changed versions.
    Example: closes version 1 and inserts version 2 -> [1, 2]
    """
    assert change.article is not None
    versions = fetch_article_versions(conn, change.article["id"])
    if _already_applied(change, versions):
        return []
    same_day_prev = _check_article_open(conn, change, versions)
    snapshot = _undated_snapshot(versions, change.ref)
    contained = _snapshot_contains(change, snapshot)
    previous = same_day_prev or _covering(
        versions, change.date, snapshot if contained else None, change.ref
    )
    dated = [row["valid_from"] for row in versions if row["valid_from"] is not None]
    later = sorted(date for date in dated if date > change.date)
    has_history = previous is not None or any(date < change.date for date in dated)
    _check_previous(change, previous, has_history)
    wording = _new_wording(change, previous, bool(later))
    if previous is not None and _same_wording(wording, previous["content"]):
        raise TimelineConflict(f"{change.ref}: the new wording equals the previous one")
    if same_day_prev is not None:
        set_version_end(conn, same_day_prev["id"], change.date)
        touched = [int(same_day_prev["id"])]
        change = _Change(
            change.law,
            change.amending,
            change.article,
            change.operation,
            flags=(*change.flags, "same_day_jo_tiebreak"),
        )
    else:
        touched = _close(conn, previous, change.date)
    if contained and snapshot is not None and _same_wording(wording, snapshot["content"]):
        if later and later[0] <= change.law["snapshot_not_before"]:
            raise TimelineConflict(f"{change.ref}: the snapshot wording returns after a change")
        date_article_version(conn, snapshot["id"], change.date, change.amending["id"])
        return [*touched, snapshot["id"]]
    end = _new_end(change, previous, later, contained)
    touched.append(_insert(conn, change, wording, end))
    return touched


def _close(conn: sqlite3.Connection, previous: dict[str, Any] | None, date: str) -> list[int]:
    """End the previous version on the day before date.

    Inputs: connection, version row or None, ISO date. Outputs: ids of the closed versions.
    Example: _close(conn, row, "2001-01-01") sets valid_to to "2000-12-31"
    """
    if previous is None:
        return []
    set_version_end(conn, previous["id"], _day_before(date))
    return [int(previous["id"])]


def _new_end(
    change: _Change, previous: dict[str, Any] | None, later: list[str], contained: bool
) -> str | None:
    """Return the last day of the new version, or None when it is still in force.

    Inputs: change, closed version, later start dates, whether a snapshot follows.
    Outputs: ISO date or None. Example: a version starts on 1996-01-01 -> "1995-12-31"
    """
    ends = [_day_before(later[0])] if later else []
    if contained:
        limit = change.law["snapshot_not_before"]
        if change.date >= limit:
            raise TimelineConflict(
                f"{change.ref}: the snapshot should contain this wording but it is different"
            )
        ends.append(_day_before(limit))
    if previous is not None and previous["valid_to"] is not None:
        ends.append(previous["valid_to"])
    if change.article is not None and change.article["abrogated_on"] is not None:
        ends.append(_day_before(change.article["abrogated_on"]))
    return min(ends) if ends else None


def _insert(conn: sqlite3.Connection, change: _Change, wording: str, end: str | None) -> int:
    """Insert the new version. Inputs: connection, change, wording, last day. Outputs: id.

    Example: _insert(conn, change, "Texte.", None) -> 4
    """
    assert change.article is not None
    return insert_article_version(
        conn,
        article_id=change.article["id"],
        content=wording,
        paragraphs=wording.split("\n"),
        valid_from=change.date,
        valid_to=end,
        version_kind="amendment",
        introduced_by_text_id=change.amending["id"],
        flags=list(change.flags),
    )


def _apply_abrogation(conn: sqlite3.Connection, change: _Change) -> list[int]:
    """Close the version in force and mark the article as abrogated.

    Inputs: connection, change. Outputs: ids of the closed versions.
    Example: _apply_abrogation(conn, change) -> [1]
    """
    if change.article is None:
        raise TimelineConflict(f"{change.ref}: unknown article")
    versions = fetch_article_versions(conn, change.article["id"])
    recorded = (change.article["abrogated_on"], change.article["abrogated_by_text_id"])
    if recorded == (change.date, change.amending["id"]):
        return []
    _check_article_open(conn, change, versions)
    if recorded[0] is not None:
        raise TimelineConflict(f"{change.ref}: already abrogated on {recorded[0]}")
    snapshot = _undated_snapshot(versions, change.ref)
    if _snapshot_contains(change, snapshot):
        raise TimelineConflict(f"{change.ref}: the later snapshot still contains the article")
    if any((row["valid_from"] or "") > change.date for row in versions):
        raise TimelineConflict(f"{change.ref}: versions start after the abrogation")
    previous = _covering(versions, change.date, None, change.ref)
    if previous is None:
        raise TimelineConflict(f"{change.ref}: no version is in force on {change.date}")
    closed = _close(conn, previous, change.date)
    set_article_abrogation(conn, change.article["id"], change.date, change.amending["id"])
    return closed


def _create_article(conn: sqlite3.Connection, change: _Change) -> dict[str, Any]:
    """Create the identity of an inserted article, at its place in the law.

    Inputs: connection, change. Outputs: article row.
    Example: "5 bis" is placed after "5" and before "6"
    """
    limit = change.law["snapshot_not_before"]
    signed = change.amending["date_signed"]
    if limit is not None and (change.date <= limit or (signed is not None and signed <= limit)):
        raise TimelineConflict(f"{change.ref}: missing from the later snapshot")
    try:
        article_sort_key(change.operation.target_number)
    except ValueError as exc:
        raise TimelineConflict(f"{change.ref}: {exc}") from exc
    article_id = insert_article_in_order(conn, change.law["id"], change.operation.target_number)
    created = fetch_article(conn, article_id)
    assert created is not None
    return created


def _apply_change(conn: sqlite3.Connection, change: _Change) -> list[int]:
    """Apply one operation. Inputs: connection, change. Outputs: changed version ids.

    Example: _apply_change(conn, change) -> [1, 2]
    """
    if change.operation.kind == "abrogate":
        return _apply_abrogation(conn, change)
    if change.article is None:
        if change.operation.kind != "insert":
            raise TimelineConflict(f"{change.ref}: unknown article")
        created = _create_article(conn, change)
        change = _Change(change.law, change.amending, created, change.operation, change.flags)
    return _apply_wording(conn, change)


def _check_operation(
    operation: AmendmentOperation, relation: dict[str, Any], *, article_chosen: bool
) -> None:
    """Refuse an operation that is incomplete or doubtful.

    Inputs: operation, relation row, whether a reviewer chose the article. Outputs: None.
    Example: _check_operation(op, row, article_chosen=False)
    """
    name = f"article {operation.target_number}"
    if operation.kind != "abrogate" and operation.new_content is None:
        raise TimelineConflict(f"{name}: the new wording is not printed in full")
    if not article_chosen and operation.confidence < CONFIDENCE_CONTEXT:
        raise TimelineConflict(f"{name}: doubtful operation, link the relation to the article")
    if operation.effective_date is None:
        raise TimelineConflict(f"{name}: no effective date")
    if relation["effective_date"] not in (None, operation.effective_date):
        raise TimelineConflict(
            f"{name}: the text says {operation.effective_date}, "
            f"the relation says {relation['effective_date']}"
        )


def _select_operations(
    conn: sqlite3.Connection,
    relation: dict[str, Any],
    law: dict[str, Any],
    amending: dict[str, Any],
    article: dict[str, Any] | None,
) -> list[tuple[AmendmentOperation, tuple[str, ...]]]:
    """Read operations from relation evidence, falling back to JO publication_date (P-001).

    Inputs: connection, relation row, target law row, amending row, optional target article.
    Outputs: list of (AmendmentOperation, flags) pairs.
    Example: evidence "L'article 5 est abrogé." -> [(op, ())]
    """
    pub_date = (
        fetch_text_publication_date(conn, int(amending["id"]))
        if relation["effective_date"] is None
        else None
    )
    parsed_explicit = parse_amendment_text(
        relation["evidence_snippet"] or "",
        target_ref_key=law["ref_key"],
        default_effective_date=relation["effective_date"],
    )
    kinds = _KINDS_BY_RELATION[relation["relation_type"]]
    selected_raw = [
        op
        for op in parsed_explicit
        if op.kind in kinds and (article is None or op.target_number == article["number"])
    ]
    if not selected_raw or (article is not None and len(selected_raw) > 1):
        raise TimelineConflict(
            f"relation {relation['id']}: evidence states {len(selected_raw)} usable operation(s)"
        )
    selected: list[tuple[AmendmentOperation, tuple[str, ...]]] = []
    for op in selected_raw:
        flags: tuple[str, ...] = ()
        if op.effective_date is None and pub_date is not None:
            op = op.model_copy(update={"effective_date": pub_date})
            flags = ("publication_date_fallback",)
        _check_operation(op, relation, article_chosen=article is not None)
        selected.append((op, flags))
    return selected


def _check_no_overlap(conn: sqlite3.Connection, article_id: int, law: dict[str, Any]) -> None:
    """Check the result: no two versions of an article may cover the same day (except E08 tiebreak).

    An undated snapshot counts from snapshot_not_before, when its wording becomes certain.
    Inputs: connection, article id, target text row. Outputs: None, or TimelineConflict.
    Example: _check_no_overlap(conn, 1, law)
    """
    rows = fetch_article_versions(conn, article_id)
    spans = sorted(
        (
            row["valid_from"] or law["snapshot_not_before"] or "",
            row["valid_to"] or "9999-12-31",
            str(row.get("flags_json") or ""),
        )
        for row in rows
    )
    for (first_start, first_end, _), (second_start, _, second_flags) in zip(
        spans, spans[1:], strict=False
    ):
        if second_start <= first_end:
            is_same_day_tiebreak = (
                first_start == first_end == second_start and "same_day_jo_tiebreak" in second_flags
            )
            if not is_same_day_tiebreak:
                raise TimelineConflict(f"article id {article_id}: versions would overlap")


# @feature F3.2  apply_relation_to_timeline - applies one validated relation to its articles
# @tests   backend/tests/f3_versions/test_apply_relation.py
# @demo    make demo F=F3.2
def apply_relation_to_timeline(conn: sqlite3.Connection, relation_id: int) -> list[int]:
    """Apply one validated relation inside the caller's transaction.

    Inputs: connection with an open transaction, relation id.
    Outputs: ids of the closed, dated or inserted versions; [] when nothing had to change.
    Example: apply_relation_to_timeline(conn, 7) -> [1, 2]
    """
    relation = fetch_text_relation(conn, relation_id)
    if relation is None:
        raise ValueError(f"unknown relation id: {relation_id}")
    if relation["relation_type"] not in _KINDS_BY_RELATION:
        return []
    if relation["status"] != "validated":
        raise TimelineConflict(f"relation {relation_id} is not validated by a human")
    article = fetch_article(conn, relation["to_article_id"]) if relation["to_article_id"] else None
    law_id = article["legal_text_id"] if article is not None else relation["to_text_id"]
    if relation["to_text_id"] not in (None, law_id):
        raise TimelineConflict(f"relation {relation_id}: the article is not in the target text")
    law = fetch_legal_text(conn, law_id)
    amending = fetch_legal_text(conn, relation["from_text_id"])
    assert law is not None
    assert amending is not None
    touched: list[int] = []
    for operation, flags in _select_operations(conn, relation, law, amending, article):
        article_id = resolve_article_ref(conn, f"{law['ref_key']}#{operation.target_number}")
        target = fetch_article(conn, article_id) if article_id is not None else None
        touched += _apply_change(conn, _Change(law, amending, target, operation, flags))
        if target is not None:
            _check_no_overlap(conn, target["id"], law)
    return list(dict.fromkeys(touched))
