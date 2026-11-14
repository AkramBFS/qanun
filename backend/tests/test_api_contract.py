"""Contract tests for REST API stub routes, validation and OpenAPI schema."""

from fastapi.testclient import TestClient

from app.main import create_app


def _expected_response_schema(openapi: dict, path: str, method: str) -> str:
    """Extract referenced component schema name from a 200 JSON response."""
    op = openapi["paths"][path][method]
    ref = op["responses"]["200"]["content"]["application/json"]["schema"]["$ref"]
    return ref.rsplit("/", 1)[-1]


def test_health_unchanged(client: TestClient) -> None:
    """Verify existing /api/health endpoint continues returning ok payload."""
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_stub_routes_return_501_with_exact_detail(client: TestClient) -> None:
    """Verify all six new contract endpoints respond 501 with detail 'not implemented yet'."""
    responses = [
        client.post("/api/ask", json={"question": "Quelle duree ?"}),
        client.get("/api/article/fake-law/33", params={"as_of": "2025-01-01"}),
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


def test_ask_request_validation_422_vs_501(client: TestClient) -> None:
    """Verify empty AskRequest triggers 422 validation while valid body reaches 501 stub."""
    bad = client.post("/api/ask", json={"question": "   "})
    assert bad.status_code == 422
    good = client.post("/api/ask", json={"question": "Valid question"})
    assert good.status_code == 501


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
