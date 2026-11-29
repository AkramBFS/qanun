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
            conn, article_id=art, content="v1", paragraphs=["v1"], valid_from="2000-01-01"
        )
        insert_article_version(
            conn, article_id=art, content="v2", paragraphs=["v2"], valid_from="2010-01-01"
        )
        insert_text_relation(
            conn, from_text_id=t2, to_article_id=art, relation_type="modifies", status="validated"
        )
        conn.commit()
        return db_file
    finally:
        conn.close()


def test_health_unchanged(client: TestClient) -> None:
    """Verify existing /api/health endpoint continues returning ok payload."""
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_stub_routes_return_501_with_exact_detail(client: TestClient) -> None:
    """Verify remaining three contract endpoints respond 501 with 'not implemented yet'."""
    responses = [
        client.get("/api/graph", params={"ref_key": "fake-law"}),
        client.get("/api/review/items", params={"kind": "relation"}),
        client.post(
            "/api/review/relation/1",
            json={"decision": {"decision": "accept", "reviewer": "tester"}},
        ),
    ]
    for resp in responses:
        assert resp.status_code == 501
        assert resp.json() == {"detail": "not implemented yet"}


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
        assert len(payload["relations"]) == 1 and payload["lookup"] is None

        missing = client.get("/api/article/fake-law/999")
        assert missing.status_code == 404 and missing.json() == {"detail": "unknown article"}
        assert (
            client.get("/api/article/fake-law/33", params={"as_of": "bad-date"}).status_code == 422
        )
    finally:
        get_settings.cache_clear()


def test_openapi_lists_all_7_paths_methods_and_schemas() -> None:
    """Verify OpenAPI specification advertises all 7 routes and typed response schemas."""
    openapi = create_app().openapi()
    expected_methods = {
        "/api/health": {"get"},
        "/api/ask": {"post"},
        "/api/article/{ref_key}/{number}": {"get"},
        "/api/graph": {"get"},
        "/api/eval/run": {"post"},
        "/api/review/items": {"get"},
        "/api/review/{kind}/{item_id}": {"post"},
    }
    assert set(openapi["paths"].keys()) == set(expected_methods.keys())
    for path, methods in expected_methods.items():
        assert set(openapi["paths"][path].keys()) == methods

    expected_schemas = {
        ("/api/ask", "post"): "Answer",
        ("/api/article/{ref_key}/{number}", "get"): "ArticleDetailResponse",
        ("/api/graph", "get"): "GraphData",
        ("/api/eval/run", "post"): "RunReport",
        ("/api/review/items", "get"): "ReviewItemsResponse",
        ("/api/review/{kind}/{item_id}", "post"): "ReviewItem",
    }
    for (path, method), schema_name in expected_schemas.items():
        assert _expected_response_schema(openapi, path, method) == schema_name
        assert schema_name in openapi["components"]["schemas"]
