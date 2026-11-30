"""Answer composition and structured refusal/clarification builders (Features F5.5-F5.6)."""

from collections.abc import Sequence

from app.common.models import (
    Analysis,
    Answer,
    ArticleVersionView,
    CitedArticle,
    Claim,
    ConfidenceSignals,
    GeneratedAnswer,
    Language,
    RetrievedArticle,
    RuleTrace,
    StageTrace,
    VerificationReport,
    VerifiedClaim,
)
from app.f5_reasoning.confidence import ConfidenceScorer
from app.f5_reasoning.fixed_messages import (
    ENGLISH_FALLBACK_NOTE,
    active_fixed_messages,
)

_REFUSAL_KEY_MAP: dict[str, str] = {
    "no_result": "refusal_no_result",
    "threshold": "refusal_threshold",
    "out_of_scope": "refusal_out_of_scope",
    "unverified": "unverified",
}

_STANDARD_REASON_KEYS = frozenset(
    {"no_result", "threshold", "out_of_scope", "retrieval_only", "unverified", "not_implemented"}
)


def _append_fallback_note(
    notes: list[str], language: Language, english_fallback: bool
) -> list[str]:
    """Append explicit English-fallback note when fixed notices could not be localized."""
    if not english_fallback:
        return notes
    note = ENGLISH_FALLBACK_NOTE.format(language=language)
    return [*notes, note] if note not in notes else notes


def _cited(
    views: Sequence[ArticleVersionView],
    language: Language | None = None,
) -> list[CitedArticle]:
    """Convert ArticleVersionView records into CitedArticle citation entries."""
    items: list[CitedArticle] = []
    for view in views:
        lang = language if language is not None else view.language
        bundle, _ = active_fixed_messages(lang)
        note = (
            bundle.snapshot_note.format(date=view.snapshot_not_before)
            if view.valid_from is None and view.snapshot_not_before is not None
            else None
        )
        items.append(
            CitedArticle(
                ref=view.ref,
                version_id=view.version_id,
                language=view.language,
                text=view.content,
                valid_from=view.valid_from,
                valid_to=view.valid_to,
                superseded=False,
                snapshot_note=note,
                pdf_page=view.page_start,
                source_document_id=view.source_document_id,
                parallel_ref=view.parallel_ref,
            )
        )
    return items


def _limitations(
    language: Language,
    cited: Sequence[CitedArticle],
    views: Sequence[ArticleVersionView] = (),
) -> list[str]:
    """Build disclaimer, snapshot notes, circulaire interpretation note, and fallback note."""
    bundle, fb = active_fixed_messages(language)
    notes = [bundle.disclaimer]
    seen: set[str] = set()
    for item in cited:
        if item.snapshot_note and item.snapshot_note not in seen:
            seen.add(item.snapshot_note)
            notes.append(item.snapshot_note)
    if any(v.is_interpretation or v.norm_rank == 5 for v in views):
        interp = bundle.interpretation_note
        if interp not in notes:
            notes.append(interp)
    return _append_fallback_note(notes, language, fb)


def _build_verified_claims(
    claims: Sequence[Claim],
    verification: VerificationReport,
    by_ref: dict[str, ArticleVersionView],
) -> list[VerifiedClaim]:
    """Map generated claims to VerifiedClaim records with per-claim failed checks."""
    failed_by_idx: dict[int, list[str]] = {}
    for check in verification.checks:
        if not check.passed and check.claim_index is not None:
            failed_by_idx.setdefault(check.claim_index, []).append(check.name)
    result: list[VerifiedClaim] = []
    for idx, claim in enumerate(claims):
        failed = failed_by_idx.get(idx, [])
        view = by_ref.get(claim.ref)
        result.append(
            VerifiedClaim(
                sentence=claim.sentence,
                ref=claim.ref,
                quote=claim.quote,
                version_id=view.version_id if view is not None else None,
                verified=not failed,
                failed_checks=failed,
            )
        )
    return result


def _default_clarification(language: Language, missing_facts: Sequence[str]) -> str:
    """Return a localized clarification question from missing facts."""
    bundle, _ = active_fixed_messages(language)
    if missing_facts:
        sep = "، " if language.split("-", 1)[0].lower() == "ar" else ", "
        return bundle.clarification_with_facts.format(facts=sep.join(missing_facts))
    return bundle.clarification_default


