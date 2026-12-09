"""Tests for the F3.2 loader of the dated versions of loi 90-11 Arts. 73, 73-1 and 73-4.

Expected dates and words come from the manifest, which was read on the JO pages:
JO n° 17/1990 p. 494 (original Art. 73), JO n° 68/1991 pp. 2167-2168 (loi 91-29, Arts. 2-3)
and JO n° 43/1996 p. 7 (ordonnance 96-21, Art. 9).
"""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from app.common.db import connect
from app.common.migrate import db_init
from app.common.repository import (
    insert_article,
    insert_article_version,
    insert_legal_text,
    rebuild_fts,
    upsert_article_embedding,
)
from app.f3_versions.art73_loader import (
    load_article_73_versions,
    read_confirmed_manifest,
    versions_table,
)
from app.f3_versions.version_manager import VersionManager

_MANIFEST = (
    Path(__file__).resolve().parents[3] / "data" / "manifests" / "loi-90-11-art73.verified.json"
)


def _manifest_copy(tmp_path: Path, confirmed: bool) -> Path:
    """Copy the real manifest, marked as confirmed or not, into tmp_path."""
    manifest = json.loads(_MANIFEST.read_text(encoding="utf-8"))
    manifest["confirmed_by"] = "Reviewer" if confirmed else None
    manifest["confirmed_on"] = "2026-12-09" if confirmed else None
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    return path


def _add_snapshot(conn: sqlite3.Connection, law_id: int, number: str, order: int) -> None:
    """Insert one article with an undated consolidated snapshot and an embedding."""
    article_id = insert_article(
        conn,
        legal_text_id=law_id,
        unit_id=None,
        number=number,
        base_number=73,
        sub_number=None if number == "73" else int(number.split("-")[1]),
        suffix=None,
        order_idx=order,
    )
    body = f"Texte consolidé de l'article {number}."
    version_id = insert_article_version(
        conn, article_id=article_id, content=body, paragraphs=[body]
    )
    upsert_article_embedding(conn, version_id=version_id, model="m", dim=2, vector=b"\x00" * 8)


def _seed_db(path: Path) -> None:
    """Create loi 90-11 with snapshots of Arts. 73, 73-1, 73-4 and the two stub amending texts."""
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
        for ref_key, kind, signed in [
            ("loi-91-29", "loi", "1991-12-21"),
            ("ordonnance-96-21", "ordonnance", "1996-07-09"),
        ]:
            number = ref_key.split("-", 1)[1]
            insert_legal_text(
                conn,
                ref_key=ref_key,
                kind=kind,
                number=number,
                date_signed=signed,
                norm_rank=2,
                is_stub=True,
            )
        for order, number in enumerate(["73", "73-1", "73-4"], start=1):
            _add_snapshot(conn, law_id, number, order)
        rebuild_fts(conn)
        conn.commit()


def test_unconfirmed_manifest_is_refused(tmp_path: Path) -> None:
    path = _manifest_copy(tmp_path, confirmed=False)
    with pytest.raises(ValueError, match="not confirmed"):
        read_confirmed_manifest(path)


def test_load_writes_dated_versions(tmp_path: Path) -> None:
    db_path = tmp_path / "test.sqlite"
    _seed_db(db_path)
    report = load_article_73_versions(db_path, _manifest_copy(tmp_path, confirmed=True))
    assert (report.versions_written, report.relations_recorded) == (5, 4)
    assert report.invalidated_embeddings == 3

    vm = VersionManager(db_path)
    original = vm.as_of("loi-90-11#73", on="1991-06-01").version
    assert original is not None
    assert (original.valid_from, original.valid_to) == ("1990-04-25", "1991-12-24")
    assert "règlement intérieur" in original.content
    amended = vm.as_of("loi-90-11#73", on="1995-01-01").version
    assert amended is not None
    assert amended.content.startswith("Le licenciement à caractère disciplinaire")

    # Art. 73-1 was inserted by loi 91-29 (JO n° 68/1991): it did not exist before.
    assert vm.as_of("loi-90-11#73-1", on="1991-06-01").status == "not_yet_existing"
    inserted = vm.as_of("loi-90-11#73-1", on="2000-01-01").version
    assert inserted is not None
    assert "et la qualification" in inserted.content

    first = vm.as_of("loi-90-11#73-4", on="1993-03-15").version
    assert first is not None
    assert (first.valid_from, first.valid_to) == ("1991-12-25", "1996-07-09")
    current = vm.as_of("loi-90-11#73-4").version
    assert current is not None
    assert current.valid_from == "1996-07-10"


def test_second_run_changes_nothing(tmp_path: Path) -> None:
    db_path = tmp_path / "test.sqlite"
    _seed_db(db_path)
    manifest = _manifest_copy(tmp_path, confirmed=True)
    load_article_73_versions(db_path, manifest)
    again = load_article_73_versions(db_path, manifest)
    assert (again.versions_written, again.invalidated_embeddings) == (0, 0)

    vm = VersionManager(db_path)
    with closing(connect(db_path)) as conn:
        relation_ids = [row["id"] for row in conn.execute("SELECT id FROM text_relation;")]
    assert len(relation_ids) == 4
    assert all(vm.apply_relation(relation_id) == [] for relation_id in relation_ids)


def test_stub_texts_stay_stubs_but_get_their_source(tmp_path: Path) -> None:
    db_path = tmp_path / "test.sqlite"
    _seed_db(db_path)
    load_article_73_versions(db_path, _manifest_copy(tmp_path, confirmed=True))
    with closing(connect(db_path)) as conn:
        rows = conn.execute(
            "SELECT lt.is_stub, lt.page_start, sd.jo_number FROM legal_text lt "
            "JOIN source_document sd ON sd.id = lt.source_document_id "
            "WHERE lt.ref_key IN ('loi-91-29', 'ordonnance-96-21') ORDER BY lt.ref_key;"
        ).fetchall()
    assert [tuple(row) for row in rows] == [(1, 7, "68"), (1, 6, "43")]


def test_refuses_an_article_that_already_has_dated_versions(tmp_path: Path) -> None:
    db_path = tmp_path / "test.sqlite"
    _seed_db(db_path)
    with closing(connect(db_path)) as conn:
        conn.execute("UPDATE article_version SET valid_from = '1990-04-25';")
        conn.commit()
    with pytest.raises(ValueError, match="already dated"):
        load_article_73_versions(db_path, _manifest_copy(tmp_path, confirmed=True))
    with closing(connect(db_path)) as conn:
        assert conn.execute("SELECT COUNT(*) FROM text_relation;").fetchone()[0] == 0


def test_versions_table_lists_every_version() -> None:
    table = versions_table(json.loads(_MANIFEST.read_text(encoding="utf-8")))
    lines = table.splitlines()
    assert len(lines) == 2 + 5
    assert lines[2].startswith("| 73 | v1 | loi-90-11 | 1990-04-25 | 1991-12-24 |")
    assert "| 73-4 | v2 | ordonnance-96-21 | 1996-07-10 | in force |" in table
