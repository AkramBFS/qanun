"""Tests for ConfidenceScorer and AnswerComposer using synthetic FAKE data."""

import pytest

from app.common.models import (
    Analysis,
    ArticleVersionView,
    CheckResult,
    Claim,
    ConfidenceSignals,
    DerivationStep,
    GeneratedAnswer,
    Language,
    RetrievedArticle,
    RuleTrace,
    StageTrace,
    VerificationReport,
)
from app.f5_reasoning.composer import AnswerComposer
from app.f5_reasoning.confidence import ConfidenceScorer


def _sig(**overrides: object) -> ConfidenceSignals:
    """Build baseline valid ConfidenceSignals with optional field overrides."""
    base: dict[str, object] = {
        "score_margin": 0.4,
        "verifier_passed": True,
        "retried": False,
        "n_sources": 2,
        "interpretation_only": False,
        "calculation_used": False,
        "outside_snapshot": False,
    }
    base.update(overrides)
    return ConfidenceSignals(**base)  # type: ignore[arg-type]


def _view(
    version_id: int = 1,
    ref: str = "fake-law#1",
    *,
    language: Language = "fr",
    valid_from: str | None = "2020-01-01",
    snapshot_not_before: str | None = None,
    content: str = "Fake clause wording alpha.",
) -> ArticleVersionView:
    """Build synthetic ArticleVersionView without a database."""
    ref_key, number = ref.split("#", 1)
    return ArticleVersionView(
        version_id=version_id,
        article_id=version_id,
        ref=ref,
        ref_key=ref_key,
        number=number,
        language=language,
        content=content,
        paragraphs=[content],
        heading_path=["Fake Title"],
        valid_from=valid_from,
        valid_to=None,
        version_kind="consolidated_snapshot" if valid_from is None else "original",
        page_start=3,
        page_end=3,
        is_abrogated_marker=False,
        norm_rank=2,
        is_interpretation=False,
        text_kind="loi",
        is_consolidated=snapshot_not_before is not None,
        snapshot_not_before=snapshot_not_before,
        source_document_id=10,
    )


def _hit(version_id: int = 1, ref: str = "fake-law#1", rank: int = 1) -> RetrievedArticle:
    """Build synthetic RetrievedArticle."""
    return RetrievedArticle(
        version_id=version_id,
        ref=ref,
        language="fr",
        rank=rank,
        score=1.0 / rank,
        found_by=["bm25"],
    )


@pytest.mark.parametrize(
    ("overrides", "expected_level", "expected_reasons"),
    [
        ({"verifier_passed": False}, "insufficient", ["verification failed"]),
        ({"n_sources": 0}, "insufficient", ["no cited article"]),
        ({"outside_snapshot": True}, "low", ["date outside the reliable snapshot"]),
        (
            {"interpretation_only": True},
            "low",
            ["only an interpretation (circulaire) supports the answer"],
        ),
        ({"retried": True}, "medium", ["first generation failed verification"]),
        ({"score_margin": 0.14}, "medium", ["top results are close"]),
        ({"score_margin": 0.15, "n_sources": 1}, "high", ["verified, single clear source"]),
        ({"score_margin": None, "n_sources": 2}, "high", ["verified, several sources"]),
    ],
)
def test_confidence_scorer_single_rules(
    overrides: dict[str, object],
    expected_level: str,
    expected_reasons: list[str],
) -> None:
    """Verify each row of the ConfidenceScorer rule table individually."""
    decision = ConfidenceScorer().score(_sig(**overrides))
    assert decision.level == expected_level
    assert decision.reasons == expected_reasons


