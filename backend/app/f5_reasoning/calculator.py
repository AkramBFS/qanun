"""Deterministic calendar duration and seniority calculations (Feature F5.4)."""

from typing import Literal

from app.common.models import DurationResult


# @feature F5.4  elapsed - computes calendar years, months, days between ISO dates
# @tests   backend/tests/f5_reasoning/test_contracts.py
# @demo    make demo F=F5.4
def elapsed(start: str, end: str) -> DurationResult:
    """Calculate calendar-exact duration between ISO dates start and end.

    Owner: Moundji. Feature F5.4. Pure Python, ISO dates, calendar-correct, ValueError
    when end is before start.
    Inputs: start and end ISO date strings (YYYY-MM-DD). Outputs: DurationResult.
    Example: elapsed("2020-01-01", "2022-03-15")
    """
    raise NotImplementedError("elapsed: not implemented yet (Moundji, F5.4)")


# @feature F5.4  add_period - shifts an ISO date by exact calendar days, months or years
# @tests   backend/tests/f5_reasoning/test_contracts.py
# @demo    make demo F=F5.4
def add_period(start: str, amount: int, unit: Literal["day", "month", "year"]) -> str:
    """Add amount days, months, or years to an ISO date start and return an ISO date.

    Owner: Moundji. Feature F5.4. Pure Python, ISO dates, calendar-correct; month
    arithmetic clamps to the last day of the target month.
    Inputs: start ISO date, signed integer amount, unit ('day', 'month', 'year').
    Example: add_period("2024-01-31", 1, "month")
    """
    raise NotImplementedError("add_period: not implemented yet (Moundji, F5.4)")


# @feature F5.4  seniority_months - computes completed seniority months between ISO dates
# @tests   backend/tests/f5_reasoning/test_contracts.py
# @demo    make demo F=F5.4
def seniority_months(start: str, end: str) -> int:
    """Compute completed integer months of seniority between ISO dates start and end.

    Owner: Moundji. Feature F5.4. Pure Python, ISO dates, calendar-correct, ValueError
    when end is before start.
    Inputs: start and end ISO date strings. Outputs: non-negative integer months.
    Example: seniority_months("2020-01-15", "2021-01-15")
    """
    raise NotImplementedError("seniority_months: not implemented yet (Moundji, F5.4)")
