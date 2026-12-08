"""Deterministic calendar duration and seniority calculations (Feature F5.4)."""

import calendar
import datetime
import math
from collections.abc import Mapping
from typing import Any, Literal, cast

from app.common.models import DurationResult


# @feature F5.4  parse_date - parses and validates ISO date string
# @tests   backend/tests/f5_reasoning/test_calculator.py
# @demo    make demo F=F5.4
def parse_date(date_str: str) -> datetime.date:
    """Parse an ISO date string (YYYY-MM-DD) into a datetime.date object.

    Inputs: date_str (string in YYYY-MM-DD format).
    Outputs: datetime.date instance.
    Raises: ValueError if the string is empty or not in valid YYYY-MM-DD format.
    Example: parse_date("2024-01-31") -> datetime.date(2024, 1, 31)
    """
    if not isinstance(date_str, str) or not date_str.strip():
        raise ValueError(f"Invalid date value {date_str!r}, expected YYYY-MM-DD")
    try:
        return datetime.date.fromisoformat(date_str.strip())
    except (ValueError, TypeError) as exc:
        raise ValueError(f"Invalid ISO date format: {date_str!r}, expected YYYY-MM-DD") from exc


def _days_in_month(year: int, month: int) -> int:
    """Return the number of days in the specified year and month."""
    return calendar.monthrange(year, month)[1]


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
    start_dt = parse_date(start)
    if not isinstance(amount, int) or isinstance(amount, bool):
        raise ValueError(f"amount must be an integer, got {amount!r}")

    normalized_unit = str(unit).lower().strip()
    if normalized_unit in ("day", "days"):
        res = start_dt + datetime.timedelta(days=amount)
        return res.isoformat()
    elif normalized_unit in ("week", "weeks"):
        res = start_dt + datetime.timedelta(weeks=amount)
        return res.isoformat()
    elif normalized_unit in ("month", "months"):
        total_months = (start_dt.year * 12 + (start_dt.month - 1)) + amount
        target_year = total_months // 12
        target_month = (total_months % 12) + 1
        max_days = _days_in_month(target_year, target_month)
        target_day = min(start_dt.day, max_days)
        return datetime.date(target_year, target_month, target_day).isoformat()
    elif normalized_unit in ("year", "years"):
        target_year = start_dt.year + amount
        target_month = start_dt.month
        max_days = _days_in_month(target_year, target_month)
        target_day = min(start_dt.day, max_days)
        return datetime.date(target_year, target_month, target_day).isoformat()
    else:
        raise ValueError(f"Unknown unit {unit!r}, expected 'day', 'month', or 'year'")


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
    start_dt = parse_date(start)
    end_dt = parse_date(end)
    if end_dt < start_dt:
        raise ValueError(f"end date {end} is before start date {start}")

    total_days = (end_dt - start_dt).days

    # Calculate completed calendar years
    candidate_years = end_dt.year - start_dt.year
    if (end_dt.month, end_dt.day) < (start_dt.month, start_dt.day):
        candidate_years -= 1
    years = max(0, candidate_years)

    anchor_year = add_period(start, years, "year")
    anchor_year_dt = parse_date(anchor_year)

    # Calculate completed calendar months from anchor_year
    # Day-of-month convention: a full month is counted only when the day of month is reached
    candidate_months = (end_dt.year - anchor_year_dt.year) * 12 + (
        end_dt.month - anchor_year_dt.month
    )
    if end_dt.day < anchor_year_dt.day:
        candidate_months -= 1
    months = max(0, candidate_months)

    total_months = years * 12 + months

    anchor_month = add_period(anchor_year, months, "month")
    anchor_month_dt = parse_date(anchor_month)
    days = (end_dt - anchor_month_dt).days

    return DurationResult(
        years=years,
        months=months,
        days=days,
        total_days=total_days,
        total_months=total_months,
    )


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
    return elapsed(start, end).total_months


# @feature F5.4  seniority - calculates seniority duration breakdown and formula
# @tests   backend/tests/f5_reasoning/test_calculator.py
# @demo    make demo F=F5.4
def seniority(start: str, end: str) -> dict[str, Any]:
    """Calculate seniority with inputs, duration breakdown, and human-readable formula.

    Inputs: start and end ISO date strings.
    Outputs: dictionary with start, end, years, months, days, total_months, total_days, formula.
    Example: seniority("2020-01-01", "2022-03-15")
    """
    res = elapsed(start, end)
    formula = (
        f"{res.years} year(s), {res.months} month(s), {res.days} day(s) "
        f"(total {res.total_months} months, {res.total_days} days)"
    )
    return {
        "start": start,
        "end": end,
        "years": res.years,
        "months": res.months,
        "days": res.days,
        "total_months": res.total_months,
        "total_days": res.total_days,
        "formula": formula,
    }


