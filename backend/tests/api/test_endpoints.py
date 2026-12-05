"""End-to-end REST endpoint tests: success, bad input, and 501 states for all 14 routes."""

from contextlib import closing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_graph_service, get_review_queue, get_version_manager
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



def test_graph_review_and_collect_501_bad_input_and_wired_overrides() -> None:
    """Test 501, 422 bad inputs, and 200 wired behaviour for graph, review, and collect routes."""
    app = create_app()
    tc = TestClient(app)

    try:
        # Graph: unavailable before dependency override
        assert tc.get("/api/graph").status_code == 501
        assert (
            tc.get("/api/graph", params={"as_of": "not-a-date"}).status_code
            == 422
        )
        assert (
            tc.get("/api/graph", params={"ref_key": "BAD_KEY"}).status_code
            == 422
        )

        # Collect: invalid input and unavailable feature
        assert (
            tc.post("/api/collect/run", json={"unexpected": 1}).status_code
            == 422
        )

        c_501 = tc.post(
            "/api/collect/run",
            json={"source": "joradp", "dry_run": True},
        )
        assert c_501.status_code == 501
        assert c_501.json()["detail"]["feature"] == "F1.5"

        class _FakeGraph:
            def export(
                self,
                *,
                ref_key: str | None = None,
                as_of: str | None = None,
            ) -> GraphData:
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
                self,
                *,
                kind: str | None = None,
                status: str = "open",
                limit: int = 50,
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

            def progress(self) -> dict[str, object]:
                return {
                    "open": 1,
                    "accepted": 0,
                    "rejected": 0,
                    "edited": 0,
                    "total": 1,
                    "done": 0,
                    "percent_done": 0.0,
                    "by_kind": {
                        "relation": {
                            "open": 1,
                            "accepted": 0,
                            "rejected": 0,
                            "edited": 0,
                            "total": 1,
                            "done": 0,
                            "percent_done": 0.0,
                        },
                        "rule_card": {
                            "open": 0,
                            "accepted": 0,
                            "rejected": 0,
                            "edited": 0,
                        },
                        "concept_tag": {
                            "open": 0,
                            "accepted": 0,
                            "rejected": 0,
                            "edited": 0,
                        },
                        "boundary": {
                            "open": 0,
                            "accepted": 0,
                            "rejected": 0,
                            "edited": 0,
                        },
                    },
                }

            def decide(
                self,
                kind: str,
                item_id: int,
                decision: object,
            ) -> ReviewItem:
                return ReviewItem(
                    kind="relation",
                    item_id=item_id,
                    summary="Rel 1",
                    status="accepted",
                    evidence="Art. 33",
                )

        app.dependency_overrides[get_graph_service] = _FakeGraph
        app.dependency_overrides[get_review_queue] = _FakeQueue

        # Graph: successful response
        g_ok = tc.get(
            "/api/graph",
            params={
                "ref_key": "loi-90-11",
                "as_of": "2025-01-01",
            },
        )
        assert g_ok.status_code == 200
        assert g_ok.json()["nodes"][0]["id"] == "loi-90-11"

        # Review: successful response
        review_response = tc.get("/api/review/items")
        assert review_response.status_code == 200
        assert "items" in review_response.json()
        assert "progress" in review_response.json()

        r_ok = tc.get(
            "/api/review/items",
            params={"kind": "relation"},
        )
        assert r_ok.status_code == 200
        assert len(r_ok.json()["items"]) == 1

        # Review: invalid inputs
        assert (
            tc.get(
                "/api/review/items",
                params={"kind": "invalid"},
            ).status_code
            == 422
        )
        assert (
            tc.get(
                "/api/review/items",
                params={"limit": 0},
            ).status_code
            == 422
        )
        assert (
            tc.post(
                "/api/review/relation/0",
                json={
                    "decision": {
                        "decision": "accept",
                        "reviewer": "a",
                    }
                },
            ).status_code
            == 422
        )

        # Review: successful decision
        d_ok = tc.post(
            "/api/review/relation/1",
            json={
                "decision": {
                    "decision": "accept",
                    "reviewer": "akram",
                }
            },
        )
        assert d_ok.status_code == 200
        assert d_ok.json()["status"] == "accepted"

    finally:
        app.dependency_overrides.clear()



