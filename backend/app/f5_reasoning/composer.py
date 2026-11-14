"""Answer composition and structured refusal/clarification contracts (Features F5.5-F5.6)."""

from collections.abc import Sequence

from app.common.models import (
    Analysis,
    Answer,
    ArticleVersionView,
    ConfidenceSignals,
    GeneratedAnswer,
    Language,
    RetrievedArticle,
    RuleTrace,
    StageTrace,
    VerificationReport,
)


# @feature F5.5-F5.6  AnswerComposer - assembles final Answer models for all outcomes
# @tests   backend/tests/f5_reasoning/test_contracts.py
# @demo    make demo F=F5.5
class AnswerComposer:
    """Stub composer building final Answer responses for answered, refused, and degraded paths.

    Owner: Lead. Feature F5.5.
    Inputs: none.
    Outputs: AnswerComposer instance.
    Example: AnswerComposer()
    """

    # @feature F5.5  AnswerComposer.compose - assembles verified answer with citations and traces
    # @tests   backend/tests/f5_reasoning/test_contracts.py
    # @demo    make demo F=F5.5
    def compose(
        self,
        *,
        question: str,
        analysis: Analysis,
        generated: GeneratedAnswer,
        verification: VerificationReport,
        context: Sequence[ArticleVersionView],
        retrieved: Sequence[RetrievedArticle],
        trace: RuleTrace | None,
        signals: ConfidenceSignals,
        stages: Sequence[StageTrace],
    ) -> Answer:
        """Assemble a complete Answer with verified claims, cited articles and limitations.

        Owner: Lead. Feature F5.5. Ensures confidence, citations and trace align.
        Example: composer.compose(question=..., ...)
        """
        raise NotImplementedError("AnswerComposer.compose: not implemented yet (Lead, F5.5)")

    # @feature F5.6  AnswerComposer.refuse - builds structured refusal answer with closest hits
    # @tests   backend/tests/f5_reasoning/test_contracts.py
    # @demo    make demo F=F5.6
    def refuse(
        self,
        *,
        question: str,
        reason: str,
        language: Language,
        closest: Sequence[RetrievedArticle],
        stages: Sequence[StageTrace],
    ) -> Answer:
        """Assemble an honest refusal Answer without fabricated claims.

        Owner: Lead. Feature F5.6. Preserves question language and closest retrieved articles.
        Example: composer.refuse(question="...", reason="out_of_scope", ...)
        """
        raise NotImplementedError("AnswerComposer.refuse: not implemented yet (Lead, F5.6)")

    # @feature F5.5  AnswerComposer.clarification - requests missing facts from user
    # @tests   backend/tests/f5_reasoning/test_contracts.py
    # @demo    make demo F=F5.5
    def clarification(
        self,
        *,
        question: str,
        analysis: Analysis,
        stages: Sequence[StageTrace],
    ) -> Answer:
        """Assemble a needs_clarification Answer asking for missing calculation facts.

        Owner: Lead. Feature F5.5. Preserves question language and analysis question.
        Example: composer.clarification(question="...", analysis=analysis, stages=[])
        """
        raise NotImplementedError("AnswerComposer.clarification: not implemented yet (Lead, F5.5)")

    # @feature F5.6  AnswerComposer.retrieval_only - returns degraded retrieval-only response
    # @tests   backend/tests/f5_reasoning/test_contracts.py
    # @demo    make demo F=F5.6
    def retrieval_only(
        self,
        *,
        question: str,
        language: Language,
        retrieved: Sequence[RetrievedArticle],
        reason: str,
        stages: Sequence[StageTrace],
    ) -> Answer:
        """Assemble a degraded retrieval_only Answer when model quota/budget is exhausted.

        Owner: Lead. Feature F5.6. Never guesses unverified legal conclusions.
        Example: composer.retrieval_only(question="...", language="fr", ...)
        """
        raise NotImplementedError("AnswerComposer.retrieval_only: not implemented yet (Lead, F5.6)")
