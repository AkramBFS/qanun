"""Deterministic rule-based confidence scoring contract (Feature F5.5)."""

from app.common.models import ConfidenceDecision, ConfidenceSignals


# @feature F5.5  ConfidenceScorer - maps retrieval and verifier signals to ConfidenceDecision
# @tests   backend/tests/f5_reasoning/test_contracts.py
# @demo    make demo F=F5.5
class ConfidenceScorer:
    """Stub deterministic confidence classifier driven strictly by system signals.

    Owner: Lead. Feature F5.5.
    Inputs: none.
    Outputs: ConfidenceScorer instance.
    Example: ConfidenceScorer()
    """

    # @feature F5.5  ConfidenceScorer.score - evaluates deterministic confidence rules
    # @tests   backend/tests/f5_reasoning/test_contracts.py
    # @demo    make demo F=F5.5
    def score(self, signals: ConfidenceSignals) -> ConfidenceDecision:
        """Compute confidence level and human-readable reasons from ConfidenceSignals.

        Owner: Lead. Feature F5.5. Uses a fixed deterministic rule table, never an LLM
        self-assessment of confidence.
        Inputs: ConfidenceSignals. Outputs: ConfidenceDecision.
        Example: scorer.score(signals)
        """
        raise NotImplementedError("ConfidenceScorer.score: not implemented yet (Lead, F5.5)")
