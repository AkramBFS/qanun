"""API route definitions for Jurideazor backend."""

from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Response

from app.api.deps import get_eval_runner, get_pipeline
from app.api.schemas import (
    ArticleDetailResponse,
    EvalRunRequest,
    ReviewDecisionRequest,
    ReviewItemsResponse,
)
from app.common.config import get_settings, resolve_db_path
from app.common.db import connect
from app.common.models import (
    Answer,
    AskRequest,
    GraphData,
    ReviewItem,
    ReviewKind,
    RunReport,
    StageTrace,
)
from app.common.repository import (
    fetch_article_versions,
    fetch_text_relations_for_article,
    fetch_version_views,
    list_qa_tests,
    resolve_article_ref,
)
from app.common.temporal import parse_iso_date
from app.common.textutil import detect_personal_data
from app.f5_reasoning.pipeline import AnswerPipeline
from app.f7_eval.runner import EvalRunner

router = APIRouter()

_PUBLIC_STAGE_DATA_KEYS = frozenset(
    {
        "model_name",
        "cache_hit",
        "prompt_file",
        "schema_name",
        "repair_attempts",
        "personal_data_warning",
        "personal_data_categories",
    }
)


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


def _attach_pii_flag(answer: Answer, categories: list[str]) -> Answer:
    """Add an E22 personal-data warning limitation and Q0 flag without echoing PII."""
    banner = (
        f"Personal data detected ({', '.join(categories)}); avoid sharing personal "
        "identifiers with external model providers (E22)."
    )
    limitations = list(answer.limitations)
    if banner not in limitations:
        limitations.insert(0, banner)
    stages = [
        (
            tr.model_copy(
                update={
                    "data": {
                        **tr.data,
                        "personal_data_warning": True,
                        "personal_data_categories": list(categories),
                    }
                }
            )
            if tr.stage == "Q0"
            else tr
        )
        for tr in answer.stages
    ]
    return answer.model_copy(update={"limitations": limitations, "stages": stages})


def _filter_stage_traces(stages: list[StageTrace], *, debug: bool) -> list[StageTrace]:
    """Keep full trace data in debug mode; otherwise keep only public B-002/E22 keys."""
    if debug:
        return stages
    return [
        tr.model_copy(
            update={"data": {k: v for k, v in tr.data.items() if k in _PUBLIC_STAGE_DATA_KEYS}}
        )
        for tr in stages
    ]


# @feature F5.5  ask_question - executes Q0..Q8 QA pipeline on a question request
# @tests   backend/tests/test_api_contract.py
# @demo    make demo F=F5.5
@router.post("/ask", response_model=Answer)
def ask_question(
    body: AskRequest,
    response: Response,
    pipeline: Annotated[AnswerPipeline, Depends(get_pipeline)],
) -> Answer:
    """Answer a legal question in any language with E22 PII warning and public B-002 telemetry.

    Inputs: AskRequest body, FastAPI Response for E22 headers, injected AnswerPipeline.
    Outputs: Answer payload; exposes public B-002/E22 trace keys or full data when debug=True.
    Example: POST /api/ask -> 200 Answer
    """
    pii = detect_personal_data(body.question)
    response.headers["X-Personal-Data-Warning"] = "true" if pii else "false"
    if pii:
        response.headers["X-Personal-Data-Categories"] = ",".join(pii)
    answer = pipeline.run(body)
    if pii:
        answer = _attach_pii_flag(answer, pii)
    return answer.model_copy(
        update={"stages": _filter_stage_traces(answer.stages, debug=body.debug)}
    )


def _load_article_detail(db_path: Path, ref_key: str, number: str) -> ArticleDetailResponse:
    """Query ordered article versions and incoming text relations for ref_key#number."""
    if "#" in ref_key or "#" in number:
        raise HTTPException(status_code=404, detail="unknown article")
    ref = f"{ref_key}#{number}"
    conn = connect(db_path)
    try:
        article_id = resolve_article_ref(conn, ref)
        if article_id is None:
            raise HTTPException(status_code=404, detail="unknown article")
        v_ids = [int(row["id"]) for row in fetch_article_versions(conn, article_id)]
        versions = fetch_version_views(conn, v_ids)
        relations = fetch_text_relations_for_article(conn, article_id)
        return ArticleDetailResponse(ref=ref, versions=versions, relations=relations, lookup=None)
    finally:
        conn.close()


# @feature F6.2  get_article_detail - returns versions, relations and as-of lookup
# @tests   backend/tests/test_api_contract.py
# @demo    make demo F=F6.2
@router.get("/article/{ref_key}/{number}", response_model=ArticleDetailResponse)
def get_article_detail(
    ref_key: str,
    number: str,
    as_of: str | None = None,
) -> ArticleDetailResponse:
    """Return article versions and incoming relations for ref_key#number.

    Inputs: path ref_key and article number plus optional as_of ISO date query string
        (validated via parse_iso_date, currently unused until F3.3 VersionManager lands).
    Outputs: ArticleDetailResponse with lookup=None.
    Example: GET /api/article/fake-law/33?as_of=2025-01-01
    """
    if as_of is not None:
        try:
            parse_iso_date(as_of)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    db_path = resolve_db_path(get_settings())
    if not db_path.is_file():
        raise HTTPException(status_code=503, detail="database not initialized")
    return _load_article_detail(db_path, ref_key, number)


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
def run_evaluation(
    body: EvalRunRequest,
    runner: Annotated[EvalRunner, Depends(get_eval_runner)],
) -> RunReport:
    """Run an offline evaluation benchmark and optionally store results in SQLite.

    Inputs: EvalRunRequest with RunConfig and store toggle plus injected EvalRunner.
    Outputs: RunReport summary and per-question outcomes (with run_id when stored).
    Example: POST /api/eval/run -> 200 RunReport
    """
    if not runner.db_path.is_file():
        raise HTTPException(status_code=503, detail="database not initialized")
    conn = connect(runner.db_path)
    try:
        db_split = None if body.config.split == "all" else body.config.split
        questions = list_qa_tests(conn, split=db_split)
    finally:
        conn.close()
    if not questions:
        raise HTTPException(status_code=400, detail="no evaluation questions loaded in qa_test")
    try:
        report = runner.run_all(body.config, questions)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if body.store:
        run_id = runner.store(report)
        report = report.model_copy(update={"run_id": run_id})
    return report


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
