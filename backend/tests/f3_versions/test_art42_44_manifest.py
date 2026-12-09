"""Tests for the dated versions of loi 90-11 Arts. 42 and 44 (F3.2).

The same loader as Arts. 73, 73-1, 73-4 reads a second manifest. Expected dates and words come
from that manifest, read on JO n° 17/1990 p. 491 (original wording) and JO n° 43/1996 pp. 6-7
(ordonnance 96-21, Arts. 6 and 7).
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
from app.f3_versions.version_manager import VersionManager

_MANIFEST = (
    Path(__file__).resolve().parents[3] / "data" / "manifests" / "loi-90-11-art42-44.verified.json"
)


def _confirmed_copy(tmp_path: Path) -> Path:
    """Copy the manifest into tmp_path, marked as confirmed by a reviewer."""
    manifest = json.loads(_MANIFEST.read_text(encoding="utf-8"))
    manifest["confirmed_by"], manifest["confirmed_on"] = "Reviewer", "2026-12-09"
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    return path


def _seed_db(path: Path) -> None:
    """Create loi 90-11 with undated snapshots of Arts. 42 and 44, and the 96-21 stub."""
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
        for order, number in enumerate(["42", "44"], start=1):
            article_id = insert_article(
                conn,
                legal_text_id=law_id,
                unit_id=None,
                number=number,
                base_number=int(number),
                sub_number=None,
                suffix=None,
                order_idx=order,
            )
            body = f"Texte consolidé de l'article {number}."
            insert_article_version(conn, article_id=article_id, content=body, paragraphs=[body])
        rebuild_fts(conn)
        conn.commit()


def test_load_gives_two_dated_versions_per_article(tmp_path: Path) -> None:
    db_path = tmp_path / "test.sqlite"
    _seed_db(db_path)
    report = load_article_73_versions(db_path, _confirmed_copy(tmp_path))
    assert (report.versions_written, report.relations_recorded) == (4, 2)

    vm = VersionManager(db_path)
    before = vm.as_of("loi-90-11#42", on="1995-01-01").version
    assert before is not None
    assert (before.valid_from, before.valid_to) == ("1990-04-25", "1996-07-09")
    assert "régions du Sud" in before.content
    now = vm.as_of("loi-90-11#42").version
    assert now is not None
    assert "wilayas du Sud" in now.content

    old_44 = vm.as_of("loi-90-11#44", on="1995-01-01").version
    assert old_44 is not None
    assert "nouvellement recrutés" in old_44.content
    new_44 = vm.as_of("loi-90-11#44", on="1996-07-10").version
    assert new_44 is not None
    assert new_44.content.startswith("La période supérieure")


def test_second_run_and_relations_change_nothing(tmp_path: Path) -> None:
    db_path = tmp_path / "test.sqlite"
    _seed_db(db_path)
    manifest = _confirmed_copy(tmp_path)
    load_article_73_versions(db_path, manifest)
    assert load_article_73_versions(db_path, manifest).versions_written == 0
    vm = VersionManager(db_path)
    with closing(connect(db_path)) as conn:
        ids = [row["id"] for row in conn.execute("SELECT id FROM text_relation;")]
    assert len(ids) == 2
    assert all(vm.apply_relation(relation_id) == [] for relation_id in ids)


def test_versions_table_has_four_rows() -> None:
    table = versions_table(json.loads(_MANIFEST.read_text(encoding="utf-8")))
    assert len(table.splitlines()) == 2 + 4
    assert "| 44 | v2 | ordonnance-96-21 | 1996-07-10 | in force |" in table
