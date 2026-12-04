"""Contract tests for REST API routes, validation and OpenAPI schema."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_eval_runner, get_pipeline
from app.common.config import get_settings
from app.common.db import connect
from app.common.migrate import db_init
from app.common.models import Answer, AskRequest, EvalQuestion, StageTrace
from app.common.repository import (
    count_rows,
    insert_article,
    insert_article_version,
    insert_legal_text,
    insert_text_relation,
    rebuild_fts,
    save_qa_tests,
    upsert_article_embedding,
)
from app.f4_retrieval.bm25 import Bm25Retriever
from app.f7_eval.runner import EvalRunner
from app.main import create_app


def _expected_response_schema(openapi: dict, path: str, method: str) -> str:
    """Extract referenced component schema name from a 200 JSON response."""
    op = openapi["paths"][path][method]
    ref = op["responses"]["200"]["content"]["application/json"]["schema"]["$ref"]
    return ref.rsplit("/", 1)[-1]


class _FakePipeline:
    """Minimal fake pipeline returning an Answer with StageTrace data."""

    def run(self, request: AskRequest, *, today: str | None = None) -> Answer:
        traces = [
            StageTrace(
                stage="Q0",
                name="normalize",
                feature="F5.1",
                status="ok",
                data={"secret_debug": "yes"},
            )
        ]
        return Answer(
            question=request.question,
            language=request.language or "fr",
            status="retrieval_only",
            confidence="insufficient",
            as_of_date=request.as_of_date,
            explanation="Fake answer.",
            stages=traces,
        )


def _build_article_db(tmp_path: Path) -> Path:
    """Create temporary FAKE SQLite DB with two versions and one relation."""
    db_file = tmp_path / "api_article.sqlite"
    db_init(db_file)
    conn = connect(db_file)
    try:
        t1 = insert_legal_text(conn, ref_key="fake-law", kind="loi", norm_rank=2)
        t2 = insert_legal_text(conn, ref_key="fake-mod", kind="loi", norm_rank=2)
        art = insert_article(
            conn,
            legal_text_id=t1,
            unit_id=None,
            number="33",
            base_number=33,
            sub_number=None,
            suffix=None,
            order_idx=1,
        )
        insert_article_version(
            conn,
            article_id=art,
            content="v1",
            paragraphs=["v1"],
            valid_from="2000-01-01",
            valid_to="2009-12-31",
        )
        v2 = insert_article_version(
            conn, article_id=art, content="v2", paragraphs=["v2"], valid_from="2010-01-01"
        )
        insert_text_relation(
            conn, from_text_id=t2, to_article_id=art, relation_type="modifies", status="validated"
        )
        rebuild_fts(conn)
        upsert_article_embedding(
            conn, version_id=v2, model="fake-embed", dim=1, vector=b"\x00\x00\x80\x3f"
        )
        conn.commit()
        return db_file
    finally:
        conn.close()


def test_health_unchanged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, client: TestClient
) -> None:
    """Verify /api/health returns ok payload when DB and indexes exist."""
    db_file = _build_article_db(tmp_path)
    monkeypatch.setenv("DB_PATH", str(db_file))
    get_settings.cache_clear()
    try:
        resp = client.get("/api/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"
    finally:
        get_settings.cache_clear()


def test_stub_routes_return_structured_501_waiting_for_feature(client: TestClient) -> None:
    """Verify unimplemented teammate endpoints return structured 501 with feature and owner."""
    cases = [
        (client.get("/api/review/items", params={"kind": "relation"}), "F2.6", "Souki"),
        (
            client.post(
                "/api/review/relation/1",
                json={"decision": {"decision": "accept", "reviewer": "tester"}},
            ),
            "F2.6",
            "Souki",
        ),
        (
            client.post("/api/collect/run", json={"source": "joradp", "dry_run": True}),
            "F1.5",
            "Souki",
        ),
    ]
    for resp, feature, owner in cases:
        assert resp.status_code == 501
        assert resp.json() == {
            "detail": {
                "status": "not_available",
                "feature": feature,
                "owner": owner,
                "message": f"not available yet, waiting for {feature}",
            }
        }


def test_graph_endpoint_returns_graph_data(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify GET /api/graph returns 200 GraphData from SQLite."""
    db_file = _build_article_db(tmp_path)
    monkeypatch.setenv("DB_PATH", str(db_file))
    get_settings.cache_clear()
    try:
        tc = TestClient(create_app())
        resp = tc.get("/api/graph", params={"ref_key": "fake-law"})
        assert resp.status_code == 200
        body = resp.json()
        assert {n["id"] for n in body["nodes"]} == {"fake-law", "fake-mod"}
        assert len(body["edges"]) == 1
        assert body["edges"][0]["relation_type"] == "modifies"
    finally:
        get_settings.cache_clear()


