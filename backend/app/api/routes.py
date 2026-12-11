"""API route definitions for Jurideazor backend."""

import inspect
import json
import queue
import threading
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi import Path as FastAPIPath
from fastapi.responses import StreamingResponse

from app.api.deps import (
    get_collection_pipeline,
    get_eval_runner,
    get_graph_service,
    get_pipeline,
    get_review_queue,
    get_version_manager,
)
from app.api.schemas import (
    ArticleDetailResponse,
    ArticleListItem,
    ArticleSearchItem,
    ArticleSearchResponse,
    CollectRunRequest,
    CollectRunResponse,
    CorpusStatsResponse,
    CorpusTextsResponse,
    EvalRunRequest,
    EvalRunsListResponse,
    EvalRunSummary,
    HealthResponse,
    LegalTextDetailResponse,
    LegalTextSummary,
    ReviewDecisionRequest,
    ReviewItemsResponse,
    SourceSummary,
    StructuralUnitView,
)
from app.common.app_logging import sanitize_log_text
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
    VersionDiff,
)
from app.common.repository import (
    REF_KEY_PATTERN,
    fetch_article_versions,
    fetch_corpus_stats,
    fetch_legal_text_by_ref,
    fetch_source_document,
    fetch_text_relations_for_article,
    fetch_text_relations_for_text,
    fetch_version_views,
    inspect_db_health,
    list_articles_for_text,
    list_legal_texts,
    list_qa_tests,
    list_sources,
    list_structural_units,
    resolve_article_ref,
    search_articles_autocomplete,
)
from app.common.temporal import parse_iso_date
from app.common.textutil import detect_personal_data
from app.f1_collect.collection_pipeline import CollectionPipeline
from app.f2_structure.review_queue import ReviewQueue
from app.f3_versions.version_manager import VersionManager
from app.f3_versions.word_diff import compute_word_diff
from app.f4_retrieval.graph import GraphService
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
        "question_language",
        "reply_language",
        "language_fallback",
        "search_query",
        "translated",
        "translation_cached",
        "translation_fallback",
        "translation_fallback_reason",
        "standalone",
        "method",
        "follow_up",
    }
)


def _not_available(feature: str, owner: str) -> HTTPException:
    """Build a structured HTTP 501 response naming the blocking feature and owner."""
    return HTTPException(
        status_code=501,
        detail={
            "status": "not_available",
            "feature": feature,
            "owner": owner,
            "message": f"not available yet, waiting for {feature}",
        },
    )


def _require_db_path() -> Path:
    """Resolve the active SQLite database path or raise HTTP 503 if not initialized."""
    db_path = resolve_db_path(get_settings())
    if not db_path.is_file():
        raise HTTPException(status_code=503, detail="database not initialized")
    return db_path


def _health_warnings_and_status(
    probe: dict[str, Any],
) -> tuple[Literal["ok", "degraded", "unavailable"], list[str]]:
    """Derive E24 warnings list and overall health status from an inspect_db_health dict."""
    warnings: list[str] = []
    if not probe["db_exists"]:
        warnings.append("database_missing")
    if probe["db_locked"]:
        warnings.append("database_locked")
    if probe["db_error"]:
        warnings.append("database_error")
    if probe["db_exists"] and not probe["db_locked"] and not probe["db_error"]:
        if not probe["keyword_index_ok"]:
            warnings.append("missing_keyword_index")
        if not probe["meaning_index_ok"]:
            warnings.append("missing_meaning_index")
    if probe["db_locked"] or probe["db_error"]:
        return "unavailable", warnings
    if not probe["db_exists"] or not probe["keyword_index_ok"] or not probe["meaning_index_ok"]:
        return "degraded", warnings
    return "ok", warnings