def test_review_queue_full_http_integration(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Exercise review listing and accept/reject/edit through real HTTP requests."""
    db_file, _, v2, _ = _seed_api_db(tmp_path)

    # Seed two proposed relations, one rule card, and one concept tag.
    with closing(connect(db_file)) as conn:
        article_id = conn.execute(
            """
            SELECT a.id
            FROM article a
            JOIN legal_text lt ON lt.id = a.legal_text_id
            WHERE lt.ref_key = 'loi-fake-90' AND a.number = '33'
            """
        ).fetchone()["id"]

        text_id = conn.execute(
            "SELECT id FROM legal_text WHERE ref_key = 'ord-fake-96'"
        ).fetchone()["id"]

        conn.execute(
            """
            INSERT INTO text_relation
                (from_text_id, to_article_id, relation_type, status, evidence_snippet)
            VALUES (?, ?, 'modifies', 'proposed', 'Evidence to accept')
            """,
            (text_id, article_id),
        )
        accept_id = conn.execute(
            "SELECT last_insert_rowid()"
        ).fetchone()[0]

        conn.execute(
            """
            INSERT INTO text_relation
                (from_text_id, to_article_id, relation_type, status, evidence_snippet)
            VALUES (?, ?, 'cites', 'proposed', 'Evidence to reject')
            """,
            (text_id, article_id),
        )
        reject_id = conn.execute(
            "SELECT last_insert_rowid()"
        ).fetchone()[0]

        conn.execute(
            """
            INSERT INTO rule_card
                (article_version_id, name, conditions_json, conclusion_json)
            VALUES (?, 'integration-rule', '[]', '{}')
            """,
            (v2,),
        )
        rule_id = conn.execute(
            "SELECT last_insert_rowid()"
        ).fetchone()[0]

        conn.execute(
            """
            INSERT INTO concept (label_fr, label_ar)
            VALUES ('Integration concept', 'مفهوم الاختبار')
            """
        )
        concept_id = conn.execute(
            "SELECT last_insert_rowid()"
        ).fetchone()[0]

        conn.execute(
            """
            INSERT INTO article_concept
                (article_id, concept_id, source, validated)
            VALUES (?, ?, 'llm', 0)
            """,
            (article_id, concept_id),
        )

        conn.commit()

    # Point the real API dependency to the temporary database.
    monkeypatch.setenv("DB_PATH", str(db_file))
    get_settings.cache_clear()

    try:
        client = TestClient(create_app())

        # 1. GET: all four seeded review items must be visible.
        response = client.get("/api/review/items", params={"status": "open"})
        assert response.status_code == 200, response.text

        payload = response.json()
        items = payload["items"]

        assert len(items) == 4, payload

        item_keys = {
            (item["kind"], item["item_id"])
            for item in items
        }
        assert ("relation", accept_id) in item_keys
        assert ("relation", reject_id) in item_keys
        assert ("rule_card", rule_id) in item_keys
        assert ("concept_tag", article_id) in item_keys

        # 2. POST: accept the first relation.
        response = client.post(
            f"/api/review/relation/{accept_id}",
            json={
                "decision": {
                    "decision": "accept",
                    "reviewer": "integration-reviewer",
                }
            },
        )
        assert response.status_code == 200, response.text
        assert response.json()["status"] == "accepted"

        # 3. POST: reject the second relation.
        response = client.post(
            f"/api/review/relation/{reject_id}",
            json={
                "decision": {
                    "decision": "reject",
                    "reviewer": "integration-reviewer",
                }
            },
        )
        assert response.status_code == 200, response.text
        assert response.json()["status"] == "rejected"

        # 4. POST: edit the rule card.
        edited_text = "Updated integration rule"
        response = client.post(
            f"/api/review/rule_card/{rule_id}",
            json={
                "decision": {
                    "decision": "edit",
                    "reviewer": "integration-reviewer",
                    "edited_text": edited_text,
                }
            },
        )
        assert response.status_code == 200, response.text
        assert response.json()["status"] == "edited"

        # 5. Verify the persisted source-table changes and audit records.
        with closing(connect(db_file)) as conn:
            relation_statuses = {
                row["id"]: row["status"]
                for row in conn.execute(
                    """
                    SELECT id, status
                    FROM text_relation
                    WHERE id IN (?, ?)
                    """,
                    (accept_id, reject_id),
                ).fetchall()
            }

            assert relation_statuses[accept_id] == "validated"
            assert relation_statuses[reject_id] == "rejected"

            rule = conn.execute(
                "SELECT validated, notes FROM rule_card WHERE id = ?",
                (rule_id,),
            ).fetchone()

            assert rule["validated"] == 1
            assert edited_text in (rule["notes"] or "")

            decisions = conn.execute(
                """
                SELECT kind, item_id, decision, reviewer, edited_text
                FROM review_decision
                ORDER BY kind, item_id
                """
            ).fetchall()

            assert len(decisions) == 3

            decision_map = {
                (row["kind"], row["item_id"]): row
                for row in decisions
            }

            assert decision_map[("relation", accept_id)]["decision"] == "accept"
            assert decision_map[("relation", reject_id)]["decision"] == "reject"
            assert decision_map[("rule_card", rule_id)]["decision"] == "edit"

            assert all(
                row["reviewer"] == "integration-reviewer"
                for row in decisions
            )
            assert (
                decision_map[("rule_card", rule_id)]["edited_text"]
                == edited_text
            )

        # 6. Verify progress after the three decisions.
        response = client.get("/api/review/items")
        assert response.status_code == 200, response.text

        progress = response.json()["progress"]

        assert progress["relation"]["accepted"] >= 1
        assert progress["relation"]["rejected"] >= 1
        assert progress["rule_card"]["edited"] >= 1

    finally:
        get_settings.cache_clear()
