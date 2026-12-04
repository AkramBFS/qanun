"""Tests for shared domain and pipeline Pydantic models (Feature X2)."""

import json
from typing import Any

import pytest
from pydantic import BaseModel, ValidationError

from app.common import models
from app.common.llm_backends import FakeBackend
from app.common.llm_types import LLMRequest
from app.common.models import (
    AmendmentOperation,
    Analysis,
    Answer,
    ArticleDraft,
    ArticleVersionView,
    AskRequest,
    CheckResult,
    CitedArticle,
    Claim,
    Conclusion,
    Condition,
    ConfidenceDecision,
    ConfidenceSignals,
    ConflictNote,
    DerivationStep,
    DiffSegment,
    DurationResult,
    EvalQuestion,
    ExpandedTerm,
    ExpansionResult,
    Fact,
    FiredRule,
    GeneratedAnswer,
    GraphData,
    GraphEdge,
    GraphNode,
    LegalTextView,
    MetricSummary,
    ProposedRelation,
    QuestionOutcome,
    RetrievalResult,
    RetrievedArticle,
    ReviewDecision,
    ReviewItem,
    RuleCard,
    RuleTrace,
    RunConfig,
    RunReport,
    StageTrace,
    TextRelationView,
    Turn,
    VerificationReport,
    VerifiedClaim,
    VersionDiff,
    VersionLookup,
)

LLM_FACING_CLASSES: tuple[type[BaseModel], ...] = (
    Fact,
    Analysis,
    Claim,
    GeneratedAnswer,
)

