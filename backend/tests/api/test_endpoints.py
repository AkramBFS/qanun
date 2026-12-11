"""End-to-end REST endpoint tests: success, bad input, and 501 states for all 14 routes."""

from contextlib import closing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.deps import (
    get_collection_pipeline,
    get_graph_service,
    get_review_queue,
    get_version_manager,
)
from app.common.config import get_settings
from app.common.db import connect
from app.common.migrate import db_init
from app.common.models import (
    EvalQuestion,
    GraphData,
    GraphEdge,
    GraphNode,
    ReviewItem,
    RunConfig,
    VersionDiff,
)
from app.common.repository import (
    get_or_create_source,
    insert_article,
    insert_article_version,
    insert_legal_text,
    insert_source_document,
    insert_structural_unit,
    insert_text_relation,
    rebuild_fts,
    save_qa_tests,
    upsert_article_embedding,
)
from app.f7_eval.runner import EvalRunner
from app.main import create_app


def _seed_api_db(tmp_path: Path) -> tuple[Path, int, int, int]:
    """Create a populated SQLite database and return (db_path, v1_id, v2_id, run_id)."""
    db_file = tmp_path / "endpoints.sqlite"
    db_init(db_file)
    with closing(connect(db_file)) as conn:
        src = get_or_create_source(conn, name="JORADP", base_url="https://www.joradp.dz")
        doc = insert_source_document(
            conn,
            source_id=src,
            kind="jo_issue",
            title="JO 17",
            language="fr",
            url=None,
            local_path=None,
            sha256="e" * 64,
            jo_year=1990,
            jo_number="17",
            extraction_method="text_layer",
            page_count=12,
        )
        t_loi = insert_legal_text(
            conn,
            ref_key="loi-fake-90",
            source_document_id=doc,
            kind="loi",
            number="90-99",
            date_signed="1990-04-21",
            title="Loi fictive",
            norm_rank=2,
        )
        t_mod = insert_legal_text(
            conn,
            ref_key="ord-fake-96",
            source_document_id=doc,
            kind="ordonnance",
            number="96-99",
            date_signed="1996-07-09",
            title="Ordonnance fictive",
            norm_rank=2,
        )
        unit = insert_structural_unit(
            conn, legal_text_id=t_loi, parent_id=None, level=1, label="Titre I", order_idx=0
        )
        art_33 = insert_article(
            conn,
            legal_text_id=t_loi,
            unit_id=unit,
            number="33",
            base_number=33,
            sub_number=None,
            suffix=None,
            order_idx=0,
        )
        other_art = insert_article(
            conn,
            legal_text_id=t_mod,
            unit_id=None,
            number="1",
            base_number=1,
            sub_number=None,
            suffix=None,
            order_idx=0,
        )
        v1 = insert_article_version(
            conn,
            article_id=art_33,
            content="texte initial alpha",
            paragraphs=["texte initial alpha"],
            valid_from="1990-04-21",
            valid_to="1996-07-08",
        )
        v2 = insert_article_version(
            conn,
            article_id=art_33,
            content="texte modifie beta",
            paragraphs=["texte modifie beta"],
            valid_from="1996-07-09",
        )
        insert_article_version(
            conn,
            article_id=other_art,
            content="autre texte",
            paragraphs=["autre texte"],
            valid_from="1996-07-09",
        )
        insert_text_relation(
            conn,
            from_text_id=t_mod,
            to_article_id=art_33,
            relation_type="modifies",
            status="validated",
            evidence_snippet="Article 33 modifie.",
        )
        rebuild_fts(conn)
        upsert_article_embedding(
            conn, version_id=v2, model="fake-embed", dim=1, vector=b"\x00\x00\x80\x3f"
        )
        q = EvalQuestion(
            external_id="Q-END-1",
            question="beta",
            language="fr",
            level="direct",
            split="dev",
            expected_article_refs=["loi-fake-90#33"],
        )
        save_qa_tests(conn, [(q, q.expected_article_refs)])
        conn.commit()
    runner = EvalRunner(db_file, {})
    with closing(connect(db_file)) as conn:
        q_list = [q]
        _ = conn
    from app.f4_retrieval.bm25 import Bm25Retriever

    runner = EvalRunner(db_file, {"bm25": Bm25Retriever(db_file)})
    report = runner.run_all(RunConfig(name="seed-run", retriever="bm25", split="dev"), q_list)
    run_id = runner.store(report)
    return db_file, v1, v2, run_id


