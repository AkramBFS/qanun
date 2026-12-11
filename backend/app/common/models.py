"""Core domain models for Jurideazor."""

import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.common.temporal import parse_iso_date
from app.common.textutil import normalize_language_code


# @feature F2.1 ArticleDraft - draft representation of an article extracted from text
# @tests   backend/tests/f2_structure/test_normalize.py
# @demo    make demo F=F2.1
class ArticleDraft(BaseModel):
    """Draft representation of an article extracted from legal text.

    Inputs:
        number: Normalized label, e.g. '33', '33 bis', or '73-1'.
        base_number: Integer base number of the article.
        sub_number: Integer sub-article number (e.g. 1 in 73-1), or None.
        suffix: Suffix string like 'bis', 'ter' in lowercase, or None.
        unit: Document partition unit ('main' or 'front').
        content: Paragraphs joined by a newline.
        paragraphs: List of best-effort alineas.
        heading_path: Structural headings hierarchy leading to this article.
        page_start: 1-based starting page in the document.
        page_end: 1-based ending page in the document.
        is_abrogated_marker: True if content marks the article as abrogated.
        flags: List of structural or anomaly flags.

    Outputs:
        Configured ArticleDraft instance.

    Example:
        >>> a = ArticleDraft(
        ...     number="1",
        ...     base_number=1,
        ...     suffix=None,
        ...     content="Text",
        ...     paragraphs=["Text"],
        ...     heading_path=["TITRE I"],
        ...     page_start=1,
        ...     page_end=1,
        ... )
        >>> a.number
        '1'
    """

    number: str
    base_number: int
    sub_number: int | None = None
    suffix: str | None = None
    unit: str = "main"
    content: str
    paragraphs: list[str]
    heading_path: list[str]
    page_start: int
    page_end: int
    is_abrogated_marker: bool = False
    flags: list[str] = Field(default_factory=list)


CorpusLanguage = Literal["fr", "ar"]
Language = str
Difficulty = Literal["direct", "combined", "practical", "dated", "out_of_scope"]
AnswerStatus = Literal["answered", "refused", "needs_clarification", "retrieval_only", "error"]
Confidence = Literal["high", "medium", "low", "insufficient"]
VersionStatus = Literal["in_force", "abrogated", "not_yet_existing", "before_snapshot", "not_found"]
ReviewKind = Literal["relation", "rule_card", "concept_tag", "boundary"]
Scalar = str | int | float | bool


def _validate_iso_date(cls: type[BaseModel], value: str | None) -> str | None:
    """Validate optional YYYY-MM-DD date strings using parse_iso_date."""
    if value is not None:
        parse_iso_date(value)
    return value


def _date_validator(*fields: str) -> Any:
    """Attach strict ISO date validation to the named fields on a model."""
    return field_validator(*fields)(classmethod(_validate_iso_date))


def _validate_language(cls: type[BaseModel], value: str) -> str:
    """Validate and normalize a required ISO-639 / BCP-47 language code after parsing."""
    return normalize_language_code(value)


def _validate_optional_language(cls: type[BaseModel], value: str | None) -> str | None:
    """Validate and normalize an optional ISO-639 / BCP-47 language code after parsing."""
    if value is None:
        return None
    return normalize_language_code(value)


def _language_validator(*fields: str, allow_none: bool = False) -> Any:
    """Attach post-parse ISO-639/BCP-47 language validation without bloating JSON Schema."""
    fn = _validate_optional_language if allow_none else _validate_language
    return field_validator(*fields)(classmethod(fn))


# @feature X2  Fact - extracted key-value legal fact for LLM query analysis
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class Fact(BaseModel):
    """Single factual parameter extracted from a user question.

    Inputs: name, value, optional evidence text.
    Outputs: validated Fact instance.
    Example: Fact(name='contract_type', value='fake-cdi')
    """

    model_config = ConfigDict(extra="ignore")

    name: str
    value: str
    evidence: str = ""


# @feature X2  Analysis - structured LLM query analysis output
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class Analysis(BaseModel):
    """Structured Q1 query analysis returned by the LLM gateway.

    Inputs: language, scope, difficulty, date, extracted facts, concepts, clarification.
    Outputs: validated Analysis instance.
    Example: Analysis(question_language='fr', in_scope=True, difficulty='direct')
    """

    model_config = ConfigDict(extra="ignore")

    question_language: Language
    reply_language: Language | None = None
    search_query_fr: str = ""
    in_scope: bool
    difficulty: Difficulty
    scope_reason: str = ""
    as_of_date: str | None = None
    date_explicit: bool = False
    facts: list[Fact] = Field(default_factory=list)
    missing_facts: list[str] = Field(default_factory=list)
    concepts: list[str] = Field(default_factory=list)
    needs_clarification: bool = False
    clarification_question: str | None = None

    _check_dates = _date_validator("as_of_date")
    _check_question_language = _language_validator("question_language")
    _check_reply_language = _language_validator("reply_language", allow_none=True)


