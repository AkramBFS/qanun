"""Offline console demo for Feature F2.5: Ontology concept loading and tagging."""

import sys
import tempfile
from contextlib import closing
from pathlib import Path

from app.common.db import connect
from app.common.migrate import db_init
from app.common.repository import insert_article, insert_article_version, insert_legal_text
from app.f2_structure.ontology_tagger import OntologyTagger


def main(argv: list[str] | None = None) -> int:
    """Load concepts_fr.csv into a temporary SQLite DB and tag a synthetic article.

    Inputs: optional argv list (unused). Outputs: exit code 0.
    Example: main()
    """
    _ = argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    csv_path = Path(__file__).resolve().parents[3] / "data" / "ontology" / "concepts_fr.csv"
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = Path(tmp_dir) / "f2_5_demo.sqlite"
        db_init(db_path)
        with closing(connect(db_path)) as conn:
            tid = insert_legal_text(conn, ref_key="fake-law", kind="loi", norm_rank=2)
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
            insert_article_version(
                conn,
                article_id=aid,
                content="Le travailleur bénéficie d'un congé annuel et du repos hebdomadaire.",
                paragraphs=["Le travailleur bénéficie d'un congé annuel."],
            )
            conn.commit()
        tagger = OntologyTagger(db_path)
        n_concepts = tagger.load_concepts_csv(csv_path)
        tags = tagger.tag_article(aid)
        print(f"F2.5 loaded {n_concepts} concepts; tagged article with: {tags}")
    print("F2.5 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