# @feature X3  health_check - returns service health, lock state and index readiness (E24)
# @tests   backend/tests/test_health.py
# @demo    make demo F=X3
@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Return service health status, DB lock state, and keyword/meaning index readiness.

    Inputs: none.
    Outputs: HealthResponse payload (reports ok, degraded, or unavailable per E24).
    Example: GET /api/health -> 200 HealthResponse
    """
    probe = inspect_db_health(resolve_db_path(get_settings()))
    status, warnings = _health_warnings_and_status(probe)
    return HealthResponse(
        status=status,
        version="0.1.0",
        db_exists=bool(probe["db_exists"]),
        db_locked=bool(probe["db_locked"]),
        db_error=probe["db_error"],
        keyword_index_ok=bool(probe["keyword_index_ok"]),
        meaning_index_ok=bool(probe["meaning_index_ok"]),
        legal_texts=int(probe["legal_texts"]),
        article_versions=int(probe["article_versions"]),
        fts_rows=int(probe["fts_rows"]),
        llm_real_calls=int(probe["llm_real_calls"]),
        embedding_models=dict(probe["embedding_models"]),
        warnings=warnings,
    )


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


def _detect_request_pii(body: AskRequest) -> list[str]:
    """Detect E22 personal-data categories across the question and all history questions."""
    categories: list[str] = list(detect_personal_data(body.question))
    for turn in body.history:
        categories.extend(detect_personal_data(turn.question))
    return list(dict.fromkeys(categories))


def _filter_stage_dict(trace: dict[str, Any], *, debug: bool) -> dict[str, Any]:
    """Filter a serialized StageTrace dictionary to public keys unless debug=True."""
    if debug:
        return trace
    raw_data = trace.get("data")
    public_data = (
        {k: v for k, v in raw_data.items() if k in _PUBLIC_STAGE_DATA_KEYS}
        if isinstance(raw_data, dict)
        else {}
    )
    return {**trace, "data": public_data}


def _invoke_pipeline(pipeline: AnswerPipeline, body: AskRequest, on_event: Any) -> Answer:
    """Invoke pipeline.run passing on_event when supported by the injected implementation."""
    params = inspect.signature(pipeline.run).parameters
    if "on_event" in params:
        return pipeline.run(body, on_event=on_event)
    return pipeline.run(body)


def _stream_ask_events(body: AskRequest, pipeline: AnswerPipeline, pii: list[str]) -> Iterator[str]:
    """Run pipeline in a worker thread and yield NDJSON stage and terminal events."""
    events: queue.Queue[dict[str, Any] | None] = queue.Queue()

    def _on_event(event: dict[str, Any]) -> None:
        if event.get("type") == "stage" and isinstance(event.get("trace"), dict):
            event = {**event, "trace": _filter_stage_dict(event["trace"], debug=body.debug)}
        events.put(event)

    def _worker() -> None:
        try:
            answer = _invoke_pipeline(pipeline, body, _on_event)
            if pii:
                answer = _attach_pii_flag(answer, pii)
            filtered = answer.model_copy(
                update={"stages": _filter_stage_traces(answer.stages, debug=body.debug)}
            )
            events.put({"type": "answer", "answer": filtered.model_dump(mode="json")})
        except Exception as exc:
            detail = sanitize_log_text(str(exc) or type(exc).__name__)
            events.put({"type": "error", "detail": detail})
        finally:
            events.put(None)

    threading.Thread(target=_worker, daemon=True).start()
    while True:
        item = events.get()
        if item is None:
            break
        yield json.dumps(item, ensure_ascii=False) + "\n"


# @feature F5.5  ask_question_stream - streams NDJSON stage events and final Answer
# @tests   backend/tests/test_api_contract.py
# @demo    make demo F=F5.5
@router.post("/ask/stream")
def ask_question_stream(
    body: AskRequest,
    pipeline: Annotated[AnswerPipeline, Depends(get_pipeline)],
) -> StreamingResponse:
    """Stream live Q0..Q8 stage events and final Answer as application/x-ndjson.

    Known limitation: the synchronous pipeline executes in a background worker thread; if
    the client disconnects early, the in-flight run may finish in the background.
    Inputs: AskRequest body, injected AnswerPipeline.
    Outputs: StreamingResponse (application/x-ndjson) with E22 PII and no-cache headers.
    Example: POST /api/ask/stream -> NDJSON lines ending with {"type":"answer",...}
    """
    pii = _detect_request_pii(body)
    headers = {
        "X-Personal-Data-Warning": "true" if pii else "false",
        "Cache-Control": "no-cache",
        "X-Accel-Buffering": "no",
    }
    if pii:
        headers["X-Personal-Data-Categories"] = ",".join(pii)
    return StreamingResponse(
        _stream_ask_events(body, pipeline, pii),
        media_type="application/x-ndjson",
        headers=headers,
    )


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
    pii = _detect_request_pii(body)
    response.headers["X-Personal-Data-Warning"] = "true" if pii else "false"
    if pii:
        response.headers["X-Personal-Data-Categories"] = ",".join(pii)
    answer = pipeline.run(body)
    if pii:
        answer = _attach_pii_flag(answer, pii)
    return answer.model_copy(
        update={"stages": _filter_stage_traces(answer.stages, debug=body.debug)}
    )


def _load_article_detail(
    db_path: Path,
    ref_key: str,
    number: str,
    as_of: str | None,
    vm: VersionManager,
) -> ArticleDetailResponse:
    """Query ordered article versions, text relations, and F3.3 as-of lookup."""
    if "#" in ref_key or "#" in number:
        raise HTTPException(status_code=404, detail="unknown article")
    ref = f"{ref_key}#{number}"
    with closing(connect(db_path)) as conn:
        article_id = resolve_article_ref(conn, ref)
        if article_id is None:
            raise HTTPException(status_code=404, detail="unknown article")
        v_ids = [int(row["id"]) for row in fetch_article_versions(conn, article_id)]
        versions = fetch_version_views(conn, v_ids)
        relations = fetch_text_relations_for_article(conn, article_id)
    try:
        lookup = vm.as_of(ref, on=as_of)
    except NotImplementedError:
        lookup = None
    return ArticleDetailResponse(ref=ref, versions=versions, relations=relations, lookup=lookup)


# @feature F6.2  get_article_detail - returns versions, relations and as-of lookup
# @tests   backend/tests/test_api_contract.py
# @demo    make demo F=F6.2
@router.get("/article/{ref_key}/{number}", response_model=ArticleDetailResponse)
def get_article_detail(
    ref_key: str,
    number: str,
    vm: Annotated[VersionManager, Depends(get_version_manager)],
    as_of: str | None = None,
) -> ArticleDetailResponse:
    """Return article versions, incoming relations, and F3.3 VersionLookup for ref_key#number.

    Inputs: path ref_key and article number, optional ISO date as_of, injected VersionManager.
    Outputs: ArticleDetailResponse with real VersionLookup when F3.3 is available.
    Example: GET /api/article/fake-law/33?as_of=2025-01-01
    """
    if as_of is not None:
        try:
            parse_iso_date(as_of)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _load_article_detail(_require_db_path(), ref_key, number, as_of, vm)


# @feature F3.4  get_article_diff - compares two versions of the same article word by word
# @tests   backend/tests/api/test_endpoints.py
# @demo    make demo F=F3.4
@router.get("/article/{ref_key}/{number}/diff", response_model=VersionDiff)
def get_article_diff(
    ref_key: str,
    number: str,
    vm: Annotated[VersionManager, Depends(get_version_manager)],
    from_version_id: int = Query(..., gt=0),
    to_version_id: int = Query(..., gt=0),
) -> VersionDiff:
    """Compute word-level VersionDiff between two version IDs of ref_key#number.

    Inputs: path ref_key and article number, positive from/to version IDs, VersionManager.
    Outputs: VersionDiff with equal/insert/delete segments.
    Example: GET /api/article/fake-law/33/diff?from_version_id=1&to_version_id=2
    """
    if "#" in ref_key or "#" in number:
        raise HTTPException(status_code=404, detail="unknown article")
    db_path = _require_db_path()
    with closing(connect(db_path)) as conn:
        article_id = resolve_article_ref(conn, f"{ref_key}#{number}")
        if article_id is None:
            raise HTTPException(status_code=404, detail="unknown article")
        valid_ids = {int(r["id"]) for r in fetch_article_versions(conn, article_id)}
    if from_version_id not in valid_ids or to_version_id not in valid_ids:
        raise HTTPException(status_code=400, detail="version id does not belong to this article")
    try:
        return vm.diff(from_version_id, to_version_id)
    except NotImplementedError as exc:
        raise _not_available("F3.4", "Anas") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# @feature F3.4  get_versions_diff - compares any two stored article versions word by word
# @tests   backend/tests/api/test_endpoints.py
# @demo    make demo F=F3.4
@router.get("/diff", response_model=VersionDiff)
def get_versions_diff(
    from_version_id: int = Query(..., gt=0),
    to_version_id: int = Query(..., gt=0),
) -> VersionDiff:
    """Compute word-level VersionDiff between any two article versions (including cross-text).

    Inputs: positive from_version_id and to_version_id query parameters.
    Outputs: VersionDiff with equal/insert/delete segments; 404 if either version is absent.
    Example: GET /api/diff?from_version_id=29&to_version_id=180
    """
    db_path = _require_db_path()
    with closing(connect(db_path)) as conn:
        views = fetch_version_views(conn, [from_version_id, to_version_id])
    by_id = {v.version_id: v for v in views}
    for vid in (from_version_id, to_version_id):
        if vid not in by_id:
            raise HTTPException(status_code=404, detail=f"unknown version id: {vid}")
    old_v, new_v = by_id[from_version_id], by_id[to_version_id]
    segments, inserted, deleted = compute_word_diff(old_v.content, new_v.content)
    return VersionDiff(
        from_version_id=from_version_id,
        to_version_id=to_version_id,
        segments=segments,
        inserted_words=inserted,
        deleted_words=deleted,
    )


# @feature F6.4  get_graph - exports legal text graph filtered by text and date
# @tests   backend/tests/test_api_contract.py
# @demo    make demo F=F6.4
@router.get("/graph", response_model=GraphData)
def get_graph(
    graph: Annotated[GraphService, Depends(get_graph_service)],
    ref_key: str | None = None,
    as_of: str | None = None,
) -> GraphData:
    """Export legal text nodes and relation edges optionally filtered by ref_key and as_of.

    Inputs: optional ref_key, optional ISO date as_of, injected GraphService.
    Outputs: GraphData payload, or 501 waiting for F4.5 (Moundji) until implemented.
    Example: GET /api/graph?ref_key=fake-law
    """
    if ref_key is not None and not REF_KEY_PATTERN.fullmatch(ref_key):
        raise HTTPException(status_code=422, detail="invalid ref_key format")
    if as_of is not None:
        try:
            parse_iso_date(as_of)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    try:
        return graph.export(ref_key=ref_key, as_of=as_of)
    except NotImplementedError as exc:
        raise _not_available("F4.5", "Moundji") from exc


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


# @feature F7.2  list_eval_runs - lists stored evaluation runs with status counts
# @tests   backend/tests/api/test_endpoints.py
# @demo    make demo F=F7.2
@router.get("/eval/runs", response_model=EvalRunsListResponse)
def list_eval_runs(
    runner: Annotated[EvalRunner, Depends(get_eval_runner)],
    split: Literal["dev", "heldout"] | None = None,
    limit: int = Query(50, ge=1, le=200),
) -> EvalRunsListResponse:
    """List saved evaluation runs newest-first with optional split filter and limit.

    Inputs: optional split ('dev' or 'heldout'), limit 1..200, injected EvalRunner.
    Outputs: EvalRunsListResponse wrapping EvalRunSummary entries.
    Example: GET /api/eval/runs?split=dev&limit=20
    """
    if not runner.db_path.is_file():
        raise HTTPException(status_code=503, detail="database not initialized")
    rows = runner.list_runs(split=split, limit=limit)
    return EvalRunsListResponse(runs=[EvalRunSummary(**row) for row in rows])


# @feature F7.2  get_eval_run - loads one saved evaluation run and all results by id
# @tests   backend/tests/api/test_endpoints.py
# @demo    make demo F=F7.2
@router.get("/eval/runs/{run_id}", response_model=RunReport)
def get_eval_run(
    run_id: Annotated[int, FastAPIPath(..., gt=0)],
    runner: Annotated[EvalRunner, Depends(get_eval_runner)],
) -> RunReport:
    """Load a stored evaluation RunReport by run_id.

    Inputs: positive integer path run_id and injected EvalRunner.
    Outputs: full RunReport (or 404 when run_id is not found).
    Example: GET /api/eval/runs/1 -> 200 RunReport
    """
    if not runner.db_path.is_file():
        raise HTTPException(status_code=503, detail="database not initialized")
    try:
        return runner.load_run(run_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="unknown evaluation run") from exc


# @feature F2.6  list_review_items - lists human review queue items and progress counts
# @tests   backend/tests/test_api_contract.py
# @demo    make demo F=F2.6
@router.get("/review/items", response_model=ReviewItemsResponse)
def list_review_items(
    queue: Annotated[ReviewQueue, Depends(get_review_queue)],
    kind: ReviewKind | None = None,
    status: str = "open",
    limit: int = Query(50, ge=1, le=200),
) -> ReviewItemsResponse:
    """List review queue items by kind and status alongside per-kind completion counts.

    Inputs: optional ReviewKind filter, status string, limit 1..200, ReviewQueue dependency.
    Outputs: ReviewItemsResponse with filtered items and per-kind progress counts.
    Example: GET /api/review/items?kind=relation&status=open
    """
    try:
        items = queue.list_items(kind=kind, status=status, limit=limit)
        progress = queue.progress()
    except NotImplementedError as exc:
        raise _not_available("F2.6", "Souki") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ReviewItemsResponse(items=items, progress=progress)


# @feature F2.6  submit_review_decision - records accept, reject or edit decision
# @tests   backend/tests/test_api_contract.py
# @demo    make demo F=F2.6
@router.post("/review/{kind}/{item_id}", response_model=ReviewItem)
def submit_review_decision(
    kind: ReviewKind,
    item_id: Annotated[int, FastAPIPath(..., gt=0)],
    body: ReviewDecisionRequest,
    queue: Annotated[ReviewQueue, Depends(get_review_queue)],
) -> ReviewItem:
    """Record a reviewer decision for an item in the review queue.

    Inputs: path ReviewKind and positive item_id, ReviewDecisionRequest, ReviewQueue dependency.
    Outputs: updated ReviewItem (or 404 when item is missing, 400 on invalid decision).
    Example: POST /api/review/relation/1 -> 200 ReviewItem
    """
    try:
        return queue.decide(kind, item_id, body.decision)
    except NotImplementedError as exc:
        raise _not_available("F2.6", "Souki") from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# @feature F1.5  run_collection - triggers corpus collection and relevance filtering
# @tests   backend/tests/api/test_endpoints.py
# @demo    make demo F=F1.5
@router.post("/collect/run", response_model=CollectRunResponse)
def run_collection(
    body: CollectRunRequest,
    collector: Annotated[CollectionPipeline, Depends(get_collection_pipeline)],
) -> CollectRunResponse:
    """Trigger automated JORADP collection planning or local PDF relevance filtering.

    Inputs: CollectRunRequest (optional source filter, dry_run toggle) and CollectionPipeline.
    Outputs: CollectRunResponse with status, source name, and processed document count.
    Example: POST /api/collect/run {"source": "JORADP", "dry_run": true} -> 200 CollectRunResponse
    """
    try:
        outcome = collector.run_api(source=body.source, dry_run=body.dry_run)
    except NotImplementedError as exc:
        raise _not_available("F1.5", "Souki") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return CollectRunResponse(**outcome)


# @feature X2  get_corpus_stats - returns corpus inventory, index sizes and sources
# @tests   backend/tests/api/test_endpoints.py
# @demo    make demo F=X2
@router.get("/corpus/stats", response_model=CorpusStatsResponse)
def get_corpus_stats() -> CorpusStatsResponse:
    """Return aggregate corpus counts, kind/language distributions and registered sources.

    Inputs: none.
    Outputs: CorpusStatsResponse payload (or 503 if database is uninitialized).
    Example: GET /api/corpus/stats -> 200 CorpusStatsResponse
    """
    with closing(connect(_require_db_path())) as conn:
        stats = fetch_corpus_stats(conn)
        sources = [SourceSummary(**src) for src in list_sources(conn)]
    return CorpusStatsResponse(**stats, source_list=sources)


# @feature X2  list_corpus_texts - lists legal texts with kind/language filters and paging
# @tests   backend/tests/api/test_endpoints.py
# @demo    make demo F=X2
@router.get("/texts", response_model=CorpusTextsResponse)
def list_corpus_texts(
    kind: str | None = None,
    language: Literal["fr", "ar"] | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> CorpusTextsResponse:
    """List legal texts in the corpus with optional kind/language filters and pagination.

    Inputs: optional kind, optional language ('fr'/'ar'), limit 1..200, non-negative offset.
    Outputs: CorpusTextsResponse with paginated LegalTextSummary items and total count.
    Example: GET /api/texts?kind=loi&limit=20
    """
    with closing(connect(_require_db_path())) as conn:
        items, total = list_legal_texts(
            conn, kind=kind, language=language, limit=limit, offset=offset
        )
    return CorpusTextsResponse(
        items=[LegalTextSummary(**item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


# @feature X2  get_legal_text_detail - returns full reading view for one legal text by ref_key
# @tests   backend/tests/api/test_endpoints.py
# @demo    make demo F=X2
@router.get("/texts/{ref_key}", response_model=LegalTextDetailResponse)
def get_legal_text_detail(ref_key: str) -> LegalTextDetailResponse:
    """Return full metadata, headings, articles and relations for a legal text by ref_key.

    Inputs: canonical ref_key path segment (lowercase alphanumeric and hyphens).
    Outputs: LegalTextDetailResponse (or 422 on invalid ref_key, 404 when unknown).
    Example: GET /api/texts/loi-90-11 -> 200 LegalTextDetailResponse
    """
    if not REF_KEY_PATTERN.fullmatch(ref_key):
        raise HTTPException(status_code=422, detail="invalid ref_key format")
    with closing(connect(_require_db_path())) as conn:
        text = fetch_legal_text_by_ref(conn, ref_key)
        if text is None:
            raise HTTPException(status_code=404, detail="unknown legal text")
        text_id = int(text["id"])
        units = list_structural_units(conn, text_id)
        articles = list_articles_for_text(conn, text_id)
        relations = fetch_text_relations_for_text(conn, text_id)
    summary = LegalTextSummary(
        id=text_id,
        ref_key=str(text["ref_key"]),
        kind=str(text["kind"]),
        number=text["number"],
        date_signed=text["date_signed"],
        title=str(text["title"] or ""),
        norm_rank=int(text["norm_rank"]),
        is_interpretation=bool(text["is_interpretation"]),
        is_consolidated=bool(text["is_consolidated"]),
        is_stub=bool(text["is_stub"]),
        source_document_id=text["source_document_id"],
        language=str(text["language"]),
        jo_year=text["jo_year"],
        jo_number=text["jo_number"],
        article_count=len(articles),
    )
    return LegalTextDetailResponse(
        text=summary,
        source_url=text["source_url"],
        sha256=text["sha256"],
        extraction_method=text["extraction_method"],
        page_count=text["page_count"],
        source_document_title=text["source_document_title"],
        preamble=text["preamble"],
        closing=text["closing"],
        notes=text["notes"],
        structural_units=[StructuralUnitView(**u) for u in units],
        articles=[ArticleListItem(**a) for a in articles],
        relations=relations,
    )


def _resolve_raw_pdf(local_path: str | None) -> Path | None:
    """Resolve a source_document.local_path strictly inside the repo's data/raw directory."""
    if not local_path:
        return None
    repo_root = Path(__file__).resolve().parents[3]
    raw_root = (repo_root / "data" / "raw").resolve()
    candidate = Path(local_path)
    if not candidate.is_absolute():
        candidate = repo_root / candidate
    try:
        resolved = candidate.resolve(strict=False)
        resolved.relative_to(raw_root)
    except ValueError:
        return None
    return resolved if resolved.is_file() else None