# @feature X2  Claim - sentence linked to an article reference and verbatim quote
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class Claim(BaseModel):
    """Atomic answer statement citing a canonical article ref and verbatim quote.

    Inputs: sentence, canonical ref, verbatim quote.
    Outputs: validated Claim instance.
    Example: Claim(sentence='Rule applies.', ref='fake-law#1', quote='Rule applies.')
    """

    model_config = ConfigDict(extra="ignore")

    sentence: str
    ref: str
    quote: str


# @feature X2  GeneratedAnswer - structured LLM answer payload with claims
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class GeneratedAnswer(BaseModel):
    """Structured Q6 answer generated by the LLM before deterministic verification.

    Inputs: short_answer, explanation, claims, cannot_answer flags.
    Outputs: validated GeneratedAnswer instance.
    Example: GeneratedAnswer(short_answer='Yes.', explanation='See ref.')
    """

    model_config = ConfigDict(extra="ignore")

    short_answer: str
    explanation: str
    claims: list[Claim] = Field(default_factory=list)
    cannot_answer: bool = False
    cannot_answer_reason: str | None = None


# @feature X2  ArticleVersionView - read view of an article version with metadata
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class ArticleVersionView(BaseModel):
    """Hydrated read view of an article_version joined with article and legal_text.

    Inputs: database identifiers, ref, text fields, temporal bounds, hierarchy, metadata.
    Outputs: validated ArticleVersionView instance.
    Example: ArticleVersionView(version_id=1, article_id=1, ref='fake-law#1', ...)
    """

    model_config = ConfigDict(extra="forbid")

    version_id: int
    article_id: int
    ref: str
    ref_key: str
    number: str
    language: CorpusLanguage
    content: str
    paragraphs: list[str]
    heading_path: list[str]
    valid_from: str | None
    valid_to: str | None
    version_kind: str
    page_start: int | None
    page_end: int | None
    is_abrogated_marker: bool
    norm_rank: int
    is_interpretation: bool
    text_kind: str
    is_consolidated: bool
    snapshot_not_before: str | None
    abrogated_on: str | None = None
    source_document_id: int | None
    parallel_ref: str | None = None

    _check_dates = _date_validator("valid_from", "valid_to", "snapshot_not_before", "abrogated_on")


# @feature X2  LegalTextView - read view of a legal text record
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class LegalTextView(BaseModel):
    """Read view of a legal_text entity with derived language and snapshot metadata.

    Inputs: ref_key, kind, optional number/date/title, rank, flags, language.
    Outputs: validated LegalTextView instance.
    Example: LegalTextView(ref_key='fake-law', kind='loi', ...)
    """

    model_config = ConfigDict(extra="forbid")

    ref_key: str
    kind: str
    number: str | None
    date_signed: str | None
    title: str | None
    norm_rank: int
    is_stub: bool
    is_consolidated: bool
    snapshot_not_before: str | None
    language: CorpusLanguage

    _check_dates = _date_validator("date_signed", "snapshot_not_before")


# @feature X2  TextRelationView - read view of a cross-text legal relation
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class TextRelationView(BaseModel):
    """Read view of a text_relation graph edge using canonical ref keys.

    Inputs: id, source/target ref_keys, relation_type, effective_date, status, snippet.
    Outputs: validated TextRelationView instance.
    Example: TextRelationView(id=1, from_ref_key='fake-a', ...)
    """

    model_config = ConfigDict(extra="forbid")

    id: int
    from_ref_key: str
    to_ref_key: str | None
    to_article_ref: str | None
    relation_type: str
    effective_date: str | None
    status: str
    evidence_snippet: str | None

    _check_dates = _date_validator("effective_date")


# @feature X2  VersionLookup - result of point-in-time as_of article lookup
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class VersionLookup(BaseModel):
    """Point-in-time lookup result returned by VersionManager.as_of.

    Inputs: status, article_ref, as_of_date, reliability, reason, optional version/abrogation.
    Outputs: validated VersionLookup instance.
    Example: VersionLookup(status='not_found', article_ref='fake#1', as_of_date='2026-01-01',
        reliable=True, reason='Missing')
    """

    model_config = ConfigDict(extra="forbid")

    status: VersionStatus
    article_ref: str
    as_of_date: str
    reliable: bool
    reason: str
    version: ArticleVersionView | None = None
    superseded_by_version_id: int | None = None
    abrogated_on: str | None = None
    abrogated_by: str | None = None
    later_version_ids: list[int] = Field(default_factory=list)

    _check_dates = _date_validator("as_of_date", "abrogated_on")


