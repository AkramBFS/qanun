"""Unit tests for F5.4 forward-chaining legal RuleEngine and rule loaders."""

import json
import sqlite3
from pathlib import Path

import pytest

from app.common.models import Conclusion, Condition, RuleCard, RuleTrace
from app.f5_reasoning.rule_engine import RuleEngine, load_rule_cards, missing_facts


def test_chain_order_independence() -> None:
    """Dependent rule listed first still fires in subsequent forward-chaining round."""
    # Rule 1 needs trial_eligible=True to derive notice_days=30
    r1 = RuleCard(
        id=1,
        article_version_id=10,
        name="rule_dependent",
        conditions=[Condition(field="trial_eligible", op="==", value=True)],
        conclusion=Conclusion(field="notice_days", value=30),
        validated=True,
    )
    # Rule 2 needs seniority_months >= 6 to derive trial_eligible=True
    r2 = RuleCard(
        id=2,
        article_version_id=10,
        name="rule_antecedent",
        conditions=[Condition(field="seniority_months", op=">=", value=6)],
        conclusion=Conclusion(field="trial_eligible", value=True),
        validated=True,
    )

    engine = RuleEngine()
    initial_facts = {"seniority_months": 12}
    trace = engine.forward_chain(initial_facts, [r1, r2])

    assert isinstance(trace, RuleTrace)
    assert trace.facts_after["trial_eligible"] is True
    assert trace.facts_after["notice_days"] == 30
    assert len(trace.fired) == 2
    # Verify input facts not mutated
    assert initial_facts == {"seniority_months": 12}


def test_no_fire_on_unmet_conditions() -> None:
    """Rules whose conditions do not hold do not fire."""
    r = RuleCard(
        id=1,
        article_version_id=1,
        name="high_seniority",
        conditions=[Condition(field="seniority_months", op=">=", value=24)],
        conclusion=Conclusion(field="bonus", value=True),
        validated=True,
    )
    engine = RuleEngine()
    trace = engine.forward_chain({"seniority_months": 10}, [r])
    assert "bonus" not in trace.facts_after
    assert len(trace.fired) == 0


def test_conflict_handling_preserves_existing_value() -> None:
    """When a rule derives a conflicting value, existing value is kept and conflict recorded."""
    r = RuleCard(
        id=1,
        article_version_id=1,
        name="rule_conflict",
        conditions=[Condition(field="role", op="==", value="executive")],
        conclusion=Conclusion(field="tier", value="high"),
        validated=True,
    )
    engine = RuleEngine()
    # Fact already defines tier as "standard"
    trace = engine.forward_chain({"role": "executive", "tier": "standard"}, [r])
    assert trace.facts_after["tier"] == "standard"
    assert len(trace.fired) == 1
    # Check that detail indicates conflict
    conflict_steps = [s for s in trace.steps if "Conflict" in s.detail]
    assert len(conflict_steps) == 1
    assert "preserved existing tier='standard'" in conflict_steps[0].detail


def test_termination_each_rule_fires_at_most_once() -> None:
    """Each rule fires at most once, preventing infinite forward-chaining loops."""
    # Rule that conclusion matches its own condition
    r = RuleCard(
        id=1,
        article_version_id=1,
        name="self_loop",
        conditions=[Condition(field="counter", op=">=", value=0)],
        conclusion=Conclusion(field="counter", value=1),
        validated=True,
    )
    engine = RuleEngine()
    trace = engine.forward_chain({"counter": 0}, [r])
    # The rule must have fired once, setting counter to 0 (conflict preserve) or 1
    assert len(trace.fired) == 1


def test_unknown_operator_raises() -> None:
    """Unsupported operator raises ValueError during condition evaluation."""
    r = RuleCard(
        id=1,
        article_version_id=1,
        name="bad_op",
        conditions=[Condition(field="x", op="==", value=1)],
        conclusion=Conclusion(field="y", value=2),
        validated=True,
    )
    # Monkeypatch op to an invalid one to test guard
    r.conditions[0].op = "invalid_op"  # type: ignore[assignment]
    engine = RuleEngine()
    with pytest.raises(ValueError, match="Unknown condition operator"):
        engine.forward_chain({"x": 1}, [r])


def test_only_validated_cards_fire() -> None:
    """Unvalidated rules (validated=False) never fire."""
    r1 = RuleCard(
        id=1,
        article_version_id=1,
        name="valid_rule",
        conditions=[Condition(field="x", op="==", value=1)],
        conclusion=Conclusion(field="y", value=10),
        validated=True,
    )
    r2 = RuleCard(
        id=2,
        article_version_id=1,
        name="unvalidated_rule",
        conditions=[Condition(field="x", op="==", value=1)],
        conclusion=Conclusion(field="z", value=20),
        validated=False,
    )
    engine = RuleEngine()
    trace = engine.forward_chain({"x": 1}, [r1, r2])
    assert "y" in trace.facts_after
    assert "z" not in trace.facts_after
    assert len(trace.fired) == 1


def test_missing_facts_helper() -> None:
    """missing_facts identifies required input fields that cannot be derived."""
    r1 = RuleCard(
        id=1,
        article_version_id=1,
        name="r1",
        conditions=[
            Condition(field="contract_type", op="==", value="CDI"),
            Condition(field="seniority_months", op=">=", value=6),
        ],
        conclusion=Conclusion(field="trial_ended", value=True),
        validated=True,
    )
    r2 = RuleCard(
        id=2,
        article_version_id=1,
        name="r2",
        conditions=[Condition(field="hire_date", op="!=", value="")],
        conclusion=Conclusion(field="seniority_months", value=12),
        validated=True,
    )
    # Facts has nothing
    # contract_type is missing and cannot be derived
    # hire_date is missing and cannot be derived
    # seniority_months can be derived by r2!
    needed = missing_facts({}, [r1, r2])
    assert needed == ["contract_type", "hire_date"]


def test_load_rule_cards_from_sqlite(tmp_path: Path) -> None:
    """load_rule_cards loads validated RuleCards from SQLite database."""
    db_file = tmp_path / "test_rules.sqlite"
    conn = sqlite3.connect(str(db_file))
    conn.execute(
        """
        CREATE TABLE rule_card (
            id INTEGER PRIMARY KEY,
            article_version_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            conditions_json TEXT NOT NULL,
            conclusion_json TEXT NOT NULL,
            validated INTEGER NOT NULL DEFAULT 0,
            notes TEXT
        );
        """
    )
    cond1 = json.dumps([{"field": "level", "op": "==", "value": "A"}])
    concl1 = json.dumps({"field": "score", "value": 100})
    conn.execute(
        "INSERT INTO rule_card VALUES (1, 101, 'rule_a', ?, ?, 1, 'notes a')",
        (cond1, concl1),
    )
    conn.execute(
        "INSERT INTO rule_card VALUES (2, 101, 'rule_b_unvalidated', ?, ?, 0, 'draft')",
        (cond1, concl1),
    )
    conn.commit()
    conn.close()

    # Default: validated_only=True
    cards = load_rule_cards(db_file, [101])
    assert len(cards) == 1
    assert cards[0].id == 1
    assert cards[0].name == "rule_a"
    assert cards[0].validated is True

    # validated_only=False
    all_cards = load_rule_cards(db_file, [101], validated_only=False)
    assert len(all_cards) == 2

    # Nonexistent db or version
    assert load_rule_cards(tmp_path / "absent.sqlite", [101]) == []
    assert load_rule_cards(db_file, [999]) == []