def test_confidence_scorer_combined_rules_lowest_wins_and_rule_order() -> None:
    """Verify combined rules preserve order and select the lowest confidence level."""
    d_low_med = ConfidenceScorer().score(
        _sig(interpretation_only=True, retried=True, score_margin=0.05)
    )
    assert d_low_med.level == "low"
    assert d_low_med.reasons == [
        "only an interpretation (circulaire) supports the answer",
        "first generation failed verification",
        "top results are close",
    ]

    d_all = ConfidenceScorer().score(
        _sig(
            verifier_passed=False,
            n_sources=0,
            outside_snapshot=True,
            interpretation_only=True,
            retried=True,
            score_margin=0.01,
        )
    )
    assert d_all.level == "insufficient"
    assert d_all.reasons == [
        "verification failed",
        "no cited article",
        "date outside the reliable snapshot",
        "only an interpretation (circulaire) supports the answer",
        "first generation failed verification",
        "top results are close",
    ]


@pytest.mark.parametrize(
    ("lang", "expected_no_result", "expected_disclaimer"),
    [
        (
            "fr",
            "Je ne trouve pas de règle correspondante dans le corpus.",
            "Information uniquement, ce n’est pas un conseil juridique.",
        ),
        (
            "ar",
            "لا أجد قاعدة مطابقة في النصوص المتوفرة.",
            "هذه معلومات وليست استشارة قانونية.",
        ),
    ],
)
def test_composer_refuse_fr_and_ar(
    lang: Language, expected_no_result: str, expected_disclaimer: str
) -> None:
    """Verify exact refusal messages and disclaimer in French and Arabic."""
    comp = AnswerComposer()
    closest = [_hit(1, "fake-law#1")]
    ans = comp.refuse(question="Q?", reason="no_result", language=lang, closest=closest, stages=[])
    assert ans.status == "refused"
    assert ans.confidence == "insufficient"
    assert ans.short_answer == ""
    assert ans.explanation == expected_no_result
    assert ans.refusal_reason == "no_result"
    assert ans.closest_articles == closest
    assert ans.limitations == [expected_disclaimer]

    custom = comp.refuse(
        question="Q?", reason="custom reason", language=lang, closest=[], stages=[]
    )
    assert custom.explanation == "custom reason"
    thr = comp.refuse(question="Q?", reason="threshold", language=lang, closest=[], stages=[])
    oos = comp.refuse(question="Q?", reason="out_of_scope", language=lang, closest=[], stages=[])
    assert thr.explanation and oos.explanation


@pytest.mark.parametrize(
    ("lang", "expected_prefix", "expected_disclaimer"),
    [
        (
            "fr",
            (
                "Le modèle n’est pas disponible : "
                "voici les articles les plus proches de votre question."
            ),
            "Information uniquement, ce n’est pas un conseil juridique.",
        ),
        (
            "ar",
            "النموذج غير متاح حاليا: هذه أقرب المواد إلى سؤالك.",
            "هذه معلومات وليست استشارة قانونية.",
        ),
    ],
)
def test_composer_retrieval_only_fr_and_ar(
    lang: Language, expected_prefix: str, expected_disclaimer: str
) -> None:
    """Verify retrieval_only message, custom error suffix, empty citations, and disclaimer."""
    comp = AnswerComposer()
    hits = [_hit(1, "fake-law#1")]
    std = comp.retrieval_only(
        question="Q?", language=lang, retrieved=hits, reason="retrieval_only", stages=[]
    )
    assert std.status == "retrieval_only"
    assert std.confidence == "insufficient"
    assert std.explanation == expected_prefix
    assert std.cited_articles == []
    assert std.closest_articles == hits
    assert std.limitations == [expected_disclaimer]

    quota = comp.retrieval_only(
        question="Q?", language=lang, retrieved=hits, reason="quota used", stages=[]
    )
    assert quota.explanation == f"{expected_prefix} quota used"


