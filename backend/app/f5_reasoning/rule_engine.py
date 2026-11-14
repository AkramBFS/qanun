"""Deterministic forward-chaining legal rule engine contract (Feature F5.4)."""

from collections.abc import Mapping, Sequence
from pathlib import Path

from app.common.models import RuleCard, RuleTrace, Scalar


# @feature F5.4  RuleEngine - deterministic forward-chaining engine over RuleCards
# @tests   backend/tests/f5_reasoning/test_contracts.py
# @demo    make demo F=F5.4
class RuleEngine:
    """Stub deterministic rule engine applying validated legal RuleCards.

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

        Owner: Moundji. Feature F5.4. Loop { fire every rule whose conditions all hold on
        the current facts and whose conclusion adds or changes nothing already true; add
        conclusions to the facts } until nothing new fires; only validated rules;
        deterministic order by rule id; one step per fired rule.
        Example: engine.forward_chain({"days": 30}, rules)
        """
        raise NotImplementedError("RuleEngine.forward_chain: not implemented yet (Moundji, F5.4)")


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
    raise NotImplementedError("load_rule_cards: not implemented yet (Moundji, F5.4)")