# @feature F5.5-F5.6  AnswerComposer - assembles final Answer models for all outcomes
# @tests   backend/tests/f5_reasoning/test_confidence_composer.py
# @demo    make demo F=F5.5
class AnswerComposer:
    """Composer building final Answer responses for answered, refused, and degraded paths.

    Owner: Lead. Feature F5.5.
    Inputs: none.
    Outputs: AnswerComposer instance.
    Example: AnswerComposer()
    """

    # @feature F5.5  AnswerComposer.compose - assembles verified answer with citations and traces
    # @tests   backend/tests/f5_reasoning/test_confidence_composer.py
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
        lang = analysis.reply_language or analysis.question_language
        if generated.cannot_answer:
            reason = generated.cannot_answer_reason or "no_result"
            return self._refuse_compose(question, reason, lang, retrieved, verification, stages)
        if not verification.passed:
            return self._refuse_compose(
                question, "unverified", lang, retrieved, verification, stages
            )
        return self._compose_verified(
            question, lang, generated, verification, context, retrieved, trace, signals, stages
        )

    def _refuse_compose(
        self,
        question: str,
        reason: str,
        language: Language,
        retrieved: Sequence[RetrievedArticle],
        verification: VerificationReport,
        stages: Sequence[StageTrace],
    ) -> Answer:
        """Build refusal Answer from compose while keeping retrieved hits and report."""
        refusal = self.refuse(
            question=question,
            reason=reason,
            language=language,
            closest=list(retrieved)[:3],
            stages=stages,
        )
        return refusal.model_copy(
            update={"retrieved": list(retrieved), "verification": verification}
        )

    def _compose_verified(
        self,
        question: str,
        language: Language,
        generated: GeneratedAnswer,
        verification: VerificationReport,
        context: Sequence[ArticleVersionView],
        retrieved: Sequence[RetrievedArticle],
        trace: RuleTrace | None,
        signals: ConfidenceSignals,
        stages: Sequence[StageTrace],
    ) -> Answer:
        """Build a verified Answer after verification and cannot_answer checks pass."""
        decision = ConfidenceScorer().score(signals)
        by_ref = {view.ref: view for view in context}
        claims = _build_verified_claims(generated.claims, verification, by_ref)
        used_refs = {claim.ref for claim in generated.claims}
        cited_views = [v for v in context if v.ref in used_refs]
        cited = _cited(cited_views, language=language)
        return Answer(
            question=question,
            language=language,
            status="answered",
            confidence=decision.level,
            short_answer=generated.short_answer,
            explanation=generated.explanation,
            claims=claims,
            cited_articles=cited,
            confidence_reasons=decision.reasons,
            limitations=_limitations(language, cited, cited_views),
            derivation=list(trace.steps) if trace is not None else [],
            retrieved=list(retrieved),
            verification=verification,
            stages=list(stages),
        )

    # @feature F5.6  AnswerComposer.refuse - builds structured refusal answer with closest hits
    # @tests   backend/tests/f5_reasoning/test_confidence_composer.py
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
        bundle, fb = active_fixed_messages(language)
        msg_key = _REFUSAL_KEY_MAP.get(reason)
        explanation = getattr(bundle, msg_key) if msg_key is not None else reason
        return Answer(
            question=question,
            language=language,
            status="refused",
            confidence="insufficient",
            as_of_date=None,
            short_answer="",
            explanation=explanation,
            refusal_reason=reason,
            closest_articles=list(closest),
            limitations=_append_fallback_note([bundle.disclaimer], language, fb),
            stages=list(stages),
            llm_calls=0,
        )

    # @feature F5.5  AnswerComposer.clarification - requests missing facts from user
    # @tests   backend/tests/f5_reasoning/test_confidence_composer.py
    # @demo    make demo F=F5.5
    def clarification(
        self,
        *,
        question: str,
        analysis: Analysis,
        stages: Sequence[StageTrace],
    ) -> Answer:
        """Assemble a needs_clarification Answer asking for missing calculation facts.

        Owner: Lead. Feature F5.5. Preserves reply language and analysis question.
        Example: composer.clarification(question="...", analysis=analysis, stages=[])
        """
        lang = analysis.reply_language or analysis.question_language
        bundle, fb = active_fixed_messages(lang)
        q_text = (analysis.clarification_question or "").strip() or _default_clarification(
            lang, analysis.missing_facts
        )
        return Answer(
            question=question,
            language=lang,
            status="needs_clarification",
            confidence="insufficient",
            as_of_date=None,
            short_answer="",
            explanation=q_text,
            clarification_question=q_text,
            limitations=_append_fallback_note([bundle.disclaimer], lang, fb),
            stages=list(stages),
            llm_calls=0,
        )

    # @feature F5.6  AnswerComposer.retrieval_only - returns degraded retrieval-only response
    # @tests   backend/tests/f5_reasoning/test_confidence_composer.py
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
        bundle, fb = active_fixed_messages(language)
        base = bundle.retrieval_only
        if reason and reason not in _STANDARD_REASON_KEYS:
            explanation = f"{base} {reason}"
        else:
            explanation = base
        return Answer(
            question=question,
            language=language,
            status="retrieval_only",
            confidence="insufficient",
            as_of_date=None,
            short_answer="",
            explanation=explanation,
            refusal_reason=reason or None,
            closest_articles=list(retrieved),
            cited_articles=[],
            retrieved=list(retrieved),
            limitations=_append_fallback_note([bundle.disclaimer], language, fb),
            stages=list(stages),
            llm_calls=0,
        )
