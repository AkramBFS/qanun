"""LLM-backed query analysis contract (Feature F5.1)."""

from app.common.llm_gateway import LLMGateway
from app.common.models import Analysis


# @feature F5.1  QueryAnalyzer - extracts scope, language, dates and facts from questions
# @tests   backend/tests/f5_reasoning/test_contracts.py
# @demo    make demo F=F5.1
class QueryAnalyzer:
    """Stub query analyzer translating a user question into an Analysis contract.

    Owner: Anas. Feature F5.1.
    Inputs: gateway implementing LLMGateway.
    Outputs: QueryAnalyzer instance.
    Example: QueryAnalyzer(gateway)
    """

    def __init__(self, gateway: LLMGateway) -> None:
        """Store LLM gateway without calling the model."""
        self.gateway = gateway

    # @feature F5.1  QueryAnalyzer.analyze - runs query_analysis.v1 prompt with language authority
    # @tests   backend/tests/f5_reasoning/test_contracts.py
    # @demo    make demo F=F5.1
    def analyze(self, question: str, *, today: str) -> Analysis:
        """Analyse question using prompts/query_analysis.v1.txt and return Analysis.

        Owner: Anas. Feature F5.1. Uses task name 'query_analysis', one JSON call through
        gateway; language from detect_language is authoritative over the model's guess;
        relative dates ('last year') resolved with today.
        Example: analyzer.analyze("Quelle duree ?", today="2026-01-15")
        """
        raise NotImplementedError("QueryAnalyzer.analyze: not implemented yet (Anas, F5.1)")
