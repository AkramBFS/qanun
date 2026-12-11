"""Offline console demo for Feature F2.6: Human review queue."""

import sys
import tempfile
from contextlib import closing
from pathlib import Path

from app.common.db import connect
from app.common.migrate import db_init
from app.common.models import ReviewDecision
from app.common.repository import insert_legal_text, insert_text_relation
from app.f2_structure.review_queue import ReviewQueue


def main(argv: list[str] | None = None) -> int:
    """Seed a proposed relation in a temporary DB, list it, and accept it via ReviewQueue.

    Inputs: optional argv list (unused). Outputs: exit code 0.
    Example: main()
    """
    _ = argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = Path(tmp_dir) / "f2_6_demo.sqlite"
        db_init(db_path)
        with closing(connect(db_path)) as conn:
            t1 = insert_legal_text(conn, ref_key="fake-a", kind="loi", norm_rank=2)
            t2 = insert_legal_text(conn, ref_key="fake-b", kind="loi", norm_rank=2)
            rid = insert_text_relation(
                conn,
                from_text_id=t2,
                to_text_id=t1,
                relation_type="cites",
                evidence_snippet="Vu la loi fictive.",
                status="proposed",
            )
            conn.commit()
        queue = ReviewQueue(db_path)
        items = queue.list_items(kind="relation", status="open")
        print(f"F2.6 open items={len(items)} progress={queue.progress()['relation']}")
        decided = queue.decide(
            "relation", rid, ReviewDecision(decision="accept", reviewer="demo-reviewer")
        )
        print(f"F2.6 decided item={decided.item_id} status={decided.status}")
    print("F2.6 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
