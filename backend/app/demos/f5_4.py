"""Offline console demo for Feature F5.4: Symbolic rule engine and calculator tool."""

import sys

from app.common.models import Conclusion, Condition, RuleCard
from app.f5_reasoning.calculator import calculator_tool
from app.f5_reasoning.rule_engine import RuleEngine
from app.f5_reasoning.rule_loader import apply_rule_computations, enrich_facts_with_dates


def main(argv: list[str] | None = None) -> int:
    """Run deterministic calculator_tool and forward-chaining rule derivations on FAKE cards.

    Inputs: optional argv list (unused). Outputs: exit code 0.
    Example: main()
    """
    _ = argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    fake_card = RuleCard(
        id=1,
        article_version_id=1,
        name="fake_leave_rate",
        conditions=[Condition(field="months_worked", op=">=", value=1)],
        conclusion=Conclusion(
            field="leave_days_per_month", value=2.0, unit="days", note="annual_cap_days=20"
        ),
        validated=True,
    )
    facts, pre_steps = enrich_facts_with_dates(
        {"start_date": "2024-01-01", "end_date": "2024-07-01"}
    )
    trace = apply_rule_computations(
        RuleEngine().forward_chain(facts, [fake_card]), pre_steps=pre_steps
    )
    scaled = calculator_tool("scale", {"value": 500, "factor": 0.5})
    print(f"F5.4 enriched facts={trace.facts_after}")
    print(f"F5.4 derivation steps={len(trace.steps)} | tool formula={scaled['formula']}")
    print("F5.4 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