def test_composer_clarification_fr_and_ar() -> None:
    """Verify clarification uses explicit question or falls back from missing_facts."""
    comp = AnswerComposer()
    explicit = Analysis(
        question_language="fr",
        in_scope=True,
        difficulty="practical",
        needs_clarification=True,
        clarification_question="Quelle ancienneté exacte ?",
    )
    ans = comp.clarification(question="Q?", analysis=explicit, stages=[])
    assert ans.status == "needs_clarification"
    assert ans.confidence == "insufficient"
    assert ans.clarification_question == "Quelle ancienneté exacte ?"
    assert ans.explanation == "Quelle ancienneté exacte ?"

    fallback = Analysis(
        question_language="ar",
        in_scope=True,
        difficulty="practical",
        needs_clarification=True,
        missing_facts=["seniority_months"],
    )
    ans_ar = comp.clarification(question="س؟", analysis=fallback, stages=[])
    assert ans_ar.language == "ar"
    assert "seniority_months" in (ans_ar.clarification_question or "")


def test_composer_compose_verified_and_snapshot_notes() -> None:
    """Verify compose restricts cited articles, copies derivation, and handles snapshot notes."""
    ctx = [
        _view(1, "fake-law#1", valid_from=None, snapshot_not_before="1997-01-11"),
        _view(2, "fake-law#2", valid_from="2020-01-01", snapshot_not_before="1997-01-11"),
        _view(3, "fake-law#3", valid_from=None, snapshot_not_before=None),
        _view(4, "fake-law#4", valid_from=None, snapshot_not_before="1997-01-11"),
    ]
    gen = GeneratedAnswer(
        short_answer="Fake short.",
        explanation="Fake explanation.",
        claims=[
            Claim(sentence="S1.", ref=f"fake-law#{i}", quote="Fake clause wording alpha.")
            for i in (1, 2, 3)
        ],
    )
    step = DerivationStep(kind="result", label="notice", output="10")
    ans = AnswerComposer().compose(
        question="Q?",
        analysis=Analysis(question_language="fr", in_scope=True, difficulty="direct"),
        generated=gen,
        verification=VerificationReport(
            passed=True, checks=[CheckResult(name="ref_exists", passed=True)]
        ),
        context=ctx,
        retrieved=[_hit(1, "fake-law#1")],
        trace=RuleTrace(facts_before={}, facts_after={}, steps=[step]),
        signals=_sig(n_sources=3),
        stages=[StageTrace(stage="Q0", name="normalize", feature="F5.1", status="ok")],
    )
    assert ans.status == "answered" and ans.confidence == "high"
    assert [c.ref for c in ans.cited_articles] == ["fake-law#1", "fake-law#2", "fake-law#3"]
    assert ans.cited_articles[0].snapshot_note == (
        "Texte consolidé : la rédaction antérieure au 1997-01-11 n’est pas connue."
    )
    assert ans.cited_articles[1].snapshot_note is None
    assert ans.cited_articles[2].snapshot_note is None
    assert ans.cited_articles[0].pdf_page == 3 and ans.derivation == [step]
    assert len(ans.limitations) == 2


def test_composer_compose_failed_claim_annotation() -> None:
    """Verify claim_index failed check marks VerifiedClaim as unverified."""
    gen = GeneratedAnswer(
        short_answer="S",
        explanation="E",
        claims=[Claim(sentence="S.", ref="fake-law#1", quote="Fake clause wording alpha.")],
    )
    partial = VerificationReport(
        passed=True,
        checks=[CheckResult(name="quote_match", passed=False, claim_index=0)],
    )
    ans = AnswerComposer().compose(
        question="Q?",
        analysis=Analysis(question_language="fr", in_scope=True, difficulty="direct"),
        generated=gen,
        verification=partial,
        context=[_view(1, "fake-law#1")],
        retrieved=[_hit(1, "fake-law#1")],
        trace=None,
        signals=_sig(n_sources=1),
        stages=[],
    )
    assert ans.claims[0].verified is False
    assert ans.claims[0].failed_checks == ["quote_match"]
    assert ans.claims[0].version_id == 1


