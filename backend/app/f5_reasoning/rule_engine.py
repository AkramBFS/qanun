"""Deterministic forward-chaining legal rule engine contract (Feature F5.4)."""

import json
import sqlite3
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from app.common.models import (
    Condition,
    DerivationStep,
    FiredRule,
    RuleCard,
    RuleTrace,
    Scalar,
)


def _eval_condition(cond: Condition, facts: Mapping[str, Scalar]) -> bool:
    """Evaluate a single Condition against the current facts mapping.

    Returns False if the field is missing or types are incomparable.
    Raises ValueError for unknown operators.
    """
    if cond.field not in facts:
        return False

    val = facts[cond.field]
    target = cond.value

    op = cond.op
    if op == "==":
        return bool(val == target)
    elif op == "!=":
        return bool(val != target)
    elif op == "in":
        if isinstance(target, (list, tuple, set)):
            return val in target
        elif isinstance(target, str) and isinstance(val, str):
            return val in target
        return False
    elif op in (">", ">=", "<", "<="):
        # Type safety: catch incomparable types gracefully
        try:
            if op == ">":
                return bool(val > target)  # type: ignore[operator]
            elif op == ">=":
                return bool(val >= target)  # type: ignore[operator]
            elif op == "<":
                return bool(val < target)  # type: ignore[operator]
            elif op == "<=":
                return bool(val <= target)  # type: ignore[operator]
        except TypeError:
            return False
    raise ValueError(f"Unknown condition operator {op!r}")


# @feature F5.4  missing_facts - identifies unresolved input fields needed by rules
# @tests   backend/tests/f5_reasoning/test_contracts.py
# @demo    make demo F=F5.4
def missing_facts(facts: Mapping[str, Scalar], rules: Sequence[RuleCard]) -> list[str]:
    """Find input fields required by validated rules that are missing and cannot be derived.

    Inputs: current facts mapping and sequence of candidate RuleCard models.
    Outputs: sorted list of missing input field names.
    Example: missing_facts({"days": 30}, rules) -> ["contract_type"]
    """
    derivable = {r.conclusion.field for r in rules if r.validated}
    needed_fields: set[str] = set()
    for rule in rules:
        if not rule.validated:
            continue
        for cond in rule.conditions:
            if cond.field not in facts and cond.field not in derivable:
                needed_fields.add(cond.field)
    return sorted(needed_fields)


