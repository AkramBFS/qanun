"""API route definitions for Jurideazor backend."""

from typing import Any

from fastapi import APIRouter, HTTPException

from app.api.schemas import (
    ArticleDetailResponse,
    EvalRunRequest,
    ReviewDecisionRequest,
    ReviewItemsResponse,
)
from app.common.config import get_settings, resolve_db_path
from app.common.models import Answer, AskRequest, GraphData, ReviewItem, ReviewKind, RunReport

router = APIRouter()


# @feature X3  health_check - returns service health status and database existence
# @tests   backend/tests/test_health.py
# @demo    make demo F=X3
@router.get("/health")
def health_check() -> dict[str, Any]:
    """Return application health status, version, and database file availability.

    Inputs:
        None.

    Outputs:
        Dictionary with status string, version string, and db_exists boolean.

    Example:
        >>> response = health_check()
        >>> response["status"]
        'ok'
    """
    settings = get_settings()
    db_exists = resolve_db_path(settings).is_file()
    return {
        "status": "ok",
        "version": "0.1.0",
        "db_exists": db_exists,
    }


# @feature F5.5  ask_question - executes Q0..Q8 QA pipeline on a question request
# @tests   backend/tests/test_api_contract.py
# @demo    make demo F=F5.5
@router.post("/ask", response_model=Answer)
def ask_question(body: AskRequest) -> Answer:
    """Answer a legal question with citations, timeline context and optional debug trace.

    Inputs: AskRequest body with question, optional as_of_date, language and debug flag.
    Outputs: Answer payload (currently 501 stub until F5.5 wiring lands).
    Example: POST /api/ask -> 501 not implemented yet
    """
    raise HTTPException(status_code=501, detail="not implemented yet")


# @feature F6.2  get_article_detail - returns versions, relations and as-of lookup
# @tests   backend/tests/test_api_contract.py
# @demo    make demo F=F6.2
@router.get("/article/{ref_key}/{number}", response_model=ArticleDetailResponse)
def get_article_detail(
    ref_key: str,
    number: str,
    as_of: str | None = None,
) -> ArticleDetailResponse:
    """Return article versions, graph relations and optional as_of status for ref_key#number.

    Inputs: path ref_key and article number plus optional as_of ISO date query string.
    Outputs: ArticleDetailResponse (currently 501 stub).
    Example: GET /api/article/fake-law/33?as_of=2025-01-01
    """
    raise HTTPException(status_code=501, detail="not implemented yet")


# @feature F6.4  get_graph - exports legal text graph filtered by text and date
# @tests   backend/tests/test_api_contract.py
# @demo    make demo F=F6.4
@router.get("/graph", response_model=GraphData)
def get_graph(ref_key: str | None = None, as_of: str | None = None) -> GraphData:
    """Export legal text nodes and relation edges optionally filtered by ref_key and as_of.

    Inputs: optional ref_key and optional ISO date as_of query parameters.
    Outputs: GraphData payload (currently 501 stub).
    Example: GET /api/graph?ref_key=fake-law
    """
    raise HTTPException(status_code=501, detail="not implemented yet")


# @feature F7.2  run_evaluation - runs an evaluation benchmark configuration
# @tests   backend/tests/test_api_contract.py
# @demo    make demo F=F7.2
@router.post("/eval/run", response_model=RunReport)
def run_evaluation(body: EvalRunRequest) -> RunReport:
    """Run an offline evaluation benchmark and optionally store results in SQLite.

    Inputs: EvalRunRequest with RunConfig and persistence flag.
    Outputs: RunReport summary and outcomes (currently 501 stub).
    Example: POST /api/eval/run -> 501 not implemented yet
    """
    raise HTTPException(status_code=501, detail="not implemented yet")


# @feature F2.6  list_review_items - lists human review queue items and progress counts
# @tests   backend/tests/test_api_contract.py
# @demo    make demo F=F2.6
@router.get("/review/items", response_model=ReviewItemsResponse)
def list_review_items(
    kind: ReviewKind | None = None,
    status: str = "open",
    limit: int = 50,
) -> ReviewItemsResponse:
    """List review queue items by kind and status alongside per-kind completion counts.

    Inputs: optional ReviewKind filter, status string, maximum item limit.
    Outputs: ReviewItemsResponse (currently 501 stub).
    Example: GET /api/review/items?kind=relation&status=open
    """
    raise HTTPException(status_code=501, detail="not implemented yet")


# @feature F2.6  submit_review_decision - records accept, reject or edit decision
# @tests   backend/tests/test_api_contract.py
# @demo    make demo F=F2.6
@router.post("/review/{kind}/{item_id}", response_model=ReviewItem)
def submit_review_decision(
    kind: ReviewKind,
    item_id: int,
    body: ReviewDecisionRequest,
) -> ReviewItem:
    """Record a reviewer decision for an item in the review queue.

    Inputs: path ReviewKind and item_id plus ReviewDecisionRequest body.
    Outputs: updated ReviewItem (currently 501 stub).
    Example: POST /api/review/relation/1 -> 501 not implemented yet
    """
    raise HTTPException(status_code=501, detail="not implemented yet")