# @feature X2  DiffSegment - single word-level edit segment between two versions
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class DiffSegment(BaseModel):
    """Single operation chunk in a word diff between two article versions.

    Inputs: op ('equal', 'insert', 'delete') and text segment.
    Outputs: validated DiffSegment instance.
    Example: DiffSegment(op='equal', text='fake clause')
    """

    model_config = ConfigDict(extra="forbid")

    op: Literal["equal", "insert", "delete"]
    text: str


# @feature X2  VersionDiff - diff comparison between two article versions
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class VersionDiff(BaseModel):
    """Structured difference summary between two article_version records.

    Inputs: version ids, diff segments, inserted and deleted word counts.
    Outputs: validated VersionDiff instance.
    Example: VersionDiff(from_version_id=1, to_version_id=2, segments=[],
        inserted_words=0, deleted_words=0)
    """

    model_config = ConfigDict(extra="forbid")

    from_version_id: int
    to_version_id: int
    segments: list[DiffSegment]
    inserted_words: int
    deleted_words: int


# @feature X2  ExpandedTerm - single ontology-expanded query term
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class ExpandedTerm(BaseModel):
    """Single synonym, child, or parent term added by ontology expansion.

    Inputs: term string, concept label, relation kind.
    Outputs: validated ExpandedTerm instance.
    Example: ExpandedTerm(term='fake-syn', concept='fake-concept', relation='synonym')
    """

    model_config = ConfigDict(extra="forbid")

    term: str
    concept: str
    relation: Literal["synonym", "child", "parent"]


# @feature X2  ExpansionResult - query expansion output from legal ontology
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class ExpansionResult(BaseModel):
    """Output of OntologyService.expand for a user query.

    Inputs: original query string and list of ExpandedTerm entries.
    Outputs: validated ExpansionResult instance.
    Example: ExpansionResult(original='fake query')
    """

    model_config = ConfigDict(extra="forbid")

    original: str
    added_terms: list[ExpandedTerm] = Field(default_factory=list)


# @feature X2  RetrievedArticle - ranked retrieved article version with provenance
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class RetrievedArticle(BaseModel):
    """Single ranked article version returned by a retriever or fusion step.

    Inputs: version_id, ref, language, rank, score, method provenance, metadata.
    Outputs: validated RetrievedArticle instance.
    Example: RetrievedArticle(version_id=1, ref='fake#1', language='fr', rank=1,
        score=0.5, found_by=['bm25'])
    """

    model_config = ConfigDict(extra="forbid")

    version_id: int
    ref: str
    language: CorpusLanguage
    rank: int
    score: float
    found_by: list[str]
    method_scores: dict[str, float] = Field(default_factory=dict)
    method_ranks: dict[str, int] = Field(default_factory=dict)
    heading_path: list[str] = Field(default_factory=list)
    snippet: str = ""
    norm_rank: int = 2
    is_interpretation: bool = False
    superseded_note: str | None = None
    parallel_ref: str | None = None


# @feature X2  ConflictNote - hierarchy conflict note between two retrieved norms
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class ConflictNote(BaseModel):
    """Note recording norm hierarchy precedence between two retrieved texts.

    Inputs: higher_ref, lower_ref, reason.
    Outputs: validated ConflictNote instance.
    Example: ConflictNote(higher_ref='fake-law#1', lower_ref='fake-dec#1', reason='Norm rank')
    """

    model_config = ConfigDict(extra="forbid")

    higher_ref: str
    lower_ref: str
    reason: str


# @feature X2  RetrievalResult - combined retrieval output across Q2-Q4
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class RetrievalResult(BaseModel):
    """Aggregated retrieval output including fusion, graph additions, and conflicts.

    Inputs: query, method, items, optional date, languages, expansions, additions, margin.
    Outputs: validated RetrievalResult instance.
    Example: RetrievalResult(query='fake', method='hybrid', items=[])
    """

    model_config = ConfigDict(extra="forbid")

    query: str
    method: str
    items: list[RetrievedArticle]
    as_of_date: str | None = None
    languages: list[CorpusLanguage] = Field(default_factory=list)
    expanded_terms: list[str] = Field(default_factory=list)
    graph_additions: list[RetrievedArticle] = Field(default_factory=list)
    conflicts: list[ConflictNote] = Field(default_factory=list)
    top_score_margin: float | None = None

    _check_dates = _date_validator("as_of_date")


