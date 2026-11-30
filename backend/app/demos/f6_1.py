"""Console demo for Feature F6.1: Ask page REST contract (E22, E23, E24, 4-part answer)."""

from __future__ import annotations

import os
import sys
import tempfile
from contextlib import closing
from pathlib import Path

from fastapi.testclient import TestClient

from app.api.deps import get_pipeline
from app.common.config import get_settings
from app.common.db import connect
from app.common.migrate import db_init
from app.common.models import Answer, AskRequest, CitedArticle, StageTrace, VerifiedClaim
from app.common.repository import (
    get_or_create_source,
    insert_article,
    insert_article_version,
    insert_legal_text,
    insert_source_document,
    rebuild_fts,
    upsert_article_embedding,
)
from app.main import create_app


class _DemoAskPipeline:
    """Offline fake pipeline returning a deterministic 4-part verified Answer."""

    def run(self, request: AskRequest, *, today: str | None = None) -> Answer:
        _ = today
        return Answer(
            question=request.question,
            language="fr",
            status="answered",
            confidence="high",
            as_of_date=request.as_of_date,
            short_answer="Le zorbax fictif s'applique selon fake-law#1.",
            explanation="D'après fake-law#1, le zorbax fictif dure trois cycles.",
            claims=[
                VerifiedClaim(
                    sentence="Le zorbax fictif dure trois cycles.",
                    ref="fake-law#1",
                    quote="zorbax fictif dure trois cycles",
                    version_id=1,
                    verified=True,
                )
            ],
            cited_articles=[
                CitedArticle(
                    ref="fake-law#1",
                    version_id=1,
                    language="fr",
                    text="Le zorbax fictif dure trois cycles.",
                    valid_from="2020-01-01",
                    valid_to=None,
                    superseded=False,
                    snapshot_note=None,
                    pdf_page=1,
                    source_document_id=1,
                )
            ],
            confidence_reasons=["verified, single clear source"],
            limitations=["Information uniquement, ce n’est pas un conseil juridique."],
            stages=[
                StageTrace(stage="Q0", name="normalize", feature="F5.1", status="ok"),
                StageTrace(
                    stage="Q6",
                    name="generation",
                    feature="F5.2",
                    status="ok",
                    data={
                        "model_name": "fake-model",
                        "cache_hit": True,
                        "prompt_file": "prompts/answer_generation.v1.txt",
                        "schema_name": "GeneratedAnswer",
                        "repair_attempts": 0,
                    },
                ),
            ],
        )


def _seed_db(db_path: Path) -> None:
    """Create a tiny FAKE SQLite database with FTS5 and embedding rows for /api/health."""
    db_init(db_path)
    with closing(connect(db_path)) as conn:
        src = get_or_create_source(conn, name="FAKE_SOURCE")
        doc = insert_source_document(
            conn,
            source_id=src,
            kind="consolidated_text",
            title="Fake Law",
            language="fr",
            url=None,
            local_path=None,
            sha256="1" * 64,
            extraction_method="text_layer",
            page_count=1,
        )
        tid = insert_legal_text(
            conn,
            ref_key="fake-law",
            source_document_id=doc,
            kind="loi",
            title="Loi FAKE",
            norm_rank=2,
        )
        aid = insert_article(
            conn,
            legal_text_id=tid,
            unit_id=None,
            number="1",
            base_number=1,
            sub_number=None,
            suffix=None,
            order_idx=1,
        )
        vid = insert_article_version(
            conn,
            article_id=aid,
            content="Le zorbax fictif dure trois cycles.",
            paragraphs=["Le zorbax fictif dure trois cycles."],
            valid_from="2020-01-01",
        )
        rebuild_fts(conn)
        upsert_article_embedding(
            conn, version_id=vid, model="fake-embed", dim=1, vector=b"\x00\x00\x80\x3f"
        )
        conn.commit()


def main(argv: list[str] | None = None) -> int:
    """Demonstrate F6.1 Ask page endpoints offline via FastAPI TestClient."""
    _ = argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print("=== [Jurideazor] Feature F6.1 Demo: Ask Page API ===")
    prev_db = os.environ.get("DB_PATH")
    try:
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "demo_f6_1.sqlite"
            _seed_db(db_path)
            os.environ["DB_PATH"] = str(db_path)
            get_settings.cache_clear()

            app = create_app()
            app.dependency_overrides[get_pipeline] = lambda: _DemoAskPipeline()
            tc = TestClient(app)

            health = tc.get("/api/health").json()
            print(
                f"1) GET /api/health (E24): status={health['status']} warnings={health['warnings']}"
            )

            ok = tc.post("/api/ask", json={"question": "Quelle est la règle du zorbax ?"}).json()
            print(
                f"2) POST /api/ask: status={ok['status']} confidence={ok['confidence']} "
                f"claims={len(ok['claims'])} cited={len(ok['cited_articles'])}"
            )
            print(f"   short_answer: {ok['short_answer']}")

            pii = tc.post("/api/ask", json={"question": "Contact test@example.dz pour zorbax ?"})
            print(
                f"3) POST /api/ask (E22 PII): warning={pii.headers['X-Personal-Data-Warning']} "
                f"categories={pii.headers.get('X-Personal-Data-Categories')}"
            )

            bad = tc.post("/api/ask", json={"question": "   "})
            print(f"4) POST /api/ask (E23 blank): HTTP {bad.status_code}")
    finally:
        if prev_db is None:
            os.environ.pop("DB_PATH", None)
        else:
            os.environ["DB_PATH"] = prev_db
        get_settings.cache_clear()
    print("UI route: http://localhost:5173/ (start with: python tools/run.py dev-frontend)")
    print("F6.1 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
