"""Console demo for Feature F6.6: Evaluation dashboard REST endpoints (dev/heldout split)."""

from __future__ import annotations

import os
import sys
import tempfile
from contextlib import closing
from pathlib import Path

from fastapi.testclient import TestClient

from app.api.deps import get_eval_runner
from app.common.config import get_settings
from app.common.db import connect
from app.common.migrate import db_init
from app.common.models import EvalQuestion
from app.common.repository import (
    insert_article,
    insert_article_version,
    insert_legal_text,
    rebuild_fts,
    save_qa_tests,
)
from app.f4_retrieval.bm25 import Bm25Retriever
from app.f7_eval.runner import EvalRunner
from app.main import create_app


def _seed_eval_db(db_path: Path) -> None:
    """Seed minimal FAKE articles and dev/heldout qa_test questions."""
    db_init(db_path)
    with closing(connect(db_path)) as conn:
        t1 = insert_legal_text(conn, ref_key="fake-law", kind="loi", norm_rank=2)
        for idx, body in enumerate(
            (
                "Le zorbax du matin fixe la règle principale.",
                "La quelmite bleue précise le second cas.",
            ),
            start=1,
        ):
            aid = insert_article(
                conn,
                legal_text_id=t1,
                unit_id=None,
                number=str(idx),
                base_number=idx,
                sub_number=None,
                suffix=None,
                order_idx=idx,
            )
            insert_article_version(
                conn, article_id=aid, content=body, paragraphs=[body], valid_from="2020-01-01"
            )
        rebuild_fts(conn)
        questions = [
            EvalQuestion(
                external_id="Q-F66-1",
                question="zorbax",
                language="fr",
                level="direct",
                split="dev",
                expected_article_refs=["fake-law#1"],
            ),
            EvalQuestion(
                external_id="Q-F66-2",
                question="quelmite",
                language="fr",
                level="combined",
                split="dev",
                expected_article_refs=["fake-law#2"],
            ),
            EvalQuestion(
                external_id="Q-F66-3",
                question="zorbax heldout",
                language="fr",
                level="direct",
                split="heldout",
                expected_article_refs=["fake-law#1"],
            ),
        ]
        save_qa_tests(conn, [(q, q.expected_article_refs) for q in questions])
        conn.commit()


def main(argv: list[str] | None = None) -> int:
    """Demonstrate F6.6 Evaluation dashboard API endpoints offline."""
    _ = argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print("=== [Jurideazor] Feature F6.6 Demo: Evaluation Dashboard API ===")
    prev_db = os.environ.get("DB_PATH")
    try:
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "demo_f6_6.sqlite"
            _seed_eval_db(db_path)
            os.environ["DB_PATH"] = str(db_path)
            get_settings.cache_clear()

            app = create_app()
            app.dependency_overrides[get_eval_runner] = lambda: EvalRunner(
                db_path, {"bm25": Bm25Retriever(db_path)}
            )
            tc = TestClient(app)

            run_resp = tc.post(
                "/api/eval/run",
                json={
                    "config": {
                        "name": "demo-f6-6-dev-bm25",
                        "retriever": "bm25",
                        "split": "dev",
                        "use_llm": False,
                    },
                    "store": True,
                },
            ).json()
            summary = run_resp["summary"]
            print(
                f"1) POST /api/eval/run: run_id={run_resp['run_id']} n={summary['n']} "
                f"hit@1={summary['hit_at_1']:.3f} mrr={summary['mrr']:.3f} "
                f"citation_validity={summary['citation_validity']}"
            )

            runs = tc.get("/api/eval/runs", params={"split": "dev"}).json()["runs"]
            print(f"2) GET /api/eval/runs?split=dev: {len(runs)} saved run(s)")

            loaded = tc.get(f"/api/eval/runs/{run_resp['run_id']}").json()
            print(
                f"3) GET /api/eval/runs/{run_resp['run_id']}: "
                f"outcomes={len(loaded['outcomes'])} llm_calls={loaded['llm_calls']}"
            )
    finally:
        if prev_db is None:
            os.environ.pop("DB_PATH", None)
        else:
            os.environ["DB_PATH"] = prev_db
        get_settings.cache_clear()
    print("UI route: http://localhost:5173/?page=evaluation")
    print("F6.6 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