_TOOL_ARG_KEYS: dict[str, frozenset[str]] = {
    "elapsed": frozenset({"start", "end"}),
    "add_period": frozenset({"start", "amount", "unit"}),
    "seniority_months": frozenset({"start", "end"}),
    "seniority": frozenset({"start", "end"}),
    "scale": frozenset({"value", "factor"}),
}


def _require_number(value: Any, field_name: str) -> int | float:
    """Validate that value is a finite int or float and not a bool."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be a number, got {value!r}")
    if not math.isfinite(value):
        raise ValueError(f"{field_name} must be finite, got {value!r}")
    return value


def _require_str(value: Any, field_name: str) -> str:
    """Validate that value is a string."""
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string, got {value!r}")
    return value


def _validate_tool_call(name: str, args: Mapping[str, Any]) -> dict[str, Any]:
    """Check whitelisted tool name and exact argument key set."""
    if not isinstance(name, str) or name not in _TOOL_ARG_KEYS:
        allowed = ", ".join(sorted(_TOOL_ARG_KEYS))
        raise ValueError(f"Unknown calculator operation {name!r}; allowed: {allowed}")
    if not isinstance(args, Mapping):
        raise ValueError(f"args must be a mapping, got {type(args).__name__}")
    provided = frozenset(args.keys())
    expected = _TOOL_ARG_KEYS[name]
    if provided != expected:
        missing = sorted(expected - provided)
        extra = sorted(provided - expected)
        raise ValueError(f"Invalid arguments for {name!r}: missing={missing}, unexpected={extra}")
    return dict(args)


# @feature F5.4  calculator_tool - whitelisted deterministic calculation dispatcher
# @tests   backend/tests/f5_reasoning/test_calculator.py
# @demo    make demo F=F5.4
def calculator_tool(name: str, args: Mapping[str, Any]) -> dict[str, Any]:
    """Dispatch one whitelisted deterministic calculation with strict validation.

    Accepts only the named operations elapsed, add_period, seniority_months,
    seniority, and scale (value * factor). Rejects unknown operations, missing
    or extra argument keys, booleans passed as numbers, and invalid types.
    Inputs: operation name (str) and mapping of exact named arguments.
    Outputs: dict with keys name, args, result, and formula.
    Example: calculator_tool("scale", {"value": 6, "factor": 2})
    """
    clean_args = _validate_tool_call(name, args)

    if name == "elapsed":
        start = _require_str(clean_args["start"], "start")
        end = _require_str(clean_args["end"], "end")
        dur = elapsed(start, end)
        formula = (
            f"elapsed({start}, {end}) = {dur.years}y {dur.months}m {dur.days}d "
            f"({dur.total_months} months, {dur.total_days} days)"
        )
        return {"name": name, "args": clean_args, "result": dur.model_dump(), "formula": formula}

    if name == "add_period":
        start = _require_str(clean_args["start"], "start")
        amount = clean_args["amount"]
        unit = _require_str(clean_args["unit"], "unit")
        shifted = add_period(start, amount, cast(Literal["day", "month", "year"], unit))
        formula = f"add_period({start}, {amount}, {unit}) = {shifted}"
        return {"name": name, "args": clean_args, "result": shifted, "formula": formula}

    if name == "seniority_months":
        start = _require_str(clean_args["start"], "start")
        end = _require_str(clean_args["end"], "end")
        months = seniority_months(start, end)
        formula = f"seniority_months({start}, {end}) = {months} months"
        return {"name": name, "args": clean_args, "result": months, "formula": formula}

    if name == "seniority":
        start = _require_str(clean_args["start"], "start")
        end = _require_str(clean_args["end"], "end")
        info = seniority(start, end)
        return {"name": name, "args": clean_args, "result": info, "formula": info["formula"]}

    # name == "scale"
    value = _require_number(clean_args["value"], "value")
    factor = _require_number(clean_args["factor"], "factor")
    product = value * factor
    formula = f"{value} * {factor} = {product}"
    return {"name": name, "args": clean_args, "result": product, "formula": formula}
