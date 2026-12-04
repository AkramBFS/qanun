"""Tests for F3.2 Ordonnance n° 97-03 verified loader and Option A1 abrogation timeline."""

from contextlib import closing
from pathlib import Path

from app.common.db import connect
from app.common.migrate import db_init
from app.common.repository import (
    count_article_embeddings,
    insert_article,
    insert_article_version,
    insert_legal_text,
    insert_text_relation,
    rebuild_fts,
    update_legal_text_snapshot_not_before,
    upsert_article_embedding,
)
from app.f3_versions.ord_97_03_loader import load_ordonnance_97_03
from app.f3_versions.version_manager import VersionManager

_MANIFEST = (
    Path(__file__).resolve().parents[3] / "data" / "manifests" / "ordonnance-97-03.verified.json"
)


def _seed_db(path: Path) -> None:
    """Create minimal DB mimicking pre-Stage-1 loi-90-11 Arts. 22-26, 41, and ord-97-03 stub."""
    db_init(path)
    with closing(connect(path)) as conn:
        loi_id = insert_legal_text(
            conn,
            ref_key="loi-90-11",
            kind="loi",
            number="90-11",
            date_signed="1990-04-21",
            title="relative aux relations de travail",
            norm_rank=2,
            is_consolidated=True,
            snapshot_not_before="1997-01-11",
        )
        ord_id = insert_legal_text(
            conn,
            ref_key="ordonnance-97-03",
            kind="ordonnance",
            number="97-03",
            date_signed="1997-01-11",
            norm_rank=2,
            is_stub=True,
        )
        insert_text_relation(
            conn,
            from_text_id=ord_id,
            to_text_id=loi_id,
            relation_type="modifies",
            evidence_snippet="l'ordonnance n° 97-03 du 11 janvier 1997",
            status="proposed",
        )
        bodies = {
            "22": "La durée légale de travail est fixée à quarante-quatre (44) heures.",
            "23": "Par dérogation à l'article 22 ci-dessus.",
            "24": "Dans les exploitations agricoles, 2000 heures.",
            "25": "Séance continue, pause d'une heure.",
            "26": "L'amplitude journalière ne doit pas dépasser douze heures.",
            "41": "Deux jours et demi par mois de travail.",
        }
        for idx, (num, body) in enumerate(bodies.items(), start=1):
            aid = insert_article(
                conn,
                legal_text_id=loi_id,
                unit_id=None,
                number=num,
                base_number=int(num),
                sub_number=None,
                suffix=None,
                order_idx=idx,
            )
            vid = insert_article_version(
                conn,
                article_id=aid,
                content=body,
                paragraphs=[body],
                version_kind="consolidated_snapshot",
            )
            upsert_article_embedding(
                conn, version_id=vid, model="BAAI/bge-m3", dim=2, vector=b"\x00" * 8
            )
        rebuild_fts(conn)
        conn.commit()


def test_load_ordonnance_97_03_and_temporal_lookups(tmp_path: Path) -> None:
    db_path = tmp_path / "test.sqlite"
    _seed_db(db_path)

    rep1 = load_ordonnance_97_03(db_path, _MANIFEST)
    assert rep1.ord_articles_inserted == 10
    assert rep1.loi_versions_dated == 5
    assert rep1.relations_validated == 5
    assert rep1.stub_relations_rejected == 1
    assert rep1.applied_relations == 5
    assert rep1.fts_rows == 16

    # Article 41 embedding stays untouched (at least 1 preserved, plus unchanged ones)
    with closing(connect(db_path)) as conn:
        assert count_article_embeddings(conn, "BAAI/bge-m3") >= 1
        stub = conn.execute(
            "SELECT status, validated_by FROM text_relation WHERE to_article_id IS NULL;"
        ).fetchone()
        assert dict(stub) == {"status": "rejected", "validated_by": "Akram"}

    vm = VersionManager(db_path)
    assert vm.as_of("loi-90-11#22", on="2026-12-04").status == "abrogated"
    abr = vm.as_of("loi-90-11#22", on="1997-03-12")
    assert abr.status == "abrogated"
    assert abr.abrogated_on == "1997-03-12"
    assert abr.abrogated_by == "ordonnance-97-03"

    before_change = vm.as_of("loi-90-11#22", on="1995-01-01")
    assert before_change.status == "in_force"
    assert before_change.reliable is True
    assert before_change.version is not None
    assert "quarante quatre (44) heures" in before_change.version.content
    assert before_change.version.valid_from == "1990-04-25"
    assert before_change.version.valid_to == "1997-03-11"

    assert vm.as_of("loi-90-11#22", on="1990-04-24").status == "not_yet_existing"

    ord_now = vm.as_of("ordonnance-97-03#2", on="2026-12-04")
    assert ord_now.status == "in_force"
    assert ord_now.version is not None
    assert "quarante (40) heures" in ord_now.version.content
    assert ord_now.version.valid_from == "1997-03-12"

    assert vm.as_of("ordonnance-97-03#2", on="1997-03-11").status == "not_yet_existing"

    # Untouched consolidated article stays before_snapshot before 1997-01-11
    art41 = vm.as_of("loi-90-11#41", on="1995-01-01")
    assert art41.status == "before_snapshot"
    assert art41.reliable is False

    # Idempotent re-run
    rep2 = load_ordonnance_97_03(db_path, _MANIFEST)
    assert rep2.ord_articles_inserted == 0
    assert rep2.loi_versions_dated == 0
    assert rep2.stub_relations_rejected == 0
    assert rep2.applied_relations == 0
    assert rep2.fts_rows == 16


def test_constitution_snapshot_not_before_excludes_1995(tmp_path: Path) -> None:
    db_path = tmp_path / "test_consti.sqlite"
    _seed_db(db_path)
    with closing(connect(db_path)) as conn:
        const_id = insert_legal_text(
            conn,
            ref_key="constitution-1996-extract",
            kind="constitution",
            norm_rank=1,
            is_consolidated=False,
            snapshot_not_before=None,
        )
        aid = insert_article(
            conn,
            legal_text_id=const_id,
            unit_id=None,
            number="55",
            base_number=55,
            sub_number=None,
            suffix=None,
            order_idx=1,
        )
        const_vid = insert_article_version(
            conn,
            article_id=aid,
            content="Tous les citoyens ont droit au travail.",
            paragraphs=["Tous les citoyens ont droit au travail."],
            version_kind="consolidated_snapshot",
        )
        conn.commit()

    load_ordonnance_97_03(db_path, _MANIFEST)
    vm = VersionManager(db_path)
    assert const_vid in vm.versions_in_force("1995-01-01")

    with closing(connect(db_path)) as conn:
        updated = update_legal_text_snapshot_not_before(
            conn, "constitution-1996-extract", "1996-12-07"
        )
        conn.commit()
    assert updated == 1

    in_force_1995 = vm.versions_in_force("1995-01-01")
    assert const_vid not in in_force_1995
    assert len(in_force_1995) == 5  # only loi-90-11 Arts. 22..26
    assert const_vid in vm.versions_in_force("2026-12-04")