# @feature F5.4  RuleEngine - deterministic forward-chaining engine over RuleCards
# @tests   backend/tests/f5_reasoning/test_contracts.py
# @demo    make demo F=F5.4
class RuleEngine:
    """Deterministic forward-chaining rule engine over validated legal RuleCards.

    Owner: Moundji. Feature F5.4.
    Inputs: none.
    Outputs: RuleEngine instance.
    Example: RuleEngine()
    """

    # @feature F5.4  RuleEngine.forward_chain - fires validated rules until fixpoint
    # @tests   backend/tests/f5_reasoning/test_contracts.py
    # @demo    make demo F=F5.4
    def forward_chain(self, facts: Mapping[str, Scalar], rules: Sequence[RuleCard]) -> RuleTrace:
        """Apply validated rules forward until no new conclusions can be derived.

        Owner: Moundji. Feature F5.4.
        Guarantees:
        - Input facts mapping is never mutated.
        - Only validated rules fire (validated=True).
        - Each rule fires at most once per execution, guaranteeing termination.
        - Conflicting conclusions for the same field preserve the existing value.
        - Execution order is deterministic by rule id.
        Example: engine.forward_chain({"days": 30}, rules)
        """
        current_facts: dict[str, Scalar] = dict(facts)
        facts_before: dict[str, Scalar] = dict(facts)

        # Only validated rules participate
        candidate_rules = [r for r in rules if r.validated]
        candidate_rules.sort(key=lambda r: r.id if r.id is not None else 0)

        fired_rule_ids: set[int] = set()
        fired_list: list[FiredRule] = []
        steps: list[DerivationStep] = []

        # Add initial facts to steps trace
        for k, v in sorted(facts_before.items()):
            steps.append(
                DerivationStep(
                    kind="fact",
                    label=f"Fact: {k}",
                    output=f"{k}={v}",
                )
            )

        while True:
            fired_any_this_round = False
            for rule in candidate_rules:
                rule_key = id(rule) if rule.id is None else rule.id
                if rule_key in fired_rule_ids:
                    continue

                conditions_met = all(_eval_condition(c, current_facts) for c in rule.conditions)
                if not conditions_met:
                    continue

                # Rule fires
                fired_rule_ids.add(rule_key)
                fired_any_this_round = True

                matched = {
                    c.field: current_facts[c.field]
                    for c in rule.conditions
                    if c.field in current_facts
                }
                fired_list.append(FiredRule(rule=rule, matched_facts=matched))

                c_field = rule.conclusion.field
                c_val = rule.conclusion.value

                if c_field in current_facts:
                    existing_val = current_facts[c_field]
                    if existing_val == c_val:
                        steps.append(
                            DerivationStep(
                                kind="rule",
                                label=rule.name,
                                rule_id=rule.id,
                                inputs={k: str(v) for k, v in matched.items()},
                                output=f"{c_field}={c_val}",
                                detail=f"Confirmed existing fact: {c_field}={c_val}",
                            )
                        )
                    else:
                        # Conflict: keep existing value, record rejection
                        steps.append(
                            DerivationStep(
                                kind="rule",
                                label=rule.name,
                                rule_id=rule.id,
                                inputs={k: str(v) for k, v in matched.items()},
                                output=f"{c_field}={existing_val}",
                                detail=(
                                    f"Conflict: preserved existing {c_field}={existing_val!r}, "
                                    f"rejected {c_val!r} from rule '{rule.name}'"
                                ),
                            )
                        )
                else:
                    current_facts[c_field] = c_val
                    steps.append(
                        DerivationStep(
                            kind="rule",
                            label=rule.name,
                            rule_id=rule.id,
                            inputs={k: str(v) for k, v in matched.items()},
                            output=f"{c_field}={c_val}",
                            detail=f"Derived new fact: {c_field}={c_val}",
                        )
                    )

            if not fired_any_this_round:
                break

        unresolved = missing_facts(current_facts, candidate_rules)

        return RuleTrace(
            facts_before=facts_before,
            facts_after=current_facts,
            fired=fired_list,
            steps=steps,
            missing_facts=unresolved,
        )


# @feature F5.4  load_rule_cards - loads RuleCards associated with article versions
# @tests   backend/tests/f5_reasoning/test_contracts.py
# @demo    make demo F=F5.4
def load_rule_cards(
    db_path: Path,
    article_version_ids: Sequence[int],
    *,
    validated_only: bool = True,
) -> list[RuleCard]:
    """Load RuleCard records linked to article_version_ids from SQLite.

    Owner: Moundji. Feature F5.4. Filters validated=True by default.
    Inputs: db_path, sequence of version ids, validated_only toggle.
    Outputs: deterministic list of RuleCard models ordered by rule id.
    Example: load_rule_cards(Path("corp.sqlite"), [1, 2], validated_only=True)
    """
    if not db_path.is_file() or not article_version_ids:
        return []

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        # Check table existence
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='rule_card'")
        if not cursor.fetchone():
            return []

        placeholders = ",".join("?" for _ in article_version_ids)
        query = (
            f"SELECT id, article_version_id, name, conditions_json, conclusion_json, "
            f"validated, notes FROM rule_card WHERE article_version_id IN ({placeholders})"
        )
        params: list[Any] = list(article_version_ids)
        if validated_only:
            query += " AND validated = 1"
        query += " ORDER BY id ASC"

        rows = cursor.execute(query, params).fetchall()
        cards: list[RuleCard] = []
        for row in rows:
            conds_raw = json.loads(row["conditions_json"])
            concl_raw = json.loads(row["conclusion_json"])
            cards.append(
                RuleCard(
                    id=int(row["id"]),
                    article_version_id=int(row["article_version_id"]),
                    name=str(row["name"]),
                    conditions=conds_raw,
                    conclusion=concl_raw,
                    validated=bool(row["validated"]),
                    notes=row["notes"],
                )
            )
        return cards
    finally:
        conn.close()
