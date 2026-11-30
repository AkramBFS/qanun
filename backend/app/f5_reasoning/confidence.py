"""Deterministic rule-based confidence scoring (Feature F5.5)."""

from app.common.models import Confidence, ConfidenceDecision, ConfidenceSignals

_LEVEL_RANK: dict[Confidence, int] = {
    "insufficient": 0,
    "low": 1,
    "medium": 2,
    "high": 3,
}
_SCORE_MARGIN_MIN = 0.15


def _collect_rules(signals: ConfidenceSignals) -> list[tuple[Confidence, str]]:
    """Evaluate ordered confidence rules and return all triggered (level, reason) pairs."""
    hits: list[tuple[Confidence, str]] = []
    if signals.verifier_passed is False:
        hits.append(("insufficient", "verification failed"))
    if signals.n_sources == 0:
        hits.append(("insufficient", "no cited article"))
    if signals.outside_snapshot:
        hits.append(("low", "date outside the reliable snapshot"))
    if signals.interpretation_only:
        hits.append(("low", "only an interpretation (circulaire) supports the answer"))
    if signals.retried:
        hits.append(("medium", "first generation failed verification"))
    if signals.score_margin is not None and signals.score_margin < _SCORE_MARGIN_MIN:
        hits.append(("medium", "top results are close"))
    return hits


# @feature F5.5  ConfidenceScorer - maps retrieval and verifier signals to ConfidenceDecision
# @tests   backend/tests/f5_reasoning/test_confidence_composer.py
# @demo    make demo F=F5.5
class ConfidenceScorer:
    """Deterministic confidence classifier driven strictly by system signals.

    Owner: Lead. Feature F5.5.
    Inputs: none.
    Outputs: ConfidenceScorer instance.
    Example: ConfidenceScorer()
    """

    # @feature F5.5  ConfidenceScorer.score - evaluates deterministic confidence rules
    # @tests   backend/tests/f5_reasoning/test_confidence_composer.py
    # @demo    make demo F=F5.5
    def score(self, signals: ConfidenceSignals) -> ConfidenceDecision:
        """Compute confidence level and human-readable reasons from ConfidenceSignals.

        Owner: Lead. Feature F5.5. Uses a fixed deterministic rule table, never an LLM
        self-assessment of confidence.
        Inputs: ConfidenceSignals. Outputs: ConfidenceDecision.
        Example: scorer.score(signals)
        """
        hits = _collect_rules(signals)
        if not hits:
            reasons = [
                "verified, single clear source"
                if signals.n_sources == 1
                else "verified, several sources"
            ]
            if signals.calculation_used:
                reasons.append("deterministic calculation applied")
            return ConfidenceDecision(level="high", reasons=reasons)
        level = min((lvl for lvl, _ in hits), key=_LEVEL_RANK.__getitem__)
        reasons = [reason for _, reason in hits]
        return ConfidenceDecision(level=level, reasons=reasons)
