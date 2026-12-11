"""Unit tests for Feature F2.5 OntologyTagger CSV loading and article tagging."""

import sqlite3
from pathlib import Path

import pytest

from app.common.migrate import db_init
from app.common.repository import (
    count_rows,
    insert_article,
    insert_article_version,
    insert_legal_text,
    insert_structural_unit,
    list_concepts_with_synonyms,
)
from app.f2_structure.ontology_tagger import OntologyTagger


def _seed_corpus(db_path: Path) -> tuple[int, int]:
    """Create a temporary SQLite corpus with two articles for tagging tests."""
    db_init(db_path)
    conn = sqlite3.connect(db_path)
    try:
        tid = insert_legal_text(conn, ref_key="loi-fake-90", kind="loi", norm_rank=2)
        uid = insert_structural_unit(
            conn, legal_text_id=tid, parent_id=None, level=1, label="Repos et conges", order_idx=1
        )
        a1 = insert_article(
            conn,
            legal_text_id=tid,
            unit_id=uid,
            number="41",
            base_number=41,
            sub_number=None,
            suffix=None,
            order_idx=1,
        )
        insert_article_version(
            conn,
            article_id=a1,
            content="Tout travailleur a droit a un conge paye annuel.",
            paragraphs=["Tout travailleur a droit a un conge paye annuel."],
            valid_from="1990-04-25",
            valid_to=None,
        )
        a2 = insert_article(
            conn,
            legal_text_id=tid,
            unit_id=None,
            number="99",
            base_number=99,
            sub_number=None,
            suffix=None,
            order_idx=2,
        )
        insert_article_version(
            conn,
            article_id=a2,
            content="Disposition generale sans terme specifique.",
            paragraphs=["Disposition generale sans terme specifique."],
            valid_from="1990-04-25",
            valid_to=None,
        )
        conn.commit()
        return a1, a2
    finally:
        conn.close()


def test_load_concepts_csv_idempotent_and_tags_articles(tmp_path: Path) -> None:
    """OntologyTagger loads CSV idempotently and tags articles with validated=0."""
    db_path = tmp_path / "ont.sqlite"
    a1, a2 = _seed_corpus(db_path)

    csv_path = tmp_path / "concepts.csv"
    csv_path.write_text(
        "id,parent_id,label_fr,synonyms,source,status\n"
        "10,,droit du travail,,test,draft\n"
        "20,10,conge annuel,conge paye|conge remunere,test,draft\n"
        "30,10,travailleur,salarie,test,draft\n",
        encoding="utf-8",
    )

    tagger = OntologyTagger(db_path)
    assert tagger.load_concepts_csv(csv_path) == 3
    # Second call must be idempotent without duplicating rows
    assert tagger.load_concepts_csv(csv_path) == 3

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        assert count_rows(conn, "concept") == 3
        assert count_rows(conn, "concept_synonym") == 3
        concepts = list_concepts_with_synonyms(conn)
        assert [c["label_fr"] for c in concepts] == [
            "droit du travail",
            "conge annuel",
            "travailleur",
        ]
    finally:
        conn.close()

    tags_a1 = tagger.tag_article(a1)
    assert tags_a1 == ["conge annuel", "travailleur"]
    assert tagger.tag_article(a2) == []

    # tag_all(only_untagged=True) skips already-tagged a1 and finds 0 new matches on a2
    assert tagger.tag_all(only_untagged=True) == 0
    # tag_all(only_untagged=False) re-tags a1 cleanly
    assert tagger.tag_all(only_untagged=False) == 1

    conn = sqlite3.connect(db_path)
    try:
        rows = conn.execute(
            "SELECT article_id, concept_id, source, validated "
            "FROM article_concept ORDER BY concept_id"
        ).fetchall()
        assert rows == [(a1, 20, "manual", 0), (a1, 30, "manual", 0)]
    finally:
        conn.close()


def test_load_concepts_csv_rejects_unverified_validated_row(tmp_path: Path) -> None:
    """OntologyTagger rejects CSV rows marked validated without verified provenance."""
    db_path = tmp_path / "ont_bad.sqlite"
    db_init(db_path)
    bad_csv = tmp_path / "bad.csv"
    bad_csv.write_text(
        "id,parent_id,label_fr,synonyms,source,status\n1,,conge annuel,,UNVERIFIED,validated\n",
        encoding="utf-8",
    )
    tagger = OntologyTagger(db_path)
    with pytest.raises(ValueError, match="lacks verified source"):
        tagger.load_concepts_csv(bad_csv)


def test_tag_article_uses_llm_fallback_when_no_keyword_matches(tmp_path: Path) -> None:
    """When keywords miss and gateway is set, cached LLM tags articles with source='llm'."""
    from app.common.llm_gateway import FakeBackend, LLMGateway

    db_path = tmp_path / "ont_llm.sqlite"
    _a1, a2 = _seed_corpus(db_path)
    csv_path = tmp_path / "concepts.csv"
    csv_path.write_text(
        "id,parent_id,label_fr,synonyms,source,status\n"
        "10,,droit du travail,,test,draft\n"
        "20,10,conge annuel,conge paye,test,draft\n",
        encoding="utf-8",
    )
    gateway = LLMGateway(
        backend=FakeBackend(
            scripted={"concept_tag": ['{"labels": ["droit du travail", "unknown"]}']}
        ),
        db_path=db_path,
    )
    tagger = OntologyTagger(db_path, gateway=gateway)
    tagger.load_concepts_csv(csv_path)

    labels = tagger.tag_article(a2)
    assert labels == ["droit du travail"]
    assert gateway.stats()["requests"] == 1

    conn = sqlite3.connect(db_path)
    try:
        rows = conn.execute(
            "SELECT concept_id, source, validated FROM article_concept WHERE article_id = ?",
            (a2,),
        ).fetchall()
        assert rows == [(10, "llm", 0)]
    finally:
        conn.close()