def test_composer_compose_verification_failure_hides_generated() -> None:
    """Verify failed verification refuses and never outputs generated prose."""
    gen = GeneratedAnswer(
        short_answer="SECRET_UNVERIFIED_SHORT",
        explanation="SECRET_UNVERIFIED_EXPL",
        claims=[Claim(sentence="S.", ref="fake-law#1", quote="Fake clause wording alpha.")],
    )
    ans = AnswerComposer().compose(
        question="Q?",
        analysis=Analysis(question_language="fr", in_scope=True, difficulty="direct"),
        generated=gen,
        verification=VerificationReport(passed=False, failures=["quote mismatch"]),
        context=[_view(1, "fake-law#1")],
        retrieved=[_hit(1, "fake-law#1")],
        trace=None,
        signals=_sig(verifier_passed=False, n_sources=1),
        stages=[],
    )
    assert ans.status == "refused" and ans.refusal_reason == "unverified"
    assert ans.explanation == "Le texte généré n’a pas pu être vérifié : il n’est pas affiché."
    assert "SECRET_UNVERIFIED" not in ans.model_dump_json()


def test_composer_compose_cannot_answer() -> None:
    """Verify cannot_answer produces refusal with reason or default no_result."""
    an = Analysis(question_language="ar", in_scope=True, difficulty="direct")
    gen = GeneratedAnswer(
        short_answer="IGNORED",
        explanation="IGNORED",
        cannot_answer=True,
        cannot_answer_reason="no_result",
    )
    ans = AnswerComposer().compose(
        question="س؟",
        analysis=an,
        generated=gen,
        verification=VerificationReport(passed=True),
        context=[_view(1, "fake-law#1", language="ar")],
        retrieved=[_hit(1, "fake-law#1")],
        trace=None,
        signals=_sig(n_sources=0),
        stages=[],
    )
    assert ans.status == "refused"
    assert ans.refusal_reason == "no_result"
    assert ans.explanation == "لا أجد قاعدة مطابقة في النصوص المتوفرة."
    assert "IGNORED" not in ans.model_dump_json()


def test_confidence_calculation_used_and_circulaire_interpretation_notes() -> None:
    """Verify calculation_used reason and FR/AR circulaire interpretation limitations."""
    dec = ConfidenceScorer().score(_sig(calculation_used=True, n_sources=1, score_margin=0.4))
    assert dec.level == "high"
    assert dec.reasons == ["verified, single clear source", "deterministic calculation applied"]

    for lang, expected_note in (
        (
            "fr",
            "Une circulaire est une interprétation de l’administration, pas une règle de droit.",
        ),
        ("ar", "المنشور تفسير إداري وليس قاعدة قانونية ملزمة."),
    ):
        circ = _view(1, "fake-circ#1", language=lang).model_copy(
            update={"is_interpretation": True, "norm_rank": 5}
        )
        gen = GeneratedAnswer(
            short_answer="S",
            explanation="E",
            claims=[Claim(sentence="S1.", ref="fake-circ#1", quote="Fake clause wording alpha.")],
        )
        ans = AnswerComposer().compose(
            question="Q?",
            analysis=Analysis(question_language=lang, in_scope=True, difficulty="direct"),
            generated=gen,
            verification=VerificationReport(passed=True),
            context=[circ],
            retrieved=[_hit(1, "fake-circ#1")],
            trace=None,
            signals=_sig(interpretation_only=True, n_sources=1),
            stages=[],
        )
        assert ans.confidence == "low"
        assert expected_note in ans.limitations


