"""Unit tests for Feature F4.5 stretch RDF/SPARQL export via rdflib."""

from pathlib import Path

import pytest

from app.common.db import connect
from app.common.migrate import db_init
from app.common.repository import (
    insert_article,
    insert_article_version,
    insert_concept_synonym,
    insert_legal_text,
    insert_text_relation,
    replace_article_concepts,
    upsert_concept,
)
from app.f4_retrieval.rdf_export import build_rdf_graph, export_rdf_turtle, run_sparql_select


def _seed_rdf_db(db_path: Path) -> None:
    """Build a minimal FAKE SQLite graph with texts, articles, relations, and SKOS concepts."""
    db_init(db_path)
    with connect(db_path) as conn:
        t1 = insert_legal_text(conn, ref_key="fake-law", kind="loi", norm_rank=2, title="Loi fake")
        t2 = insert_legal_text(
            conn, ref_key="fake-ord", kind="ordonnance", norm_rank=2, title="Ord fake"
        )
        a1 = insert_article(
            conn,
            legal_text_id=t1,
            unit_id=None,
            number="10",
            base_number=10,
            sub_number=None,
            suffix=None,
            order_idx=1,
        )
        insert_article_version(conn, article_id=a1, content="Texte fictif.", paragraphs=["Texte."])
        insert_text_relation(
            conn,
            from_text_id=t2,
            to_text_id=t1,
            to_article_id=a1,
            relation_type="abrogates",
            status="validated",
        )
        c1 = upsert_concept(conn, concept_id=1, parent_id=None, label_fr="travail")
        c2 = upsert_concept(conn, concept_id=2, parent_id=c1, label_fr="conge")
        insert_concept_synonym(conn, concept_id=c2, term="vacances")
        replace_article_concepts(conn, article_id=a1, concept_ids=[c2], source="manual")
        conn.commit()


def test_rdf_turtle_export_and_sparql_select(tmp_path: Path) -> None:
    """Turtle export includes LegalText, Article, relation predicate, and SKOS hierarchy."""
    db_path = tmp_path / "rdf.sqlite"
    _seed_rdf_db(db_path)

    ttl = export_rdf_turtle(db_path)
    assert "@prefix juri:" in ttl
    assert "@prefix skos:" in ttl
    assert "fake-law" in ttl
    assert "juri:abrogates" in ttl

    graph = build_rdf_graph(db_path)
    assert len(graph) >= 12

    abrogations = run_sparql_select(
        db_path,
        "PREFIX juri: <https://jurideazor.local/vocab#> "
        "SELECT ?src ?num WHERE { ?src juri:abrogates ?art . ?art juri:articleNumber ?num }",
    )
    assert len(abrogations) == 1
    assert abrogations[0]["src"].endswith("/text/fake-ord")
    assert abrogations[0]["num"] == "10"

    skos_rows = run_sparql_select(
        db_path,
        "PREFIX skos: <http://www.w3.org/2004/02/skos/core#> "
        "SELECT ?child ?parent WHERE { "
        "?c skos:prefLabel ?child ; skos:broader ?p . ?p skos:prefLabel ?parent }",
    )
    assert skos_rows == [{"child": "conge", "parent": "travail"}]


def test_run_sparql_select_blocks_mutations(tmp_path: Path) -> None:
    """Read-only SPARQL runner rejects UPDATE/DELETE/DROP statements."""
    db_path = tmp_path / "rdf_ro.sqlite"
    _seed_rdf_db(db_path)
    with pytest.raises(ValueError, match="read-only SPARQL SELECT"):
        run_sparql_select(db_path, "DELETE WHERE { ?s ?p ?o }")