MINIMAL_MODEL_CASES: list[tuple[type[BaseModel], dict[str, Any]]] = [
    (
        ArticleDraft,
        {
            "number": "1",
            "base_number": 1,
            "content": "Fake text",
            "paragraphs": ["Fake text"],
            "heading_path": ["TITRE I"],
            "page_start": 1,
            "page_end": 1,
        },
    ),
    (Fact, {"name": "contract", "value": "fake"}),
    (
        Analysis,
        {"question_language": "fr", "in_scope": True, "difficulty": "direct"},
    ),
    (Claim, {"sentence": "Fake sentence.", "ref": "fake-law#1", "quote": "Fake sentence."}),
    (GeneratedAnswer, {"short_answer": "Fake", "explanation": "Fake explanation"}),
    (
        ArticleVersionView,
        {
            "version_id": 1,
            "article_id": 1,
            "ref": "fake-law#1",
            "ref_key": "fake-law",
            "number": "1",
            "language": "fr",
            "content": "Fake content",
            "paragraphs": ["Fake content"],
            "heading_path": [],
            "valid_from": None,
            "valid_to": None,
            "version_kind": "consolidated_snapshot",
            "page_start": 1,
            "page_end": 1,
            "is_abrogated_marker": False,
            "norm_rank": 2,
            "is_interpretation": False,
            "text_kind": "loi",
            "is_consolidated": True,
            "snapshot_not_before": None,
            "source_document_id": None,
        },
    ),
    (
        LegalTextView,
        {
            "ref_key": "fake-law",
            "kind": "loi",
            "number": "00-01",
            "date_signed": None,
            "title": "Fake Law",
            "norm_rank": 2,
            "is_stub": False,
            "is_consolidated": True,
            "snapshot_not_before": None,
            "language": "fr",
        },
    ),
    (
        TextRelationView,
        {
            "id": 1,
            "from_ref_key": "fake-b",
            "to_ref_key": "fake-a",
            "to_article_ref": None,
            "relation_type": "modifies",
            "effective_date": None,
            "status": "validated",
            "evidence_snippet": None,
        },
    ),
    (
        VersionLookup,
        {
            "status": "not_found",
            "article_ref": "fake-law#1",
            "as_of_date": "2026-01-31",
            "reliable": True,
            "reason": "Not found",
        },
    ),
    (DiffSegment, {"op": "equal", "text": "fake"}),
    (
        VersionDiff,
        {
            "from_version_id": 1,
            "to_version_id": 2,
            "segments": [],
            "inserted_words": 0,
            "deleted_words": 0,
        },
    ),
    (ExpandedTerm, {"term": "syn", "concept": "c", "relation": "synonym"}),
    (ExpansionResult, {"original": "fake query"}),
    (
        RetrievedArticle,
        {
            "version_id": 1,
            "ref": "fake-law#1",
            "language": "fr",
            "rank": 1,
            "score": 0.5,
            "found_by": ["bm25"],
        },
    ),
    (ConflictNote, {"higher_ref": "fake-law#1", "lower_ref": "fake-circ#1", "reason": "Rank"}),
    (RetrievalResult, {"query": "fake", "method": "hybrid", "items": []}),
    (CheckResult, {"name": "ref_exists", "passed": True}),
    (VerificationReport, {"passed": True}),
    (
        VerifiedClaim,
        {
            "sentence": "Fake.",
            "ref": "fake-law#1",
            "quote": "Fake.",
            "version_id": 1,
            "verified": True,
        },
    ),
    (
        ConfidenceSignals,
        {
            "score_margin": 0.1,
            "verifier_passed": True,
            "retried": False,
            "n_sources": 1,
            "interpretation_only": False,
            "calculation_used": False,
            "outside_snapshot": False,
        },
    ),
    (ConfidenceDecision, {"level": "high", "reasons": ["OK"]}),
    (
        CitedArticle,
        {
            "ref": "fake-law#1",
            "version_id": 1,
            "language": "fr",
            "text": "Fake",
            "valid_from": None,
            "valid_to": None,
            "superseded": False,
            "snapshot_note": None,
            "pdf_page": None,
            "source_document_id": None,
        },
    ),
    (DerivationStep, {"kind": "fact", "label": "fake"}),
    (StageTrace, {"stage": "Q0", "name": "normalize", "feature": "F5.1", "status": "ok"}),
    (Turn, {"question": "Fake previous question?", "answer_status": "answered"}),
    (AskRequest, {"question": "Fake question?"}),
    (
        Answer,
        {
            "question": "Fake question?",
            "language": "fr",
            "status": "refused",
            "confidence": "insufficient",
        },
    ),
    (Condition, {"field": "months", "op": ">=", "value": 6}),
    (Conclusion, {"field": "days", "value": 30}),
    (
        RuleCard,
        {
            "id": 1,
            "article_version_id": 1,
            "name": "fake_rule",
            "conditions": [],
            "conclusion": {"field": "days", "value": 30},
        },
    ),
    (
        FiredRule,
        {
            "rule": {
                "id": 1,
                "article_version_id": 1,
                "name": "fake_rule",
                "conditions": [],
                "conclusion": {"field": "days", "value": 30},
            },
            "matched_facts": {"months": 6},
        },
    ),
    (RuleTrace, {"facts_before": {}, "facts_after": {}}),
    (
        DurationResult,
        {"years": 1, "months": 0, "days": 0, "total_days": 365, "total_months": 12},
    ),
    (
        AmendmentOperation,
        {
            "kind": "modify",
            "target_number": "1",
            "new_content": "New fake text",
            "effective_date": None,
            "evidence": "Art. 1 modified",
        },
    ),
    (
        ProposedRelation,
        {
            "from_ref_key": "fake-b",
            "to_ref_key": "fake-a",
            "to_article_number": None,
            "relation_type": "modifies",
            "effective_date": None,
            "evidence_snippet": "Modifies fake-a",
        },
    ),
    (ReviewItem, {"kind": "relation", "item_id": 1, "status": "open", "summary": "Check"}),
    (ReviewDecision, {"decision": "accept", "reviewer": "tester"}),
    (GraphNode, {"id": "fake-law", "label": "Fake Law", "kind": "loi", "norm_rank": 2}),
    (
        GraphEdge,
        {
            "source": "fake-b",
            "target": "fake-a",
            "relation_type": "modifies",
            "status": "validated",
        },
    ),
    (GraphData, {"nodes": [], "edges": []}),
    (
        EvalQuestion,
        {
            "external_id": "Q-FAKE-1",
            "question": "Fake question?",
            "language": "fr",
            "level": "direct",
        },
    ),
    (
        MetricSummary,
        {"n": 1, "hit_at_1": 1.0, "hit_at_3": 1.0, "hit_at_5": 1.0, "mrr": 1.0},
    ),
    (RunConfig, {"name": "fake-run", "retriever": "bm25"}),
    (QuestionOutcome, {"external_id": "Q-FAKE-1", "status": "ok"}),
    (
        RunReport,
        {
            "config": {"name": "fake-run", "retriever": "bm25"},
            "outcomes": [],
            "summary": {"n": 0, "hit_at_1": 0.0, "hit_at_3": 0.0, "hit_at_5": 0.0, "mrr": 0.0},
        },
    ),
]


