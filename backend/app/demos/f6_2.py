"""Console demo for Feature F6.2: Citation panel, version diff, and source provenance."""

from __future__ import annotations

import os
import sys
import tempfile
from contextlib import closing
from pathlib import Path

from fastapi.testclient import TestClient

from app.common.config import get_settings
from app.common.db import connect
from app.common.migrate import db_init
from app.common.repository import (
    get_or_create_source,
    insert_article,
    insert_article_version,
    insert_legal_text,
    insert_source_document,
    insert_structural_unit,
    insert_text_relation,
)
from app.main import create_app


def _seed_db(db_path: Path) -> tuple[int, int]:
    """Seed temp FAKE DB with 2 versions of fake-law#1 and 1 modifies relation."""
    db_init(db_path)
    with closing(connect(db_path)) as conn:
        src = get_or_create_source(conn, name="FAKE_JORADP", base_url="https://example.invalid")
        doc = insert_source_document(
            conn,
            source_id=src,
            kind="jo_issue",
            title="JO FAKE 01",
            language="fr",
            url="https://example.invalid/jo01.pdf",
            local_path=None,
            sha256="2" * 64,
            extraction_method="text_layer",
            page_count=12,
        )
        t1 = insert_legal_text(
            conn,
            ref_key="fake-law",
            source_document_id=doc,
            kind="loi",
            number="99-01",
            date_signed="2000-01-01",
            title="Loi FAKE sur le zorbax",
            norm_rank=2,
        )
        t2 = insert_legal_text(
            conn,
            ref_key="fake-mod",
            source_document_id=doc,
            kind="loi",
            number="10-02",
            date_signed="2010-01-01",
            title="Loi FAKE modificative",
            norm_rank=2,
        )
        unit = insert_structural_unit(
            conn,
            legal_text_id=t1,
            parent_id=None,
            level=1,
            label="Titre I — Principes",
            order_idx=1,
        )
        art = insert_article(
            conn,
            legal_text_id=t1,
            unit_id=unit,
            number="1",
            base_number=1,
            sub_number=None,
            suffix=None,
            order_idx=1,
        )
        v1 = insert_article_version(
            conn,
            article_id=art,
            introduced_by_text_id=t1,
            version_kind="original",
            content="Le zorbax dure deux cycles complets.",
            paragraphs=["Le zorbax dure deux cycles complets."],
            valid_from="2000-01-01",
            valid_to="2009-12-31",
            page_start=3,
            page_end=3,
        )
        v2 = insert_article_version(
            conn,
            article_id=art,
            introduced_by_text_id=t2,
            version_kind="amendment",
            content="Le zorbax dure quatre cycles complets.",
            paragraphs=["Le zorbax dure quatre cycles complets."],
            valid_from="2010-01-01",
            page_start=5,
            page_end=5,
        )
        insert_text_relation(
            conn,
            from_text_id=t2,
            to_article_id=art,
            relation_type="modifies",
            effective_date="2010-01-01",
            status="validated",
        )
        conn.commit()
    return v1, v2


def main(argv: list[str] | None = None) -> int:
    """Demonstrate F6.2 Citation panel endpoints offline via FastAPI TestClient."""
    _ = argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print("=== [Jurideazor] Feature F6.2 Demo: Citation Panel & Provenance ===")
    prev_db = os.environ.get("DB_PATH")
    try:
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "demo_f6_2.sqlite"
            v1, v2 = _seed_db(db_path)
            os.environ["DB_PATH"] = str(db_path)
            get_settings.cache_clear()
            tc = TestClient(create_app())

            art = tc.get("/api/article/fake-law/1", params={"as_of": "2025-01-01"}).json()
            print(
                f"1) GET /api/article/fake-law/1: versions={len(art['versions'])} "
                f"relations={len(art['relations'])} lookup={art['lookup']['status']}"
            )
            print(f"   in-force text: {art['lookup']['version']['content']}")

            diff = tc.get(
                "/api/article/fake-law/1/diff",
                params={"from_version_id": v1, "to_version_id": v2},
            ).json()
            print(
                f"2) GET /api/article/fake-law/1/diff: "
                f"+{diff['inserted_words']} / -{diff['deleted_words']} words"
            )

            prov = tc.get("/api/texts/fake-law").json()
            print(
                f"3) GET /api/texts/fake-law (Source tab): title={prov['text']['title']!r} "
                f"extraction={prov['extraction_method']} pages={prov['page_count']}"
            )
    finally:
        if prev_db is None:
            os.environ.pop("DB_PATH", None)
        else:
            os.environ["DB_PATH"] = prev_db
        get_settings.cache_clear()
    print("UI route: http://localhost:5173/?pane=citation")
    print("F6.2 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
