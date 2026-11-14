"""LLM-backed answer generation contract (Feature F5.2)."""

from collections.abc import Sequence

from app.common.llm_gateway import LLMGateway
from app.common.models import Analysis, ArticleVersionView, GeneratedAnswer, RuleTrace


# @feature F5.2  AnswerGenerator - drafts grounded claim-based answers via LLMGateway
# @tests   backend/tests/f5_reasoning/test_contracts.py
# @demo    make demo F=F5.2
class AnswerGenerator:
    """Stub generator drafting grounded answers with explicit claim citations.

    Owner: Anas. Feature F5.2.
    Inputs: gateway implementing LLMGateway.
    Outputs: AnswerGenerator instance.
    Example: AnswerGenerator(gateway)
    """

    def __init__(self, gateway: LLMGateway) -> None:
        """Store LLM gateway without making model requests."""
        self.gateway = gateway

    # @feature F5.2  AnswerGenerator.generate - produces GeneratedAnswer from articles and rules
    # @tests   backend/tests/f5_reasoning/test_contracts.py
    # @demo    make demo F=F5.2
    def generate(
        self,
        question: str,
        analysis: Analysis,
        articles: Sequence[ArticleVersionView],
        *,
        trace: RuleTrace | None = None,
        failures: Sequence[str] = (),
    ) -> GeneratedAnswer:
        """Generate a claim-structured answer grounded strictly in articles and trace.

        Owner: Anas. Feature F5.2. Uses prompts/answer_generation.v1.txt; cites by ref
        (Claim.ref) and quotes verbatim; failures hold verifier messages from prior retry.
        Example: generator.generate("?", analysis, articles)
        """
        raise NotImplementedError("AnswerGenerator.generate: not implemented yet (Anas, F5.2)")
