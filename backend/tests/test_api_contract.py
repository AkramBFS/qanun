"""Contract tests for REST API routes, validation and OpenAPI schema."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_pipeline
from app.common.config import get_settings
from app.common.db import connect
from app.common.migrate import db_init
from app.common.models import Answer, AskRequest, StageTrace
from app.common.repository import (
    insert_article,
    insert_article_version,
    insert_legal_text,
    insert_text_relation,
)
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
    """Verify remaining four contract endpoints respond 501 with 'not implemented yet'."""
    responses = [
        client.get("/api/graph", params={"ref_key": "fake-law"}),
        client.post(
            "/api/eval/run",
            json={"config": {"name": "fake-run", "retriever": "bm25"}, "store": True},
        ),
        client.get("/api/review/items", params={"kind": "relation"}),
        client.post(
            "/api/review/relation/1",
            json={"decision": {"decision": "accept", "reviewer": "tester"}},
        ),
    ]
    for resp in responses:
        assert resp.status_code == 501
        assert resp.json() == {"detail": "not implemented yet"}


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
