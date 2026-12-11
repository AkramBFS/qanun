"""Tests for the articles inserted into loi 90-11 by loi 91-29, décret législatif 94-03
and ordonnance 97-02 (F3.2).

The same loader as Arts. 73, 73-1, 73-4 reads a third manifest. Expected dates and words come
from that manifest, read on JO n° 68/1991 pp. 2167-2168 (loi 91-29, Art. 3),
JO n° 20/1994 p. 5 (décret législatif 94-03, Art. 1er) and JO n° 3/1997 p. 6
(ordonnance 97-02, Arts. 2-4).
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
    Path(__file__).resolve().parents[3]
    / "data"
    / "manifests"
    / "loi-90-11-inserted-1991-1997.verified.json"
)
_ARTICLES = ["73-2", "73-3", "73-5", "73-6", "87 bis", "52 bis", "52 ter", "52 quater"]
_STUBS = [
    ("loi-91-29", "loi", "91-29", "1991-12-21"),
    ("decret-legislatif-94-03", "decret_legislatif", "94-03", "1994-04-11"),
    ("ordonnance-97-02", "ordonnance", "97-02", "1997-01-11"),
]


def _confirmed_copy(tmp_path: Path) -> Path:
    """Copy the manifest into tmp_path, marked as confirmed by a reviewer."""
    manifest = json.loads(_MANIFEST.read_text(encoding="utf-8"))
    manifest["confirmed_by"], manifest["confirmed_on"] = "Reviewer", "2026-12-11"
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    return path


def _number_parts(number: str) -> tuple[int, int | None, str | None]:
    """Split '73-2' into (73, 2, None) and '52 bis' into (52, None, 'bis')."""
    if "-" in number:
        base, sub = number.split("-")
        return int(base), int(sub), None
    base, _, suffix = number.partition(" ")
    return int(base), None, suffix or None


def _seed_db(path: Path) -> None:
    """Create loi 90-11 with undated snapshots of the eight articles and the three stubs."""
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
        for ref_key, kind, number, signed in _STUBS:
            insert_legal_text(
                conn,
                ref_key=ref_key,
                kind=kind,
                number=number,
                date_signed=signed,
                norm_rank=2,
                is_stub=True,
            )
        for order, number in enumerate(_ARTICLES, start=1):
            base, sub, suffix = _number_parts(number)
            article_id = insert_article(
                conn,
                legal_text_id=law_id,
                unit_id=None,
                number=number,
                base_number=base,
                sub_number=sub,
                suffix=suffix,
                order_idx=order,
            )
            body = f"Texte consolidé de l'article {number}."
            insert_article_version(conn, article_id=article_id, content=body, paragraphs=[body])
        rebuild_fts(conn)
        conn.commit()


def test_each_inserted_article_starts_on_its_jo_date(tmp_path: Path) -> None:
    db_path = tmp_path / "test.sqlite"
    _seed_db(db_path)
    report = load_article_73_versions(db_path, _confirmed_copy(tmp_path))
    assert (report.versions_written, report.relations_recorded) == (8, 8)

    vm = VersionManager(db_path)
    # Art. 73-6 was inserted by loi 91-29, published in JO n° 68 of 1991-12-25.
    assert vm.as_of("loi-90-11#73-6", on="1991-12-24").status == "not_yet_existing"
    art_73_6 = vm.as_of("loi-90-11#73-6", on="1991-12-25").version
    assert art_73_6 is not None
    assert "cumulables et rémunérées" in art_73_6.content

    # Art. 87 bis: décret législatif 94-03, JO n° 20 of 1994-04-13.
    assert vm.as_of("loi-90-11#87 bis", on="1994-04-12").status == "not_yet_existing"
    assert vm.as_of("loi-90-11#87 bis", on="1994-04-13").version is not None

    # Art. 52 ter: ordonnance 97-02, JO n° 3 of 1997-01-12; two paragraphs in the JO.
    assert vm.as_of("loi-90-11#52 ter", on="1997-01-11").status == "not_yet_existing"
    art_52_ter = vm.as_of("loi-90-11#52 ter").version
    assert art_52_ter is not None
    assert art_52_ter.valid_from == "1997-01-12"
    assert art_52_ter.content.count("\n") == 1


def test_second_run_and_relations_change_nothing(tmp_path: Path) -> None:
    db_path = tmp_path / "test.sqlite"
    _seed_db(db_path)
    manifest = _confirmed_copy(tmp_path)
    load_article_73_versions(db_path, manifest)
    assert load_article_73_versions(db_path, manifest).versions_written == 0
    vm = VersionManager(db_path)
    with closing(connect(db_path)) as conn:
        ids = [row["id"] for row in conn.execute("SELECT id FROM text_relation;")]
    assert len(ids) == 8
    assert all(vm.apply_relation(relation_id) == [] for relation_id in ids)


def test_versions_table_has_eight_rows() -> None:
    table = versions_table(json.loads(_MANIFEST.read_text(encoding="utf-8")))
    assert len(table.splitlines()) == 2 + 8
    assert "| 87 bis | v1 | decret-legislatif-94-03 | 1994-04-13 | in force |" in table
