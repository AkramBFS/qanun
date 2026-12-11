"""Request and response Pydantic schemas used exclusively by the REST API."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.common.models import (
    ArticleVersionView,
    ReviewDecision,
    ReviewItem,
    RunConfig,
    TextRelationView,
    VersionLookup,
)


# @feature X3  HealthResponse - REST payload reporting DB and index readiness (E24)
# @tests   backend/tests/test_health.py
# @demo    make demo F=X3
class HealthResponse(BaseModel):
    """API health response reporting database lock status and search index readiness.

    Inputs: status, version, db flags, index flags, counts and optional warning keys.
    Outputs: validated HealthResponse model.
    Example: HealthResponse(status="ok", version="0.1.0", db_exists=True, db_locked=False,
        keyword_index_ok=True, meaning_index_ok=True)
    """

    model_config = ConfigDict(extra="forbid")

    status: Literal["ok", "degraded", "unavailable"]
    version: str
    db_exists: bool
    db_locked: bool
    db_error: str | None = None
    keyword_index_ok: bool
    meaning_index_ok: bool
    legal_texts: int = 0
    article_versions: int = 0
    fts_rows: int = 0
    llm_real_calls: int = 0
    embedding_models: dict[str, int] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)


# @feature X2  ArticleDetailResponse - REST payload for an article timeline and relations
# @tests   backend/tests/test_api_contract.py
# @demo    make demo F=X2
class ArticleDetailResponse(BaseModel):
    """API response bundling all versions, relations and optional lookup for an article.

    Inputs: canonical ref, chronological versions, relations, optional VersionLookup.
    Outputs: validated ArticleDetailResponse model.
    Example: ArticleDetailResponse(ref="fake-law#33", versions=[], relations=[])
    """

    model_config = ConfigDict(extra="forbid")

    ref: str
    versions: list[ArticleVersionView]
    relations: list[TextRelationView]
    lookup: VersionLookup | None = None


# @feature X2  EvalRunRequest - REST payload triggering an evaluation benchmark run
# @tests   backend/tests/test_api_contract.py
# @demo    make demo F=X2
class EvalRunRequest(BaseModel):
    """API request payload configuring an evaluation run and persistence toggle.

    Inputs: RunConfig specification and store boolean flag.
    Outputs: validated EvalRunRequest model.
    Example: EvalRunRequest(config=RunConfig(name="dev-bm25", retriever="bm25"), store=True)
    """

    model_config = ConfigDict(extra="forbid")

    config: RunConfig
    store: bool = True


# @feature X2  ReviewItemsResponse - REST payload listing review items and progress counts
# @tests   backend/tests/test_api_contract.py
# @demo    make demo F=X2
class ReviewItemsResponse(BaseModel):
    """API response returning filtered review queue items and aggregate progress counts.

    Inputs: list of ReviewItem records and nested per-kind status counts dictionary.
    Outputs: validated ReviewItemsResponse model.
    Example: ReviewItemsResponse(items=[], progress={"relation": {"open": 0}})
    """

    model_config = ConfigDict(extra="forbid")

    items: list[ReviewItem]
    progress: dict[str, dict[str, int]] = Field(default_factory=dict)


# @feature X2  ReviewDecisionRequest - REST payload submitting a human review decision
# @tests   backend/tests/test_api_contract.py
# @demo    make demo F=X2
class ReviewDecisionRequest(BaseModel):
    """API request wrapping a reviewer's accept, reject or edit decision.

    Inputs: ReviewDecision payload.
    Outputs: validated ReviewDecisionRequest model.
    Example: ReviewDecisionRequest(decision=ReviewDecision(decision="accept", reviewer="s"))
    """

    model_config = ConfigDict(extra="forbid")

    decision: ReviewDecision


# @feature F7.2  EvalRunSummary - summary metadata row for one stored evaluation run
# @tests   backend/tests/api/test_endpoints.py
# @demo    make demo F=F7.2
class EvalRunSummary(BaseModel):
    """Summary metadata and outcome counts for a persisted evaluation run.

    Inputs: run id, timestamp, split, config dict, call count and result status totals.
    Outputs: validated EvalRunSummary model.
    Example: EvalRunSummary(id=1, started_at="2026-01-01T00:00:00Z")
    """

    model_config = ConfigDict(extra="forbid")

    id: int
    started_at: str
    split: str | None = None
    config: dict[str, Any] = Field(default_factory=dict)
    llm_calls: int = 0
    notes: str | None = None
    total_questions: int = 0
    ok_count: int = 0
    skipped_count: int = 0
    failed_count: int = 0


# @feature F7.2  EvalRunsListResponse - paginated list of saved evaluation runs
# @tests   backend/tests/api/test_endpoints.py
# @demo    make demo F=F7.2
class EvalRunsListResponse(BaseModel):
    """API response wrapping ordered evaluation run summaries.

    Inputs: list of EvalRunSummary models ordered newest first.
    Outputs: validated EvalRunsListResponse model.
    Example: EvalRunsListResponse(runs=[])
    """

    model_config = ConfigDict(extra="forbid")

    runs: list[EvalRunSummary]


# @feature X2  SourceSummary - registered legal source entry with document count
# @tests   backend/tests/api/test_endpoints.py
# @demo    make demo F=X2
class SourceSummary(BaseModel):
    """Metadata summary for one configured collection source.

    Inputs: source id, name, optional URL/licence/robots/notes, and ingested document count.
    Outputs: validated SourceSummary model.
    Example: SourceSummary(id=1, name="JORADP", document_count=10)
    """

    model_config = ConfigDict(extra="forbid")

    id: int
    name: str
    base_url: str | None = None
    licence: str | None = None
    robots_allowed: int | None = None
    notes: str | None = None
    document_count: int = 0


# @feature X2  CorpusStatsResponse - corpus inventory, index sizes and source breakdown
# @tests   backend/tests/api/test_endpoints.py
# @demo    make demo F=X2
class CorpusStatsResponse(BaseModel):
    """API response aggregating corpus counts, index readiness sizes and sources.

    Inputs: table totals, in-force/abrogated counts, index counts and source summaries.
    Outputs: validated CorpusStatsResponse model.
    Example: CorpusStatsResponse(sources=1, source_documents=1, legal_texts=1, structural_units=0,
        articles=1, article_versions=1, versions_in_force=1, abrogated_articles=0,
        text_relations=0, fts_rows=1)
    """

    model_config = ConfigDict(extra="forbid")

    sources: int
    source_documents: int
    legal_texts: int
    structural_units: int
    articles: int
    article_versions: int
    versions_in_force: int
    abrogated_articles: int
    text_relations: int
    fts_rows: int
    embedding_models: dict[str, int] = Field(default_factory=dict)
    kinds: dict[str, int] = Field(default_factory=dict)
    languages: dict[str, int] = Field(default_factory=dict)
    source_list: list[SourceSummary] = Field(default_factory=list)


# @feature X2  LegalTextSummary - summary row for one legal text in corpus listings
# @tests   backend/tests/api/test_endpoints.py
# @demo    make demo F=X2
class LegalTextSummary(BaseModel):
    """Catalog summary for a single legal text record.

    Inputs: identifiers, kind, date, title, norm rank, flags, JO issue and article count.
    Outputs: validated LegalTextSummary model.
    Example: LegalTextSummary(id=1, ref_key="loi-90-11", kind="loi", title="Loi", norm_rank=2,
        is_interpretation=False, is_consolidated=True, is_stub=False, language="fr",
        article_count=1)
    """

    model_config = ConfigDict(extra="forbid")

    id: int
    ref_key: str
    kind: str
    number: str | None = None
    date_signed: str | None = None
    title: str
    norm_rank: int
    is_interpretation: bool
    is_consolidated: bool
    is_stub: bool
    source_document_id: int | None = None
    language: str
    jo_year: int | None = None
    jo_number: str | None = None
    article_count: int


# @feature X2  CorpusTextsResponse - paginated listing of legal texts in the corpus
# @tests   backend/tests/api/test_endpoints.py
# @demo    make demo F=X2
class CorpusTextsResponse(BaseModel):
    """API response wrapping paginated legal text catalog entries.

    Inputs: matching items slice, total matching count, limit and offset.
    Outputs: validated CorpusTextsResponse model.
    Example: CorpusTextsResponse(items=[], total=0, limit=50, offset=0)
    """

    model_config = ConfigDict(extra="forbid")

    items: list[LegalTextSummary]
    total: int
    limit: int
    offset: int


# @feature X2  StructuralUnitView - ordered structural heading node inside a legal text
# @tests   backend/tests/api/test_endpoints.py
# @demo    make demo F=X2
class StructuralUnitView(BaseModel):
    """One hierarchical heading node (titre, chapitre, section) of a legal text.

    Inputs: id, optional parent_id, integer hierarchy level, label and order_idx.
    Outputs: validated StructuralUnitView model.
    Example: StructuralUnitView(id=1, level=1, label="Chapitre I", order_idx=0)
    """

    model_config = ConfigDict(extra="forbid")

    id: int
    parent_id: int | None = None
    level: int
    label: str
    order_idx: int


# @feature X2  ArticleListItem - ordered article entry within a legal text detail view
# @tests   backend/tests/api/test_endpoints.py
# @demo    make demo F=X2
class ArticleListItem(BaseModel):
    """Compact article entry returned as part of a legal text's table of contents.

    Inputs: article id, canonical ref, number, abrogation info, version summary, heading_path.
    Outputs: validated ArticleListItem model.
    Example: ArticleListItem(id=1, ref="loi-90-11#1", number="1", is_abrogated=False,
        version_count=1)
    """

    model_config = ConfigDict(extra="forbid")

    id: int
    ref: str
    number: str
    is_abrogated: bool
    abrogated_on: str | None = None
    version_count: int
    latest_version_id: int | None = None
    latest_language: str | None = None
    latest_valid_from: str | None = None
    latest_valid_to: str | None = None
    heading_path: list[str] = Field(default_factory=list)


# @feature X2  LegalTextDetailResponse - full structural reading view for one legal text
# @tests   backend/tests/api/test_endpoints.py
# @demo    make demo F=X2
class LegalTextDetailResponse(BaseModel):
    """Full corpus reader response for one legal text with structure, articles and relations.

    Inputs: LegalTextSummary, source metadata, units, ordered articles and text relations.
    Outputs: validated LegalTextDetailResponse model.
    Example: LegalTextDetailResponse(text=LegalTextSummary(id=1, ref_key="loi-90-11", kind="loi",
        title="Loi", norm_rank=2, is_interpretation=False, is_consolidated=True, is_stub=False,
        language="fr", article_count=0))
    """

    model_config = ConfigDict(extra="forbid")

    text: LegalTextSummary
    source_url: str | None = None
    sha256: str | None = None
    extraction_method: str | None = None
    page_count: int | None = None
    source_document_title: str | None = None
    preamble: str | None = None
    closing: str | None = None
    notes: str | None = None
    structural_units: list[StructuralUnitView] = Field(default_factory=list)
    articles: list[ArticleListItem] = Field(default_factory=list)
    relations: list[TextRelationView] = Field(default_factory=list)


# @feature F1.5  CollectRunRequest - REST payload requesting a collection pipeline run
# @tests   backend/tests/api/test_endpoints.py
# @demo    make demo F=F1.5
class CollectRunRequest(BaseModel):
    """API request triggering corpus collection from registered sources.

    Inputs: optional source code filter and dry_run boolean toggle.
    Outputs: validated CollectRunRequest model.
    Example: CollectRunRequest(source="joradp", dry_run=True)
    """

    model_config = ConfigDict(extra="forbid")

    source: str | None = None
    dry_run: bool = False


# @feature F1.5  CollectRunResponse - REST payload summarizing a collection pipeline run
# @tests   backend/tests/api/test_endpoints.py
# @demo    make demo F=F1.5
class CollectRunResponse(BaseModel):
    """API response summarizing documents handled by a collection run.

    Inputs: run status string, optional source name and processed document count.
    Outputs: validated CollectRunResponse model.
    Example: CollectRunResponse(status="ok", source="joradp", documents_processed=0)
    """

    model_config = ConfigDict(extra="forbid")

    status: str
    source: str | None = None
    documents_processed: int = 0


# @feature F6.1  ArticleSearchItem - autocomplete summary for one matching article
# @tests   backend/tests/api/test_endpoints.py
# @demo    make demo F=F6.1
class ArticleSearchItem(BaseModel):
    """Single article hit returned by GET /api/articles command palette autocomplete.

    Inputs: canonical ref, ref_key, number, text_title, norm_rank, language, snippet, version_count.
    Outputs: validated ArticleSearchItem model.
    Example: ArticleSearchItem(ref="loi-90-11#41", ref_key="loi-90-11", number="41", ...)
    """

    model_config = ConfigDict(extra="forbid")

    ref: str
    ref_key: str
    number: str
    text_title: str
    norm_rank: int
    language: str
    snippet: str = ""
    version_count: int = 1


# @feature F6.1  ArticleSearchResponse - REST payload for article search autocomplete
# @tests   backend/tests/api/test_endpoints.py
# @demo    make demo F=F6.1
class ArticleSearchResponse(BaseModel):
    """API response wrapping matching articles for command palette autocomplete.

    Inputs: items list and total count.
    Outputs: validated ArticleSearchResponse model.
    Example: ArticleSearchResponse(items=[], total=0)
    """

    model_config = ConfigDict(extra="forbid")

    items: list[ArticleSearchItem] = Field(default_factory=list)
    total: int = 0