def _all_module_models() -> list[type[BaseModel]]:
    """Collect every Pydantic BaseModel subclass defined directly in app.common.models."""
    return [
        obj
        for obj in vars(models).values()
        if isinstance(obj, type)
        and issubclass(obj, BaseModel)
        and obj is not BaseModel
        and obj.__module__ == models.__name__
    ]


def test_every_model_in_module_is_covered() -> None:
    """Every model defined in app.common.models is included in MINIMAL_MODEL_CASES."""
    listed = {cls for cls, _ in MINIMAL_MODEL_CASES}
    actual = set(_all_module_models())
    assert listed == actual


@pytest.mark.parametrize(("model_cls", "kwargs"), MINIMAL_MODEL_CASES)
def test_model_minimal_round_trip(model_cls: type[BaseModel], kwargs: dict[str, Any]) -> None:
    """Every model builds with minimal arguments and round-trips via JSON cleanly."""
    instance = model_cls(**kwargs)
    rebuilt = model_cls.model_validate_json(instance.model_dump_json())
    assert rebuilt == instance


@pytest.mark.parametrize(("model_cls", "kwargs"), MINIMAL_MODEL_CASES)
def test_extra_fields_policy(model_cls: type[BaseModel], kwargs: dict[str, Any]) -> None:
    """Internal models forbid extra fields; the four LLM-facing models ignore them."""
    if model_cls is ArticleDraft:
        return
    with_extra = {**kwargs, "unexpected_extra_field": "x"}
    if model_cls in LLM_FACING_CLASSES:
        instance = model_cls(**with_extra)
        assert not hasattr(instance, "unexpected_extra_field")
    else:
        with pytest.raises(ValidationError):
            model_cls(**with_extra)


@pytest.mark.parametrize("bad_date", ["2026-02-30", "20260101", ""])
def test_date_validators_reject_bad_dates(bad_date: str) -> None:
    """Strict ISO date validators reject malformed or invalid calendar dates."""
    with pytest.raises(ValidationError):
        Analysis(
            question_language="fr",
            in_scope=True,
            difficulty="direct",
            as_of_date=bad_date,
        )
    with pytest.raises(ValidationError):
        VersionLookup(
            status="not_found",
            article_ref="fake-law#1",
            as_of_date=bad_date,
            reliable=True,
            reason="Missing",
        )
    base_view = dict(dict(MINIMAL_MODEL_CASES)[ArticleVersionView])
    base_view["valid_from"] = bad_date
    with pytest.raises(ValidationError):
        ArticleVersionView(**base_view)
    base_view_abr = dict(dict(MINIMAL_MODEL_CASES)[ArticleVersionView])
    base_view_abr["abrogated_on"] = bad_date
    with pytest.raises(ValidationError):
        ArticleVersionView(**base_view_abr)


def test_date_validators_accept_valid_and_none() -> None:
    """Optional date fields accept None and valid YYYY-MM-DD dates."""
    assert (
        Analysis(
            question_language="fr", in_scope=True, difficulty="direct", as_of_date=None
        ).as_of_date
        is None
    )
    assert (
        Analysis(
            question_language="fr",
            in_scope=True,
            difficulty="direct",
            as_of_date="2026-01-31",
        ).as_of_date
        == "2026-01-31"
    )
    vl = VersionLookup(
        status="not_found",
        article_ref="fake-law#1",
        as_of_date="2026-01-31",
        reliable=True,
        reason="Missing",
        abrogated_on=None,
    )
    assert vl.as_of_date == "2026-01-31"
    base_view = dict(dict(MINIMAL_MODEL_CASES)[ArticleVersionView])
    base_view["valid_from"] = "2026-01-31"
    base_view["abrogated_on"] = "2026-02-01"
    built_view = ArticleVersionView(**base_view)
    assert (built_view.valid_from, built_view.abrogated_on) == ("2026-01-31", "2026-02-01")


