"""Console demo for Feature F6.3: Time Machine date slider via GET /api/article?as_of=."""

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
    insert_article,
    insert_article_version,
    insert_legal_text,
    set_article_abrogation,
)
from app.main import create_app


def _seed_timeline_db(db_path: Path) -> None:
    """Seed one FAKE article with v1 (2000-2009), v2 (2010-2019), and abrogation on 2020-01-01."""
    db_init(db_path)
    with closing(connect(db_path)) as conn:
        t1 = insert_legal_text(
            conn, ref_key="fake-law", kind="loi", date_signed="2000-01-01", norm_rank=2
        )
        t2 = insert_legal_text(
            conn, ref_key="fake-abrog", kind="loi", date_signed="2020-01-01", norm_rank=2
        )
        art = insert_article(
            conn,
            legal_text_id=t1,
            unit_id=None,
            number="10",
            base_number=10,
            sub_number=None,
            suffix=None,
            order_idx=1,
        )
        set_article_abrogation(conn, art, "2020-01-01", t2)
        insert_article_version(
            conn,
            article_id=art,
            version_kind="original",
            content="Version 1990-2009 fictive : délai de deux lunes.",
            paragraphs=["Version 1990-2009 fictive : délai de deux lunes."],
            valid_from="2000-01-01",
            valid_to="2009-12-31",
        )
        insert_article_version(
            conn,
            article_id=art,
            version_kind="amendment",
            content="Version 2010-2019 fictive : délai de quatre lunes.",
            paragraphs=["Version 2010-2019 fictive : délai de quatre lunes."],
            valid_from="2010-01-01",
            valid_to="2019-12-31",
        )
        conn.commit()


def main(argv: list[str] | None = None) -> int:
    """Demonstrate F6.3 Time Machine lookups across four historical dates."""
    _ = argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print("=== [Jurideazor] Feature F6.3 Demo: Time Machine (as_of) ===")
    prev_db = os.environ.get("DB_PATH")
    try:
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "demo_f6_3.sqlite"
            _seed_timeline_db(db_path)
            os.environ["DB_PATH"] = str(db_path)
            get_settings.cache_clear()
            tc = TestClient(create_app())

            for label, date_str in (
                ("E10 before creation", "1995-06-01"),
                ("v1 superseded", "2005-06-01"),
                ("v2 in force", "2015-06-01"),
                ("E11 abrogated", "2025-01-01"),
            ):
                res = tc.get("/api/article/fake-law/10", params={"as_of": date_str}).json()
                lk = res["lookup"]
                ver = lk["version"]["content"] if lk["version"] else "(none)"
                print(
                    f"  as_of={date_str} ({label}): status={lk['status']} "
                    f"later={lk['later_version_ids']} text={ver}"
                )
    finally:
        if prev_db is None:
            os.environ.pop("DB_PATH", None)
        else:
            os.environ["DB_PATH"] = prev_db
        get_settings.cache_clear()
    print("UI route: http://localhost:5173/?pane=timemachine")
    print("F6.3 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