# @feature X2  CheckResult - outcome of a single deterministic verifier check
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class CheckResult(BaseModel):
    """Result of one deterministic anti-hallucination check in Q7 verification.

    Inputs: check name, passed boolean, detail message, optional claim_index.
    Outputs: validated CheckResult instance.
    Example: CheckResult(name='ref_exists', passed=True)
    """

    model_config = ConfigDict(extra="forbid")

    name: str
    passed: bool
    detail: str = ""
    claim_index: int | None = None


# @feature X2  VerificationReport - full Q7 verifier report
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class VerificationReport(BaseModel):
    """Aggregate report of all deterministic verification checks for one generation attempt.

    Inputs: overall passed boolean, check results, failure messages, attempt number.
    Outputs: validated VerificationReport instance.
    Example: VerificationReport(passed=True)
    """

    model_config = ConfigDict(extra="forbid")

    passed: bool
    checks: list[CheckResult] = Field(default_factory=list)
    failures: list[str] = Field(default_factory=list)
    attempt: int = 1


# @feature X2  VerifiedClaim - claim annotated with deterministic verification status
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class VerifiedClaim(BaseModel):
    """Claim resolved to a concrete version_id and annotated by the verifier.

    Inputs: sentence, ref, quote, resolved version_id, verified flag, failed_checks.
    Outputs: validated VerifiedClaim instance.
    Example: VerifiedClaim(sentence='S.', ref='fake#1', quote='S.', version_id=1, verified=True)
    """

    model_config = ConfigDict(extra="forbid")

    sentence: str
    ref: str
    quote: str
    version_id: int | None
    verified: bool
    failed_checks: list[str] = Field(default_factory=list)


# @feature X2  ConfidenceSignals - deterministic inputs to ConfidenceScorer
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class ConfidenceSignals(BaseModel):
    """Observable pipeline signals used by the fixed confidence rule table.

    Inputs: score_margin, verifier_passed, retried, n_sources, interpretation/calc/snapshot flags.
    Outputs: validated ConfidenceSignals instance.
    Example: ConfidenceSignals(score_margin=0.1, verifier_passed=True, retried=False,
        n_sources=1, interpretation_only=False, calculation_used=False, outside_snapshot=False)
    """

    model_config = ConfigDict(extra="forbid")

    score_margin: float | None
    verifier_passed: bool
    retried: bool
    n_sources: int
    interpretation_only: bool
    calculation_used: bool
    outside_snapshot: bool


# @feature X2  ConfidenceDecision - calibrated confidence level and reasons
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class ConfidenceDecision(BaseModel):
    """Deterministic confidence classification produced by ConfidenceScorer.

    Inputs: confidence level and list of human-readable reasons.
    Outputs: validated ConfidenceDecision instance.
    Example: ConfidenceDecision(level='high', reasons=['Verified primary norm'])
    """

    model_config = ConfigDict(extra="forbid")

    level: Confidence
    reasons: list[str]


# @feature X2  CitedArticle - citation panel entry attached to an answer
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class CitedArticle(BaseModel):
    """Full provenance citation entry for an article version referenced in an Answer.

    Inputs: ref, version_id, language, text, validity bounds, flags, pdf_page, source_document_id.
    Outputs: validated CitedArticle instance.
    Example: CitedArticle(ref='fake#1', version_id=1, language='fr', text='T',
        valid_from=None, valid_to=None, superseded=False, snapshot_note=None,
        pdf_page=1, source_document_id=1)
    """

    model_config = ConfigDict(extra="forbid")

    ref: str
    version_id: int
    language: CorpusLanguage
    text: str
    valid_from: str | None
    valid_to: str | None
    superseded: bool
    snapshot_note: str | None
    pdf_page: int | None
    source_document_id: int | None
    parallel_ref: str | None = None

    _check_dates = _date_validator("valid_from", "valid_to")


# @feature X2  DerivationStep - one step in the symbolic rule or calculation proof trace
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class DerivationStep(BaseModel):
    """Single traceable reasoning step for facts, fired rules, or computations.

    Inputs: kind, label, detail, optional rule_id, article_ref, inputs, output.
    Outputs: validated DerivationStep instance.
    Example: DerivationStep(kind='fact', label='contract_type', output='fake')
    """

    model_config = ConfigDict(extra="forbid")

    kind: Literal["fact", "rule", "computation", "result"]
    label: str
    detail: str = ""
    rule_id: int | None = None
    article_ref: str | None = None
    inputs: dict[str, str] = Field(default_factory=dict)
    output: str | None = None


