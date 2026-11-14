"""Tests for strict ISO date parsing and temporal validity helpers (Feature X2)."""

import datetime

import pytest

from app.common.temporal import is_in_force, parse_iso_date, today_iso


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
