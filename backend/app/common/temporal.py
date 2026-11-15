"""Strict ISO date parsing and temporal validity helpers (Feature X2)."""

import datetime
import re
from collections.abc import Callable

_ISO_DATE_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


# @feature X2  parse_iso_date - strictly parses YYYY-MM-DD into datetime.date
# @tests   backend/tests/common/test_temporal.py
# @demo    make demo F=X2
def parse_iso_date(value: str) -> datetime.date:
    """Strictly parse a YYYY-MM-DD string into a datetime.date.

    Inputs:
        value: Date string matching ^\\d{4}-\\d{2}-\\d{2}$ and representing a valid date.

    Outputs:
        Parsed datetime.date object. Raises ValueError for malformed or impossible dates.

    Example:
        >>> parse_iso_date('2026-01-31')
        datetime.date(2026, 1, 31)
    """
    if not isinstance(value, str) or _ISO_DATE_RE.fullmatch(value) is None:
        raise ValueError(f"Invalid ISO date (expected YYYY-MM-DD): {value!r}")
    return datetime.date.fromisoformat(value)


# @feature X2  is_in_force - checks inclusive temporal interval membership
# @tests   backend/tests/common/test_temporal.py
# @demo    make demo F=X2
def is_in_force(valid_from: str | None, valid_to: str | None, on: str) -> bool:
    """Check whether a version with [valid_from, valid_to] bounds is in force on a date.

    Inputs:
        valid_from: Inclusive start ISO date or None if open/unknown.
        valid_to: Inclusive end ISO date or None if still in force.
        on: Query ISO date.

    Outputs:
        True when on falls inclusively within the interval; raises ValueError on bad dates
        or when valid_to < valid_from.

    Example:
        >>> is_in_force('1990-01-01', '1991-12-31', '1991-12-31')
        True
    """
    on_date = parse_iso_date(on)
    from_date = parse_iso_date(valid_from) if valid_from is not None else None
    to_date = parse_iso_date(valid_to) if valid_to is not None else None
    if from_date is not None and to_date is not None and to_date < from_date:
        raise ValueError(f"valid_to ({valid_to}) cannot precede valid_from ({valid_from})")
    if from_date is not None and on_date < from_date:
        return False
    if to_date is not None and on_date > to_date:
        return False
    return True


# @feature X2  today_iso - returns current ISO date using optional clock callable
# @tests   backend/tests/common/test_temporal.py
# @demo    make demo F=X2
def today_iso(now: Callable[[], datetime.date] | None = None) -> str:
    """Return today's date as a YYYY-MM-DD string from an injectable clock.

    Inputs:
        now: Optional zero-argument callable returning datetime.date (defaults to date.today).

    Outputs:
        ISO-8601 date string YYYY-MM-DD.

    Example:
        >>> import datetime
        >>> today_iso(lambda: datetime.date(2026, 1, 15))
        '2026-01-15'
    """
    clock = now if now is not None else datetime.date.today
    return clock().isoformat()


# @feature X2  version_reliably_in_force - single source of truth for reliable in-force status
# @tests   backend/tests/common/test_temporal.py
# @demo    make demo F=X2
def version_reliably_in_force(
    *,
    valid_from: str | None,
    valid_to: str | None,
    version_kind: str,
    snapshot_not_before: str | None,
    abrogated_on: str | None,
    on: str,
) -> tuple[bool, str]:
    """Single source of truth for the in-force rule. VersionManager (F3.3) must use it.

    Inputs: version bounds, version_kind, snapshot_not_before, abrogated_on, and query date.
    Outputs: (True, 'in force') or (False, reason); raises ValueError on invalid dates.
    Example: version_reliably_in_force(valid_from=None, valid_to=None,
        version_kind='consolidated_snapshot', snapshot_not_before='1997-01-11',
        abrogated_on=None, on='2025-01-01') -> (True, 'in force')
    """
    on_d = parse_iso_date(on)
    abr_d = parse_iso_date(abrogated_on) if abrogated_on is not None else None
    snap_d = parse_iso_date(snapshot_not_before) if snapshot_not_before is not None else None
    if valid_from is not None:
        parse_iso_date(valid_from)
    if valid_to is not None:
        parse_iso_date(valid_to)
    if abr_d is not None and on_d >= abr_d:
        return False, f"abrogated on {abrogated_on}"
    if (
        valid_from is None
        and version_kind == "consolidated_snapshot"
        and snap_d is not None
        and on_d < snap_d
    ):
        return False, f"before snapshot: wording before {snapshot_not_before} is unknown"
    if not is_in_force(valid_from, valid_to, on):
        return False, f"not in force on {on}"
    return True, "in force"
