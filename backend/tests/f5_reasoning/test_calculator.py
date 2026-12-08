"""Unit tests for F5.4 calculator and seniority arithmetic."""

import pytest

from app.common.models import DurationResult
from app.f5_reasoning.calculator import (
    add_period,
    calculator_tool,
    elapsed,
    parse_date,
    seniority,
    seniority_months,
)


def test_parse_date_valid() -> None:
    """Valid ISO dates parse correctly into datetime.date."""
    dt = parse_date("2024-02-29")
    assert (dt.year, dt.month, dt.day) == (2024, 2, 29)


def test_parse_date_invalid() -> None:
    """Invalid date strings raise ValueError with informative message."""
    with pytest.raises(ValueError, match="Invalid ISO date format"):
        parse_date("not-a-date")
    with pytest.raises(ValueError, match="Invalid date value"):
        parse_date("")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="Invalid ISO date format"):
        parse_date("2024-02-30")


def test_add_period_days_and_weeks() -> None:
    """Adding days and weeks shifts dates correctly."""
    assert add_period("2024-01-01", 10, "day") == "2024-01-11"
    assert add_period("2024-01-01", -5, "day") == "2023-12-27"
    assert add_period("2024-01-01", 2, "week") == "2024-01-15"


def test_add_period_month_clamping() -> None:
    """Adding months clamps to the last day of the target month when needed."""
    # Jan 31 + 1 month in leap year 2024 clamps to Feb 29
    assert add_period("2024-01-31", 1, "month") == "2024-02-29"
    # Jan 31 + 1 month in non-leap year 2023 clamps to Feb 28
    assert add_period("2023-01-31", 1, "month") == "2023-02-28"
    # Aug 31 + 1 month clamps to Sep 30
    assert add_period("2024-08-31", 1, "month") == "2024-09-30"
    # Negative month shift
    assert add_period("2024-03-31", -1, "month") == "2024-02-29"


def test_add_period_year_clamping() -> None:
    """Adding years shifts year and clamps Feb 29 to Feb 28 in non-leap years."""
    assert add_period("2020-01-15", 2, "year") == "2022-01-15"
    assert add_period("2024-02-29", 1, "year") == "2025-02-28"
    assert add_period("2024-02-29", 4, "year") == "2028-02-29"


def test_add_period_invalid_unit_or_amount() -> None:
    """Invalid unit or non-integer amount raises ValueError."""
    with pytest.raises(ValueError, match="Unknown unit"):
        add_period("2024-01-01", 1, "century")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="amount must be an integer"):
        add_period("2024-01-01", "two", "day")  # type: ignore[arg-type]


def test_elapsed_day_of_month_convention() -> None:
    """A full month is counted only when the day of month is reached."""
    # 31 Jan to 29 Feb is 0 full months and 29 days
    res = elapsed("2024-01-31", "2024-02-29")
    assert res.years == 0
    assert res.months == 0
    assert res.days == 29
    assert res.total_months == 0
    assert res.total_days == 29

    # 31 Jan to 31 Mar is exactly 2 full months and 0 days
    res_mar = elapsed("2024-01-31", "2024-03-31")
    assert res_mar.years == 0
    assert res_mar.months == 2
    assert res_mar.days == 0
    assert res_mar.total_months == 2


def test_elapsed_multi_year() -> None:
    """Multi-year duration computes years, months, and remaining days."""
    res = elapsed("2020-01-01", "2022-03-15")
    assert isinstance(res, DurationResult)
    assert res.years == 2
    assert res.months == 2
    assert res.days == 14
    assert res.total_months == 26
    assert res.total_days == 804


def test_elapsed_reversed_dates_raises() -> None:
    """End date strictly before start date raises ValueError."""
    with pytest.raises(ValueError, match="is before start date"):
        elapsed("2024-05-01", "2024-04-30")


def test_seniority_months_and_seniority_dict() -> None:
    """seniority_months returns integer and seniority() returns formula dictionary."""
    assert seniority_months("2020-01-15", "2021-01-15") == 12
    assert seniority_months("2024-01-31", "2024-02-29") == 0

    s_info = seniority("2020-01-01", "2022-03-15")
    assert s_info["start"] == "2020-01-01"
    assert s_info["end"] == "2022-03-15"
    assert s_info["years"] == 2
    assert s_info["months"] == 2
    assert s_info["days"] == 14
    assert s_info["total_months"] == 26
    assert s_info["total_days"] == 804
    assert "2 year(s), 2 month(s), 14 day(s)" in s_info["formula"]