# @feature X2  StageTrace - execution telemetry for one Q0-Q8 pipeline stage
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class StageTrace(BaseModel):
    """Execution trace record emitted by each stage Q0..Q8 in AnswerPipeline.

    Inputs: stage id, name, feature id, status, timing, summary, data, call counts.
    Outputs: validated StageTrace instance.
    Example: StageTrace(stage='Q0', name='normalize', feature='F5.1', status='ok')
    """

    model_config = ConfigDict(extra="forbid")

    stage: Literal["Q0", "Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "Q8"]
    name: str
    feature: str
    status: Literal["ok", "skipped", "failed"]
    duration_ms: int = 0
    summary: str = ""
    data: dict[str, Any] = Field(default_factory=dict)
    llm_calls: int = 0
    cached_calls: int = 0


_CONVERSATION_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_MAX_HISTORY_INPUT = 6
_MAX_HISTORY_KEPT = 3


# @feature X2  Turn - single previous conversation turn supplied by the client
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class Turn(BaseModel):
    """Client-supplied summary of one previous turn for follow-up condensation.

    Inputs: question, language, answer_status, short_answer, clarification_question,
    cited_refs (max 5), as_of_date, standalone_question.
    Outputs: validated Turn instance with capped text fields.
    Example: Turn(question='Fake question?', answer_status='answered')
    """

    model_config = ConfigDict(extra="forbid")

    question: str
    language: Language | None = None
    answer_status: AnswerStatus
    short_answer: str = ""
    clarification_question: str | None = None
    cited_refs: list[str] = Field(default_factory=list)
    as_of_date: str | None = None
    standalone_question: str | None = None

    _check_dates = _date_validator("as_of_date")
    _check_language = _language_validator("language", allow_none=True)

    @field_validator("question")
    @classmethod
    def _validate_question(cls, value: str) -> str:
        """Strip whitespace and enforce 1..2000 character length."""
        stripped = value.strip()
        if not stripped or len(stripped) > 2000:
            raise ValueError("question must be between 1 and 2000 characters after stripping")
        return stripped

    @field_validator("short_answer")
    @classmethod
    def _cap_short_answer(cls, value: str) -> str:
        """Truncate short_answer to 600 characters."""
        return value[:600]

    @field_validator("clarification_question")
    @classmethod
    def _cap_clarification(cls, value: str | None) -> str | None:
        """Truncate clarification_question to 300 characters when present."""
        return None if value is None else value[:300]

    @field_validator("cited_refs")
    @classmethod
    def _cap_cited_refs(cls, value: list[str]) -> list[str]:
        """Keep at most 5 non-empty cited article references."""
        return [ref.strip() for ref in value if ref.strip()][:5]

    @field_validator("standalone_question")
    @classmethod
    def _clean_standalone(cls, value: str | None) -> str | None:
        """Strip optional standalone_question and cap length at 2000 characters."""
        if value is None:
            return None
        stripped = value.strip()
        return stripped[:2000] if stripped else None


# @feature X2  AskRequest - validated API input for question answering
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class AskRequest(BaseModel):
    """Validated user request payload for POST /api/ask.

    Inputs: question (1..2000 chars stripped), optional as_of_date, language, debug,
    history (up to 6 turns; last 3 kept), conversation_id (^[A-Za-z0-9_-]{1,64}$).
    Outputs: validated AskRequest instance.
    Example: AskRequest(question='What does fake-law say?')
    """

    model_config = ConfigDict(extra="forbid")

    question: str
    as_of_date: str | None = None
    language: Language | None = None
    debug: bool = False
    history: list[Turn] = Field(default_factory=list)
    conversation_id: str | None = None
    scope_ref_keys: list[str] | None = None

    _check_dates = _date_validator("as_of_date")
    _check_language = _language_validator("language", allow_none=True)

    @field_validator("scope_ref_keys")
    @classmethod
    def _validate_scope_ref_keys(cls, value: list[str] | None) -> list[str] | None:
        """Validate optional corpus ref_key scope filter (1..10 unique canonical slugs)."""
        if value is None:
            return None
        cleaned: list[str] = []
        for raw in value:
            key = raw.strip()
            if not re.fullmatch(r"^[a-z0-9][a-z0-9-]*$", key):
                raise ValueError(f"invalid scope ref_key: {raw!r}")
            if key not in cleaned:
                cleaned.append(key)
        if len(cleaned) > 10:
            raise ValueError("scope_ref_keys accepts at most 10 legal texts")
        return cleaned or None

    @field_validator("question")
    @classmethod
    def _validate_question(cls, value: str) -> str:
        """Strip surrounding whitespace and enforce 1..2000 character length."""
        stripped = value.strip()
        if not stripped or len(stripped) > 2000:
            raise ValueError("question must be between 1 and 2000 characters after stripping")
        return stripped

    @field_validator("history")
    @classmethod
    def _validate_history(cls, value: list[Turn]) -> list[Turn]:
        """Reject more than 6 history turns and keep only the last 3 turns."""
        if len(value) > _MAX_HISTORY_INPUT:
            raise ValueError(f"history accepts at most {_MAX_HISTORY_INPUT} turns")
        return value[-_MAX_HISTORY_KEPT:]

    @field_validator("conversation_id")
    @classmethod
    def _validate_conversation_id(cls, value: str | None) -> str | None:
        """Validate optional client conversation identifier."""
        if value is None:
            return None
        if not _CONVERSATION_ID_RE.fullmatch(value):
            raise ValueError("conversation_id must match ^[A-Za-z0-9_-]{1,64}$")
        return value


# @feature X2  Answer - complete end-to-end answer response from the pipeline
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class Answer(BaseModel):
    """Full structured response returned by AnswerPipeline.run and POST /api/ask.

    Inputs: question, language, status, confidence, prose, claims, citations, traces, timings.
    Outputs: validated Answer instance.
    Example: Answer(question='Fake?', language='fr', status='refused', confidence='insufficient')
    """

    model_config = ConfigDict(extra="forbid")

    question: str
    language: Language
    status: AnswerStatus
    confidence: Confidence
    as_of_date: str | None = None
    short_answer: str = ""
    explanation: str = ""
    claims: list[VerifiedClaim] = Field(default_factory=list)
    cited_articles: list[CitedArticle] = Field(default_factory=list)
    confidence_reasons: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    derivation: list[DerivationStep] = Field(default_factory=list)
    clarification_question: str | None = None
    refusal_reason: str | None = None
    closest_articles: list[RetrievedArticle] = Field(default_factory=list)
    verification: VerificationReport | None = None
    retrieved: list[RetrievedArticle] = Field(default_factory=list)
    stages: list[StageTrace] = Field(default_factory=list)
    llm_calls: int = 0
    cached_calls: int = 0
    elapsed_ms: int = 0
    standalone_question: str | None = None
    follow_up: bool = False

    _check_dates = _date_validator("as_of_date")
    _check_language = _language_validator("language")


# @feature X2  Condition - single symbolic condition inside a RuleCard
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class Condition(BaseModel):
    """Symbolic predicate evaluated against extracted case facts by RuleEngine.

    Inputs: fact field name, comparison operator, target scalar or list of strings.
    Outputs: validated Condition instance.
    Example: Condition(field='months', op='>=', value=6)
    """

    model_config = ConfigDict(extra="forbid")

    field: str
    op: Literal["==", "!=", ">", ">=", "<", "<=", "in"]
    value: Scalar | list[str]


# @feature X2  Conclusion - symbolic conclusion assigned when a RuleCard fires
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class Conclusion(BaseModel):
    """Fact assignment produced when all conditions of a RuleCard hold.

    Inputs: target field name, scalar value, optional unit and note.
    Outputs: validated Conclusion instance.
    Example: Conclusion(field='notice_days', value=30, unit='days')
    """

    model_config = ConfigDict(extra="forbid")

    field: str
    value: Scalar
    unit: str | None = None
    note: str | None = None


# @feature X2  RuleCard - human-validated symbolic rule tied to an article version
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class RuleCard(BaseModel):
    """Declarative production rule extracted from an article version and human-validated.

    Inputs: optional id, article_version_id, name, conditions, conclusion, validated flag, notes.
    Outputs: validated RuleCard instance.
    Example: RuleCard(id=1, article_version_id=1, name='r1', conditions=[],
        conclusion=Conclusion(field='x', value=1))
    """

    model_config = ConfigDict(extra="forbid")

    id: int | None
    article_version_id: int
    name: str
    conditions: list[Condition]
    conclusion: Conclusion
    validated: bool = False
    notes: str | None = None


# @feature X2  FiredRule - record of a RuleCard that fired during forward chaining
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class FiredRule(BaseModel):
    """Record pairing a fired RuleCard with the fact values that matched it.

    Inputs: fired RuleCard and dict of matched fact scalars.
    Outputs: validated FiredRule instance.
    Example: FiredRule(rule=RuleCard(...), matched_facts={'x': 1})
    """

    model_config = ConfigDict(extra="forbid")

    rule: RuleCard
    matched_facts: dict[str, Scalar]


# @feature X2  RuleTrace - complete forward-chaining execution trace
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class RuleTrace(BaseModel):
    """Trace of forward chaining over RuleCards in Q5.

    Inputs: facts_before, facts_after, fired rules, derivation steps, missing_facts.
    Outputs: validated RuleTrace instance.
    Example: RuleTrace(facts_before={'x': 1}, facts_after={'x': 1})
    """

    model_config = ConfigDict(extra="forbid")

    facts_before: dict[str, Scalar]
    facts_after: dict[str, Scalar]
    fired: list[FiredRule] = Field(default_factory=list)
    steps: list[DerivationStep] = Field(default_factory=list)
    missing_facts: list[str] = Field(default_factory=list)


# @feature X2  DurationResult - calendar-exact duration breakdown
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class DurationResult(BaseModel):
    """Calendar-accurate elapsed duration returned by deterministic date calculators.

    Inputs: years, months, days, total_days, total_months.
    Outputs: validated DurationResult instance.
    Example: DurationResult(years=1, months=2, days=0, total_days=425, total_months=14)
    """

    model_config = ConfigDict(extra="forbid")

    years: int
    months: int
    days: int
    total_days: int
    total_months: int


# @feature X2  AmendmentOperation - parsed amendment operation targeting an article
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class AmendmentOperation(BaseModel):
    """Structured amendment operation parsed from an amending legal text.

    Inputs: kind, target_number, optional new_content, effective_date, evidence, confidence.
    Outputs: validated AmendmentOperation instance.
    Example: AmendmentOperation(kind='abrogate', target_number='10', new_content=None,
        effective_date='1995-01-01', evidence='Abroge art 10')
    """

    model_config = ConfigDict(extra="forbid")

    kind: Literal["modify", "insert", "abrogate", "complete"]
    target_number: str
    new_content: str | None
    effective_date: str | None
    evidence: str
    confidence: float = 0.0

    _check_dates = _date_validator("effective_date")


# @feature X2  ProposedRelation - candidate cross-text relation extracted from text
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class ProposedRelation(BaseModel):
    """Candidate cross-text relationship proposed before human review.

    Inputs: source/target refs, relation_type, effective_date, evidence_snippet, confidence.
    Outputs: validated ProposedRelation instance.
    Example: ProposedRelation(from_ref_key='fake-b', to_ref_key='fake-a',
        to_article_number=None, relation_type='modifies', effective_date=None,
        evidence_snippet='Modifies fake-a')
    """

    model_config = ConfigDict(extra="forbid")

    from_ref_key: str
    to_ref_key: str | None
    to_article_number: str | None
    relation_type: Literal["modifies", "abrogates", "completes", "applies", "cites"]
    effective_date: str | None
    evidence_snippet: str
    confidence: float = 0.0

    _check_dates = _date_validator("effective_date")


# @feature X2  ReviewItem - item queued for human validation in the review queue
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class ReviewItem(BaseModel):
    """Human review queue item covering relations, rule cards, tags, or boundaries.

    Inputs: kind, item_id, status, summary, evidence, optional source_page/doc_id.
    Outputs: validated ReviewItem instance.
    Example: ReviewItem(kind='relation', item_id=1, status='open', summary='Check')
    """

    model_config = ConfigDict(extra="forbid")

    kind: ReviewKind
    item_id: int
    status: Literal["open", "accepted", "rejected", "edited"]
    summary: str
    evidence: str = ""
    source_page: int | None = None
    source_document_id: int | None = None


# @feature X2  ReviewDecision - reviewer decision payload on a ReviewItem
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class ReviewDecision(BaseModel):
    """Decision submitted by a human reviewer for a queued item.

    Inputs: decision ('accept', 'reject', 'edit'), reviewer name, optional edited_text.
    Outputs: validated ReviewDecision instance.
    Example: ReviewDecision(decision='accept', reviewer='reviewer-1')
    """

    model_config = ConfigDict(extra="forbid")

    decision: Literal["accept", "reject", "edit"]
    reviewer: str
    edited_text: str | None = None


# @feature X2  GraphNode - node in the legal text citation and amendment graph
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class GraphNode(BaseModel):
    """Node representing a legal text in GraphData exports.

    Inputs: id (ref_key), label, kind, norm_rank, is_stub flag.
    Outputs: validated GraphNode instance.
    Example: GraphNode(id='fake-law', label='Fake Law', kind='loi', norm_rank=2)
    """

    model_config = ConfigDict(extra="forbid")

    id: str
    label: str
    kind: str
    norm_rank: int
    is_stub: bool = False


# @feature X2  GraphEdge - directed edge in the legal text graph
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class GraphEdge(BaseModel):
    """Directed relation edge between two legal text nodes in GraphData.

    Inputs: source, target, relation_type, status, optional effective_date.
    Outputs: validated GraphEdge instance.
    Example: GraphEdge(source='fake-b', target='fake-a', relation_type='modifies',
        status='validated')
    """

    model_config = ConfigDict(extra="forbid")

    source: str
    target: str
    relation_type: str
    status: str
    effective_date: str | None = None

    _check_dates = _date_validator("effective_date")


# @feature X2  GraphData - nodes and edges exported for graph visualization
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class GraphData(BaseModel):
    """Graph payload returned by GraphService.export and GET /api/graph.

    Inputs: lists of GraphNode and GraphEdge objects.
    Outputs: validated GraphData instance.
    Example: GraphData(nodes=[], edges=[])
    """

    model_config = ConfigDict(extra="forbid")

    nodes: list[GraphNode]
    edges: list[GraphEdge]


# @feature X2  EvalQuestion - annotated evaluation benchmark question
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class EvalQuestion(BaseModel):
    """Curated evaluation question annotated against the legal corpus.

    Inputs: external_id, question, language, level, split, expected refs, refusal flag.
    Outputs: validated EvalQuestion instance.
    Example: EvalQuestion(external_id='Q-1', question='Fake?', language='fr', level='direct')
    """

    model_config = ConfigDict(extra="forbid")

    external_id: str
    question: str
    language: Language
    level: Difficulty
    split: Literal["dev", "heldout"] = "dev"
    expected_answer: str | None = None
    expected_article_refs: list[str] = Field(default_factory=list)
    as_of_date: str | None = None
    should_refuse: bool = False
    annotated_by: str | None = None
    notes: str | None = None

    _check_dates = _date_validator("as_of_date")
    _check_language = _language_validator("language")


# @feature X2  MetricSummary - aggregate retrieval and answer evaluation metrics
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class MetricSummary(BaseModel):
    """Aggregate benchmark metrics over scorable evaluation questions.

    Inputs: n, hit_at_1, hit_at_3, hit_at_5, mrr, skipped, optional refusal/citation scores.
    Outputs: validated MetricSummary instance.
    Example: MetricSummary(n=10, hit_at_1=0.6, hit_at_3=0.8, hit_at_5=0.9, mrr=0.72)
    """

    model_config = ConfigDict(extra="forbid")

    n: int
    hit_at_1: float
    hit_at_3: float
    hit_at_5: float
    mrr: float
    skipped: int = 0
    refusal_accuracy: float | None = None
    citation_validity: float | None = None


# @feature X2  RunConfig - configuration of an offline evaluation run
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class RunConfig(BaseModel):
    """Parameters defining one evaluation run in EvalRunner.

    Inputs: name, retriever mode, split, top-k cutoff, use_llm flag, optional notes.
    Outputs: validated RunConfig instance.
    Example: RunConfig(name='baseline-bm25', retriever='bm25')
    """

    model_config = ConfigDict(extra="forbid")

    name: str
    retriever: Literal["bm25", "dense", "hybrid", "hybrid_ontology", "hybrid_graph"]
    split: Literal["dev", "heldout", "all"] = "dev"
    k: int = 10
    use_llm: bool = False
    notes: str | None = None


# @feature X2  QuestionOutcome - per-question result inside an evaluation run
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class QuestionOutcome(BaseModel):
    """Outcome recorded for a single EvalQuestion during an evaluation run.

    Inputs: external_id, status, retrieved_refs, rank_of_expected, answer/citation flags, score.
    Outputs: validated QuestionOutcome instance.
    Example: QuestionOutcome(external_id='Q-1', status='ok', retrieved_refs=['fake#1'])
    """

    model_config = ConfigDict(extra="forbid")

    external_id: str
    status: Literal["ok", "skipped", "failed"]
    retrieved_refs: list[str] = Field(default_factory=list)
    rank_of_expected: int | None = None
    answer_status: str | None = None
    citation_valid: bool | None = None
    refused: bool | None = None
    score: float | None = None


# @feature X2  RunReport - complete report emitted by EvalRunner
# @tests   backend/tests/common/test_models.py
# @demo    make demo F=X2
class RunReport(BaseModel):
    """Complete evaluation run output with outcomes, summary, and breakdowns.

    Inputs: config, outcomes, summary, llm_calls, run_id, language/level breakdowns.
    Outputs: validated RunReport instance.
    Example: RunReport(config=RunConfig(name='r', retriever='bm25'), outcomes=[],
        summary=MetricSummary(n=0, hit_at_1=0.0, hit_at_3=0.0, hit_at_5=0.0, mrr=0.0))
    """

    model_config = ConfigDict(extra="forbid")

    config: RunConfig
    outcomes: list[QuestionOutcome]
    summary: MetricSummary
    llm_calls: int = 0
    run_id: int | None = None
    by_language: dict[str, MetricSummary] = Field(default_factory=dict)
    by_level: dict[str, MetricSummary] = Field(default_factory=dict)
