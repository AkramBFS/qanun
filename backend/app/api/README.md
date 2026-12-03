# REST API Layer (`backend/app/api/`)

## Purpose
Exposes the typed HTTP contract consumed by the React frontend (`F6`) and external callers across 14 REST endpoints under `/api`. Enforces Pydantic boundary validation (`E23`), personal-data flagging without logging PII (`E22`), database lock and search-index health probing (`E24`), public `B-002` model-stage telemetry, unified X4 HTTP request logging (`backend/app/main.py`), and honest structured HTTP `501` responses for unimplemented teammate services.

## Input
- HTTP requests under `/api` validated by Pydantic v2 models (`AskRequest`, `EvalRunRequest`, `ReviewDecisionRequest`, `CollectRunRequest`, typed query/path parameters).
- FastAPI dependency providers (`deps.py`) wired from `Settings` and overridable in tests via `app.dependency_overrides`.

## Output
- Typed JSON responses documented in OpenAPI (`/docs`), [docs/CONTRACTS.md](../../../docs/CONTRACTS.md), and [docs/CLICKTHROUGH.md](../../../docs/CLICKTHROUGH.md):
  - **Live (11 routes):** `GET /api/health`, `POST /api/ask`, `POST /api/ask/stream` (`application/x-ndjson`), `GET /api/article/{ref_key}/{number}`, `GET /api/article/{ref_key}/{number}/diff`, `POST /api/eval/run`, `GET /api/eval/runs`, `GET /api/eval/runs/{run_id}`, `GET /api/corpus/stats`, `GET /api/texts`, `GET /api/texts/{ref_key}`.
  - **Structured `501` waiting on teammates (4 routes):** `GET /api/graph` (`F4.5` Moundji), `GET /api/review/items` (`F2.6` Souki), `POST /api/review/{kind}/{item_id}` (`F2.6` Souki), `POST /api/collect/run` (`F1.5` Souki).
- `POST /api/ask` and `POST /api/ask/stream` response headers `X-Personal-Data-Warning` and `X-Personal-Data-Categories` (`E22`), plus `Cache-Control: no-cache` and `X-Accel-Buffering: no` on `/api/ask/stream`.

## Key functions
- `create_app` (FastAPI factory, X4 `configure_logging` + safe HTTP access middleware logging method, path, status, duration without query strings or bodies) in [../main.py](../main.py).
- Route handlers (`health_check`, `ask_question`, `ask_question_stream`, `get_article_detail`, `get_article_diff`, `get_graph`, `run_evaluation`, `list_eval_runs`, `get_eval_run`, `list_review_items`, `submit_review_decision`, `run_collection`, `get_corpus_stats`, `list_corpus_texts`, `get_legal_text_detail`) in [routes.py](routes.py).
- Dependency providers (`get_pipeline`, `get_eval_runner`, `get_version_manager`, `get_graph_service`, `get_review_queue`) in [deps.py](deps.py).
- API-only schemas (`HealthResponse`, `ArticleDetailResponse`, `EvalRunRequest`, `EvalRunSummary`, `EvalRunsListResponse`, `CorpusStatsResponse`, `CorpusTextsResponse`, `LegalTextDetailResponse`, `ReviewItemsResponse`, `ReviewDecisionRequest`, `CollectRunRequest`, `CollectRunResponse`) in [schemas.py](schemas.py).

## Tests
- `backend/tests/test_health.py`
- `backend/tests/test_api_contract.py`
- `backend/tests/api/test_endpoints.py`

## Demo
- `python tools/run.py dev-backend` (serves OpenAPI at `http://localhost:8000/docs`)
- Offline API demos: `python tools/run.py demo F6.1` through `F6.6`, `X2`, `X3`, `X4`

## Known limits
- No business logic or SQL lives in this package; every query delegates to `app.common.repository` or injected feature services.
- `POST /api/ask/stream` runs the synchronous `AnswerPipeline` in a background worker thread; if the client disconnects mid-stream, the in-flight run may finish in the background.
- Four routes return structured HTTP `501` until `F4.5`, `F2.6`, and `F1.5` implementations land; they activate automatically once merged because routes catch `NotImplementedError`.
- Optional future endpoints (`B-001` `ui_lang`, `B-010` PDF page facsimile, `B-011` `scope_ref_key`, `B-012` article search autocomplete) are tracked in [docs/DECISIONS.md](../../../docs/DECISIONS.md).

## Owner
Lead (Akram)