def test_calculator_tool_all_whitelisted_operations() -> None:
    """Every whitelisted operation returns name, args, result, and formula."""
    res_elapsed = calculator_tool("elapsed", {"start": "2020-01-01", "end": "2022-03-15"})
    assert res_elapsed["name"] == "elapsed"
    assert res_elapsed["args"] == {"start": "2020-01-01", "end": "2022-03-15"}
    assert res_elapsed["result"]["years"] == 2
    assert res_elapsed["result"]["months"] == 2
    assert res_elapsed["result"]["days"] == 14
    assert res_elapsed["result"]["total_months"] == 26
    assert "elapsed(2020-01-01, 2022-03-15)" in res_elapsed["formula"]

    res_add = calculator_tool("add_period", {"start": "2024-01-31", "amount": 1, "unit": "month"})
    assert res_add["result"] == "2024-02-29"
    assert res_add["formula"] == "add_period(2024-01-31, 1, month) = 2024-02-29"

    res_sm = calculator_tool("seniority_months", {"start": "2025-01-01", "end": "2025-07-01"})
    assert res_sm["result"] == 6
    assert res_sm["formula"] == "seniority_months(2025-01-01, 2025-07-01) = 6 months"

    res_sen = calculator_tool("seniority", {"start": "2020-01-01", "end": "2021-01-01"})
    assert res_sen["result"]["years"] == 1
    assert res_sen["result"]["total_months"] == 12
    assert "1 year(s), 0 month(s), 0 day(s)" in res_sen["formula"]

    res_scale = calculator_tool("scale", {"value": 4, "factor": 3.5})
    assert res_scale["result"] == pytest.approx(14.0)
    assert res_scale["formula"] == "4 * 3.5 = 14.0"


def test_calculator_tool_toy_contract_six_months_scaled() -> None:
    """Six months of a toy contract scaled by a toy factor gives expected number."""
    # Toy values only (not legal constants): 6 months * toy factor 2.0 = 12.0
    duration_step = calculator_tool(
        "seniority_months", {"start": "2025-01-01", "end": "2025-07-01"}
    )
    assert duration_step["result"] == 6

    scaled_step = calculator_tool("scale", {"value": duration_step["result"], "factor": 2.0})
    assert scaled_step["result"] == pytest.approx(12.0)
    assert scaled_step["formula"] == "6 * 2.0 = 12.0"


def test_calculator_tool_rejects_unknown_operation() -> None:
    """Unknown operation names raise ValueError."""
    with pytest.raises(ValueError, match="Unknown calculator operation"):
        calculator_tool("eval", {"expr": "1+1"})
    with pytest.raises(ValueError, match="Unknown calculator operation"):
        calculator_tool("parse_date", {"date_str": "2025-01-01"})


def test_calculator_tool_rejects_wrong_argument_names_or_container() -> None:
    """Missing keys, extra keys, or non-mapping args raise ValueError."""
    with pytest.raises(ValueError, match="Invalid arguments"):
        calculator_tool("scale", {"value": 5})
    with pytest.raises(ValueError, match="Invalid arguments"):
        calculator_tool("scale", {"value": 5, "factor": 2, "extra": 1})
    with pytest.raises(ValueError, match="Invalid arguments"):
        calculator_tool("elapsed", {"from": "2025-01-01", "to": "2025-07-01"})
    with pytest.raises(ValueError, match="args must be a mapping"):
        calculator_tool("scale", [("value", 5), ("factor", 2)])  # type: ignore[arg-type]


def test_calculator_tool_rejects_wrong_types_and_booleans() -> None:
    """Wrong argument types and bool passed as number raise ValueError."""
    with pytest.raises(ValueError, match="value must be a number"):
        calculator_tool("scale", {"value": True, "factor": 2})
    with pytest.raises(ValueError, match="factor must be a number"):
        calculator_tool("scale", {"value": 6, "factor": False})
    with pytest.raises(ValueError, match="value must be a number"):
        calculator_tool("scale", {"value": "6", "factor": 2})
    with pytest.raises(ValueError, match="factor must be finite"):
        calculator_tool("scale", {"value": 6, "factor": float("nan")})
    with pytest.raises(ValueError, match="amount must be an integer"):
        calculator_tool("add_period", {"start": "2025-01-01", "amount": True, "unit": "day"})
    with pytest.raises(ValueError, match="start must be a string"):
        calculator_tool("elapsed", {"start": 20250101, "end": "2025-07-01"})
    with pytest.raises(ValueError, match="unit must be a string"):
        calculator_tool("add_period", {"start": "2025-01-01", "amount": 1, "unit": 12})