def test_article_as_of_and_diff_endpoints(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Test GET /api/article/{ref_key}/{number} and /diff for success, errors and 501."""
    db_file, v1, v2, _ = _seed_api_db(tmp_path)
    monkeypatch.setenv("DB_PATH", str(db_file))
    get_settings.cache_clear()
    app = create_app()
    tc = TestClient(app)
    try:
        r_1992 = tc.get("/api/article/loi-fake-90/33", params={"as_of": "1992-01-01"})
        assert r_1992.status_code == 200
        assert r_1992.json()["lookup"]["version"]["content"] == "texte initial alpha"

        r_diff = tc.get(
            "/api/article/loi-fake-90/33/diff",
            params={"from_version_id": v1, "to_version_id": v2},
        )
        assert r_diff.status_code == 200
        diff_body = r_diff.json()
        assert diff_body["inserted_words"] > 0 and diff_body["deleted_words"] > 0

        assert (
            tc.get(
                "/api/article/loi-fake-90/33/diff",
                params={"from_version_id": v1, "to_version_id": 9999},
            ).status_code
            == 400
        )
        assert (
            tc.get(
                "/api/article/loi-fake-90/999/diff",
                params={"from_version_id": v1, "to_version_id": v2},
            ).status_code
            == 404
        )
        assert (
            tc.get(
                "/api/article/loi-fake-90/33/diff",
                params={"from_version_id": 0, "to_version_id": v2},
            ).status_code
            == 422
        )

        class _StubVm:
            def as_of(self, article_ref: str, on: str | None = None) -> None:
                raise NotImplementedError("stub")

            def diff(self, from_version_id: int, to_version_id: int) -> VersionDiff:
                raise NotImplementedError("stub")

        app.dependency_overrides[get_version_manager] = _StubVm
        stub_art = tc.get("/api/article/loi-fake-90/33", params={"as_of": "1992-01-01"})
        assert stub_art.status_code == 200 and stub_art.json()["lookup"] is None
        stub_diff = tc.get(
            "/api/article/loi-fake-90/33/diff",
            params={"from_version_id": v1, "to_version_id": v2},
        )
        assert stub_diff.status_code == 501
        assert stub_diff.json()["detail"]["feature"] == "F3.4"
    finally:
        app.dependency_overrides.clear()
        get_settings.cache_clear()


def test_eval_runs_list_and_detail_endpoints(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Test GET /api/eval/runs and /api/eval/runs/{run_id} for 200, 404, 422 and 503."""
    db_file, _, _, run_id = _seed_api_db(tmp_path)
    monkeypatch.setenv("DB_PATH", str(db_file))
    get_settings.cache_clear()
    tc = TestClient(create_app())
    try:
        listed = tc.get("/api/eval/runs", params={"split": "dev", "limit": 10})
        assert listed.status_code == 200
        runs = listed.json()["runs"]
        assert len(runs) == 1 and runs[0]["id"] == run_id and runs[0]["total_questions"] == 1

        detail = tc.get(f"/api/eval/runs/{run_id}")
        assert detail.status_code == 200
        assert detail.json()["run_id"] == run_id and len(detail.json()["outcomes"]) == 1

        assert tc.get("/api/eval/runs/9999").status_code == 404
        assert tc.get("/api/eval/runs", params={"split": "all"}).status_code == 422
        assert tc.get("/api/eval/runs/0").status_code == 422

        monkeypatch.setenv("DB_PATH", str(tmp_path / "missing.sqlite"))
        get_settings.cache_clear()
        assert tc.get("/api/eval/runs").status_code == 503
        assert tc.get(f"/api/eval/runs/{run_id}").status_code == 503
    finally:
        get_settings.cache_clear()


def test_corpus_library_endpoints(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Test GET /api/corpus/stats, /api/texts, and /api/texts/{ref_key}."""
    db_file, _, _, _ = _seed_api_db(tmp_path)
    monkeypatch.setenv("DB_PATH", str(db_file))
    get_settings.cache_clear()
    tc = TestClient(create_app())
    try:
        stats = tc.get("/api/corpus/stats")
        assert stats.status_code == 200
        s_body = stats.json()
        assert s_body["legal_texts"] == 2 and s_body["articles"] == 2
        assert s_body["source_list"][0]["name"] == "JORADP"

        texts = tc.get("/api/texts", params={"kind": "loi", "language": "fr"})
        assert texts.status_code == 200
        t_body = texts.json()
        assert t_body["total"] == 1 and t_body["items"][0]["ref_key"] == "loi-fake-90"

        detail = tc.get("/api/texts/loi-fake-90")
        assert detail.status_code == 200
        d_body = detail.json()
        assert d_body["text"]["ref_key"] == "loi-fake-90"
        assert len(d_body["structural_units"]) == 1
        assert [a["number"] for a in d_body["articles"]] == ["33"]
        assert len(d_body["relations"]) == 1

        assert tc.get("/api/texts", params={"language": "es"}).status_code == 422
        assert tc.get("/api/texts/BAD_KEY").status_code == 422
        assert tc.get("/api/texts/missing-text").status_code == 404

        monkeypatch.setenv("DB_PATH", str(tmp_path / "absent.sqlite"))
        get_settings.cache_clear()
        assert tc.get("/api/corpus/stats").status_code == 503
        assert tc.get("/api/texts").status_code == 503
        assert tc.get("/api/texts/loi-fake-90").status_code == 503
    finally:
        get_settings.cache_clear()


def test_graph_review_and_collect_501_bad_input_and_wired_overrides(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Test 501, 422 bad inputs, and 200 wired behaviour for graph, review, and collect routes."""
    db_file, _, _, _ = _seed_api_db(tmp_path)
    monkeypatch.setenv("DB_PATH", str(db_file))
    get_settings.cache_clear()
    app = create_app()
    tc = TestClient(app)
    try:
        assert tc.get("/api/graph").status_code == 200
        assert tc.get("/api/graph", params={"as_of": "not-a-date"}).status_code == 422
        assert tc.get("/api/graph", params={"ref_key": "BAD_KEY"}).status_code == 422

        live_review = tc.get("/api/review/items", params={"status": "all"})
        assert live_review.status_code == 200
        assert "relation" in live_review.json()["progress"]
        assert tc.get("/api/review/items", params={"kind": "invalid"}).status_code == 422
        assert tc.get("/api/review/items", params={"limit": 0}).status_code == 422

        assert (
            tc.post(
                "/api/review/relation/0",
                json={"decision": {"decision": "accept", "reviewer": "a"}},
            ).status_code
            == 422
        )
        assert (
            tc.post(
                "/api/review/relation/9999",
                json={"decision": {"decision": "accept", "reviewer": "a"}},
            ).status_code
            == 404
        )
        assert tc.post("/api/collect/run", json={"unexpected": 1}).status_code == 422
        c_ok = tc.post("/api/collect/run", json={"source": "JORADP", "dry_run": True})
        assert c_ok.status_code == 200
        assert c_ok.json()["status"] == "dry_run"
        assert c_ok.json()["source"] == "JORADP"
        assert c_ok.json()["documents_processed"] >= 1
        assert (
            tc.post("/api/collect/run", json={"source": "unknown-src", "dry_run": True}).status_code
            == 400
        )

        class _StubCollector:
            def run_api(self, *, source: str | None = None, dry_run: bool = True) -> dict:
                raise NotImplementedError("stub")

        app.dependency_overrides[get_collection_pipeline] = _StubCollector
        c_501 = tc.post("/api/collect/run", json={"source": "joradp", "dry_run": True})
        assert c_501.status_code == 501 and c_501.json()["detail"]["feature"] == "F1.5"
        del app.dependency_overrides[get_collection_pipeline]

        class _FakeGraph:
            def export(self, *, ref_key: str | None = None, as_of: str | None = None) -> GraphData:
                return GraphData(
                    nodes=[
                        GraphNode(
                            id=ref_key or "loi-90-11",
                            label="Loi 90-11",
                            kind="loi",
                            norm_rank=2,
                        )
                    ],
                    edges=[
                        GraphEdge(
                            source="dec-1",
                            target=ref_key or "loi-90-11",
                            relation_type="applies",
                            status="validated",
                        )
                    ],
                )

        class _FakeQueue:
            def list_items(
                self, *, kind: str | None = None, status: str = "open", limit: int = 50
            ) -> list[ReviewItem]:
                return [
                    ReviewItem(
                        kind="relation",
                        item_id=1,
                        summary="Rel 1",
                        status="open",
                        evidence="Art. 33",
                    )
                ]

            def progress(self) -> dict[str, dict[str, int]]:
                return {"relation": {"open": 1}}

            def decide(self, kind: str, item_id: int, decision: object) -> ReviewItem:
                return ReviewItem(
                    kind="relation",
                    item_id=item_id,
                    summary="Rel 1",
                    status="accepted",
                    evidence="Art. 33",
                )

        app.dependency_overrides[get_graph_service] = _FakeGraph
        app.dependency_overrides[get_review_queue] = _FakeQueue

        g_ok = tc.get("/api/graph", params={"ref_key": "loi-90-11", "as_of": "2025-01-01"})
        assert g_ok.status_code == 200 and g_ok.json()["nodes"][0]["id"] == "loi-90-11"

        r_ok = tc.get("/api/review/items", params={"kind": "relation"})
        assert r_ok.status_code == 200 and len(r_ok.json()["items"]) == 1

        d_ok = tc.post(
            "/api/review/relation/1",
            json={"decision": {"decision": "accept", "reviewer": "akram"}},
        )
        assert d_ok.status_code == 200 and d_ok.json()["status"] == "accepted"
    finally:
        app.dependency_overrides.clear()
        get_settings.cache_clear()


def test_cross_article_versions_diff_endpoint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Test GET /api/diff across two different articles and 404/422 handling."""
    db_file, _, _, _ = _seed_api_db(tmp_path)
    monkeypatch.setenv("DB_PATH", str(db_file))
    get_settings.cache_clear()
    tc = TestClient(create_app())
    try:
        res = tc.get("/api/diff", params={"from_version_id": 1, "to_version_id": 3})
        assert res.status_code == 200
        body = res.json()
        assert body["from_version_id"] == 1 and body["to_version_id"] == 3
        assert body["inserted_words"] >= 1 or body["deleted_words"] >= 1
        assert (
            tc.get("/api/diff", params={"from_version_id": 1, "to_version_id": 9999}).status_code
            == 404
        )
        assert (
            tc.get("/api/diff", params={"from_version_id": 0, "to_version_id": 1}).status_code
            == 422
        )
    finally:
        get_settings.cache_clear()


def test_articles_autocomplete_and_pdf_facsimile_endpoints(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Test GET /api/articles autocomplete and GET /api/source-documents/{doc_id}/page/{p}."""
    import pymupdf

    from app.api import routes as api_routes
    from app.common.repository import insert_source_document

    db_file, _, _, _ = _seed_api_db(tmp_path)
    monkeypatch.setenv("DB_PATH", str(db_file))
    get_settings.cache_clear()

    # Create a tiny valid 2-page PDF inside a monkeypatched data/raw root.
    fake_raw = tmp_path / "data" / "raw"
    fake_raw.mkdir(parents=True)
    pdf_file = fake_raw / "sample.pdf"
    doc = pymupdf.open()
    page1 = doc.new_page()
    page1.insert_text((72, 72), "Page 1")
    doc.new_page()
    doc.save(pdf_file)
    doc.close()

    with connect(db_file) as conn:
        valid_doc = insert_source_document(
            conn,
            source_id=1,
            kind="jo_issue",
            title="Sample JO",
            language="fr",
            url=None,
            local_path=str(pdf_file),
            sha256="1" * 64,
            extraction_method="text_layer",
            page_count=2,
        )
        traversal_doc = insert_source_document(
            conn,
            source_id=1,
            kind="jo_issue",
            title="Outside",
            language="fr",
            url=None,
            local_path=str(tmp_path / "outside.pdf"),
            sha256="2" * 64,
            extraction_method="text_layer",
            page_count=1,
        )
        conn.commit()

    monkeypatch.setattr(
        api_routes,
        "_resolve_raw_pdf",
        lambda lp: pdf_file if lp == str(pdf_file) else None,
    )
    tc = TestClient(create_app())
    try:
        res_all = tc.get("/api/articles", params={"limit": 10})
        assert res_all.status_code == 200 and res_all.json()["total"] >= 1

        res_q = tc.get("/api/articles", params={"q": "33"})
        assert res_q.status_code == 200
        assert any(item["number"] == "33" for item in res_q.json()["items"])

        res_png = tc.get(f"/api/source-documents/{valid_doc}/page/1")
        assert res_png.status_code == 200
        assert res_png.headers["content-type"] == "image/png"
        assert res_png.content.startswith(b"\x89PNG\r\n\x1a\n")

        assert tc.get(f"/api/source-documents/{valid_doc}/page/99").status_code == 404
        assert tc.get(f"/api/source-documents/{traversal_doc}/page/1").status_code == 404
        assert tc.get("/api/source-documents/9999/page/1").status_code == 404
    finally:
        get_settings.cache_clear()