def test_eval_run_endpoint_200_store_and_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify POST /api/eval/run runs dev evaluation, stores optionally, and validates errors."""
    missing_db = tmp_path / "missing.sqlite"
    monkeypatch.setenv("DB_PATH", str(missing_db))
    get_settings.cache_clear()
    try:
        app = create_app()
        tc = TestClient(app)
        resp_503 = tc.post(
            "/api/eval/run",
            json={"config": {"name": "r", "retriever": "bm25"}, "store": True},
        )
        assert resp_503.status_code == 503

        empty_db = tmp_path / "empty.sqlite"
        db_init(empty_db)
        monkeypatch.setenv("DB_PATH", str(empty_db))
        get_settings.cache_clear()
        resp_400 = tc.post(
            "/api/eval/run",
            json={"config": {"name": "r", "retriever": "bm25"}, "store": True},
        )
        assert resp_400.status_code == 400
        assert "no evaluation questions" in resp_400.json()["detail"]

        db_file = _build_article_db(tmp_path)
        conn = connect(db_file)
        try:
            with conn:
                rebuild_fts(conn)
                q = EvalQuestion(
                    external_id="Q-API-1",
                    question="v2",
                    language="fr",
                    level="direct",
                    split="dev",
                    expected_article_refs=["fake-law#33"],
                )
                save_qa_tests(conn, [(q, q.expected_article_refs)])
        finally:
            conn.close()

        app.dependency_overrides[get_eval_runner] = lambda: EvalRunner(
            db_file, {"bm25": Bm25Retriever(db_file)}
        )
        no_store = tc.post(
            "/api/eval/run",
            json={"config": {"name": "api-no-store", "retriever": "bm25"}, "store": False},
        )
        assert no_store.status_code == 200
        assert no_store.json()["run_id"] is None
        assert no_store.json()["summary"]["hit_at_1"] == 1.0

        stored = tc.post(
            "/api/eval/run",
            json={"config": {"name": "api-stored", "retriever": "bm25"}, "store": True},
        )
        assert stored.status_code == 200
        assert stored.json()["run_id"] == 1

        bad_ret = tc.post(
            "/api/eval/run",
            json={"config": {"name": "bad", "retriever": "dense"}, "store": False},
        )
        assert bad_ret.status_code == 400

        conn = connect(db_file)
        try:
            assert count_rows(conn, "qa_run") == 1
            assert count_rows(conn, "qa_result") == 1
        finally:
            conn.close()
    finally:
        app.dependency_overrides.clear()
        get_settings.cache_clear()


def test_ask_endpoint_200_debug_and_422() -> None:
    """Verify POST /api/ask returns Answer, strips data unless debug=True, and 422 on blank."""
    app = create_app()
    app.dependency_overrides[get_pipeline] = lambda: _FakePipeline()
    try:
        tc = TestClient(app)
        assert tc.post("/api/ask", json={"question": "   "}).status_code == 422
        resp = tc.post("/api/ask", json={"question": "Valid question"})
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "retrieval_only"
        assert body["stages"][0]["data"] == {}

        dbg = tc.post("/api/ask", json={"question": "Valid question", "debug": True})
        assert dbg.status_code == 200
        assert dbg.json()["stages"][0]["data"] == {"secret_debug": "yes"}
    finally:
        app.dependency_overrides.clear()


def test_ask_accepts_any_language_flags_e22_and_keeps_public_b002_trace() -> None:
    """Accept EN/FR/AR (no E19 rejection), validate E23, flag E22 PII, keep B-002 keys."""

    class _TelemetryPipeline:
        def run(self, request: AskRequest, *, today: str | None = None) -> Answer:
            return Answer(
                question=request.question,
                language=request.language or "fr",
                status="retrieval_only",
                confidence="insufficient",
                as_of_date=request.as_of_date,
                explanation="Fake answer.",
                stages=[
                    StageTrace(
                        stage="Q0",
                        name="normalize",
                        feature="F5.1",
                        status="ok",
                        data={"internal_only": True},
                    ),
                    StageTrace(
                        stage="Q6",
                        name="generate",
                        feature="F5.2",
                        status="ok",
                        data={
                            "model_name": "fake-model",
                            "cache_hit": True,
                            "prompt_file": "prompts/answer_generation.v1.txt",
                            "schema_name": "GeneratedAnswer",
                            "repair_attempts": 0,
                            "internal_prompt": "secret",
                        },
                    ),
                ],
            )

    app = create_app()
    app.dependency_overrides[get_pipeline] = lambda: _TelemetryPipeline()
    try:
        tc = TestClient(app)
        assert tc.post("/api/ask", json={"question": "x" * 2001}).status_code == 422

        for q in (
            "What is the statutory notice period for dismissal?",
            "Quelle est la période d'essai légale ?",
            "ما هي مدة فترة التجربة؟",
        ):
            ok = tc.post("/api/ask", json={"question": q})
            assert ok.status_code == 200
            assert ok.headers["X-Personal-Data-Warning"] == "false"
            q6 = ok.json()["stages"][1]["data"]
            assert q6 == {
                "model_name": "fake-model",
                "cache_hit": True,
                "prompt_file": "prompts/answer_generation.v1.txt",
                "schema_name": "GeneratedAnswer",
                "repair_attempts": 0,
            }

        pii_email = "secret.person@example.dz"
        pii_resp = tc.post(
            "/api/ask",
            json={"question": f"My email is {pii_email} and phone 0550 11 22 33, what notice?"},
        )
        assert pii_resp.status_code == 200
        assert pii_resp.headers["X-Personal-Data-Warning"] == "true"
        assert pii_resp.headers["X-Personal-Data-Categories"] == "email,phone"
        payload = pii_resp.json()
        assert any("E22" in lim and pii_email not in lim for lim in payload["limitations"])
        assert payload["stages"][0]["data"] == {
            "personal_data_warning": True,
            "personal_data_categories": ["email", "phone"],
        }
    finally:
        app.dependency_overrides.clear()


def test_article_endpoint_200_404_and_422(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, client: TestClient
) -> None:
    """Verify GET /api/article returns versions/relations, 404 unknown, and 422 bad as_of."""
    db_file = _build_article_db(tmp_path)
    monkeypatch.setenv("DB_PATH", str(db_file))
    get_settings.cache_clear()
    try:
        ok = client.get("/api/article/fake-law/33", params={"as_of": "2025-01-01"})
        assert ok.status_code == 200
        payload = ok.json()
        assert payload["ref"] == "fake-law#33"
        assert [v["content"] for v in payload["versions"]] == ["v1", "v2"]
        assert len(payload["relations"]) == 1
        assert payload["lookup"] is not None
        assert payload["lookup"]["status"] == "in_force"
        assert payload["lookup"]["reliable"] is True
        assert payload["lookup"]["version"]["content"] == "v2"

        missing = client.get("/api/article/fake-law/999")
        assert missing.status_code == 404 and missing.json() == {"detail": "unknown article"}
        assert (
            client.get("/api/article/fake-law/33", params={"as_of": "bad-date"}).status_code == 422
        )
    finally:
        get_settings.cache_clear()


_EXPECTED_OPENAPI_METHODS: dict[str, set[str]] = {
    "/api/health": {"get"},
    "/api/ask": {"post"},
    "/api/ask/stream": {"post"},
    "/api/article/{ref_key}/{number}": {"get"},
    "/api/article/{ref_key}/{number}/diff": {"get"},
    "/api/diff": {"get"},
    "/api/graph": {"get"},
    "/api/eval/run": {"post"},
    "/api/eval/runs": {"get"},
    "/api/eval/runs/{run_id}": {"get"},
    "/api/review/items": {"get"},
    "/api/review/{kind}/{item_id}": {"post"},
    "/api/collect/run": {"post"},
    "/api/corpus/stats": {"get"},
    "/api/texts": {"get"},
    "/api/texts/{ref_key}": {"get"},
}

_EXPECTED_OPENAPI_SCHEMAS: dict[tuple[str, str], str] = {
    ("/api/health", "get"): "HealthResponse",
    ("/api/ask", "post"): "Answer",
    ("/api/article/{ref_key}/{number}", "get"): "ArticleDetailResponse",
    ("/api/article/{ref_key}/{number}/diff", "get"): "VersionDiff",
    ("/api/diff", "get"): "VersionDiff",
    ("/api/graph", "get"): "GraphData",
    ("/api/eval/run", "post"): "RunReport",
    ("/api/eval/runs", "get"): "EvalRunsListResponse",
    ("/api/eval/runs/{run_id}", "get"): "RunReport",
    ("/api/review/items", "get"): "ReviewItemsResponse",
    ("/api/review/{kind}/{item_id}", "post"): "ReviewItem",
    ("/api/collect/run", "post"): "CollectRunResponse",
    ("/api/corpus/stats", "get"): "CorpusStatsResponse",
    ("/api/texts", "get"): "CorpusTextsResponse",
    ("/api/texts/{ref_key}", "get"): "LegalTextDetailResponse",
}


def test_openapi_lists_all_16_paths_methods_and_schemas() -> None:
    """Verify OpenAPI specification advertises all 16 routes and typed response schemas."""
    openapi = create_app().openapi()
    assert set(openapi["paths"].keys()) == set(_EXPECTED_OPENAPI_METHODS.keys())
    for path, methods in _EXPECTED_OPENAPI_METHODS.items():
        assert set(openapi["paths"][path].keys()) == methods
    for (path, method), schema_name in _EXPECTED_OPENAPI_SCHEMAS.items():
        assert _expected_response_schema(openapi, path, method) == schema_name
        assert schema_name in openapi["components"]["schemas"]


def test_ask_accepts_any_language_and_exposes_public_multilingual_trace_keys() -> None:
    """POST /api/ask accepts arbitrary ISO codes and keeps public multilingual trace keys."""

    class _MultiPipeline:
        def run(self, request: AskRequest, *, today: str | None = None) -> Answer:
            _ = today
            return Answer(
                question=request.question,
                language=request.language or "en",
                status="answered",
                confidence="high",
                short_answer="Rule applies.",
                stages=[
                    StageTrace(
                        stage="Q1",
                        name="query_analysis",
                        feature="F5.1",
                        status="ok",
                        data={
                            "question_language": "en",
                            "reply_language": request.language or "en",
                            "language_fallback": False,
                            "cache_hit": True,
                            "private_secret_key": "strip_me",
                        },
                    ),
                    StageTrace(
                        stage="Q3",
                        name="retrieve",
                        feature="F4.3",
                        status="ok",
                        data={
                            "search_query": "duree conge annuel",
                            "translated": True,
                            "translation_cached": True,
                            "translation_fallback": False,
                            "internal_only": "strip_me",
                        },
                    ),
                ],
            )

    app = create_app()
    app.dependency_overrides[get_pipeline] = lambda: _MultiPipeline()
    with TestClient(app) as tc:
        resp = tc.post(
            "/api/ask",
            json={"question": "What is the annual leave?", "language": "es", "debug": False},
        )
    assert resp.status_code == 200
    body = resp.json()
    assert body["language"] == "es"
    q1 = next(s for s in body["stages"] if s["stage"] == "Q1")
    q3 = next(s for s in body["stages"] if s["stage"] == "Q3")
    assert q1["data"]["question_language"] == "en"
    assert q1["data"]["reply_language"] == "es"
    assert "private_secret_key" not in q1["data"]
    assert q3["data"]["search_query"] == "duree conge annuel"
    assert q3["data"]["translated"] is True
    assert q3["data"]["translation_cached"] is True
    assert "internal_only" not in q3["data"]


def _build_stream_pipeline(tmp_path: Path) -> object:
    """Build an offline fake AnswerPipeline with deterministic clock for streaming tests."""
    from app.common.config import Settings
    from app.common.llm_backends import FakeBackend
    from app.common.llm_gateway import LLMGateway
    from app.f3_versions.version_manager import VersionManager
    from app.f4_retrieval.graph import GraphService
    from app.f4_retrieval.ontology import OntologyService
    from app.f5_reasoning.composer import AnswerComposer
    from app.f5_reasoning.condenser import QuestionCondenser
    from app.f5_reasoning.confidence import ConfidenceScorer
    from app.f5_reasoning.generator import AnswerGenerator
    from app.f5_reasoning.pipeline import AnswerPipeline, PipelineDeps
    from app.f5_reasoning.query_analyzer import QueryAnalyzer
    from app.f5_reasoning.rule_engine import RuleEngine
    from app.f5_reasoning.verifier import CitationVerifier

    db_file = _build_article_db(tmp_path)
    gw = LLMGateway(backend=FakeBackend(), db_path=db_file)
    deps = PipelineDeps(
        db_path=db_file,
        gateway=gw,
        retriever=Bm25Retriever(db_file),
        version_manager=VersionManager(db_file),
        ontology=OntologyService(db_file),
        graph=GraphService(db_file),
        analyzer=QueryAnalyzer(gw),
        generator=AnswerGenerator(gw),
        verifier=CitationVerifier(db_file),
        composer=AnswerComposer(),
        scorer=ConfidenceScorer(),
        rule_engine=RuleEngine(),
        condenser=QuestionCondenser(gw, use_llm=False, db_path=db_file),
    )
    pipe = AnswerPipeline(deps)
    pipe._settings = Settings(db_path=str(db_file), llm_mode="fake")
    pipe.clock = lambda: 100.0  # type: ignore[method-assign]
    return pipe


def test_ask_stream_order_headers_filtering_and_parity_with_ask(tmp_path: Path) -> None:
    """POST /api/ask/stream emits ordered NDJSON events and matches POST /api/ask answer."""
    import json

    dir_a, dir_b = tmp_path / "sync", tmp_path / "stream"
    dir_a.mkdir()
    dir_b.mkdir()
    app = create_app()
    payload = {"question": "v2 fake question", "debug": False}
    try:
        tc = TestClient(app)
        app.dependency_overrides[get_pipeline] = lambda: _build_stream_pipeline(dir_a)
        sync_resp = tc.post("/api/ask", json=payload)
        app.dependency_overrides[get_pipeline] = lambda: _build_stream_pipeline(dir_b)
        stream_resp = tc.post("/api/ask/stream", json=payload)
        assert sync_resp.status_code == 200 and stream_resp.status_code == 200
        assert stream_resp.headers["content-type"].startswith("application/x-ndjson")
        assert stream_resp.headers["cache-control"] == "no-cache"
        assert stream_resp.headers["x-accel-buffering"] == "no"
        assert stream_resp.headers["x-personal-data-warning"] == "false"

        events = [json.loads(line) for line in stream_resp.text.splitlines() if line.strip()]
        terminals = [ev for ev in events if ev["type"] in ("answer", "error")]
        assert len(terminals) == 1 and terminals[0]["type"] == "answer"
        assert events[-1]["type"] == "answer"
        started = [ev["stage"] for ev in events if ev["type"] == "stage_started"]
        finished = [ev["trace"]["stage"] for ev in events if ev["type"] == "stage"]
        assert started == finished and started[0] == "Q0"
        q0_ev = next(ev for ev in events if ev["type"] == "stage" and ev["trace"]["stage"] == "Q0")
        assert "history_turns_used" not in q0_ev["trace"]["data"]
        assert terminals[0]["answer"] == sync_resp.json()
    finally:
        app.dependency_overrides.clear()


def test_ask_stream_emits_error_event_on_pipeline_crash() -> None:
    """Unhandled pipeline exception yields a single terminal error event on /api/ask/stream."""
    import json

    class _CrashingPipeline:
        def run(
            self, request: AskRequest, *, today: str | None = None, on_event: object = None
        ) -> Answer:
            _ = request, today, on_event
            raise RuntimeError("synthetic stream crash")

    app = create_app()
    app.dependency_overrides[get_pipeline] = lambda: _CrashingPipeline()
    try:
        tc = TestClient(app)
        resp = tc.post(
            "/api/ask/stream",
            json={"question": "Contact user@example.dz about fake rule?"},
        )
        assert resp.status_code == 200
        assert resp.headers["x-personal-data-warning"] == "true"
        events = [json.loads(line) for line in resp.text.splitlines() if line.strip()]
        assert len(events) == 1 and events[0]["type"] == "error"
        assert "synthetic stream crash" in events[0]["detail"]
    finally:
        app.dependency_overrides.clear()


def test_pipeline_observer_exception_swallowed_and_answer_identical(tmp_path: Path) -> None:
    """A failing on_event observer never affects the returned Answer."""
    dir_a, dir_b = tmp_path / "base", tmp_path / "obs"
    dir_a.mkdir()
    dir_b.mkdir()
    req = AskRequest(question="v2 fake question")
    baseline = _build_stream_pipeline(dir_a).run(req, today="2026-01-15")  # type: ignore[attr-defined]
    seen: list[str] = []

    def _bad_observer(ev: dict) -> None:
        seen.append(str(ev["type"]))
        raise RuntimeError("observer failed")

    observed = _build_stream_pipeline(dir_b).run(req, today="2026-01-15", on_event=_bad_observer)  # type: ignore[attr-defined]
    assert len(seen) >= 2
    assert observed == baseline