def test_english_handwritten_fixed_messages_and_cached_llm_localization(tmp_path) -> None:
    """Verify hand-written EN notices, cached LLM translation for ES, and English fallback."""
    import json

    from app.common.llm_backends import CacheOnlyBackend, FakeBackend
    from app.common.llm_gateway import LLMGateway
    from app.common.llm_types import QuotaExhausted
    from app.common.migrate import db_init
    from app.f5_reasoning.fixed_messages import (
        ENGLISH_FALLBACK_NOTE,
        FixedMessagesBundle,
        get_handwritten_messages,
        resolve_fixed_messages,
        using_fixed_messages,
    )

    en_bundle, en_fb = resolve_fixed_messages("en")
    assert en_fb is False
    assert en_bundle == get_handwritten_messages("en")
    ans_en = AnswerComposer().refuse(
        question="Out of scope?", reason="out_of_scope", language="en", closest=[], stages=[]
    )
    assert ans_en.language == "en"
    assert ans_en.explanation == en_bundle.refusal_out_of_scope
    assert ans_en.limitations == [en_bundle.disclaimer]

    db = tmp_path / "loc.sqlite"
    db_init(db)
    es_payload = {
        "refusal_no_result": "No encuentro una norma en el corpus disponible.",
        "refusal_threshold": "Los artículos recuperados están demasiado lejos.",
        "refusal_out_of_scope": (
            "Esta pregunta está fuera del alcance del derecho laboral argelino."
        ),
        "retrieval_only": "El modelo no está disponible: aquí están los artículos más cercanos.",
        "disclaimer": "Solo información, no constituye asesoramiento jurídico.",
        "snapshot_note": "Texto consolidado: la redacción anterior a {date} es desconocida.",
        "interpretation_note": "Una circular es una interpretación administrativa.",
        "unverified": "El texto generado no pudo verificarse.",
        "newer_version_notice": "Existe una versión más reciente de un artículo citado.",
        "clarification_default": "¿Puede aclarar su situación para poder responder?",
        "clarification_with_facts": "¿Puede aclarar la siguiente información: {facts}?",
        "conflict_note": "Jerarquía de normas: {higher} prevalece sobre {lower} ({reason}).",
        "date_invalid": "La fecha indicada no existe. ¿Puede corregirla?",
        "date_future": "La fecha indicada está en el futuro. ¿Puede corregirla?",
    }
    backend = FakeBackend({"translate_fixed_messages": json.dumps(es_payload)})
    gw = LLMGateway(backend=backend, db_path=db)
    es_bundle, es_fb = resolve_fixed_messages("es", gateway=gw)
    assert es_fb is False and isinstance(es_bundle, FixedMessagesBundle)
    assert len(backend.calls) == 1

    # Replay strictly offline via CacheOnlyBackend -> 0 real calls, exact same Spanish bundle.
    offline_gw = LLMGateway(backend=CacheOnlyBackend(model=backend.model), db_path=db)
    replayed, rep_fb = resolve_fixed_messages("es", gateway=offline_gw)
    assert rep_fb is False and replayed == es_bundle

    with using_fixed_messages("es", es_bundle, english_fallback=False):
        ans_es = AnswerComposer().refuse(
            question="¿Fuera de alcance?",
            reason="out_of_scope",
            language="es",
            closest=[],
            stages=[],
        )
        assert ans_es.language == "es"
        assert ans_es.explanation == es_payload["refusal_out_of_scope"]
        assert ans_es.limitations == [es_payload["disclaimer"]]

    # Unavailable LLM -> English fallback + explicit fallback limitation note.
    class _UnavailableBackend(FakeBackend):
        def complete(self, request, *, json_schema=None):
            raise QuotaExhausted("offline")

    fb_gw = LLMGateway(backend=_UnavailableBackend(), db_path=db)
    de_bundle, de_fb = resolve_fixed_messages("de", gateway=fb_gw)
    assert de_fb is True and de_bundle == en_bundle
    with using_fixed_messages("de", de_bundle, english_fallback=True):
        ans_de = AnswerComposer().refuse(
            question="Außerhalb?", reason="out_of_scope", language="de", closest=[], stages=[]
        )
        assert ans_de.explanation == en_bundle.refusal_out_of_scope
        assert ENGLISH_FALLBACK_NOTE.format(language="de") in ans_de.limitations
