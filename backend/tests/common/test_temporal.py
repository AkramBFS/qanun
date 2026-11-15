"""Tests for strict ISO date parsing and temporal validity helpers (Feature X2)."""

import datetime

import pytest

from app.common.temporal import (
    is_in_force,
    parse_iso_date,
    today_iso,
    version_reliably_in_force,
)


def test_parse_iso_date_valid() -> None:
    """Valid YYYY-MM-DD dates parse into datetime.date."""
    assert parse_iso_date("2026-01-31") == datetime.date(2026, 1, 31)
    assert parse_iso_date("1992-01-01") == datetime.date(1992, 1, 1)


@pytest.mark.parametrize(
    "bad_date",
    ["20260101", "2026-1-1", "2026-02-30", "", "2026-01-01\n", "not-a-date"],
)
def test_parse_iso_date_rejects_invalid(bad_date: str) -> None:
    """Malformed or impossible calendar dates raise ValueError."""
    with pytest.raises(ValueError):
        parse_iso_date(bad_date)


def test_is_in_force_boundaries_and_none_bounds() -> None:
    """Bounds are inclusive on both ends and None means open-ended."""
    assert is_in_force("1990-01-01", "1991-12-31", "1990-01-01") is True
    assert is_in_force("1990-01-01", "1991-12-31", "1991-12-31") is True
    assert is_in_force("1990-01-01", "1991-12-31", "1989-12-31") is False
    assert is_in_force("1990-01-01", "1991-12-31", "1992-01-01") is False
    assert is_in_force(None, None, "2026-05-01") is True
    assert is_in_force(None, "1991-12-31", "1991-12-31") is True
    assert is_in_force(None, "1991-12-31", "1992-01-01") is False
    assert is_in_force("1992-01-01", None, "1992-01-01") is True
    assert is_in_force("1992-01-01", None, "1991-12-31") is False


def test_is_in_force_consecutive_versions() -> None:
    """Exactly one consecutive version is in force at the transition boundary."""
    v1 = (None, "1991-12-31")
    v2 = ("1992-01-01", None)
    assert is_in_force(*v1, "1991-12-31") is True
    assert is_in_force(*v2, "1991-12-31") is False
    assert is_in_force(*v1, "1992-01-01") is False
    assert is_in_force(*v2, "1992-01-01") is True


def test_is_in_force_invalid_inputs() -> None:
    """Invalid dates or inverted intervals raise ValueError."""
    with pytest.raises(ValueError):
        is_in_force("1992-01-01", "1991-12-31", "1991-12-31")
    with pytest.raises(ValueError):
        is_in_force("20260101", None, "2026-01-01")
    with pytest.raises(ValueError):
        is_in_force(None, "2026-02-30", "2026-01-01")
    with pytest.raises(ValueError):
        is_in_force(None, None, "2026-1-1")


def test_today_iso_injected_clock() -> None:
    """today_iso returns the ISO representation of the injected clock date."""
    assert today_iso(lambda: datetime.date(2026, 3, 5)) == "2026-03-05"
    assert parse_iso_date(today_iso()) == datetime.date.today()


_IN_FORCE_CASES: list[tuple[dict[str, str | None], tuple[bool, str]]] = [
    (  # Rule 1: abrogated_on exact boundary -> False (takes precedence over rule 2/3)
        {
            "valid_from": None,
            "valid_to": None,
            "version_kind": "consolidated_snapshot",
            "snapshot_not_before": "2020-01-01",
            "abrogated_on": "2000-01-01",
            "on": "2000-01-01",
        },
        (False, "abrogated on 2000-01-01"),
    ),
    (  # Rule 1 boundary: day before abrogated_on -> True
        {
            "valid_from": None,
            "valid_to": None,
            "version_kind": "consolidated_snapshot",
            "snapshot_not_before": "1997-01-11",
            "abrogated_on": "2000-01-01",
            "on": "1999-12-31",
        },
        (True, "in force"),
    ),
    (  # Rule 2 boundary: day before snapshot_not_before -> False
        {
            "valid_from": None,
            "valid_to": None,
            "version_kind": "consolidated_snapshot",
            "snapshot_not_before": "1997-01-11",
            "abrogated_on": None,
            "on": "1997-01-10",
        },
        (False, "before snapshot: wording before 1997-01-11 is unknown"),
    ),
    (  # Rule 2 boundary: exact snapshot_not_before -> True
        {
            "valid_from": None,
            "valid_to": None,
            "version_kind": "consolidated_snapshot",
            "snapshot_not_before": "1997-01-11",
            "abrogated_on": None,
            "on": "1997-01-11",
        },
        (True, "in force"),
    ),
    (  # Snapshot version that also has valid_to: in force on valid_to, out after
        {
            "valid_from": None,
            "valid_to": "2005-12-31",
            "version_kind": "consolidated_snapshot",
            "snapshot_not_before": "1997-01-11",
            "abrogated_on": None,
            "on": "2005-12-31",
        },
        (True, "in force"),
    ),
    (  # Snapshot version with valid_to: after valid_to -> Rule 3
        {
            "valid_from": None,
            "valid_to": "2005-12-31",
            "version_kind": "consolidated_snapshot",
            "snapshot_not_before": "1997-01-11",
            "abrogated_on": None,
            "on": "2006-01-01",
        },
        (False, "not in force on 2006-01-01"),
    ),
    (  # Rule 3: before valid_from -> False
        {
            "valid_from": "1992-01-01",
            "valid_to": None,
            "version_kind": "amendment",
            "snapshot_not_before": "1997-01-11",
            "abrogated_on": None,
            "on": "1991-12-31",
        },
        (False, "not in force on 1991-12-31"),
    ),
    (  # Normal amendment with valid_from set and snapshot_not_before set -> Rule 2 skipped
        {
            "valid_from": "1992-01-01",
            "valid_to": None,
            "version_kind": "amendment",
            "snapshot_not_before": "1997-01-11",
            "abrogated_on": None,
            "on": "1995-01-01",
        },
        (True, "in force"),
    ),
]


@pytest.mark.parametrize(("kwargs", "expected"), _IN_FORCE_CASES)
def test_version_reliably_in_force_rules_and_boundaries(
    kwargs: dict[str, str | None],
    expected: tuple[bool, str],
) -> None:
    """Verify all four rules, first-match precedence, boundaries and amendment immunity."""
    assert version_reliably_in_force(**kwargs) == expected  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "field",
    ["valid_from", "valid_to", "snapshot_not_before", "abrogated_on", "on"],
)
def test_version_reliably_in_force_rejects_invalid_dates(field: str) -> None:
    """Invalid ISO dates in any date argument raise ValueError regardless of rule order."""
    kwargs: dict[str, str | None] = {
        "valid_from": None,
        "valid_to": None,
        "version_kind": "consolidated_snapshot",
        "snapshot_not_before": "1997-01-11",
        "abrogated_on": "2000-01-01",
        "on": "2020-01-01",
    }
    kwargs[field] = "2020-02-30"
    with pytest.raises(ValueError):
        version_reliably_in_force(**kwargs)  # type: ignore[arg-type]