def test_literal_fields_reject_bogus_values() -> None:
    """Literal fields reject values outside their allowed enumerations."""
    with pytest.raises(ValidationError):
        Analysis(question_language="fr", in_scope=True, difficulty="bogus")  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        Answer(
            question="Fake?",
            language="fr",
            status="bogus",  # type: ignore[arg-type]
            confidence="high",
        )
    with pytest.raises(ValidationError):
        Answer(
            question="Fake?",
            language="fr",
            status="answered",
            confidence="bogus",  # type: ignore[arg-type]
        )
    with pytest.raises(ValidationError):
        StageTrace(stage="Q9", name="bad", feature="F5.1", status="ok")  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        Condition(field="x", op="~=", value=1)  # type: ignore[arg-type]


def test_ask_request_question_validation_and_stripping() -> None:
    """AskRequest strips whitespace and enforces 1..2000 character bounds."""
    req = AskRequest(question="   Fake question?   ")
    assert req.question == "Fake question?"
    assert AskRequest(question="a" * 2000).question == "a" * 2000
    for bad in ("", "   ", "\t\n ", "a" * 2001):
        with pytest.raises(ValidationError):
            AskRequest(question=bad)


def test_stage_trace_accepts_exactly_q0_through_q8() -> None:
    """StageTrace.stage accepts Q0..Q8 and rejects other strings."""
    for code in ("Q0", "Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "Q8"):
        st = StageTrace(stage=code, name="n", feature="F5.1", status="ok")  # type: ignore[arg-type]
        assert st.stage == code
    for bad in ("", "Q9", "q0", "Q10"):
        with pytest.raises(ValidationError):
            StageTrace(stage=bad, name="n", feature="F5.1", status="ok")  # type: ignore[arg-type]


@pytest.mark.parametrize("llm_model", [Analysis, GeneratedAnswer])
def test_llm_schema_size_guard_and_fake_backend(llm_model: type[BaseModel]) -> None:
    """LLM-facing JSON schemas stay <= 2500 chars and validate FakeBackend output."""
    compact = json.dumps(llm_model.model_json_schema(), ensure_ascii=False, separators=(",", ":"))
    assert len(compact) <= 2500, f"{llm_model.__name__} schema too large: {len(compact)}"
    raw = FakeBackend().complete(LLMRequest(task="t", prompt="p"), json_schema=llm_model)
    parsed = llm_model.model_validate_json(raw.text)
    assert isinstance(parsed, llm_model)


def _find_descriptions_under(node: object) -> list[str]:
    """Recursively find any 'description' keys inside a JSON schema dict/list subtree."""
    hits: list[str] = []
    if isinstance(node, dict):
        for k, v in node.items():
            if k == "description":
                hits.append(str(v))
            else:
                hits.extend(_find_descriptions_under(v))
    elif isinstance(node, list):
        for item in node:
            hits.extend(_find_descriptions_under(item))
    return hits


@pytest.mark.parametrize("model_cls", _all_module_models())
def test_no_field_descriptions_in_schemas(model_cls: type[BaseModel]) -> None:
    """No model defines Field descriptions under properties (or nested property schemas)."""
    schema = model_cls.model_json_schema()
    hits = _find_descriptions_under(schema.get("properties", {}))
    assert hits == [], f"{model_cls.__name__} has field descriptions: {hits}"


def test_answer_populated_lists_round_trip() -> None:
    """Answer builds and round-trips when every list and optional nested model is populated."""
    kwargs = dict(MINIMAL_MODEL_CASES)
    answer = Answer(
        question="Fake full question?",
        language="fr",
        status="answered",
        confidence="high",
        as_of_date="2026-01-31",
        short_answer="Fake short answer.",
        explanation="Fake explanation.",
        claims=[VerifiedClaim(**kwargs[VerifiedClaim])],
        cited_articles=[CitedArticle(**kwargs[CitedArticle])],
        confidence_reasons=["Two sources agree"],
        limitations=["Fake limitation"],
        derivation=[DerivationStep(**kwargs[DerivationStep])],
        clarification_question=None,
        refusal_reason=None,
        closest_articles=[RetrievedArticle(**kwargs[RetrievedArticle])],
        verification=VerificationReport(passed=True, checks=[CheckResult(**kwargs[CheckResult])]),
        retrieved=[RetrievedArticle(**kwargs[RetrievedArticle])],
        stages=[StageTrace(**kwargs[StageTrace])],
        llm_calls=2,
        cached_calls=1,
        elapsed_ms=42,
    )
    rebuilt = Answer.model_validate_json(answer.model_dump_json())
    assert rebuilt == answer


def test_multilingual_language_codes_and_groq_schema_simplicity() -> None:
    """User/QA models accept arbitrary normalized ISO codes while Analysis schema stays simple."""
    from app.common.llm_backends import GroqBackend

    for raw, norm in (
        ("fr", "fr"),
        ("ar", "ar"),
        ("EN", "en"),
        ("es", "es"),
        ("he", "he"),
        ("fa", "fa"),
        ("ur", "ur"),
        ("fr_DZ", "fr-dz"),
        ("zh-hans", "zh-hans"),
        ("kab", "kab"),
    ):
        an = Analysis(
            question_language=raw,
            reply_language=raw,
            search_query_fr="duree periode essai",
            in_scope=True,
            difficulty="direct",
        )
        assert an.question_language == norm
        assert an.reply_language == norm
        assert an.search_query_fr == "duree periode essai"
        assert AskRequest(question="Fake?", language=raw).language == norm
        assert (
            Answer(question="Fake?", language=raw, status="answered", confidence="high").language
            == norm
        )
        assert (
            EvalQuestion(external_id="Q1", question="Fake?", language=raw, level="direct").language
            == norm
        )

    assert AskRequest(question="Fake?").language is None

    for bad in ("", "   ", "123", "x", "english", "fr/ar", "not a lang"):
        with pytest.raises(ValidationError):
            Analysis(question_language=bad, in_scope=True, difficulty="direct")
        with pytest.raises(ValidationError):
            AskRequest(question="Fake?", language=bad)
        with pytest.raises(ValidationError):
            Answer(question="Fake?", language=bad, status="answered", confidence="high")
        with pytest.raises(ValidationError):
            EvalQuestion(external_id="Q1", question="Fake?", language=bad, level="direct")

    # Corpus views still stay restricted to official JORADP editions ('fr' or 'ar').
    base_view = dict(dict(MINIMAL_MODEL_CASES)[ArticleVersionView])
    base_view["language"] = "en"
    with pytest.raises(ValidationError):
        ArticleVersionView(**base_view)

    # Rule B: JSON Schema sent to Groq must stay compact and omit regex 'pattern' constraints.
    schema = Analysis.model_json_schema()
    compact = json.dumps(schema, ensure_ascii=False, separators=(",", ":"))
    assert len(compact) <= 2500
    assert '"pattern"' not in compact
    assert schema["properties"]["question_language"]["type"] == "string"
    assert schema["properties"]["search_query_fr"]["type"] == "string"
    fmt = GroqBackend("k", "m", http_post=lambda *a, **kw: None)._response_format(Analysis)
    assert fmt["type"] == "json_schema"
    assert fmt["json_schema"]["schema"] == schema


def test_turn_and_ask_request_history_validators() -> None:
    """Turn caps fields cleanly; AskRequest rejects >6 turns, trims to 3, validates conv id."""
    turn = Turn(
        question="  Fake question?  ",
        language="EN",
        answer_status="answered",
        short_answer="a" * 700,
        clarification_question="c" * 350,
        cited_refs=[f"fake#{i}" for i in range(8)],
        as_of_date="2024-01-15",
        standalone_question="  Standalone fake?  ",
    )
    assert turn.question == "Fake question?"
    assert turn.language == "en"
    assert len(turn.short_answer) == 600
    assert turn.clarification_question is not None and len(turn.clarification_question) == 300
    assert len(turn.cited_refs) == 5
    assert turn.standalone_question == "Standalone fake?"

    turns = [Turn(question=f"Fake {i}?", answer_status="answered") for i in range(6)]
    req = AskRequest(question="And beta?", history=turns, conversation_id="conv_01-AZ")
    assert [t.question for t in req.history] == ["Fake 3?", "Fake 4?", "Fake 5?"]
    assert req.conversation_id == "conv_01-AZ"

    with pytest.raises(ValidationError):
        AskRequest(question="And beta?", history=[*turns, turns[0]])
    with pytest.raises(ValidationError):
        AskRequest(question="And beta?", conversation_id="invalid space")
    with pytest.raises(ValidationError):
        AskRequest(question="And beta?", conversation_id="x" * 65)
    ans = Answer(
        question="And beta?",
        language="en",
        status="answered",
        confidence="high",
        standalone_question="Fake rule for beta?",
        follow_up=True,
    )
    assert ans.follow_up is True and ans.standalone_question == "Fake rule for beta?"
