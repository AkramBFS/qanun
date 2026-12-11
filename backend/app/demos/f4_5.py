"""Offline console demo for Feature F4.5: Law Graph, norm ranking, and RDF/SPARQL."""

import sys
import tempfile
from contextlib import closing
from pathlib import Path

from app.common.db import connect
from app.common.migrate import db_init
from app.common.models import RetrievedArticle
from app.common.repository import (
    insert_article,
    insert_article_version,
    insert_legal_text,
    insert_text_relation,
)
from app.f4_retrieval.graph import GraphService
from app.f4_retrieval.rdf_export import run_sparql_select


def main(argv: list[str] | None = None) -> int:
    """Demonstrate GraphService norm ranking, graph export, and RDF/SPARQL offline.

    Inputs: optional argv list (unused). Outputs: exit code 0.
    Example: main()
    """
    _ = argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = Path(tmp_dir) / "f4_5_demo.sqlite"
        db_init(db_path)
        with closing(connect(db_path)) as conn:
            t_law = insert_legal_text(conn, ref_key="fake-law", kind="loi", norm_rank=2)
            t_circ = insert_legal_text(conn, ref_key="fake-circ", kind="circulaire", norm_rank=5)
            a1 = insert_article(
                conn,
                legal_text_id=t_law,
                unit_id=None,
                number="1",
                base_number=1,
                sub_number=None,
                suffix=None,
                order_idx=1,
            )
            v1 = insert_article_version(conn, article_id=a1, content="Loi.", paragraphs=["Loi."])
            a2 = insert_article(
                conn,
                legal_text_id=t_circ,
                unit_id=None,
                number="1",
                base_number=1,
                sub_number=None,
                suffix=None,
                order_idx=1,
            )
            v2 = insert_article_version(conn, article_id=a2, content="Circ.", paragraphs=["Circ."])
            insert_text_relation(
                conn,
                from_text_id=t_circ,
                to_text_id=t_law,
                relation_type="applies",
                status="validated",
            )
            conn.commit()

        svc = GraphService(db_path)
        items = [
            RetrievedArticle(
                version_id=v2,
                ref="fake-circ#1",
                language="fr",
                rank=1,
                score=0.9,
                found_by=["bm25"],
            ),
            RetrievedArticle(
                version_id=v1,
                ref="fake-law#1",
                language="fr",
                rank=2,
                score=0.8,
                found_by=["bm25"],
            ),
        ]
        ranked, conflicts = svc.rank_by_norm(items)
        graph_data = svc.export()
        sparql_rows = run_sparql_select(
            db_path,
            "PREFIX juri: <https://jurideazor.local/vocab#> "
            "SELECT ?s ?t WHERE { ?s juri:applies ?t }",
        )
        print(f"F4.5 norm-ranked top={ranked[0].ref} conflicts={len(conflicts)}")
        print(f"F4.5 graph nodes={len(graph_data.nodes)} edges={len(graph_data.edges)}")
        print(f"F4.5 SPARQL applies edges={len(sparql_rows)}")
    print("F4.5 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
