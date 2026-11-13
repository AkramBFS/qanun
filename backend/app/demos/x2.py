"""Console demo for Feature X2 (database schema, migrations, data-access layer)."""

import tempfile
from pathlib import Path

from app.common.db import connect
from app.common.migrate import db_init
from app.common.repository import (
    count_rows,
    get_or_create_source,
    insert_article,
    insert_article_version,
    insert_legal_text,
    insert_source_document,
    insert_structural_unit,
    rebuild_fts,
)


def main() -> int:
    """Run console demonstration of database schema, repository, and FTS5 search."""
    print("=== [Jurideazor] Feature X2 Demo: Database Schema & Access ===")

    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = Path(tmp_dir) / "demo_x2.sqlite"
        print(f"Creating demo database at {db_path}...")
        applied = db_init(db_path)
        print(f"Applied migrations: {applied}")

        conn = connect(db_path)
        try:
            ver_row = conn.execute("SELECT sqlite_version();").fetchone()
            print(f"SQLite Version: {ver_row[0]}")

            # Inspect tables
            tables = [
                row[0]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;"
                ).fetchall()
                if not row[0].startswith("fts_article_")
            ]
            print(f"Tables ({len(tables)}): {', '.join(tables)}")

            # Insert fake demonstration rows
            src_id = get_or_create_source(conn, name="DEMO_SOURCE", licence="Public Domain")
            doc_id = insert_source_document(
                conn,
                source_id=src_id,
                kind="consolidated_text",
                title="Loi FAKE Démo",
                language="fr",
                url=None,
                local_path=None,
                sha256="demo_sha256_hash",
                extraction_method="text_layer",
                page_count=10,
            )
            lt_id = insert_legal_text(
                conn,
                ref_key="loi-demo-90",
                kind="loi",
                norm_rank=2,
                number="90-99",
                date_signed="1990-01-01",
                title="Loi de démonstration",
                source_document_id=doc_id,
                is_consolidated=True,
            )
            u_id = insert_structural_unit(
                conn,
                legal_text_id=lt_id,
                parent_id=None,
                level=1,
                label="TITRE I - RELATIONS DE TRAVAIL",
                order_idx=1,
            )
            a1 = insert_article(
                conn,
                legal_text_id=lt_id,
                unit_id=u_id,
                number="1",
                base_number=1,
                sub_number=None,
                suffix=None,
                order_idx=1,
            )
            insert_article_version(
                conn,
                article_id=a1,
                content="La période d’essai du travailleur est fixée par la convention collective.",
                paragraphs=[
                    "La période d’essai du travailleur est fixée par la convention collective."
                ],
            )
            a2 = insert_article(
                conn,
                legal_text_id=lt_id,
                unit_id=u_id,
                number="2",
                base_number=2,
                sub_number=None,
                suffix=None,
                order_idx=2,
            )
            insert_article_version(
                conn,
                article_id=a2,
                content="L’employeur et l’organisme employeur garantissent la sécurité.",
                paragraphs=["L’employeur et l’organisme employeur garantissent la sécurité."],
            )

            # Rebuild FTS
            fts_count = rebuild_fts(conn)
            conn.commit()
            print(f"Rebuilt FTS index entries: {fts_count}")

            # Print row counts
            print("\nRow counts:")
            for t in [
                "source",
                "source_document",
                "legal_text",
                "structural_unit",
                "article",
                "article_version",
                "fts_article",
            ]:
                print(f"  {t:<20}: {count_rows(conn, t)}")

            # Run MATCH query with bm25 ordering
            query = "periode AND essai"
            print(f"\nRunning BM25 search for '{query}':")
            results = conn.execute(
                "SELECT rowid, bm25(fts_article) AS rank, body, headings "
                "FROM fts_article WHERE fts_article MATCH ? "
                "ORDER BY bm25(fts_article);",
                (query,),
            ).fetchall()
            for r in results:
                print(f"  [rowid={r['rowid']}] score={r['rank']:.4f} headings={r['headings']!r}")
                print(f"    body: {r['body']!r}")

        finally:
            conn.close()

    print("\nTemporary demo database cleaned up successfully.")
    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())
