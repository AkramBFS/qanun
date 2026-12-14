"""Tests for the loi 90-11 articles changed or inserted by ordonnance 96-21 (F3.2).

The same loader as Arts. 73, 73-1, 73-4 reads a fourth manifest. Expected dates and words come
from that manifest, read on JO n° 17/1990 pp. 489-499 (original wordings) and JO n° 43/1996
pp. 6-8 (ordonnance 96-21, Arts. 2-21).
"""

import json
from contextlib import closing
from pathlib import Path

from app.common.db import connect
from app.common.migrate import db_init
from app.common.repository import (
    insert_article,
    insert_article_version,
    insert_legal_text,
    rebuild_fts,
)
from app.f3_versions.art73_loader import load_article_73_versions, versions_table
from app.f3_versions.timeline import TimelineConflict
from app.f3_versions.version_manager import VersionManager

_MANIFEST = (
    Path(__file__).resolve().parents[3] / "data" / "manifests" / "loi-90-11-ord-96-21.verified.json"
)


def _manifest() -> dict:
    """Read the real manifest."""
    return json.loads(_MANIFEST.read_text(encoding="utf-8"))


def _confirmed_copy(tmp_path: Path) -> Path:
    """Copy the manifest into tmp_path, marked as confirmed by a reviewer."""
    manifest = _manifest()
    manifest["confirmed_by"], manifest["confirmed_on"] = "Reviewer", "2026-12-11"
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    return path


def _number_parts(number: str) -> tuple[int, str | None]:
    """Split '93 bis' into (93, 'bis') and '98' into (98, None)."""
    base, _, suffix = number.partition(" ")
    return int(base), suffix or None


def _seed_db(path: Path) -> None:
    """Create loi 90-11 with undated snapshots of every manifest article, and the 96-21 stub."""
    db_init(path)
    with closing(connect(path)) as conn:
        law_id = insert_legal_text(
            conn,
            ref_key="loi-90-11",
            kind="loi",
            number="90-11",
            date_signed="1990-04-21",
            norm_rank=2,
            is_consolidated=True,
            snapshot_not_before="1997-01-11",
        )
        insert_legal_text(
            conn,
            ref_key="ordonnance-96-21",
            kind="ordonnance",
            number="96-21",
            date_signed="1996-07-09",
            norm_rank=2,
            is_stub=True,
        )
        for order, article in enumerate(_manifest()["articles"], start=1):
            base, suffix = _number_parts(article["number"])
            article_id = insert_article(
                conn,
                legal_text_id=law_id,
                unit_id=None,
                number=article["number"],
                base_number=base,
                sub_number=None,
                suffix=suffix,
                order_idx=order,
            )
            body = f"Texte consolidé de l'article {article['number']}."
            insert_article_version(conn, article_id=article_id, content=body, paragraphs=[body])
        rebuild_fts(conn)
        conn.commit()


def test_rewritten_article_has_its_1990_and_1996_wordings(tmp_path: Path) -> None:
    db_path = tmp_path / "test.sqlite"
    _seed_db(db_path)
    report = load_article_73_versions(db_path, _confirmed_copy(tmp_path))
    assert (report.versions_written, report.relations_recorded) == (28, 16)

    vm = VersionManager(db_path)
    # Art. 98 (JO n° 17/1990 p. 496), rewritten by 96-21 Art. 14 (JO n° 43/1996 p. 7).
    old_98 = vm.as_of("loi-90-11#98", on="1995-01-01").version
    assert old_98 is not None
    assert (old_98.valid_from, old_98.valid_to) == ("1990-04-25", "1996-07-09")
    assert old_98.content.startswith("Le mode d'élection")
    new_98 = vm.as_of("loi-90-11#98").version
    assert new_98 is not None
    assert new_98.content.startswith("Le scrutin est à deux (2) tours.")


def test_completed_article_keeps_its_text_and_gains_the_new_case(tmp_path: Path) -> None:
    db_path = tmp_path / "test.sqlite"
    _seed_db(db_path)
    load_article_73_versions(db_path, _confirmed_copy(tmp_path))
    vm = VersionManager(db_path)
    # Art. 12: 96-21 Art. 2 adds a fifth case of fixed-term contract.
    old_12 = vm.as_of("loi-90-11#12", on="1996-07-09").version
    new_12 = vm.as_of("loi-90-11#12", on="1996-07-10").version
    assert old_12 is not None and new_12 is not None
    assert "par nature temporaires" not in old_12.content
    assert "par nature temporaires" in new_12.content
    assert new_12.content.count("\n") == old_12.content.count("\n") + 1


def test_inserted_articles_do_not_exist_before_1996(tmp_path: Path) -> None:
    db_path = tmp_path / "test.sqlite"
    _seed_db(db_path)
    load_article_73_versions(db_path, _confirmed_copy(tmp_path))
    vm = VersionManager(db_path)
    for number in ["12 bis", "93 bis", "143 bis", "146 bis"]:
        assert vm.as_of(f"loi-90-11#{number}", on="1996-07-09").status == "not_yet_existing"
        assert vm.as_of(f"loi-90-11#{number}", on="1996-07-10").version is not None


def test_second_run_and_relations_change_nothing(tmp_path: Path) -> None:
    db_path = tmp_path / "test.sqlite"
    _seed_db(db_path)
    manifest = _confirmed_copy(tmp_path)
    load_article_73_versions(db_path, manifest)
    assert load_article_73_versions(db_path, manifest).versions_written == 0
    vm = VersionManager(db_path)
    with closing(connect(db_path)) as conn:
        rows = conn.execute(
            "SELECT r.id, a.number FROM text_relation r JOIN article a ON a.id = r.to_article_id;"
        ).fetchall()
    assert len(rows) == 16
    refused = set()
    for relation_id, number in rows:
        try:
            assert vm.apply_relation(relation_id) == []
        except TimelineConflict:
            refused.add(number)
    # 96-21 prints only the added part of these four articles ("5ème paragraphe", "alinéa 2",
    # "deux alinéas", "3ème paragraphe de l'alinéa 1er"): code never composes such a wording,
    # so apply_relation refuses them; the loader writes the wording a human composed and checked.
    assert refused == {"12", "13", "31", "54"}


def test_versions_table_has_28_rows() -> None:
    table = versions_table(_manifest())
    assert len(table.splitlines()) == 2 + 28
    assert "| 134 | v2 | ordonnance-96-21 | 1996-07-10 | in force |" in table