# @feature F6.2  get_source_document_page - renders one official PDF page as PNG facsimile
# @tests   backend/tests/api/test_endpoints.py
# @demo    make demo F=F6.2
@router.get("/source-documents/{doc_id}/page/{page_num}")
def get_source_document_page(
    doc_id: int = FastAPIPath(..., ge=1),
    page_num: int = FastAPIPath(..., ge=1),
) -> Response:
    """Render one 1-based page from a local JORADP/source PDF inside data/raw as PNG.

    Inputs: positive source_document id and 1-based page_num.
    Outputs: PNG Response (image/png) at 150 DPI, or 404 when absent or out of bounds.
    Example: GET /api/source-documents/1/page/10 -> 200 image/png
    """
    with closing(connect(_require_db_path())) as conn:
        doc = fetch_source_document(conn, doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="source document not found")
    pdf_path = _resolve_raw_pdf(doc.get("local_path"))
    if pdf_path is None:
        raise HTTPException(status_code=404, detail="local PDF facsimile unavailable")
    try:
        import pymupdf
    except ImportError as exc:
        raise HTTPException(status_code=503, detail="PDF renderer unavailable") from exc
    with pymupdf.open(pdf_path) as pdf:
        if page_num < 1 or page_num > len(pdf):
            raise HTTPException(status_code=404, detail="page number out of bounds")
        png_bytes = pdf[page_num - 1].get_pixmap(dpi=150).tobytes("png")
    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=3600"},
    )


# @feature F6.1  search_articles - autocomplete search over corpus articles for command palette
# @tests   backend/tests/api/test_endpoints.py
# @demo    make demo F=F6.1
@router.get("/articles", response_model=ArticleSearchResponse)
def search_articles(
    q: str = Query(default="", max_length=120),
    limit: int = Query(default=20, ge=1, le=50),
) -> ArticleSearchResponse:
    """Search corpus articles by ref, article number, title, or text snippet.

    Inputs: optional search query q (up to 120 chars) and limit (1..50).
    Outputs: ArticleSearchResponse with matching ArticleSearchItem entries.
    Example: GET /api/articles?q=73-4&limit=10 -> 200 ArticleSearchResponse
    """
    with closing(connect(_require_db_path())) as conn:
        rows = search_articles_autocomplete(conn, q, limit=limit)
    items = [ArticleSearchItem(**r) for r in rows]
    return ArticleSearchResponse(items=items, total=len(items))
