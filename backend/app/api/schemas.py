"""Request and response Pydantic schemas used exclusively by the REST API."""

from pydantic import BaseModel, ConfigDict, Field

from app.common.models import (
    ArticleVersionView,
    ReviewDecision,
    ReviewItem,
    RunConfig,
    TextRelationView,
    VersionLookup,
)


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
