"""Console demo for Feature F3.2: amendments around a consolidated snapshot (FAKE data)."""

import tempfile
from contextlib import closing
from pathlib import Path

from app.common.db import connect
from app.common.migrate import db_init
from app.common.repository import (
    insert_article,
    insert_article_version,
    insert_legal_text,
    insert_text_relation,
)
from app.f3_versions.timeline import TimelineConflict
from app.f3_versions.version_manager import VersionManager

_LEAD = "L'article 5 de la loi n° 00-99 est modifié comme suit :"


def _build(path: Path) -> list[int]:
    """Create a FAKE article with its original and snapshot wordings, and three relations."""
    db_init(path)
    with closing(connect(path)) as conn:
        law = insert_legal_text(
            conn, ref_key="loi-00-99", kind="loi", norm_rank=2, snapshot_not_before="1997-01-11"
        )
        article = insert_article(
            conn,
            legal_text_id=law,
            unit_id=None,
            number="5",
            base_number=5,
            sub_number=None,
            suffix=None,
            order_idx=1,
        )
        for body, start, kind in (
            ("Trois jetons.", "1990-05-01", "original"),
            ("Cinq jetons.", None, "consolidated_snapshot"),
        ):
            insert_article_version(
                conn,
                article_id=article,
                content=body,
                paragraphs=[body],
                valid_from=start,
                version_kind=kind,
            )
        relations = []
        for number, body, date in (
            ("00-01", "Quatre jetons.", "1992-01-01"),
            ("00-02", "Cinq jetons.", "1996-07-10"),
            ("00-03", "..... Fin.", "1996-09-01"),
        ):
            text = insert_legal_text(
                conn, ref_key=f"loi-{number}", kind="loi", norm_rank=2, date_signed=date
            )
            relations.append(
                insert_text_relation(
                    conn,
                    from_text_id=text,
                    to_text_id=law,
                    relation_type="modifies",
                    effective_date=date,
                    evidence_snippet=f"{_LEAD} « Art. 5. — {body} »",
                    status="validated",
                )
            )
        conn.commit()
    return relations


def main() -> int:
    """Apply three relations: two are accepted, one is refused because text is missing."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "fake.sqlite"
        relations = _build(path)
        manager = VersionManager(path)
        for relation in relations:
            try:
                print(f"relation {relation}: versions {manager.apply_relation(relation)}")
            except TimelineConflict as exc:
                print(f"relation {relation}: REFUSED ({exc})")
        for view in manager.list_versions("loi-00-99#5"):
            print(f"{view.valid_from} -> {view.valid_to}: {view.content}")
    print("F3.2 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
